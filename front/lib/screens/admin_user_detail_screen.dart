part of '../app.dart';

extension _AdminUserDetailScreen on _GameAppState {
  Widget logsPage() =>
      _recordsPage(games.where(historyFilter.matches).toList());

  Widget _recordsPage(List<Json> filtered) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          TextButton(
            onPressed: loading ? null : members,
            child: const Text('← 사용자 목록'),
          ),
          heading('${selectedUser!['nickname']}', '${selectedUser!['email']}'),
          const Text(
            '게임 기록',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 12),
          historyFilters((filter) {
            refreshScreen(() => historyFilter = filter);
            writeLocation(replace: true);
          }),
          const SizedBox(height: 12),
          if (filtered.isEmpty)
            Text(games.isEmpty ? '게임 기록이 없어요.' : '선택한 상태의 게임이 없어요.'),
          if (filtered.isNotEmpty)
            LayoutBuilder(
              builder: (context, constraints) {
                const gap = 16.0;
                final maxWidth = constraints.maxWidth;
                final preferredColumns = maxWidth >= 760
                    ? 3
                    : maxWidth >= 520
                        ? 2
                        : 1;
                final columns = min(filtered.length, preferredColumns);
                final cardWidth = (maxWidth - (columns - 1) * gap) / columns;
                return Wrap(
                  spacing: gap,
                  children: [
                    for (final entry in filtered)
                      SizedBox(
                        width: cardWidth,
                        child: panel(
                          Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              gameSummary(entry),
                              if (GameApi.team) ...[
                                const SizedBox(height: 12),
                                OutlinedButton(
                                  onPressed: loading
                                      ? null
                                      : () => run(() => loadAdminGame(
                                            entry['game_id'] as String,
                                          )),
                                  child: const Text('대화 보기'),
                                ),
                              ],
                            ],
                          ),
                        ),
                      ),
                  ],
                );
              },
            ),
          const SizedBox(height: 24),
          const Text(
            'AI 호출 로그',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 12),
          if (logs.isEmpty) const Text('AI 호출 기록이 없어요.'),
          for (final log in logs)
            panel(
              ListTile(
                title: Text(
                  '${log['status']} · ${log['latency_ms']} ms  ${log['error_code'] ?? ''}',
                ),
                subtitle: Text(
                  [
                    dateLabel(log['created_at']),
                    '게임 ${log['game_id']}',
                    '요청 ${log['request_id']}',
                    // 성공한 호출: AI의 판단과 근거. 실패한 호출: 실패 사유.
                    if (log['reply'] != null)
                      '판단 ${log['intent']} · ${log['reply']}',
                    if (log['reason'] != null) '근거 ${log['reason']}',
                    if (log['detail'] != null) '사유 ${log['detail']}',
                  ].join('\n'),
                ),
              ),
            ),
          if (nextLogPosition != null)
            Center(
              child: OutlinedButton(
                onPressed: loading ? null : loadMoreLogs,
                child: const Text('더 보기'),
              ),
            ),
        ],
      );
}
