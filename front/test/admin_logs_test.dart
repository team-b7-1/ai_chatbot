import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:korean_ai_chatbot/app.dart';
import 'package:korean_ai_chatbot/game_api.dart';

class FakeApi extends GameApi {
  FakeApi(this.respond);
  final Json Function(Map<String, String>) respond;

  @override
  Future<Json> request(String path,
      {String method = 'GET', Json? body, String? requestId}) async {
    final uri = Uri.parse(path);
    return switch (uri.path) {
      '/auth/me' => {'id': 3, 'role': 'admin'},
      '/admin/users' => {
          'items': [
            {'id': 1, 'nickname': 'first', 'email': 'a@example.org'},
            {'id': 2, 'nickname': 'second', 'email': 'b@example.org'},
          ]
        },
      '/admin/games' => {'items': [], 'total': 0},
      '/admin/logs' => respond(uri.queryParameters),
      _ => throw StateError(path),
    };
  }
}

void main() {
  if (!GameApi.team) {
    test('local server returns all logs in one response', () async {
      final api = FakeApi((query) {
        expect(query, {'user_id': 'abc'});
        return {
          'logs': [
            {'request_id': 'local'}
          ]
        };
      });
      final page = await api.adminLogs('abc');
      expect(page.items.single['request_id'], 'local');
      expect(page.next, isNull);
    });
    return;
  }

  test('legacy server advances by the number of rows returned', () async {
    final api = FakeApi((query) {
      expect(query['user_id'], '1');
      expect(query['limit'], '100');
      expect(query.containsKey('before'), isFalse);
      final start = int.parse(query['offset'] ?? '0');
      return {
        'total': 41,
        'items': List.generate(start == 40 ? 1 : 20, (i) => {'id': start + i}),
      };
    });
    var page = await api.adminLogs('1');
    for (final offset in [20, 40]) {
      expect(page.next?.offset, offset);
      page = await api.adminLogs('1', position: page.next);
      expect(page.items.first['id'], offset);
    }
    expect(page.next, isNull);
  });

  testWidgets('append logs, retry the same cursor and reset on user change',
      (tester) async {
    const cursor = '2026-12-15:57';
    var attempts = 0;
    final api = FakeApi((query) {
      expect(query['limit'], '100');
      expect(query.containsKey('offset'), isFalse);
      if (query['user_id'] == '2') {
        expect(query.containsKey('before'), isFalse);
        return {'items': [], 'next_cursor': null};
      }
      expect(query['user_id'], '1');
      final more = query.containsKey('before');
      if (more) {
        expect(query['before'], cursor);
        if (++attempts == 1) throw const ApiError(503, '잠시 후 다시 시도');
      }
      return {
        'items': [
          {'request_id': more ? 'older' : 'latest', 'status': 'success'}
        ],
        'next_cursor': more ? null : cursor,
      };
    });
    await tester.pumpWidget(MaterialApp(home: GameApp(api: api)));
    await tester.pumpAndSettle();
    Future<void> tap(String label) async {
      final target = find.textContaining(label);
      await tester.ensureVisible(target);
      await tester.pumpAndSettle();
      await tester.tap(target);
      await tester.pumpAndSettle();
    }

    await tap('first');
    await tap('더 보기');
    expect(find.text('잠시 후 다시 시도'), findsOneWidget);
    expect(find.textContaining('latest'), findsOneWidget);
    await tap('더 보기');
    expect(find.textContaining('latest'), findsOneWidget);
    expect(find.textContaining('older'), findsOneWidget);
    expect(find.text('더 보기'), findsNothing);
    await tap('← 사용자 목록');
    await tap('first');
    expect(find.text('더 보기'), findsOneWidget);
    await tap('← 사용자 목록');
    await tap('second');
    expect(find.text('AI 호출 기록이 없어요.'), findsOneWidget);
    expect(find.text('더 보기'), findsNothing);
  });
}
