part of '../app.dart';

enum HistoryFilter {
  all('전체', 'total'),
  inProgress('진행 중', 'in_progress'),
  success('성공', 'success'),
  failed('실패', 'failed'),
  givenUp('포기', 'given_up');

  const HistoryFilter(this.label, this.key);
  final String label;
  final String key;

  String get path => this == all ? '/games' : '/games?status=$key';
  bool matches(Json game) =>
      this == all || game['status'] == GameApi.screenStatus(key);
}

extension _HistoryActions on _GameAppState {
  Future<void> history() => run(() => loadHistory(
        screen == Screen.detail ? historyFilter : HistoryFilter.all,
      ));

  Future<void> filterHistory(HistoryFilter filter) => run(() async {
        final listed = await api.listing(filter.path, 'games');
        games = listed.map(api.game).toList();
        historyFilter = filter;
        go(Screen.history, replace: true);
      });

  Future<Json> loadTotals() async {
    try {
      final totals = await api.request('/me/stats');
      if (GameApi.team) return totals;
      return {
        ...totals,
        'failed': totals['failure'],
        'given_up': totals['give_up'],
      };
    } on ApiError catch (e) {
      if (e.status == 401 || e.status == 403) rethrow;
      // Keep records accessible when the stats endpoint is unavailable.
      return {};
    }
  }

  Future<void> loadHistory(HistoryFilter filter) async {
    final data = await Future.wait<Object>([
      api.listing(filter.path, 'games'),
      loadTotals(),
    ]);
    games = (data[0] as List<Json>).map(api.game).toList();
    stats = data[1] as Json;
    historyFilter = filter;
    go(Screen.history);
  }
}
