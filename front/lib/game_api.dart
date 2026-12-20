import 'dart:convert';
import 'platform_native.dart' if (dart.library.html) 'platform_web.dart' as platform;

typedef Json = Map<String, dynamic>;
typedef LogPosition = ({String? before, int? offset});
typedef LogPage = ({List<Json> items, LogPosition? next});

class ApiError implements Exception {
  const ApiError(this.status, this.message, {this.code, this.requestId});

  final int status;
  final String message;
  final String? code;
  final String? requestId;
}

class GameApi {
  static const demo = bool.fromEnvironment('DEMO_GAME_API');
  static const team = !bool.fromEnvironment('LOCAL_GAME_API');
  static const _configuredOrigin = String.fromEnvironment('GAME_API_ORIGIN');
  static final base = _configuredOrigin.isEmpty ? platform.defaultApiOrigin : _configuredOrigin;
  static final _tokenKey =
      demo ? 'cm71.demo.session' : 'cm71.access_token:$base';
  String? get _token => platform.session[_tokenKey];
  void clearToken() => platform.session.remove(_tokenKey);
  final _demo = _DemoApi();

  Future<dynamic> _send(
    String path, {
    String method = 'GET',
    Json? body,
    String? requestId,
  }) async {
    if (demo) return _demo.send(path, method, body, requestId, _token);
    final token = team ? _token : null;
    final response = await platform.sendRequest(
      method,
      '$base/api$path',
      {
        if (token != null) 'Authorization': 'Bearer $token',
        if (body != null) 'Content-Type': 'application/json',
        if (requestId != null) 'Idempotency-Key': requestId,
      },
      body == null ? null : jsonEncode(body),
    );

    final status = response.status;
    try {
      final raw = response.body;
      final data = raw.isEmpty ? null : jsonDecode(raw);
      if (status >= 200 && status < 300) return data;
      final detail = team
          ? data
          : data is Map
              ? data['detail']
              : null;
      if (detail is Map && detail['message'] is String) {
        throw ApiError(status, detail['message'] as String,
            code: detail['code'] as String?,
            requestId: detail['request_id'] as String?);
      }
    } on FormatException {
      // A proxy or network error can return a non-JSON response.
    } on TypeError {
      // The API success and error envelopes are JSON objects.
    }
    throw ApiError(status, status == 0 ? '서버에 연결할 수 없어요.' : '요청을 처리하지 못했어요.');
  }

  Future<Json> request(String path,
      {String method = 'GET', Json? body, String? requestId}) async {
    final result =
        await _send(path, method: method, body: body, requestId: requestId);
    if (result is Json) return result;
    throw const ApiError(502, '서버 응답 형식이 올바르지 않아요.');
  }

  Future<Json> login(Json body) async {
    final result = await request('/auth/login', method: 'POST', body: body);
    if (!team) return result;
    final token = result['access_token'];
    final user = result['user'];
    if (token is! String || token.isEmpty || user is! Json) {
      throw const ApiError(502, '로그인 응답 형식이 올바르지 않아요.');
    }
    platform.session[_tokenKey] = token;
    return user;
  }

  Future<void> logout() async {
    if (team) {
      clearToken();
    } else {
      await request('/auth/logout', method: 'POST');
    }
  }

  Future<List<Json>> categories() async {
    if (!team)
      return [
        {'code': 'animal', 'name': '동물', 'description': '살아 있는 동물을 맞혀보세요.'},
        {'code': 'food', 'name': '음식', 'description': '먹을 수 있는 것을 맞혀보세요.'},
      ];
    final value = await _send('/categories');
    if (value is! List || value.any((item) => item is! Json)) {
      throw const ApiError(502, '카테고리 응답 형식이 올바르지 않아요.');
    }
    return value.cast<Json>();
  }

  static Json _turn(Json item) => {
        ...item,
        'question': item['content'],
        'reply': switch (item['reply']) {
          'YES' => '예',
          'NO' => '아니오',
          'UNANSWERABLE' => '예 또는 아니오로 답변할 수 없는 질문입니다.',
          'CORRECT' => '정답입니다!',
          _ => '답변을 표시할 수 없어요.',
        },
      };

  static String screenStatus(String status) => switch (status) {
        'in_progress' => 'active',
        'failed' => 'failure',
        'given_up' => 'give_up',
        _ => status,
      };

  // Keep the existing screen model stable for the local FastAPI and team API.
  Json game(Json data) {
    if (!team) return data;
    return {
      ...data,
      'game_id': data['id'].toString(),
      'status': screenStatus(data['status'] as String),
      if (data.containsKey('messages'))
        'questions': rows(data, 'messages').map(_turn).toList(),
    };
  }

  Future<Json> send(Json current, String content, String? key) async {
    final id = current['game_id'];
    final endpoint = team ? 'messages' : 'questions';
    final result = await request('/games/$id/$endpoint',
        method: 'POST', body: {'content': content}, requestId: key);
    if (!team) return result;
    final turn = result['message'] as Json;
    final gameData = result['game'] as Json;
    final turns = {
      for (final item in rows(current, 'questions')) item['seq'] as int: item,
      turn['seq'] as int: _turn(turn)
    };
    if (turns.length != gameData['used_count']) {
      // A replay may include a newer game state than this tab has seen.
      return game(await request('/games/$id'));
    }
    final order = turns.keys.toList()..sort();
    return {
      ...current,
      ...game(gameData),
      'questions': [for (final seq in order) turns[seq]!]
    };
  }

  Future<LogPage> adminLogs(String userId, {LogPosition? position}) async {
    final path = Uri(path: '/admin/logs', queryParameters: {
      'user_id': userId,
      if (team) 'limit': '100',
      if (position?.before case final cursor?) 'before': cursor,
      if (position?.offset case final offset?) 'offset': offset.toString(),
    });
    final data = await request(path.toString());
    final items = rows(data, team ? 'items' : 'logs');
    LogPosition? next;
    if (data.containsKey('next_cursor')) {
      final cursor = data['next_cursor'];
      if (cursor is String && cursor.isNotEmpty) {
        next = (before: cursor, offset: null);
      }
    } else if (data['total'] case final int total) {
      // The existing test server returns a total instead of a cursor.
      final offset = (position?.offset ?? 0) + items.length;
      if (items.isNotEmpty && offset < total) {
        next = (before: null, offset: offset);
      }
    }
    return (items: items, next: next);
  }

  Future<List<Json>> listing(String path, String localKey,
      {bool paged = true}) async {
    if (!team || !paged) {
      return rows(await request(path), team ? 'items' : localKey);
    }
    final result = <Json>[];
    final separator = path.contains('?') ? '&' : '?';
    while (true) {
      final data =
          await request('$path${separator}limit=20&offset=${result.length}');
      final batch = rows(data, 'items');
      result.addAll(batch);
      if (batch.isEmpty || result.length >= (data['total'] as int))
        return result;
    }
  }
}

List<Json> rows(Json response, String key) =>
    (response[key] as List? ?? []).cast<Json>();

class _DemoApi {
  static const _key = 'cm71.demo.v1';
  static const _categories = [
    {'code': 'animal', 'name': '동물', 'description': '숨은 동물을 맞혀 보세요.'},
    {'code': 'food', 'name': '음식', 'description': '숨은 음식을 맞혀 보세요.'},
  ];
  final _retries = <String, Json>{};
  List<Json> get _games =>
      (jsonDecode(platform.session[_key] ?? '[]') as List)
          .cast<Json>();
  void _save(List<Json> games) =>
      platform.session[_key] = jsonEncode(games);
  String _now() => DateTime.now().toIso8601String();

  Json _summary(Json game) {
    final result = Json.of(game)..remove('messages');
    if (result['status'] == 'in_progress') result['answer'] = null;
    return result;
  }

  dynamic send(
      String path, String method, Json? body, String? key, String? token) {
    final uri = Uri.parse(path);
    final parts = uri.pathSegments;
    const user = {
      'id': 1,
      'email': 'demo@example.com',
      'nickname': '데모 플레이어',
      'role': 'user'
    };
    const admin = {
      'id': 2,
      'email': 'admin@example.com',
      'nickname': '데모 관리자',
      'role': 'admin'
    };
    if (uri.path == '/auth/signup') return user;
    if (uri.path == '/auth/login') {
      final profile = body?['email'] == admin['email'] ? admin : user;
      return {
        'access_token': 'preview-${profile['role']}',
        'token_type': 'bearer',
        'user': profile
      };
    }
    if (token == null) throw const ApiError(401, '로그인이 필요해요.');
    if (uri.path == '/auth/me') return token == 'preview-admin' ? admin : user;
    if (uri.path == '/categories') return _categories;

    final stored = _games;
    final adminPath = parts.firstOrNull == 'admin';
    if (adminPath && token != 'preview-admin')
      throw const ApiError(403, '관리자 권한이 필요해요.');
    final owner = token == 'preview-admin' ? 2 : 1;
    final filterOwner = int.tryParse(uri.queryParameters['user_id'] ?? '');
    final visible = stored
        .where((g) => adminPath
            ? filterOwner == null || g['owner'] == filterOwner
            : g['owner'] == owner)
        .toList()
        .reversed
        .toList();
    Json page(List<Json> items) {
      final offset = int.tryParse(uri.queryParameters['offset'] ?? '') ?? 0;
      return {
        'total': items.length,
        'items': items.skip(offset).take(20).toList()
      };
    }

    if (uri.path == '/admin/users') return page([user, admin]);
    if (uri.path == '/admin/logs') return page(const []);
    if (uri.path == '/admin/games' ||
        (uri.path == '/games' && method == 'GET')) {
      final status = uri.queryParameters['status'];
      return page(visible
          .where((game) => status == null || game['status'] == status)
          .map(_summary)
          .toList());
    }
    if (uri.path == '/me/stats') {
      final counts = {
        for (final status in ['success', 'failed', 'given_up', 'in_progress'])
          status: visible.where((g) => g['status'] == status).length
      };
      final done = visible.length - counts['in_progress']!;
      return {
        'total': visible.length,
        ...counts,
        'success_rate': done == 0 ? 0 : counts['success']! / done
      };
    }
    if (uri.path == '/games' && method == 'POST') {
      final category =
          _categories.firstWhere((c) => c['code'] == body?['category']);
      final game = <String, dynamic>{
        'id': stored.length + 1,
        'owner': owner,
        'category': category,
        'status': 'in_progress',
        'used_count': 0,
        'max_count': 20,
        'remaining_count': 20,
        'answer': category['code'] == 'animal' ? '기린' : '비빔밥',
        'started_at': _now(),
        'ended_at': null,
        'messages': <Json>[],
      };
      _save([...stored, game]);
      return _summary(game);
    }
    final id =
        parts.length >= 2 ? int.tryParse(parts[adminPath ? 2 : 1]) : null;
    final game = visible.where((item) => item['id'] == id).firstOrNull;
    if (game == null) throw const ApiError(404, '게임을 찾을 수 없어요.');
    if (method == 'GET')
      return {..._summary(game), 'messages': game['messages']};
    final retryKey = '$id/$key';
    if (key != null && _retries.containsKey(retryKey)) {
      return {'message': _retries[retryKey], 'game': _summary(game)};
    }
    if (game['status'] != 'in_progress')
      throw const ApiError(409, '이미 끝난 게임이에요.');
    if (parts.last == 'give-up') {
      game['status'] = 'given_up';
      game['ended_at'] = _now();
      _save(stored);
      return _summary(game);
    }

    final content = body?['content'] as String;
    final answer = game['answer'] as String;
    final correct = [
      answer,
      '$answer?',
      '${answer}인가요?',
      '${answer}이야?',
      '${answer}야?'
    ].contains(content);
    final invalid = content.contains('알려줘') || content.contains('무슨');
    final yes = ['포유류', '목이', '한국 음식', '비벼'].any(content.contains);
    final next = (game['used_count'] as int) + 1;
    final message = <String, dynamic>{
      'seq': next,
      'content': content,
      'kind': correct ? 'guess' : 'question',
      'reply': correct
          ? 'CORRECT'
          : invalid
              ? 'UNANSWERABLE'
              : yes
                  ? 'YES'
                  : 'NO',
      'created_at': _now(),
    };
    game['used_count'] = next;
    game['remaining_count'] = 20 - next;
    game['status'] = correct
        ? 'success'
        : next == 20
            ? 'failed'
            : 'in_progress';
    if (game['status'] != 'in_progress') game['ended_at'] = _now();
    (game['messages'] as List).add(message);
    if (key != null) _retries[retryKey] = message;
    _save(stored);
    return {'message': message, 'game': _summary(game)};
  }
}
