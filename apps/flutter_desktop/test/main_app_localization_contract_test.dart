import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

void main() {
  test('every application state uses the locale-aware MaterialApp', () {
    final String mainSource = File('lib/main.dart').readAsStringSync();

    expect(RegExp(r'\bMaterialApp\(').allMatches(mainSource), isEmpty);
    expect(
      RegExp(r'\bJmHelperMaterialApp\(').allMatches(mainSource),
      hasLength(3),
    );
  });
}
