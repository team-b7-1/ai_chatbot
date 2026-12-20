import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:korean_ai_chatbot/app.dart';
import 'package:korean_ai_chatbot/game_api.dart';

class HistoryApi extends GameApi {
  final queries = <String?>[];
  int statsRequests = 0;
  bool failStats = false;

  @override
  Future<List<Json>> categories() async => [];

  @override
  Future<Json> request(String path,
      {String method = 'GET', Json? body, String? requestId}) async {
    final uri = Uri.parse(path);
    final game = {
      'id': 1,
      'category': 'food',
      'status': 'success',
      'used_count': 1,
      'max_count': 20,
      'answer': '김치찌개',
    };
    switch (uri.path) {
      case '/auth/me':
        return {'id': 1, 'nickname': '테스트', 'role': 'user'};
      case '/me/stats':
        statsRequests++;
        if (failStats) throw const ApiError(404, 'Not found');
        return {'total': 1, 'success': 1};
      case '/games':
        final status = uri.queryParameters['status'];
        queries.add(status);
        final items = [if (status == null || status == 'success') game];
        return {'items': items, 'total': items.length};
      case '/games/1':
        return {...game, 'messages': <Json>[]};
      default:
        throw StateError(path);
    }
  }
}

class AdminHistoryApi extends GameApi {
  @override
  Future<Json> request(String path,
      {String method = 'GET', Json? body, String? requestId}) async {
    final uri = Uri.parse(path);
    final first = uri.queryParameters['user_id'] == '1';
    final game = {
      'id': 11,
      'category': 'food',
      'status': 'failed',
      'used_count': 20,
      'max_count': 20,
      'answer': '김치찌개',
    };
    switch (uri.path) {
      case '/auth/me':
        return {'id': 3, 'role': 'admin'};
      case '/admin/users':
        return {
          'items': [
            {'id': 1, 'nickname': 'first', 'email': 'a@example.org'},
            {'id': 2, 'nickname': 'second', 'email': 'b@example.org'},
          ]
        };
      case '/admin/games':
        final items = [
          if (first) game,
          {...game, 'id': 12, 'status': 'in_progress'},
        ];
        return {'items': items, 'total': items.length};
      case '/admin/logs':
        return {
          'items': [
            {'request_id': first ? 'log-A' : 'log-B'}
          ],
          'total': 1
        };
      case '/admin/games/11':
        return {...game, 'messages': <Json>[]};
      default:
        throw StateError(path);
    }
  }
}

void main() {
  testWidgets('A missing stats endpoint leaves games accessible',
      (tester) async {
    final api = HistoryApi()..failStats = true;
    await tester.pumpWidget(MaterialApp(home: GameApp(api: api)));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('내 기록'));
    await tester.pumpAndSettle();
    expect(find.text('대화 보기'), findsOneWidget);
    api.failStats = false;
    await tester.tap(find.textContaining('전적을 불러오지 못했어요'));
    await tester.pumpAndSettle();
    expect(find.text('전체 1판'), findsOneWidget);
  }, skip: !GameApi.team);

  for (final width in [390.0, 1200.0]) {
    testWidgets('Admin filters only selected user games at $width',
        (tester) async {
      await tester.binding.setSurfaceSize(Size(width, 950));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      await tester
          .pumpWidget(MaterialApp(home: GameApp(api: AdminHistoryApi())));
      await tester.pumpAndSettle();
      Future<void> tap(String text) async {
        await tester.tap(find.textContaining(text));
        await tester.pumpAndSettle();
      }

      await tap('first');
      expect(find.text('전체 2판'), findsOneWidget);
      await tap('포기 0판');
      expect(find.text('선택한 상태의 게임이 없어요.'), findsOneWidget);
      expect(find.textContaining('log-A'), findsOneWidget);
      await tap('실패 1판');
      expect(find.text('대화 보기'), findsOneWidget);
      await tap('대화 보기');
      await tap('← 사용자 기록으로');
      expect(find.text('대화 보기'), findsOneWidget);
      await tap('← 사용자 목록');
      await tap('second');
      expect(find.text('전체 1판'), findsOneWidget);
      expect(find.text('실패 0판'), findsOneWidget);
      expect(find.text('대화 보기'), findsOneWidget);
      expect(find.textContaining('log-B'), findsOneWidget);
    }, skip: !GameApi.team);

    testWidgets('History filters and detail return at width $width',
        (tester) async {
      await tester.binding.setSurfaceSize(Size(width, 900));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      final api = HistoryApi();
      await tester.pumpWidget(MaterialApp(home: GameApp(api: api)));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('내 기록'));
      await tester.pumpAndSettle();
      Future<void> tap(String label) async {
        await tester.tap(find.text(label));
        await tester.pumpAndSettle();
      }

      await tap('실패 0판');
      expect(find.text('선택한 상태의 게임이 없어요.'), findsOneWidget);
      await tap('포기 0판');
      await tap('진행 중 0판');
      await tap('성공 1판');
      expect(api.statsRequests, 1);
      await tap('대화 보기');
      await tap('← 내 기록으로');
      expect(
          tester
              .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, '성공 1판'))
              .selected,
          isTrue);
      await tap('전체 1판');
      expect(api.queries, [
        null,
        'failed',
        'given_up',
        'in_progress',
        'success',
        'success',
        null
      ]);
    }, skip: !GameApi.team);
  }
}
