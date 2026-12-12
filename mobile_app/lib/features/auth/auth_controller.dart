import 'dart:async';

import 'package:flutter/foundation.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_client.dart';
import 'package:brihi/core/storage/token_storage.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/user.dart';

enum AuthStatus { loading, authenticated, anonymous }

/// Session state. The router redirects on [status]; any 401 from a private call ends the session.
class AuthController extends ChangeNotifier {
  AuthController({
    required AgriApi api,
    required ApiClient client,
    required TokenStorage tokens,
    required I18n i18n,
  })  : _api = api,
        _tokens = tokens,
        _i18n = i18n {
    client.onUnauthorized = _endSession;
  }

  final AgriApi _api;
  final TokenStorage _tokens;
  final I18n _i18n;

  AuthStatus _status = AuthStatus.loading;
  User? _user;

  AuthStatus get status => _status;
  User? get user => _user;

  /// Restores the session from the stored token.
  Future<void> restore() async {
    if (await _tokens.read() == null) {
      _set(AuthStatus.anonymous);
      return;
    }
    try {
      _setUser(await _api.me());
    } catch (_) {
      // a 401 already dropped the token; after a network or server error it is kept for the next start
      _set(AuthStatus.anonymous);
    }
  }

  Future<void> login(String phone, String password) async {
    final result = await _api.login(phone: phone, password: password);
    await _tokens.write(result.accessToken);
    _setUser(await _api.me());
  }

  Future<void> register({
    required String phone,
    required String fullName,
    required String password,
    required Lang language,
  }) async {
    final result = await _api.register(
      phone: phone,
      fullName: fullName,
      password: password,
      language: language.code,
    );
    await _tokens.write(result.accessToken);
    _setUser(result.user ?? await _api.me());
  }

  Future<void> logout() async {
    await _tokens.clear();
    _endSession();
  }

  void _setUser(User user) {
    _user = user;
    _status = AuthStatus.authenticated;
    notifyListeners();
    unawaited(_i18n.setLang(user.language));
  }

  void _endSession() => _set(AuthStatus.anonymous, user: null);

  void _set(AuthStatus status, {User? user}) {
    _status = status;
    _user = user;
    notifyListeners();
  }
}
