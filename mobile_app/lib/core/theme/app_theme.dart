import 'package:flutter/material.dart';

/// Brihi palette: deep rice-leaf green, lime sprout, wheat gold and the warm cream of the web banner.
abstract final class BrihiPalette {
  static const leafDeep = Color(0xFF0F3A17);
  static const primary = Color(0xFF1B5A24);
  static const lime = Color(0xFF9FCA34);
  static const gold = Color(0xFFE3A13B);
}

/// Colors that Material's [ColorScheme] has no slot for.
@immutable
class BrihiColors extends ThemeExtension<BrihiColors> {
  const BrihiColors({
    required this.lime,
    required this.gold,
    required this.goldSoft,
    required this.success,
    required this.warning,
    required this.accent,
    required this.onAccent,
    required this.mutedForeground,
    required this.muted,
  });

  final Color lime;
  final Color gold;
  final Color goldSoft;
  final Color success;
  final Color warning;
  final Color accent;
  final Color onAccent;
  final Color mutedForeground;
  final Color muted;

  static const light = BrihiColors(
    lime: Color(0xFF9FCA34),
    gold: Color(0xFFE3A13B),
    goldSoft: Color(0xFFF6E2AE),
    success: Color(0xFF2F7D32),
    warning: Color(0xFFB9791A),
    accent: Color(0xFFE9F2C8),
    onAccent: Color(0xFF1B4A1F),
    mutedForeground: Color(0xFF6B6A4C),
    muted: Color(0xFFF3EBD0),
  );

  static const dark = BrihiColors(
    lime: Color(0xFF9FCA34),
    gold: Color(0xFFE8B04F),
    goldSoft: Color(0xFF3B3115),
    success: Color(0xFF7CC380),
    warning: Color(0xFFE8B04F),
    accent: Color(0xFF23421F),
    onAccent: Color(0xFFE4F0B8),
    mutedForeground: Color(0xFFA7B392),
    muted: Color(0xFF1A3220),
  );

  @override
  BrihiColors copyWith() => this;

  @override
  BrihiColors lerp(ThemeExtension<BrihiColors>? other, double t) => t < 0.5 ? this : (other as BrihiColors? ?? this);
}

extension BrihiThemeContext on BuildContext {
  BrihiColors get brihi => Theme.of(this).extension<BrihiColors>()!;
  ColorScheme get scheme => Theme.of(this).colorScheme;
  TextTheme get textStyles => Theme.of(this).textTheme;
}

abstract final class AppTheme {
  static const _radius = 14.0;

  static ThemeData get light => _build(
        const ColorScheme(
          brightness: Brightness.light,
          primary: Color(0xFF1B5A24),
          onPrimary: Color(0xFFFDF9EA),
          secondary: Color(0xFFEFE3BF),
          onSecondary: Color(0xFF3B3A1C),
          error: Color(0xFFB3321F),
          onError: Colors.white,
          surface: Color(0xFFFFFDF6),
          onSurface: Color(0xFF1D2B17),
          outline: Color(0xFFDCCF9F),
          outlineVariant: Color(0xFFE4D9B4),
        ),
        background: const Color(0xFFFBF6E6),
        colors: BrihiColors.light,
      );

  static ThemeData get dark => _build(
        const ColorScheme(
          brightness: Brightness.dark,
          primary: Color(0xFF9FCA34),
          onPrimary: Color(0xFF0F2A14),
          secondary: Color(0xFF1E3824),
          onSecondary: Color(0xFFEEF2DC),
          error: Color(0xFFE0614D),
          onError: Color(0xFF2B0A05),
          surface: Color(0xFF14291A),
          onSurface: Color(0xFFEEF2DC),
          outline: Color(0xFF35523A),
          outlineVariant: Color(0xFF29432D),
        ),
        background: const Color(0xFF0E1F12),
        colors: BrihiColors.dark,
      );

  static ThemeData _build(ColorScheme scheme, {required Color background, required BrihiColors colors}) {
    final shape = RoundedRectangleBorder(borderRadius: BorderRadius.circular(_radius));
    final inputBorder = OutlineInputBorder(
      borderRadius: BorderRadius.circular(12),
      borderSide: BorderSide(color: scheme.outline),
    );
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: background,
      extensions: [colors],
      appBarTheme: AppBarTheme(
        backgroundColor: background,
        foregroundColor: scheme.primary,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        titleTextStyle: TextStyle(color: scheme.primary, fontSize: 20, fontWeight: FontWeight.w800),
      ),
      cardTheme: CardThemeData(
        color: scheme.surface,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(_radius),
          side: BorderSide(color: scheme.outlineVariant),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: scheme.surface,
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
        border: inputBorder,
        enabledBorder: inputBorder,
        focusedBorder: inputBorder.copyWith(borderSide: BorderSide(color: scheme.primary, width: 2)),
        errorBorder: inputBorder.copyWith(borderSide: BorderSide(color: scheme.error)),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: const Size(64, 48),
          shape: shape,
          textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size(64, 44),
          shape: shape,
          side: BorderSide(color: scheme.outline),
          textStyle: const TextStyle(fontWeight: FontWeight.w700),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(shape: shape, textStyle: const TextStyle(fontWeight: FontWeight.w700)),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: scheme.surface,
        indicatorColor: colors.accent,
        labelTextStyle: WidgetStateProperty.all(const TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
      ),
      tabBarTheme: TabBarThemeData(
        labelColor: scheme.primary,
        unselectedLabelColor: colors.mutedForeground,
        indicatorColor: scheme.primary,
        labelStyle: const TextStyle(fontWeight: FontWeight.w800),
        tabAlignment: TabAlignment.start,
      ),
      dividerTheme: DividerThemeData(color: scheme.outlineVariant, space: 1),
      snackBarTheme: SnackBarThemeData(behavior: SnackBarBehavior.floating, shape: shape),
      switchTheme: SwitchThemeData(
        trackColor: WidgetStateProperty.resolveWith(
          (s) => s.contains(WidgetState.selected) ? scheme.primary : scheme.outline,
        ),
        thumbColor: WidgetStateProperty.all(Colors.white),
      ),
    );
  }
}
