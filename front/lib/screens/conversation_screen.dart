part of '../app.dart';

extension _ConversationScreen on _GameAppState {
  Widget detailPage() {
    final turns = rows(game!, 'questions');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        TextButton(
          onPressed: loading
              ? null
              : screen == Screen.adminDetail
                  ? () => refreshScreen(() => go(Screen.logs))
                  : history,
          child: Text(screen == Screen.adminDetail ? '← 사용자 기록으로' : '← 내 기록으로'),
        ),
        heading('${category(game!['category'])} 게임 대화 내역'),
        panel(gameSummary(game!)),
        if (turns.isEmpty) const Text('저장된 질문이 없어요.'),
        for (final (index, turn) in turns.indexed)
          panel(
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '${index + 1}. ${turn['question']}',
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 6),
                Text('AI · ${turn['reply']}'),
                // 관리자 게임 상세(13번)에만 판단 근거가 내려온다.
                if (turn['reason'] != null) ...[
                  const SizedBox(height: 6),
                  Text(
                    '근거 · ${turn['reason']}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ],
            ),
          ),
      ],
    );
  }
}
