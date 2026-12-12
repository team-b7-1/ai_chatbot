part of '../app.dart';

extension _HistoryActions on _GameAppState {
  Future<void> history() => run(() async {
        final (listed, totals) = await (
          api.listing('/games', 'games'),
          api.request('/games/stats')
        ).wait;
        games = listed.map(api.game).toList();
        stats = GameApi.team
            ? {
                ...totals,
                'failure': totals['failed'],
                'give_up': totals['given_up']
              }
            : totals;
        go(Screen.history);
      });
}
