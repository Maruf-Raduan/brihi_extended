import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/notifications/reminder_plan.dart';

/// The phone side of reminders; the only part that needs a device.
abstract interface class ReminderDevice {
  Future<bool> requestPermission();
  /// Scheduled and not yet delivered.
  Future<List<int>> pendingIds();
  Future<void> cancel(int id);

  /// Also removes what is already showing.
  Future<void> cancelAll();
  Future<void> schedule(Reminder reminder);
}

/// Keeps the phone's scheduled notifications in step with the crop calendars. Off until the farmer switches it on.
class ReminderService extends ChangeNotifier {
  ReminderService(this._prefs, this._device, this._load);

  static const _storageKey = 'brihi.reminders';

  final SharedPreferences _prefs;
  final ReminderDevice _device;
  final Future<List<LandCalendar>> Function() _load;
  int _run = 0;

  bool get enabled => _prefs.getBool(_storageKey) ?? false;

  /// Returns false when the phone refused the notification permission.
  Future<bool> setEnabled(bool value) async {
    if (value && !await _device.requestPermission()) return false;
    await _prefs.setBool(_storageKey, value);
    notifyListeners();
    if (value) {
      await sync();
    } else {
      await clear();
    }
    return true;
  }

  /// Brings the pending reminders up to date, leaving delivered ones in the tray. A failed load keeps the old ones; a newer [sync] or [clear] wins over this one.
  Future<void> sync() async {
    if (!enabled) return;
    final id = ++_run;
    try {
      final calendars = await _load();
      if (id != _run) return;
      final now = DateTime.now();
      final plan = planReminders(calendars, now);
      final keep = {...dueTodayIds(calendars, now), for (final r in plan) r.id};
      for (final stale in (await _device.pendingIds()).where((i) => !keep.contains(i))) {
        if (id != _run) return;
        await _device.cancel(stale);
      }
      for (final reminder in plan) {
        if (id != _run) return;
        await _device.schedule(reminder);
      }
    } catch (e) {
      debugPrint('reminders not updated: $e');
    }
  }

  /// Removes every reminder, e.g. on sign-out. The switch keeps its setting.
  Future<void> clear() async {
    _run++;
    try {
      await _device.cancelAll();
    } catch (e) {
      debugPrint('reminders not cleared: $e');
    }
  }
}
