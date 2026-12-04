import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Light / dark / system appearance, remembered on the device.
class ThemeController extends ChangeNotifier {
  ThemeController(this._prefs) : _mode = _read(_prefs);

  static const _storageKey = 'brihi.theme';

  final SharedPreferences _prefs;
  ThemeMode _mode;

  ThemeMode get mode => _mode;

  Future<void> setMode(ThemeMode mode) async {
    if (mode == _mode) return;
    _mode = mode;
    notifyListeners();
    await _prefs.setString(_storageKey, mode.name);
  }

  static ThemeMode _read(SharedPreferences prefs) =>
      ThemeMode.values.firstWhere((m) => m.name == prefs.getString(_storageKey), orElse: () => ThemeMode.light);
}
