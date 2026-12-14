import 'package:flutter/material.dart';

/// Brihi palette: one leaf green for actions on calm neutral surfaces, lime and amber as accents.
abstract final class BrihiPalette {
  static const leafDeep = Color(0xFF052E16);
  static const primary = Color(0xFF15803D);
  static const lime = Color(0xFF84CC16);
  static const gold = Color(0xFFF59E0B);
  static const sky = Color(0xFF0284C7);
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
    lime: Color(0xFF84CC16),
    gold: Color(0xFFF59E0B),
    goldSoft: Color(0xFFFEF3C7),
    success: Color(0xFF15803D),
    warning: Color(0xFFB45309),
    accent: Color(0xFFDCFCE7),
    onAccent: Color(0xFF14532D),
    mutedForeground: Color(0xFF5B6576),
    muted: Color(0xFFF1F4F1),
  );

  static const dark = BrihiColors(
    lime: Color(0xFFA3E635),
    gold: Color(0xFFFBBF24),
    goldSoft: Color(0xFF3A2E10),
    success: Color(0xFF4ADE80),
    warning: Color(0xFFFBBF24),
    accent: Color(0xFF13301F),
    onAccent: Color(0xFFBBF7D0),
    mutedForeground: Color(0xFF9AA7BD),
    muted: Color(0xFF1A2438),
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
  static const radius = 16.0;

  static ThemeData get light => _build(
        const ColorScheme(
          brightness: Brightness.light,
          primary: Color(0xFF15803D),
          onPrimary: Colors.white,
          primaryContainer: Color(0xFFDCFCE7),
          onPrimaryContainer: Color(0xFF14532D),
          secondary: Color(0xFFF1F4F1),
          onSecondary: Color(0xFF0F172A),
          error: Color(0xFFDC2626),
          onError: Colors.white,
          surface: Colors.white,
          onSurface: Color(0xFF0F172A),
          surfaceContainerHighest: Color(0xFFF1F4F1),
          outline: Color(0xFFCBD5CB),
          outlineVariant: Color(0xFFE2E8E2),
        ),
        background: const Color(0xFFF6F8F6),
        colors: BrihiColors.light,
      );

  static ThemeData get dark => _build(
        const ColorScheme(
          brightness: Brightness.dark,
          primary: Color(0xFF4ADE80),
          onPrimary: Color(0xFF052E16),
          primaryContainer: Color(0xFF13301F),
          onPrimaryContainer: Color(0xFFBBF7D0),
          secondary: Color(0xFF1C2740),
          onSecondary: Color(0xFFE5E9F0),
          error: Color(0xFFF87171),
          onError: Color(0xFF2B0A05),
          surface: Color(0xFF111A2B),
          onSurface: Color(0xFFE5E9F0),
          surfaceContainerHighest: Color(0xFF1A2438),
          outline: Color(0xFF33415C),
          outlineVariant: Color(0xFF243049),
        ),
        background: const Color(0xFF0B1220),
        colors: BrihiColors.dark,
      );

  static ThemeData _build(ColorScheme scheme, {required Color background, required BrihiColors colors}) {
    final shape = RoundedRectangleBorder(borderRadius: BorderRadius.circular(12));
    final inputBorder = OutlineInputBorder(
      borderRadius: BorderRadius.circular(12),
      borderSide: BorderSide(color: scheme.outlineVariant),
    );
    const text = TextTheme(
      headlineSmall: TextStyle(fontSize: 22, fontWeight: FontWeight.w800, height: 1.25),
      titleLarge: TextStyle(fontSize: 19, fontWeight: FontWeight.w700),
      titleMedium: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
      bodyLarge: TextStyle(fontSize: 15, height: 1.45),
      bodyMedium: TextStyle(fontSize: 14, height: 1.45),
    );
    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      scaffoldBackgroundColor: background,
      textTheme: text,
      extensions: [colors],
      splashFactory: InkSparkle.splashFactory,
      appBarTheme: AppBarTheme(
        backgroundColor: background,
        foregroundColor: scheme.onSurface,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        titleTextStyle: TextStyle(color: scheme.onSurface, fontSize: 20, fontWeight: FontWeight.w800),
      ),
      cardTheme: CardThemeData(
        color: scheme.surface,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(radius),
          side: BorderSide(color: scheme.outlineVariant),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: scheme.surface,
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
        border: inputBorder,
        enabledBorder: inputBorder,
        focusedBorder: inputBorder.copyWith(borderSide: BorderSide(color: scheme.primary, width: 1.6)),
        errorBorder: inputBorder.copyWith(borderSide: BorderSide(color: scheme.error)),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: const Size(64, 50),
          shape: shape,
          textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: const Size(64, 48),
          shape: shape,
          side: BorderSide(color: scheme.outlineVariant),
          textStyle: const TextStyle(fontWeight: FontWeight.w700),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(shape: shape, textStyle: const TextStyle(fontWeight: FontWeight.w700)),
      ),
      floatingActionButtonTheme: FloatingActionButtonThemeData(
        backgroundColor: scheme.primary,
        foregroundColor: scheme.onPrimary,
        elevation: 2,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(radius)),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: scheme.surface,
        surfaceTintColor: Colors.transparent,
        indicatorColor: scheme.primaryContainer,
        height: 68,
        iconTheme: WidgetStateProperty.resolveWith(
          (s) => IconThemeData(color: s.contains(WidgetState.selected) ? scheme.onPrimaryContainer : colors.mutedForeground),
        ),
        labelTextStyle: WidgetStateProperty.resolveWith(
          (s) => TextStyle(
            fontSize: 12,
            fontWeight: s.contains(WidgetState.selected) ? FontWeight.w800 : FontWeight.w600,
            color: s.contains(WidgetState.selected) ? scheme.onSurface : colors.mutedForeground,
          ),
        ),
      ),
      tabBarTheme: TabBarThemeData(
        labelColor: scheme.onPrimary,
        unselectedLabelColor: colors.mutedForeground,
        indicatorSize: TabBarIndicatorSize.tab,
        indicator: BoxDecoration(color: scheme.primary, borderRadius: BorderRadius.circular(999)),
        dividerColor: Colors.transparent,
        labelStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
        unselectedLabelStyle: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
        labelPadding: const EdgeInsets.symmetric(horizontal: 16),
        splashBorderRadius: BorderRadius.circular(999),
        tabAlignment: TabAlignment.start,
      ),
      chipTheme: ChipThemeData(
        shape: const StadiumBorder(),
        side: BorderSide(color: scheme.outlineVariant),
        // a theme labelStyle replaces Material's default one instead of merging with it, so the color and size
        // must be given here; without a color the chip labels were drawn white on the light chips
        labelStyle: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: scheme.onSurface),
        secondaryLabelStyle: TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: scheme.onPrimaryContainer),
      ),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: SegmentedButton.styleFrom(
          selectedBackgroundColor: scheme.primaryContainer,
          selectedForegroundColor: scheme.onPrimaryContainer,
          side: BorderSide(color: scheme.outlineVariant),
        ),
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: scheme.surface,
        surfaceTintColor: Colors.transparent,
        showDragHandle: true,
        shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(24))),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: scheme.surface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      ),
      listTileTheme: ListTileThemeData(shape: shape),
      dividerTheme: DividerThemeData(color: scheme.outlineVariant, space: 1),
      snackBarTheme: SnackBarThemeData(behavior: SnackBarBehavior.floating, shape: shape),
      switchTheme: SwitchThemeData(
        trackColor: WidgetStateProperty.resolveWith(
          (s) => s.contains(WidgetState.selected) ? scheme.primary : scheme.outlineVariant,
        ),
        trackOutlineColor: WidgetStateProperty.all(Colors.transparent),
        thumbColor: WidgetStateProperty.all(Colors.white),
      ),
    );
  }
}
