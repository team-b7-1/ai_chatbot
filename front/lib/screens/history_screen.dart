part of '../main.dart';

extension _HistoryScreen on _GameAppState {
  Widget historyPage() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          heading('내 기록과 전적', '게임별 질문과 AI 답변을 다시 볼 수 있어요.'),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final (label, key) in [
                ('전체', 'total'),
                ('성공', 'success'),
                ('실패', 'failure'),
                ('포기', 'give_up'),
              ])
                Chip(label: Text('$label ${stats[key] ?? 0}판')),
            ],
          ),
          const SizedBox(height: 16),
          if (games.isEmpty) const Text('아직 게임 기록이 없어요.'),
          if (games.isNotEmpty)
            LayoutBuilder(
              builder: (context, constraints) {
                if (constraints.maxWidth >= 800) {
                  return panel(
                    SizedBox(
                      width: double.infinity,
                      child: DataTable(
                        headingRowColor: WidgetStatePropertyAll(pale),
                        columnSpacing: 16,
                        columns: [
                          for (final label in [
                            '종료 시각',
                            '카테고리',
                            '결과',
                            '사용 질문',
                            '정답',
                            '대화 내역',
                          ])
                            DataColumn(label: Text(label)),
                        ],
                        rows: games
                            .map(
                              (entry) => DataRow(
                                cells: [
                                  DataCell(Text(dateLabel(entry['ended_at']))),
                                  DataCell(Text(category(entry['category']))),
                                  DataCell(Text(outcome(entry['status']))),
                                  DataCell(
                                    Text(
                                      '${entry['used_count']} / ${entry['max_count']}',
                                    ),
                                  ),
                                  DataCell(Text('${entry['answer'] ?? '—'}')),
                                  DataCell(historyButton(entry)),
                                ],
                              ),
                            )
                            .toList(),
                      ),
                    ),
                  );
                }
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    for (final entry in games)
                      panel(
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            gameSummary(entry),
                            const SizedBox(height: 8),
                            historyButton(entry),
                          ],
                        ),
                      ),
                  ],
                );
              },
            ),
        ],
      );

  Widget historyButton(Json entry) => OutlinedButton(
        onPressed: loading
            ? null
            : () => run(() => loadGame(entry['game_id'] as String)),
        child: Text(entry['status'] == 'active' ? '이어하기' : '대화 보기'),
      );
}
