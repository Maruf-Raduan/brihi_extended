import 'package:flutter/widgets.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/i18n/strings_bn.dart';
import 'package:brihi/core/i18n/strings_en.dart';

enum Lang {
  bn('bn'),
  en('en');

  const Lang(this.code);
  final String code;

  static Lang fromCode(String? code) => Lang.values.firstWhere((l) => l.code == code, orElse: () => Lang.bn);
}

/// Current UI language plus translation and locale-aware formatting. Bangla is the default.
class I18n extends ChangeNotifier {
  I18n(this._prefs) : _lang = Lang.fromCode(_prefs.getString(_storageKey));

  static const _storageKey = 'brihi.lang';
  static const supportedLocales = [Locale('bn'), Locale('en')];

  final SharedPreferences _prefs;
  Lang _lang;

  Lang get lang => _lang;
  Locale get locale => Locale(_lang.code);
  bool get isBangla => _lang == Lang.bn;

  Future<void> setLang(Lang lang) async {
    if (lang == _lang) return;
    _lang = lang;
    notifyListeners();
    await _prefs.setString(_storageKey, lang.code);
  }

  Map<String, String> get _dict => isBangla ? stringsBn : stringsEn;

  /// Translates [key]; `{name}` placeholders are filled from [vars].
  String t(String key, [Map<String, Object?>? vars]) {
    var s = _dict[key] ?? stringsEn[key] ?? key;
    vars?.forEach((k, v) => s = s.replaceAll('{$k}', '$v'));
    return s;
  }

  /// Translates a dynamic key (a value from the API) that may not exist; falls back to [fallback] or the key.
  String tx(String key, [String? fallback]) => _dict[key] ?? fallback ?? key;

  /// Locale-aware number (Bangla digits in Bangla); `—` for missing values.
  String n(Object? value, [int digits = 1]) {
    final num? v = value is num ? value : num.tryParse('${value ?? ''}');
    if (v == null || !v.isFinite) return '—';
    final format = NumberFormat.decimalPattern(_lang.code)..maximumFractionDigits = digits;
    return format.format(v);
  }

  /// `a–b`, or a single number when the bounds are equal or one is missing.
  String range(num? a, num? b, [int digits = 1]) {
    if (a == null && b == null) return '—';
    if (a == null || b == null || a == b) return n(b ?? a, digits);
    return '${n(a, digits)}–${n(b, digits)}';
  }

  /// Locale-aware date from an ISO date (`2026-01-31`) or timestamp.
  String d(String? value, {bool withTime = false}) {
    if (value == null || value.isEmpty) return '—';
    final parsed = DateTime.tryParse(value);
    if (parsed == null) return value;
    final date = RegExp(r'^\d{4}-\d{2}-\d{2}$').hasMatch(value) ? parsed : parsed.toLocal();
    final format = withTime ? DateFormat.yMMMd(_lang.code).add_jm() : DateFormat.yMMMd(_lang.code);
    return format.format(date);
  }
}

extension I18nContext on BuildContext {
  /// Rebuilds the widget when the language changes. Use inside `build` only.
  I18n get i18n => watch<I18n>();

  /// For event handlers, where listening is not allowed.
  I18n get i18nRead => read<I18n>();
}
