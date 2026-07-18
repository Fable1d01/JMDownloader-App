# System-Locale CJK Typography Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Resolve the application locale from the operating system so system fonts render unified CJK characters with the correct regional glyph conventions.

**Architecture:** Add one app-specific wrapper around `MaterialApp` that owns Flutter localization delegates and the supported-locale contract. Generate the general locale list from Flutter's public Material language list, add explicit Chinese script-and-region variants, and use the wrapper in all three startup states without setting a fixed locale or font family.

**Tech Stack:** Flutter 3.41, Dart 3.11, Material 3, `flutter_localizations`, Flutter widget tests, Windows desktop runner.

---

## File structure

- Create: `apps/flutter_desktop/lib/app/jm_helper_material_app.dart` — owns the shared `MaterialApp`, localization delegates, and supported locales.
- Create: `apps/flutter_desktop/test/jm_helper_material_app_test.dart` — verifies Simplified and Traditional Chinese platform-locale resolution and the absence of a fixed locale callback.
- Modify: `apps/flutter_desktop/pubspec.yaml` — declares the SDK-provided `flutter_localizations` dependency.
- Modify: `apps/flutter_desktop/pubspec.lock` — records the dependency resolution produced by `flutter pub get`.
- Modify: `apps/flutter_desktop/lib/main.dart` — uses the shared app wrapper in the failure, loading, and ready states.

### Task 1: Define and test the system-locale application wrapper

**Files:**
- Create: `apps/flutter_desktop/test/jm_helper_material_app_test.dart`
- Create: `apps/flutter_desktop/lib/app/jm_helper_material_app.dart`
- Modify: `apps/flutter_desktop/pubspec.yaml`
- Modify: `apps/flutter_desktop/pubspec.lock`

- [ ] **Step 1: Write the failing locale-resolution widget tests**

Create `apps/flutter_desktop/test/jm_helper_material_app_test.dart`:

```dart
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:jmdownloader_app/app/jm_helper_material_app.dart';

void main() {
  Future<Locale> pumpWithSystemLocale(
    WidgetTester tester,
    Locale systemLocale,
  ) async {
    tester.binding.platformDispatcher.localesTestValue = <Locale>[
      systemLocale,
    ];
    addTearDown(
      tester.binding.platformDispatcher.clearLocalesTestValue,
    );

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

    final MaterialApp materialApp =
        tester.widget<MaterialApp>(find.byType(MaterialApp));
    expect(materialApp.locale, isNull);
    expect(materialApp.localeListResolutionCallback, isNull);
    expect(materialApp.localeResolutionCallback, isNull);
    return resolvedLocale!;
  }

  testWidgets('resolves a zh-CN system locale to Simplified Chinese',
      (WidgetTester tester) async {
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

  testWidgets('resolves a zh-HK system locale to Traditional Chinese',
      (WidgetTester tester) async {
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
```

- [ ] **Step 2: Run the tests to verify they fail for the missing wrapper**

Run:

```powershell
D:\flutter\bin\flutter.bat test test/jm_helper_material_app_test.dart
```

Working directory: `apps/flutter_desktop`.

Expected: FAIL because `lib/app/jm_helper_material_app.dart` and
`JmHelperMaterialApp` do not exist.

- [ ] **Step 3: Add the Flutter SDK localization dependency**

In `apps/flutter_desktop/pubspec.yaml`, add the dependency directly after the
Flutter SDK dependency:

```yaml
dependencies:
  flutter:
    sdk: flutter
  flutter_localizations:
    sdk: flutter
```

- [ ] **Step 4: Resolve dependencies and update the lockfile**

Run:

```powershell
D:\flutter\bin\flutter.bat pub get
```

Working directory: `apps/flutter_desktop`.

Expected: exit code 0, with `flutter_localizations` and its SDK-compatible
dependencies recorded in `pubspec.lock`.

- [ ] **Step 5: Implement the shared localized Material application**

Create `apps/flutter_desktop/lib/app/jm_helper_material_app.dart`:

```dart
import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';

final List<Locale> jmHelperSupportedLocales = List<Locale>.unmodifiable(
  <Locale>[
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
  ],
);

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
```

- [ ] **Step 6: Format the new Dart files**

Run:

```powershell
D:\flutter\bin\cache\dart-sdk\bin\dart.exe format lib/app/jm_helper_material_app.dart test/jm_helper_material_app_test.dart
```

Working directory: `apps/flutter_desktop`.

Expected: both files are formatted successfully.

- [ ] **Step 7: Run the targeted tests and verify they pass**

Run:

```powershell
D:\flutter\bin\flutter.bat test test/jm_helper_material_app_test.dart
```

Working directory: `apps/flutter_desktop`.

Expected: both locale-resolution tests PASS.

- [ ] **Step 8: Commit the tested locale wrapper**

```powershell
git add -- apps/flutter_desktop/lib/app/jm_helper_material_app.dart apps/flutter_desktop/test/jm_helper_material_app_test.dart apps/flutter_desktop/pubspec.yaml apps/flutter_desktop/pubspec.lock
git commit -m "fix: resolve CJK typography from system locale"
```

### Task 2: Apply the locale contract to every application state

**Files:**
- Modify: `apps/flutter_desktop/lib/main.dart`

- [ ] **Step 1: Replace each direct `MaterialApp` with the shared wrapper**

Add the app-wrapper import next to the existing app import:

```dart
import 'app/app_shell.dart';
import 'app/jm_helper_material_app.dart';
```

Replace the worker-start failure application with:

```dart
return JmHelperMaterialApp(
  theme: ThemeData(useMaterial3: true),
  home: Scaffold(
    body: Center(
      child: Text('Worker 启动失败：${snapshot.error}'),
    ),
  ),
);
```

Replace the worker-start loading application with:

```dart
return JmHelperMaterialApp(
  theme: ThemeData(useMaterial3: true),
  home: const Scaffold(
    body: Center(child: CircularProgressIndicator()),
  ),
);
```

Replace the ready-state application with:

```dart
return JmHelperMaterialApp(
  theme: ThemeData(
    colorScheme: ColorScheme.fromSeed(seedColor: Colors.teal),
    useMaterial3: true,
  ),
  home: AppShell(
    albumDetailController: _albumDetailController,
    downloadController: _downloadController,
    favoritesController: _favoritesController,
    searchController: _searchController,
    settingsController: _settingsController,
  ),
);
```

- [ ] **Step 2: Format and verify the three-state integration**

Run:

```powershell
D:\flutter\bin\cache\dart-sdk\bin\dart.exe format lib/main.dart
rg -n "(^|[^A-Za-z0-9_])MaterialApp\(" lib/main.dart
rg -n "JmHelperMaterialApp\(" lib/main.dart
```

Working directory: `apps/flutter_desktop`.

Expected: the first search exits with code 1 and prints no direct
`MaterialApp` construction; the second prints exactly three matches.

- [ ] **Step 3: Verify the locale and no-fixed-font contracts**

Run:

```powershell
D:\flutter\bin\flutter.bat test test/jm_helper_material_app_test.dart
rg -n "fontFamily|fontFamilyFallback|^[[:space:]]*fonts:" lib pubspec.yaml
```

Working directory: `apps/flutter_desktop`.

Expected: both widget tests PASS; the search exits with code 1 and prints no
font-family override or font-asset declaration.

- [ ] **Step 4: Run static analysis and the complete test suite**

Run:

```powershell
D:\flutter\bin\cache\dart-sdk\bin\dart.exe analyze
D:\flutter\bin\flutter.bat test
```

Working directory: `apps/flutter_desktop`.

Expected: analysis reports `No issues found!` and all tests pass.

- [ ] **Step 5: Build the Windows release**

Run:

```powershell
D:\flutter\bin\flutter.bat build windows --release
```

Working directory: `apps/flutter_desktop`.

Expected: Flutter reports
`Built build\\windows\\x64\\runner\\Release\\JMDownloader.exe`.

- [ ] **Step 6: Verify the packaged executable exists**

Run:

```powershell
Test-Path -LiteralPath 'apps/flutter_desktop/build/windows/x64/runner/Release/JMDownloader.exe'
```

Working directory: repository root.

Expected: `True`.

- [ ] **Step 7: Commit the application integration**

```powershell
git add -- apps/flutter_desktop/lib/main.dart
git commit -m "fix: apply system locale to every app state"
```
