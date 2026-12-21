import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:korean_ai_chatbot/app.dart';
import 'package:korean_ai_chatbot/game_api.dart';

class QuestionApi extends GameApi {
  final replies = <Completer<Json>>[];

  @override
  Future<List<Json>> categories() async => [
        {'code': 'animal', 'name': '동물'}
      ];

  @override
  Future<Json> request(String path,
      {String method = 'GET', Json? body, String? requestId}) async {
    if (path == '/auth/me') return {'id': 1, 'role': 'user'};
    if (path != '/games') throw StateError(path);
    return {
      'id': 1,
      'game_id': '1',
      'status': GameApi.team ? 'in_progress' : 'active',
      'category': 'animal',
      'used_count': 0,
      'max_count': 20,
    };
  }

  @override
  Future<Json> send(Json current, String content, String? key) {
    final reply = Completer<Json>();
    replies.add(reply);
    return reply.future;
  }
}

void main() {
  for (final width in [390.0, 1200.0]) {
    testWidgets('Question focus across send, retry and finish at $width',
        (tester) async {
      await tester.binding.setSurfaceSize(Size(width, 800));
      addTearDown(() => tester.binding.setSurfaceSize(null));
      final api = QuestionApi();
      await tester.pumpWidget(MaterialApp(home: GameApp(api: api)));
      await tester.pumpAndSettle();
      await tester.tap(find.text('동물로 시작'));
      await tester.pumpAndSettle();
      final input = find.byType(TextField);
      await tester.enterText(input, '날 수 있나요?');
      final focus =
          tester.widget<EditableText>(find.byType(EditableText)).focusNode;
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pump();
      expect(tester.widget<TextField>(input).enabled, isFalse);
      await tester.tap(find.text('보내기'));
      expect(api.replies, hasLength(1));
      final active = {
        'game_id': '1',
        'category': 'animal',
        'status': 'active',
        'used_count': 1,
        'max_count': 20,
        'questions': [
          {'question': '날 수 있나요?', 'reply': '아니오'}
        ],
      };
      api.replies.single.complete(active);
      await tester.pumpAndSettle();
      expect(focus.hasFocus, isTrue);
      expect(tester.widget<TextField>(input).controller!.text, isEmpty);
      tester.testTextInput.enterText('고양이');
      await tester.pump();
      await tester.tap(find.text('보내기'));
      await tester.pump();
      api.replies.last.completeError(const ApiError(502, '전송 실패'));
      await tester.pumpAndSettle();
      expect(focus.hasFocus, isTrue);
      expect(tester.widget<TextField>(input).controller!.text, '고양이');
      await tester.tap(find.text('보내기'));
      await tester.pump();
      api.replies.last.complete({...active, 'used_count': 2});
      await tester.pumpAndSettle();
      expect(focus.hasFocus, isTrue);
      tester.testTextInput.enterText('강아지');
      await tester.pump();
      await tester.testTextInput.receiveAction(TextInputAction.send);
      await tester.pump();
      api.replies.last
          .complete({...active, 'status': 'success', 'answer': '강아지'});
      await tester.pumpAndSettle();
      expect(find.text('정답을 맞혔어요!'), findsOneWidget);
      expect(focus.hasFocus, isFalse);
      final replay = tester.getRect(find.widgetWithText(FilledButton, '한 판 더'));
      final chat =
          tester.getRect(find.widgetWithText(OutlinedButton, '이 판의 대화 보기'));
      final history = tester.getRect(find.widgetWithText(TextButton, '내 기록 보기'));
      expect(chat.top - replay.bottom, greaterThanOrEqualTo(12));
      expect(history.top - chat.bottom, greaterThanOrEqualTo(12));
    });
  }
}
