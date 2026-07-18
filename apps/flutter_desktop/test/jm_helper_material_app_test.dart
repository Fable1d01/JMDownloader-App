import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jmdownloader_app/app/jm_helper_material_app.dart';

void main() {
  Future<Locale> pumpWithSystemLocale(
    WidgetTester tester,
    Locale systemLocale,
  ) async {
    tester.binding.platformDispatcher.localesTestValue = <Locale>[systemLocale];
    addTearDown(tester.binding.platformDispatcher.clearLocalesTestValue);

    Locale? resolvedLocale;
    await tester.pumpWidget(
      JmHelperMaterialApp(
        theme: ThemeData(useMaterial3: true),
        home: Builder(
          builder: (BuildContext context) {
            resolvedLocale = Localizations.localeOf(context);
            return const SizedBox();
          },
        ),
      ),
    );

    final MaterialApp materialApp = tester.widget<MaterialApp>(
      find.byType(MaterialApp),
    );
    expect(materialApp.locale, isNull);
    expect(materialApp.localeListResolutionCallback, isNull);
    expect(materialApp.localeResolutionCallback, isNull);
    return resolvedLocale!;
  }

  testWidgets('resolves a zh-CN system locale to Simplified Chinese', (
    WidgetTester tester,
  ) async {
    final Locale locale = await pumpWithSystemLocale(
      tester,
      const Locale('zh', 'CN'),
    );

    expect(
      locale,
      const Locale.fromSubtags(
        languageCode: 'zh',
        scriptCode: 'Hans',
        countryCode: 'CN',
      ),
    );
  });

  testWidgets('resolves a zh-HK system locale to Traditional Chinese', (
    WidgetTester tester,
  ) async {
    final Locale locale = await pumpWithSystemLocale(
      tester,
      const Locale('zh', 'HK'),
    );

    expect(
      locale,
      const Locale.fromSubtags(
        languageCode: 'zh',
        scriptCode: 'Hant',
        countryCode: 'HK',
      ),
    );
  });
}
