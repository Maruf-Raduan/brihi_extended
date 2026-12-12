import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Whether the opening animation has played and the first-run tour has been seen.
class IntroState extends ChangeNotifier {
  IntroState(this._prefs) : _onboarded = _prefs.getBool(_key) ?? false {
    _timer = Timer(splashTime, () {
      _splashDone = true;
      notifyListeners();
    });
  }

  static const _key = 'brihi.onboarded';
  static const splashTime = Duration(milliseconds: 2200);

  final SharedPreferences _prefs;
  late final Timer _timer;
  bool _splashDone = false;
  bool _onboarded;

  bool get splashDone => _splashDone;
  bool get onboarded => _onboarded;

  Future<void> finishOnboarding() async {
    _onboarded = true;
    notifyListeners();
    await _prefs.setBool(_key, true);
  }

  @override
  void dispose() {
    _timer.cancel();
    super.dispose();
  }
}
