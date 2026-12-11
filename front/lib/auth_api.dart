import 'dart:convert';
import 'dart:html' as web;

typedef Json = Map<String, dynamic>;

class ApiError implements Exception {
  const ApiError(this.status, this.message, {this.code, this.requestId});

  final int status;
  final String message;
  final String? code;
  final String? requestId;
}

class AuthApi {

  static const base = String.fromEnvironment('GAME_API_ORIGIN');
  static const _tokenKey = 'cm71.access_token:$base';
  String? get _token => web.window.sessionStorage[_tokenKey];
  void clearToken() => web.window.sessionStorage.remove(_tokenKey);

  Future<dynamic> _send(
    String path, {
    String method = 'GET',
    Json? body,
  }) async {
    final request = web.HttpRequest();
    request.open(method, '$base/api$path');
    request.timeout = 25000;
    final token = _token;
    if (token != null)
      request.setRequestHeader('Authorization', 'Bearer $token');
    if (body != null)
      request.setRequestHeader('Content-Type', 'application/json');
    final done = Future.any([
      request.onLoad.first,
      request.onError.first,
      request.onTimeout.first,
    ]);
    request.send(body == null ? null : jsonEncode(body));
    await done;

    final status = request.status ?? 0;
    try {
      final raw = request.responseText ?? '';
      final data = raw.isEmpty ? null : jsonDecode(raw);
      if (status >= 200 && status < 300) return data;
      final detail = data;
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
      {String method = 'GET', Json? body}) async {
    final result =
        await _send(path, method: method, body: body);
    if (result is Json) return result;
    throw const ApiError(502, '서버 응답 형식이 올바르지 않아요.');
  }

  Future<Json> login(Json body) async {
    final result = await request('/auth/login', method: 'POST', body: body);

    final token = result['access_token'];
    final user = result['user'];
    if (token is! String || token.isEmpty || user is! Json) {
      throw const ApiError(502, '로그인 응답 형식이 올바르지 않아요.');
    }
    web.window.sessionStorage[_tokenKey] = token;
    return user;
  }

  bool get hasSession => _token != null;
}
