import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/notifications/reminder_plan.dart';

/// Where a flag came from. Each kind has its own Android channel, colour and wording.
enum AlertKind {
  /// Sentinel-2 signal: flood, waterlogging, plant decline.
  field('sat'),

  /// The coming days' forecast: storm, heavy rain, strong wind, heat, cold.
  weather('weather'),

  /// A leaf check asked for a new photo on a day that has come.
  leaf('leaf');

  const AlertKind(this.scope);
  final String scope;
}

/// A land's flags of one kind; [flags] is null when they could not be judged this time.
typedef LandRisks = ({String landId, String land, AlertKind kind, List<String>? flags});

/// Shows a notification now; the only part that needs a device.
abstract interface class AlertDevice {
  Future<void> show(int id, String title, String body, AlertKind kind);
}

/// Tells the farmer about a new field risk, weather warning or a leaf re-check that is due.
/// Each flag is told once, and again only after it went away. Follows the reminders switch.
class RiskAlerts {
  RiskAlerts(this._prefs, this._device, this._t, this._load);

  static const _storageKey = 'brihi.riskAlerts';

  final SharedPreferences _prefs;
  final AlertDevice _device;
  final String Function(String key) _t;
  final Future<List<LandRisks>> Function() _load;

  /// Field risks keep their old stored key (`land|flood`), so an update does not repeat them.
  static String _key(String landId, AlertKind kind, String flag) =>
      kind == AlertKind.field ? '$landId|$flag' : '$landId|${kind.scope}.$flag';

  static bool _isOf(String key, String landId, AlertKind kind) {
    if (!key.startsWith('$landId|')) return false;
    final rest = key.substring(landId.length + 1);
    final scoped = AlertKind.values.where((k) => k != AlertKind.field).any((k) => rest.startsWith('${k.scope}.'));
    return kind == AlertKind.field ? !scoped : rest.startsWith('${kind.scope}.');
  }

  (String, String) _text(AlertKind kind, String flag) => switch (kind) {
        AlertKind.field => (_t('sat.risk.$flag'), _t('sat.risk.$flag.advice')),
        AlertKind.weather => (_t('weather.warn.$flag'), _t('weather.tip.$flag')),
        AlertKind.leaf => (_t('leaf.due'), _t('leaf.dueBody')),
      };

  Future<void> check() async {
    if (!(_prefs.getBool('brihi.reminders') ?? false)) return;
    try {
      final told = (_prefs.getStringList(_storageKey) ?? const <String>[]).toSet();
      for (final (:landId, :land, :kind, :flags) in await _load()) {
        if (flags == null) continue;
        final now = {for (final flag in flags) _key(landId, kind, flag)};
        for (final flag in flags) {
          final key = _key(landId, kind, flag);
          if (told.contains(key)) continue;
          final (title, body) = _text(kind, flag);
          await _device.show(reminderId(landId, key, 'alert'), '$land: $title', body, kind);
        }
        told
          ..removeWhere((k) => _isOf(k, landId, kind) && !now.contains(k))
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
