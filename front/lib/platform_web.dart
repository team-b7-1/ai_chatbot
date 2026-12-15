import 'dart:html' as web;
import 'dart:ui_web' as web_ui;

void configureNavigation() {
  // The app owns browser history for its query-string screen routes.
  web_ui.urlStrategy = null;
}

final session = web.window.sessionStorage;
final navigationChanges = web.window.onPopState;
const supportsBrowserHistory = true;
const defaultApiOrigin = '';

void writeHistory(String url, {required bool replace}) {
  if (replace) {
    web.window.history.replaceState(null, '', url);
  } else {
    web.window.history.pushState(null, '', url);
  }
}

Future<({int status, String body})> sendRequest(
  String method,
  String url,
  Map<String, String> headers,
  String? body,
) async {
  final request = web.HttpRequest()
    ..open(method, url)
    ..timeout = 25000;
  headers.forEach(request.setRequestHeader);
  final done = Future.any([
    request.onLoad.first,
    request.onError.first,
    request.onTimeout.first,
  ]);
  request.send(body);
  await done;
  return (status: request.status ?? 0, body: request.responseText ?? '');
}
