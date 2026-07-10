# System Font Typography Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve Flutter Material 3 platform typography so the desktop app uses each operating system's native UI font without bundled or pinned font families.

**Architecture:** The existing three `MaterialApp` instances continue to construct `ThemeData` without `fontFamily` or `fontFamilyFallback`. Flutter Material 3 selects `Segoe UI` for Windows and the appropriate typography for other desktop platforms. No application source modification is necessary because the current implementation already has this behavior.

**Tech Stack:** Flutter 3.41, Dart 3.11, Material 3, Windows desktop runner.

---

## File structure

- Verify: `apps/flutter_desktop/lib/main.dart` — the three application themes must remain free of font overrides.
- Verify: `apps/flutter_desktop/pubspec.yaml` — must not declare font assets.
- Modify: no application source files.

### Task 1: Verify the platform typography contract

**Files:**
- Verify: `apps/flutter_desktop/lib/main.dart`
- Verify: `apps/flutter_desktop/pubspec.yaml`

- [ ] **Step 1: Confirm that application themes do not override the platform font**

Run:

```powershell
rg -n "fontFamily|fontFamilyFallback" apps/flutter_desktop/lib apps/flutter_desktop/pubspec.yaml
```

Expected: command exits with code 1 and prints no matches.

- [ ] **Step 2: Confirm that Material 3 remains enabled for every application state**

Run:

```powershell
rg -n "ThemeData\(useMaterial3: true\)|useMaterial3: true" apps/flutter_desktop/lib/main.dart
```

Expected: three application themes are found: worker-start failure, loading, and the main app.

- [ ] **Step 3: Preserve the no-override result**

Do not add `fontFamily`, `fontFamilyFallback`, bundled font files, or a `fonts:` section in `apps/flutter_desktop/pubspec.yaml`. This task intentionally produces no Dart change and no commit.

### Task 2: Verify the Windows release still packages successfully

**Files:**
- Verify: `apps/flutter_desktop/test/`
- Verify: `apps/flutter_desktop/build/windows/x64/runner/Release/JMDownloader.exe`

- [ ] **Step 1: Run static analysis**

Run:

```powershell
D:\flutter\bin\cache\dart-sdk\bin\dart.exe analyze
```

Working directory: `apps/flutter_desktop`.

Expected: `No issues found!`.

- [ ] **Step 2: Run the Flutter widget tests**

Run:

```powershell
D:\flutter\bin\flutter.bat test
```

Working directory: `apps/flutter_desktop`.

Expected: all widget tests pass.

- [ ] **Step 3: Build the Windows release**

Run:

```powershell
D:\flutter\bin\flutter.bat build windows --release
```

Working directory: `apps/flutter_desktop`.

Expected: Flutter reports `Built build\\windows\\x64\\runner\\Release\\JMDownloader.exe`.

- [ ] **Step 4: Verify the executable exists**

Run:

```powershell
Test-Path -LiteralPath 'apps/flutter_desktop/build/windows/x64/runner/Release/JMDownloader.exe'
```

Working directory: repository root.

Expected: `True`.
