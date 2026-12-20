part of '../app.dart';

extension _AdminDetailActions on _GameAppState {
  Future<void> records(Json member) => run(() => loadRecords(member));

  Future<void> loadRecords(Json member,
      {HistoryFilter filter = HistoryFilter.all}) async {
    final id = memberId(member);
    final data = await Future.wait<Object>([
      api.listing(
          GameApi.team ? '/admin/games?user_id=$id' : '/admin/users/$id/games',
          'games'),
      api.adminLogs(id),
    ]);
    selectedUser = member;
    games = (data[0] as List<Json>).map(api.game).toList();
    historyFilter = filter;
    // /me/stats belongs to the signed-in admin, not the selected user.
    stats = {
      for (final item in HistoryFilter.values)
        item.key: games.where(item.matches).length,
    };
    final page = data[1] as LogPage;
    logs = page.items;
    nextLogPosition = page.next;
    go(Screen.logs);
  }

  Future<void> loadMoreLogs() => run(() async {
        final position = nextLogPosition;
        if (position == null) return;
        final page = await api.adminLogs(
          memberId(selectedUser!),
          position: position,
        );
        logs.addAll(page.items);
        nextLogPosition = page.next;
      });

  Future<void> loadAdminGame(String id) async {
    game = api.game(await api.request('/admin/games/$id'));
    go(Screen.adminDetail);
  }
}
