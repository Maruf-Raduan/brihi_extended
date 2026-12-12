import 'package:flutter/widgets.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:workmanager/workmanager.dart';

import 'package:brihi/core/config/env.dart';
import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_client.dart';
import 'package:brihi/core/notifications/local_reminder_device.dart';
import 'package:brihi/core/notifications/risk_alerts.dart';
import 'package:brihi/core/notifications/risk_loader.dart';
import 'package:brihi/core/storage/token_storage.dart';
import 'package:brihi/data/api/agri_api.dart';

const _task = 'brihi.riskCheck';

/// Runs without the app on screen, so it builds its own few objects.
@pragma('vm:entry-point')
void riskCheckDispatcher() {
  Workmanager().executeTask((_, __) async {
    WidgetsFlutterBinding.ensureInitialized();
    final prefs = await SharedPreferences.getInstance();
    final tokens = TokenStorage();
    if (await tokens.read() == null) return true;
    final i18n = I18n(prefs);
    final api = AgriApi(ApiClient(baseUrl: Env.apiBaseUrl, tokens: tokens));
    await RiskAlerts(prefs, LocalReminderDevice(i18n), i18n.t, () => loadRisks(api)).check();
    return true;
  });
}

/// About once a day, only with a network. Android may delay it to save battery.
Future<void> scheduleRiskCheck(bool on) async {
  try {
    await Workmanager().initialize(riskCheckDispatcher);
    if (on) {
      await Workmanager().registerPeriodicTask(
        _task,
        _task,
        frequency: const Duration(hours: 24),
        constraints: Constraints(networkType: NetworkType.connected),
        existingWorkPolicy: ExistingPeriodicWorkPolicy.keep,
      );
    } else {
      await Workmanager().cancelByUniqueName(_task);
    }
  } catch (e) {
    debugPrint('background risk check not scheduled: $e');
  }
}
