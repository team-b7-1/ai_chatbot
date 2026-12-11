part of '../main.dart';

extension _AdminUserDetailScreen on _GameAppState {
  Widget logsPage() => Column(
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
          if (games.isEmpty) const Text('게임 기록이 없어요.'),
          for (final entry in games)
            panel(Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                gameSummary(entry),
                if (GameApi.team)
                  OutlinedButton(
                    onPressed: loading
                        ? null
                        : () => run(() async {
                              game = api.game(await api
                                  .request('/admin/games/${entry['game_id']}'));
                              go(Screen.adminDetail);
                            }),
                    child: const Text('대화 보기'),
                  ),
              ],
            )),
          const SizedBox(height: 12),
          const Text(
            'AI 호출 로그',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
          ),
          if (logs.isEmpty) const Text('AI 호출 기록이 없어요.'),
          for (final log in logs)
            panel(
              ListTile(
                title: Text(
                  '${log['status']} · ${log['latency_ms']} ms  ${log['error_code'] ?? ''}',
                ),
                subtitle: Text(
                  '${dateLabel(log['created_at'])}\n게임 ${log['game_id']}\n요청 ${log['request_id']}',
                ),
              ),
            ),
        ],
      );
}
