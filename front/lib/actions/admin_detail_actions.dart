part of '../app.dart';

extension _AdminDetailActions on _GameAppState {
  Future<void> records(Json member) => run(() async {
        final id = (member[GameApi.team ? 'id' : 'user_id']).toString();
        final data = await Future.wait([
          api.listing(
              GameApi.team
                  ? '/admin/games?user_id=$id'
                  : '/admin/users/$id/games',
              'games'),
          api.listing('/admin/logs?user_id=$id', 'logs'),
        ]);
        selectedUser = member;
        games = data[0].map(api.game).toList();
        logs = data[1];
        go(Screen.logs);
      });
}
