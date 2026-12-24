import 'package:flutter/material.dart';

/// BoxMyPitch Caretaker light theme aligned with `/DESIGN.md` & Pomelli Brand Book.
class AppTheme {
  const AppTheme._();

  // Official 5 Brand Colours (Pomelli Brand Book)
  static const Color brunswickGreen = Color(0xFF004D40);
  static const Color forestGreen = Color(0xFF15803D);
  static const Color frostBlue = Color(0xFFDCFCE7);
  static const Color chalkWhite = Color(0xFFF8F7F4);
  static const Color obsidianBlack = Color(0xFF111827);

  // Extended Surface, Text & Status Tokens (Doc/design/tokens.md)
  static const Color cardSurface = Color(0xFFFFFFFF);
  static const Color cardMuted = Color(0xFFF3F4F6);
  static const Color borderSubtle = Color(0xFFE5E7EB);
  static const Color textSecondary = Color(0xFF4B5563);
  static const Color textMuted = Color(0xFF6B7280);
  static const Color dangerRed = Color(0xFFDC2626);
  static const Color dangerSoftBg = Color(0xFFFEE2E2);
  static const Color amberWarn = Color(0xFFD97706);
  static const Color amberSoftBg = Color(0xFFFEF3C7);
  static const Color amberText = Color(0xFF92400E);

  // Semantic Aliases (kept for backwards compatibility across existing widgets)
  static const Color slateBg = chalkWhite;
  static const Color inkPrimary = obsidianBlack;
  static const Color inkSecondary = textSecondary;
  static const Color emeraldPrimary = forestGreen;
  static const Color emeraldDark = brunswickGreen;

  // Typography
  static const String fontFamily = 'Inter';
  static const List<String> fontFamilyFallback = <String>[
    'Roboto',
    'sans-serif',
  ];

  /// Always apply to currency (₹), countdown timers, slot times, and phone numbers.
  static const List<FontFeature> tabularFigures = <FontFeature>[
    FontFeature.tabularFigures(),
  ];

  static TextStyle tabular(TextStyle style) =>
      style.copyWith(fontFeatures: tabularFigures);

  static const double minTouchTarget = 44.0;

  static ThemeData light() {
    final colorScheme = ColorScheme.fromSeed(
      seedColor: forestGreen,
      brightness: Brightness.light,
      surface: cardSurface,
      primary: forestGreen,
      onPrimary: Colors.white,
      primaryContainer: frostBlue,
      onPrimaryContainer: brunswickGreen,
      secondary: brunswickGreen,
      onSecondary: Colors.white,
      error: dangerRed,
      onError: Colors.white,
      outline: borderSubtle,
    );

    const baseTextStyle = TextStyle(
      fontFamily: fontFamily,
      fontFamilyFallback: fontFamilyFallback,
      color: obsidianBlack,
    );

    final textTheme = TextTheme(
      headlineMedium: baseTextStyle.copyWith(
        fontSize: 24,
        fontWeight: FontWeight.w700,
        letterSpacing: -0.4,
      ),
      titleLarge: baseTextStyle.copyWith(
        fontSize: 20,
        fontWeight: FontWeight.w700,
        letterSpacing: -0.3,
      ),
      titleMedium: baseTextStyle.copyWith(
        fontSize: 16,
        fontWeight: FontWeight.w600,
      ),
      titleSmall: baseTextStyle.copyWith(
        fontSize: 14,
        fontWeight: FontWeight.w600,
      ),
      bodyLarge: baseTextStyle.copyWith(
        fontSize: 16,
        fontWeight: FontWeight.w400,
      ),
      bodyMedium: baseTextStyle.copyWith(
        fontSize: 14,
        fontWeight: FontWeight.w400,
        color: textSecondary,
      ),
      bodySmall: baseTextStyle.copyWith(
        fontSize: 12,
        fontWeight: FontWeight.w400,
        color: textMuted,
      ),
      labelLarge: baseTextStyle.copyWith(
        fontSize: 14,
        fontWeight: FontWeight.w600,
      ),
      labelMedium: baseTextStyle.copyWith(
        fontSize: 12,
        fontWeight: FontWeight.w500,
      ),
      labelSmall: baseTextStyle.copyWith(
        fontSize: 11,
        fontWeight: FontWeight.w500,
      ),
    );

    return ThemeData(
      useMaterial3: true,
      fontFamily: fontFamily,
      fontFamilyFallback: fontFamilyFallback,
      colorScheme: colorScheme,
      textTheme: textTheme,
      scaffoldBackgroundColor: chalkWhite,
      appBarTheme: const AppBarTheme(
        backgroundColor: cardSurface,
        foregroundColor: obsidianBlack,
        elevation: 0,
        scrolledUnderElevation: 0.5,
        centerTitle: false,
        titleTextStyle: TextStyle(
          fontFamily: fontFamily,
          fontFamilyFallback: fontFamilyFallback,
          color: obsidianBlack,
          fontSize: 18,
          fontWeight: FontWeight.w700,
          letterSpacing: -0.2,
        ),
      ),
      cardTheme: CardThemeData(
        color: cardSurface,
        elevation: 0,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: const BorderSide(color: borderSubtle),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: cardSurface,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: borderSubtle),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: borderSubtle),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: forestGreen, width: 1.8),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: dangerRed, width: 1.5),
        ),
        focusedErrorBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: dangerRed, width: 1.8),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: forestGreen,
          foregroundColor: Colors.white,
          minimumSize: const Size.fromHeight(48),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: const TextStyle(
            fontFamily: fontFamily,
            fontFamilyFallback: fontFamilyFallback,
            fontSize: 15,
            fontWeight: FontWeight.w600,
          ),
        ).copyWith(
          overlayColor: WidgetStateProperty.resolveWith(
            (states) => states.contains(WidgetState.pressed)
                ? brunswickGreen.withValues(alpha: 0.18)
                : null,
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: obsidianBlack,
          minimumSize: const Size.fromHeight(minTouchTarget),
          side: const BorderSide(color: borderSubtle),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
          ),
          textStyle: const TextStyle(
            fontFamily: fontFamily,
            fontFamilyFallback: fontFamilyFallback,
            fontSize: 14,
            fontWeight: FontWeight.w600,
          ),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: cardSurface,
        selectedColor: frostBlue,
        side: const BorderSide(color: borderSubtle),
        labelStyle: const TextStyle(
          fontFamily: fontFamily,
          fontFamilyFallback: fontFamilyFallback,
          fontSize: 13,
          fontWeight: FontWeight.w500,
          color: obsidianBlack,
        ),
        secondaryLabelStyle: const TextStyle(
          fontFamily: fontFamily,
          fontFamilyFallback: fontFamilyFallback,
          fontSize: 13,
          fontWeight: FontWeight.w600,
          color: brunswickGreen,
        ),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(9999),
        ),
      ),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: ButtonStyle(
          backgroundColor: WidgetStateProperty.resolveWith(
            (states) =>
                states.contains(WidgetState.selected) ? frostBlue : cardSurface,
          ),
          foregroundColor: WidgetStateProperty.resolveWith(
            (states) => states.contains(WidgetState.selected)
                ? brunswickGreen
                : textSecondary,
          ),
          side: WidgetStateProperty.resolveWith(
            (states) => BorderSide(
              color: states.contains(WidgetState.selected)
                  ? forestGreen
                  : borderSubtle,
            ),
          ),
          textStyle: const WidgetStatePropertyAll(
            TextStyle(
              fontFamily: fontFamily,
              fontFamilyFallback: fontFamilyFallback,
              fontSize: 12.5,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: obsidianBlack,
        contentTextStyle: const TextStyle(
          fontFamily: fontFamily,
          fontFamilyFallback: fontFamilyFallback,
          color: chalkWhite,
          fontSize: 13.5,
          fontWeight: FontWeight.w500,
        ),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(10),
        ),
      ),
    );
  }
}
