part of '../app.dart';

extension _AdminUsersScreen on _GameAppState {
  Widget usersPage() => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          heading('사용자 목록', '사용자별 게임 기록과 AI 호출 로그를 확인할 수 있어요.'),
          if (users.isEmpty && !loading) const Text('표시할 다른 사용자가 없어요.'),
          for (final member in users)
            panel(
              ListTile(
                title: Text(
                  '${member['nickname']} · ${member['role'] == 'admin' ? '관리자' : '일반 사용자'}',
                ),
                subtitle: Text(
                  '${member['email']} · 가입 ${dateLabel(member['created_at'])}',
                ),
                onTap: loading ? null : () => records(member),
                trailing: const Icon(Icons.chevron_right),
              ),
            ),
        ],
      );
}
