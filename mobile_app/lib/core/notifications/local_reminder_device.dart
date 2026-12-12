import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:timezone/timezone.dart' as tz;

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/notifications/reminder_plan.dart';
import 'package:brihi/core/notifications/reminder_service.dart';
import 'package:brihi/core/notifications/risk_alerts.dart';

/// Android local notifications: no server, SMS or push service.
class LocalReminderDevice implements ReminderDevice, AlertDevice {
  LocalReminderDevice(this._i18n);

  final I18n _i18n;
  final _plugin = FlutterLocalNotificationsPlugin();
  Future<void>? _ready;

  Future<void> _init() => _ready ??= _plugin.initialize(
        const InitializationSettings(android: AndroidInitializationSettings('@mipmap/ic_launcher')),
      );

  @override
  Future<bool> requestPermission() async {
    await _init();
    final android = _plugin.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
    return await android?.requestNotificationsPermission() ?? false;
  }

  @override
  Future<void> show(int id, String title, String body) async {
    await _init();
    await _plugin.show(
      id,
      title,
      body,
      NotificationDetails(
        android: AndroidNotificationDetails(
          'field_risk',
          _i18n.t('sat.riskTitle'),
          importance: Importance.high,
          priority: Priority.high,
          styleInformation: BigTextStyleInformation(body),
        ),
      ),
    );
  }

  @override
  Future<List<int>> pendingIds() async {
    await _init();
    return [for (final request in await _plugin.pendingNotificationRequests()) request.id];
  }

  @override
  Future<void> cancel(int id) async {
    await _init();
    await _plugin.cancel(id);
  }

  @override
  Future<void> cancelAll() async {
    await _init();
    await _plugin.cancelAll();
  }

  @override
  Future<void> schedule(Reminder reminder) async {
    await _init();
    final task = _i18n.t('cal.event.${reminder.eventKey}');
    await _plugin.zonedSchedule(
      reminder.id,
      reminder.land,
      reminder.estimated ? '$task (${_i18n.t('cal.estimated')})' : task,
      // an absolute instant: 07:00 on the phone's clock, whatever its zone is called
      tz.TZDateTime.from(reminder.at, tz.UTC),
      NotificationDetails(android: AndroidNotificationDetails('crop_calendar', _i18n.t('set.reminders'))),
      androidScheduleMode: AndroidScheduleMode.inexactAllowWhileIdle,
    );
  }
}
