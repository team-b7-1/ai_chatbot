part of '../app.dart';

extension _AuthActions on _GameAppState {
  Future<void> restore() async {
    try {
      user = await api.request('/auth/me');
      await restoreLocation(Uri.base);
    } on ApiError catch (e) {
      if (e.status == 401) {
        api.clearToken();
        user = null;
        await restoreLocation(Uri.base);
      }
      if (e.status != 401) error = e.message;
    } finally {
      if (mounted) {
        refreshScreen(() => loading = false);
        restorePendingLocation();
      }
    }
  }

  Future<void> authenticate(bool signup) async {
    if (!(authForm.currentState?.validate() ?? false)) return;
    await run(() async {
      final body = {'email': email.text.trim(), 'password': password.text};
      if (signup) {
        await api.request(
          '/auth/signup',
          method: 'POST',
          body: {...body, 'nickname': nickname.text.trim()},
        );
        password.clear();
        go(Screen.login, replace: true);
      } else {
        user = await api.login(body);
        password.clear();
        await openHome(replace: true);
      }
    });
  }
}
