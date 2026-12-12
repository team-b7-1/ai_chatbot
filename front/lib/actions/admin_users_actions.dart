part of '../app.dart';

extension _AdminUsersActions on _GameAppState {
  Future<void> members() => run(() async {
        users = await api.listing('/admin/users', 'users', paged: false);
        go(Screen.users);
      });
}
