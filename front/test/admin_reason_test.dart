import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:korean_ai_chatbot/app.dart';
import 'package:korean_ai_chatbot/game_api.dart';

/// 관리자 화면이 AI 판단 근거(reason)와 실패 사유(detail)를 보여 주는지 확인한다 (CM71-102).
class FakeApi extends GameApi {
  @override
  Future<Json> request(String path,
      {String method = 'GET', Json? body, String? requestId}) async {
    final uri = Uri.parse(path);
    return switch (uri.path) {
      '/auth/me' => {'id': 3, 'role': 'admin'},
      '/admin/users' => {
          'items': [
            {'id': 1, 'nickname': 'first', 'email': 'a@example.org'},
          ]
        },
      '/admin/games' => {
          'total': 1,
          'items': [
            if (uri.queryParameters['offset'] == '0') _game,
          ],
        },
      '/admin/games/5' => {
          ..._game,
          'user': {'id': 1, 'nickname': 'first'},
          'messages': [
            {
              'seq': 1,
              'content': '포유류야?',
              'kind': 'question',
              'reply': 'YES',
              'reason': '기린은 포유류다',
              'created_at': '2026-12-20T09:01:00Z',
            },
            {
              // 로그에서 근거를 못 찾은 문답은 reason이 null이다.
              'seq': 2,
              'content': '바다에 살아?',
              'kind': 'question',
              'reply': 'NO',
              'reason': null,
              'created_at': '2026-12-20T09:02:00Z',
            },
          ],
        },
      '/admin/logs' => {
          'limit': 100,
          'next_cursor': null,
          'items': [
            {
              'created_at': '2026-12-20T18:02:10+09:00',
              'request_id': 'req-ok',
              'game_id': 5,
              'status': 'success',
              'latency_ms': 800,
              'error_code': null,
              'intent': 'question',
              'reply': 'YES',
              'reason': '기린은 목이 길다',
              'detail': null,
            },
            {
              'created_at': '2026-12-20T18:02:00+09:00',
              'request_id': 'req-fail',
              'game_id': 5,
              'status': 'error',
              'latency_ms': 600,
              'error_code': 'AI_INVALID_RESPONSE',
              'intent': null,
              'reply': null,
              'reason': null,
              'detail': 'confidence가 0~1의 숫자가 아니다',
            },
          ],
        },
      _ => throw StateError(path),
    };
  }

  static const Json _game = {
    'id': 5,
    'category': {'code': 'animal', 'name': '동물'},
    'status': 'given_up',
    'used_count': 2,
    'max_count': 20,
    'answer': '기린',
    'started_at': '2026-12-20T09:00:00Z',
    'ended_at': '2026-12-20T09:05:00Z',
  };
}

void main() {
  if (!GameApi.team) return;

  testWidgets('admin sees reason, failure detail and per-message reason',
      (tester) async {
    await tester.pumpWidget(MaterialApp(home: GameApp(api: FakeApi())));
    await tester.pumpAndSettle();
    Future<void> tap(String label) async {
      final target = find.textContaining(label);
      await tester.ensureVisible(target);
      await tester.pumpAndSettle();
      await tester.tap(target);
      await tester.pumpAndSettle();
    }

    await tap('first');

    // 성공한 호출: 판단과 근거가 보이고 사유 줄은 없다.
    final ok = find.textContaining('req-ok');
    expect(ok, findsOneWidget);
    final okText = tester.widget<Text>(ok).data!;
    expect(okText, contains('판단 question · YES'));
    expect(okText, contains('근거 기린은 목이 길다'));
    expect(okText, isNot(contains('사유')));

    // 실패한 호출: 사유가 보이고 판단·근거 줄은 없다.
    final fail = find.textContaining('req-fail');
    expect(fail, findsOneWidget);
    final failText = tester.widget<Text>(fail).data!;
    expect(failText, contains('사유 confidence가 0~1의 숫자가 아니다'));
    expect(failText, isNot(contains('판단')));
    expect(failText, isNot(contains('근거')));

    // 게임 상세: 근거가 있는 문답에만 근거 줄이 붙는다.
    await tap('대화 보기');
    expect(find.text('근거 · 기린은 포유류다'), findsOneWidget);
    expect(find.textContaining('근거 ·'), findsOneWidget);
    expect(find.textContaining('바다에 살아?'), findsOneWidget);
  });
}
