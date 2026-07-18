# System-Locale CJK Typography Design

## Status

Approved on 2026-07-18.

## Goal

Render unified CJK characters with the glyph conventions selected by the
operating system's preferred language while continuing to use each desktop
platform's native system UI fonts.

## Root Cause

The three `MaterialApp` instances do not declare localization delegates or
supported locales. Flutter therefore uses `en_US`, the default and only
supported locale, even when Windows reports a Chinese locale. `Text` inherits
that resolved locale through `Localizations.localeOf(context)`, and the locale
is used to select fonts and regional glyph variants for unified CJK code
points. The source strings are valid UTF-8; this is a locale-resolution defect,
not text corruption or a Traditional Chinese character-encoding problem.

This design supersedes
`docs/superpowers/specs/2026-07-10-system-font-typography-design.md`. That
design correctly avoided fixed font families but did not account for the
locale passed into font fallback and glyph selection.

## Decision

Add Flutter's SDK-provided `flutter_localizations` package and configure every
application state with:

- `GlobalMaterialLocalizations.delegates` as the localization delegates;
- a shared locale set built from Flutter's public
  `kMaterialSupportedLanguages` list;
- explicit `zh-Hans-CN`, `zh-Hans-SG`, `zh-Hant-TW`, `zh-Hant-HK`, and
  `zh-Hant-MO` entries so region-only system locales resolve to the correct
  Chinese script;
- no explicit `locale`, `localeResolutionCallback`, or fixed language mapping.

Keep this configuration in one shared `MaterialApp` wrapper used by the main
application, the worker-start loading state, and the worker-start failure
state. Leaving `locale` unset allows Flutter to resolve the application locale
from the operating system's preferred languages. A Simplified Chinese system
locale therefore selects Simplified Chinese glyph conventions, while Hong
Kong or Taiwan locales select their corresponding Traditional Chinese
conventions.

The Simplified Chinese entry is first so that a language unsupported by the
global Material delegates has a deterministic fallback matching the
application's existing Simplified Chinese source strings. Supported system
languages still resolve from the platform preference list.

## Typography Contract

The theme remains free of `fontFamily` and `fontFamilyFallback` overrides, and
the application does not bundle font assets. Material 3 continues to choose
the platform UI typography; Windows uses Segoe UI and the system's locale-aware
CJK fallback fonts, while macOS and Linux retain their platform behavior.

## Data Flow

1. The operating system supplies its preferred locale list to Flutter.
2. `MaterialApp` resolves that list against the shared locale set derived from
   Flutter's global Material language support plus the explicit Chinese script
   and region variants.
3. `Localizations` exposes the resolved locale to descendants.
4. `Text` and Material controls pass the locale into text shaping.
5. The platform font manager uses the locale when selecting CJK fallback fonts
   and regional glyph variants.

## Dependency and Failure Behavior

`flutter_localizations` is an SDK dependency and requires no downloaded font
files or external runtime service. Flutter's standard locale-resolution logic
handles matching and fallback. The app must not replace that behavior with a
custom callback as part of this change.

## Testing

- Add a widget test that supplies a Simplified Chinese platform locale and
  verifies that the app exposes the corresponding resolved locale.
- Add a widget test that supplies a Hong Kong Traditional Chinese platform
  locale and verifies that the app exposes the corresponding resolved locale.
- Verify that all three application states use the shared localized
  `MaterialApp` configuration.
- Confirm there are no application `fontFamily`, `fontFamilyFallback`, or font
  asset declarations.
- Run static analysis, the complete Flutter test suite, and a Windows release
  build.

Automated tests validate the locale contract rather than rasterized glyph
outlines because Flutter widget tests use test fonts and do not reproduce the
Windows system-font fallback stack.

## Non-goals

- Translating the application's existing hard-coded interface strings.
- Forcing Simplified or Traditional Chinese regardless of the system locale.
- Pinning Microsoft YaHei, Microsoft JhengHei, Noto Sans CJK, or another font.
- Changing text sizes, weights, colors, spacing, layout, or search behavior.
