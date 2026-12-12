import 'dart:ui_web' as web_ui;

import 'package:flutter/material.dart';

import 'app.dart';

void main() {
  // The app owns browser history for its query-string screen routes.
  web_ui.urlStrategy = null;
  runApp(buildGameApp());
}
