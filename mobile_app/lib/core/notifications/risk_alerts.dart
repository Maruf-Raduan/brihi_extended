import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/notifications/reminder_plan.dart';

/// A land's satellite risk flags; [risks] is null when they could not be judged this time.
typedef LandRisks = ({String landId, String land, List<String>? risks});

/// Shows a notification now; the only part that needs a device.
abstract interface class AlertDevice {
  Future<void> show(int id, String title, String body);
}

/// Tells the farmer about a new flood, waterlogging or plant-decline signal. Follows the reminders switch.
class RiskAlerts {
  RiskAlerts(this._prefs, this._device, this._t, this._load);

  static const _storageKey = 'brihi.riskAlerts';

  final SharedPreferences _prefs;
  final AlertDevice _device;
  final String Function(String key) _t;
  final Future<List<LandRisks>> Function() _load;

  Future<void> check() async {
    if (!(_prefs.getBool('brihi.reminders') ?? false)) return;
    try {
      final told = (_prefs.getStringList(_storageKey) ?? const <String>[]).toSet();
      for (final (:landId, :land, :risks) in await _load()) {
        if (risks == null) continue;
        final now = {for (final risk in risks) '$landId|$risk'};
        for (final risk in risks) {
          if (told.contains('$landId|$risk')) continue;
          await _device.show(
            reminderId(landId, risk, 'alert'),
            '$land: ${_t('sat.risk.$risk')}',
            _t('sat.risk.$risk.advice'),
          );
        }
        told
          ..removeWhere((k) => k.startsWith('$landId|') && !now.contains(k))
          ..addAll(now);
      }
      await _prefs.setStringList(_storageKey, told.toList());
    } catch (e) {
      debugPrint('risks not checked: $e');
    }
  }

  /// On sign-out: the next farmer's lands start fresh.
  Future<void> forget() => _prefs.remove(_storageKey);
}
