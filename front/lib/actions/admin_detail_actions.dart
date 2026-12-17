part of '../app.dart';

extension _AdminDetailActions on _GameAppState {
  Future<void> records(Json member) => run(() => loadRecords(member));

  Future<void> loadRecords(Json member) async {
    final id = memberId(member);
    final data = await Future.wait([
      api.listing(
          GameApi.team ? '/admin/games?user_id=$id' : '/admin/users/$id/games',
          'games'),
      api.listing('/admin/logs?user_id=$id', 'logs'),
    ]);
    selectedUser = member;
    games = data[0].map(api.game).toList();
    logs = data[1];
    go(Screen.logs);
  }

  Future<void> loadAdminGame(String id) async {
    game = api.game(await api.request('/admin/games/$id'));
    go(Screen.adminDetail);
  }
}
