part of '../app.dart';

extension _AdminUsersActions on _GameAppState {
  Future<void> loadMembers({bool replace = false}) async {
    go(Screen.users, replace: replace);
    final selfId = memberId(user!);
    final members = await api.listing('/admin/users', 'users', paged: false);
    users = members.where((member) => memberId(member) != selfId).toList();
  }

  Future<void> members() => run(() => loadMembers());
}
