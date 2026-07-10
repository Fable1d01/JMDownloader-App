# System Font Typography Design

## Status

Approved on 2026-07-10.

## Goal

Use each supported desktop platform's native system UI typography without
bundling fonts or pinning a platform-specific typeface.

## Decision

Keep every `MaterialApp` theme free of `fontFamily` and
`fontFamilyFallback` overrides. Continue to use `ThemeData` with Material 3,
which selects Flutter's platform typography. On Windows, the current Flutter
SDK resolves that typography to `Segoe UI`; macOS and Linux retain their own
platform defaults.

## Scope

- The main application, loading state, and worker-start failure state retain
  their existing `ThemeData` construction without font overrides.
- No font assets, `pubspec.yaml` font declarations, or Windows-only font names
  are added.
- The current implementation already meets this design, so no production Dart
  change is required.

## Verification

- Confirm the Flutter theme source does not set `fontFamily` or
  `fontFamilyFallback`.
- Build the Windows release and confirm the packaged application is generated
  successfully.

## Non-goals

- Do not force `Segoe UI`, Microsoft YaHei, or another Windows-only family on
  all platforms.
- Do not alter text sizes, weights, colours, layout, or localization fallback
  behavior.
