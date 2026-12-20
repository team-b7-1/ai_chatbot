part of '../app.dart';

extension _ResultScreen on _GameAppState {
  Widget result() {
    final data = game!;
    final title = switch (data['status']) {
      'success' => '정답을 맞혔어요!',
      'failure' => '질문을 모두 사용했어요',
      _ => '이번 게임을 포기했어요',
    };
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 610),
        child: panel(
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              heading(
                title,
                '사용한 질문  ${data['used_count']} / ${data['max_count']}',
              ),
              const Text('공개된 정답'),
              Text(
                '${data['answer']}',
                style: const TextStyle(
                  fontSize: 44,
                  fontWeight: FontWeight.bold,
                  color: green,
                ),
              ),
              const SizedBox(height: 20),
              FilledButton(
                onPressed: loading
                    ? null
                    : () {
                        final value = data['category'];
                        start(value is Map
                            ? value['code'] as String
                            : value as String);
                      },
                child: const Text('한 판 더'),
              ),
              const SizedBox(height: 12),
              OutlinedButton(
                onPressed: loading
                    ? null
                    : () => refreshScreen(() => go(Screen.detail)),
                child: const Text('이 판의 대화 보기'),
              ),
              const SizedBox(height: 12),
              TextButton(
                onPressed: loading ? null : history,
                child: const Text('내 기록 보기'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
