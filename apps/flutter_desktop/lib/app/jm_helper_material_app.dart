import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

final List<Locale> jmHelperSupportedLocales =
    List<Locale>.unmodifiable(<Locale>[
      const Locale.fromSubtags(
        languageCode: 'zh',
        scriptCode: 'Hans',
        countryCode: 'CN',
      ),
      const Locale.fromSubtags(
        languageCode: 'zh',
        scriptCode: 'Hans',
        countryCode: 'SG',
      ),
      const Locale.fromSubtags(
        languageCode: 'zh',
        scriptCode: 'Hant',
        countryCode: 'TW',
      ),
      const Locale.fromSubtags(
        languageCode: 'zh',
        scriptCode: 'Hant',
        countryCode: 'HK',
      ),
      const Locale.fromSubtags(
        languageCode: 'zh',
        scriptCode: 'Hant',
        countryCode: 'MO',
      ),
      for (final String languageCode in kMaterialSupportedLanguages)
        if (languageCode != 'zh') Locale(languageCode),
    ]);

class JmHelperMaterialApp extends StatelessWidget {
  const JmHelperMaterialApp({
    super.key,
    required this.theme,
    required this.home,
  });

  final ThemeData theme;
  final Widget home;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'JMDownloader',
      theme: theme,
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      supportedLocales: jmHelperSupportedLocales,
      home: home,
    );
  }
}
