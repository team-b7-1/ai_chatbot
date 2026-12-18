import 'dart:async';
import 'dart:convert';
import 'dart:io';

void configureNavigation() {}

final session = <String, String>{};
const navigationChanges = Stream<Object?>.empty();
const supportsBrowserHistory = false;
String get defaultApiOrigin =>
    Platform.isAndroid ? 'http://10.0.2.2:8000' : 'http://127.0.0.1:8000';

void writeHistory(String url, {required bool replace}) {}

final _cookies = <String, Cookie>{};

Future<({int status, String body})> sendRequest(
  String method,
  String url,
  Map<String, String> headers,
  String? body,
) async {
  final client = HttpClient();
  try {
    return await (() async {
      final request = await client.openUrl(method, Uri.parse(url));
      headers.forEach(request.headers.set);
      request.cookies.addAll(_cookies.values);
      if (body != null) request.add(utf8.encode(body));
      final response = await request.close();
      final responseBody = await response.transform(utf8.decoder).join();
      for (final cookie in response.cookies) {
        final expired = cookie.expires?.isBefore(DateTime.now()) ?? false;
        if (cookie.maxAge == 0 || expired) {
          _cookies.remove(cookie.name);
        } else {
          _cookies[cookie.name] = cookie;
        }
      }
      return (status: response.statusCode, body: responseBody);
    })().timeout(const Duration(seconds: 25));
  } on IOException {
    return (status: 0, body: '');
  } on TimeoutException {
    return (status: 0, body: '');
  } finally {
    client.close(force: true);
  }
}
