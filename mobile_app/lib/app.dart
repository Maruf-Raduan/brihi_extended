import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/config/env.dart';
import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_client.dart';
import 'package:brihi/core/router/app_router.dart';
import 'package:brihi/core/storage/token_storage.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/lands_store.dart';
import 'package:brihi/features/auth/auth_controller.dart';
import 'package:brihi/features/settings/theme_controller.dart';

/// Composition root: builds the long-lived objects once and exposes them through Provider.
class BrihiApp extends StatefulWidget {
  const BrihiApp({super.key, required this.prefs});

  final SharedPreferences prefs;

  @override
  State<BrihiApp> createState() => _BrihiAppState();
}

class _BrihiAppState extends State<BrihiApp> {
  late final I18n _i18n = I18n(widget.prefs);
  late final ThemeController _theme = ThemeController(widget.prefs);
  late final ApiClient _client = ApiClient(baseUrl: Env.apiBaseUrl, tokens: _tokens);
  late final TokenStorage _tokens = TokenStorage();
  late final AgriApi _api = AgriApi(_client);
  late final LandsStore _lands = LandsStore(_api);
  late final AuthController _auth = AuthController(api: _api, client: _client, tokens: _tokens, i18n: _i18n);
  late final GoRouter _router = buildRouter(_auth);

  @override
  void initState() {
    super.initState();
    _auth.addListener(_onAuthChanged);
    unawaited(_auth.restore());
  }

  /// Lands belong to one farmer: drop them on sign-out, load them on sign-in.
  void _onAuthChanged() {
    switch (_auth.status) {
      case AuthStatus.authenticated:
        if (!_lands.hasData && !_lands.loading) unawaited(_lands.reload());
      case AuthStatus.anonymous:
        _lands.clear();
      case AuthStatus.loading:
        break;
    }
  }

  @override
  void dispose() {
    _auth.removeListener(_onAuthChanged);
    _router.dispose();
    _auth.dispose();
    _lands.dispose();
    _theme.dispose();
    _i18n.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider.value(value: _i18n),
        ChangeNotifierProvider.value(value: _theme),
        ChangeNotifierProvider.value(value: _auth),
        ChangeNotifierProvider.value(value: _lands),
        Provider.value(value: _api),
      ],
      child: Consumer2<I18n, ThemeController>(
        builder: (context, i18n, theme, _) => MaterialApp.router(
          title: i18n.t('brand.name'),
          debugShowCheckedModeBanner: false,
          routerConfig: _router,
          theme: AppTheme.light,
          darkTheme: AppTheme.dark,
          themeMode: theme.mode,
          locale: i18n.locale,
          supportedLocales: I18n.supportedLocales,
          localizationsDelegates: GlobalMaterialLocalizations.delegates,
        ),
      ),
    );
  }
}
