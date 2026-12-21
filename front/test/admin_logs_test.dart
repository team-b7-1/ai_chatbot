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
      expect(query['limit'], '20');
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

  testWidgets('show 20 logs at a time and stop after the last 5',
      (tester) async {
    final requests = <String?>[];
    final api = FakeApi((query) {
      expect(query['user_id'], '1');
      expect(query['limit'], '20');
      expect(query.containsKey('offset'), isFalse);
      final cursor = query['before'];
      requests.add(cursor);
      final start = cursor == null ? 45 : int.parse(cursor.split(':').last) - 1;
      final remaining = (start - int.parse(query['limit']!)).clamp(0, start);
      return {
        'items': [
          for (var id = start; id > remaining; id--)
            {
              'request_id': 'log-$id',
              'status': id == 5 ? 'error' : 'success',
              if (id == 25) 'reason': '추가 페이지 판단 근거',
              if (id == 5) 'detail': '마지막 페이지 실패 사유',
            },
        ],
        'next_cursor': remaining > 0 ? '2026-12-15:${remaining + 1}' : null,
      };
    });
    await tester.pumpWidget(MaterialApp(home: GameApp(api: api)));
    await tester.pumpAndSettle();
    await tester.tap(find.textContaining('first'));
    await tester.pumpAndSettle();

    final more = find.text('더 보기');
    for (final count in [20, 40, 45]) {
      final logs = tester.widgetList<Text>(find.textContaining('요청 log-'));
      expect(logs.map((text) => text.data!.split('log-').last.split('\n').first),
          List.generate(count, (i) => '${45 - i}'));
      expect(find.textContaining('근거 추가 페이지 판단 근거'),
          count >= 40 ? findsOneWidget : findsNothing);
      expect(find.textContaining('사유 마지막 페이지 실패 사유'),
          count == 45 ? findsOneWidget : findsNothing);
      if (count == 45) break;
      expect(more, findsOneWidget);
      await tester.ensureVisible(more);
      await tester.pumpAndSettle();
      await tester.tap(more);
      await tester.pumpAndSettle();
    }
    expect(more, findsNothing);
    expect(requests, [null, '2026-12-15:26', '2026-12-15:6']);
  });

  testWidgets('append logs, retry the same cursor and reset on user change',
      (tester) async {
    const cursor = '2026-12-15:57';
    var attempts = 0;
    final api = FakeApi((query) {
      expect(query['limit'], '20');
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
