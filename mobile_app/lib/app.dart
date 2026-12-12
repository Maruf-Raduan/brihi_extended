import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/config/env.dart';
import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_client.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/notifications/local_reminder_device.dart';
import 'package:brihi/core/notifications/reminder_plan.dart';
import 'package:brihi/core/notifications/reminder_service.dart';
import 'package:brihi/core/notifications/background.dart';
import 'package:brihi/core/notifications/risk_alerts.dart';
import 'package:brihi/core/notifications/risk_loader.dart';
import 'package:brihi/core/router/app_router.dart';
import 'package:brihi/core/storage/token_storage.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/lands_store.dart';
import 'package:brihi/features/auth/auth_controller.dart';
import 'package:brihi/features/intro/intro_state.dart';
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
  late final IntroState _intro = IntroState(widget.prefs);
  late final GoRouter _router = buildRouter(_auth, _intro);
  late final LocalReminderDevice _device = LocalReminderDevice(_i18n);
  late final ReminderService _reminders = ReminderService(widget.prefs, _device, _loadCalendars);
  late final RiskAlerts _risks = RiskAlerts(widget.prefs, _device, _i18n.t, () => loadRisks(_api));
  late final AppLifecycleListener _lifecycle = AppLifecycleListener(onResume: _syncReminders);

  Future<List<LandCalendar>> _loadCalendars() async {
    final lands = await _api.listLandsWithCrops(strict: true);
    final active = lands.where((l) => l.active != null);
    final loaded = await Future.wait(active.map((l) async {
      try {
        return (landId: l.land.id, land: l.land.name, calendar: await _api.cropCalendar(l.land.id));
      } on ApiException catch (e) {
        if (e.status != 422) rethrow; // 422: this crop's dates are incomplete, so it has no reminders
        return null;
      }
    }));
    return loaded.nonNulls.toList();
  }

  void _syncReminders() {
    if (_auth.status != AuthStatus.authenticated) return;
    unawaited(_reminders.sync());
    unawaited(_risks.check());
  }

  @override
  void initState() {
    super.initState();
    _auth.addListener(_onAuthChanged);
    _lands.addListener(_onLandsChanged);
    _i18n.addListener(_syncReminders);
    _reminders.addListener(_onReminderSwitch);
    if (_reminders.enabled) unawaited(scheduleRiskCheck(true));
    _lifecycle; // create it now: a late field is otherwise never built
    unawaited(_auth.restore());
  }

  /// Lands belong to one farmer: drop them on sign-out, load them on sign-in.
  void _onAuthChanged() {
    switch (_auth.status) {
      case AuthStatus.authenticated:
        if (!_lands.hasData && !_lands.loading) unawaited(_lands.reload());
      case AuthStatus.anonymous:
        _lands.clear();
        unawaited(_clearRemindersIfSignedOut());
      case AuthStatus.loading:
        break;
    }
  }

  void _onReminderSwitch() {
    unawaited(scheduleRiskCheck(_reminders.enabled));
    if (_reminders.enabled) unawaited(_risks.check());
  }

  /// Starting offline also shows the login screen; the token is still there then, and the reminders stay.
  Future<void> _clearRemindersIfSignedOut() async {
    if (await _tokens.read() != null) return;
    await _reminders.clear();
    await _risks.forget();
  }

  /// Every change to lands or crop cycles reloads the store, so this is where reminders are refreshed.
  void _onLandsChanged() {
    if (_lands.hasData && !_lands.loading) _syncReminders();
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    _lands.removeListener(_onLandsChanged);
    _i18n.removeListener(_syncReminders);
    _reminders.removeListener(_onReminderSwitch);
    _reminders.dispose();
    _auth.removeListener(_onAuthChanged);
    _router.dispose();
    _intro.dispose();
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
        ChangeNotifierProvider.value(value: _intro),
        ChangeNotifierProvider.value(value: _lands),
        ChangeNotifierProvider.value(value: _reminders),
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
