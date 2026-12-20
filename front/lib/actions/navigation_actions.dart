part of '../app.dart';

extension _NavigationActions on _GameAppState {
  void writeLocation({required bool replace}) {
    if (!platform.supportsBrowserHistory) return;
    final uri = Uri.base;
    final query = Map<String, String>.of(uri.queryParameters)
      ..remove('game')
      ..remove('member')
      ..remove('status')
      ..['screen'] = screen.name;
    if ([Screen.history, Screen.detail, Screen.logs, Screen.adminDetail]
            .contains(screen) &&
        historyFilter != HistoryFilter.all) {
      query['status'] = historyFilter.key;
    }
    if ([Screen.game, Screen.result, Screen.detail, Screen.adminDetail]
        .contains(screen)) {
      query['game'] = game!['game_id'] as String;
    }
    if (screen == Screen.logs || screen == Screen.adminDetail) {
      query['member'] = memberId(selectedUser!);
    }
    final next = uri.replace(queryParameters: query).toString();
    if (next == uri.toString()) return;
    platform.writeHistory(next, replace: replace);
  }

  String memberId(Json member) =>
      (member[GameApi.team ? 'id' : 'user_id']).toString();

  void restorePendingLocation() {
    final location = pendingLocation;
    if (loading || location == null || !mounted) return;
    pendingLocation = null;
    unawaited(run(() => restoreLocation(location)));
  }

  Future<void> restoreLocation(Uri location) async {
    final query = location.queryParameters;
    final target = Screen.values
        .where((value) => value.name == query['screen'])
        .firstOrNull;
    final id = query['game'];
    final filter = HistoryFilter.values
            .where((item) => item.key == query['status'])
            .firstOrNull ??
        HistoryFilter.all;
    final pattern = GameApi.team ? r'^[1-9][0-9]*$' : r'^[a-f0-9]{32}$';
    final gameId = id != null && RegExp(pattern).hasMatch(id) ? id : null;

    restoringLocation = true;
    try {
      if (user == null) {
        final authScreen =
            target == Screen.signup ? Screen.signup : Screen.login;
        if (screen != authScreen) password.clear();
        go(authScreen);
      } else if (user!['role'] == 'admin') {
        await restoreAdminLocation(target, query['member'], gameId, filter);
      } else if (target == Screen.history) {
        await loadHistory(filter);
      } else if (gameId != null &&
          [null, Screen.game, Screen.result, Screen.detail].contains(target)) {
        historyFilter = filter;
        await loadGame(gameId, fromHistory: target == Screen.detail);
      } else {
        await openHome();
      }
    } finally {
      restoringLocation = false;
      if (mounted && pendingLocation == null) writeLocation(replace: true);
    }
  }

  Future<void> restoreAdminLocation(
      Screen? target, String? member, String? id, HistoryFilter filter) async {
    if ((target != Screen.logs && target != Screen.adminDetail) ||
        member == null) {
      await loadMembers();
      return;
    }

    var profile = users.where((entry) => memberId(entry) == member).firstOrNull;
    if (profile == null) {
      await loadMembers();
      profile = users.where((entry) => memberId(entry) == member).firstOrNull;
    }
    if (profile == null) return;
    await loadRecords(profile, filter: filter);
    if (target == Screen.adminDetail && GameApi.team && id != null) {
      await loadAdminGame(id);
    }
  }
}
