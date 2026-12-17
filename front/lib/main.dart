import 'package:flutter/material.dart';

import 'app.dart';
import 'platform_native.dart' if (dart.library.html) 'platform_web.dart' as platform;

void main() {
  platform.configureNavigation();
  runApp(buildGameApp());
}
