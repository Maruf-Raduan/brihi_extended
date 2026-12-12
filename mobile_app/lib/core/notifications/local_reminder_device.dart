import 'dart:ui' show Color;

import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:timezone/timezone.dart' as tz;

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/notifications/reminder_plan.dart';
import 'package:brihi/core/notifications/reminder_service.dart';
import 'package:brihi/core/notifications/risk_alerts.dart';

/// The white leaf in the status bar; Android draws only its shape, tinted by each channel's colour.
const _smallIcon = 'ic_stat_brihi';
const _green = Color(0xFF15803D);

/// Android channel, title key and tint per kind of alert. A farmer can mute one kind in the phone settings.
const _channels = {
  AlertKind.weather: ('weather_alert', 'weather.title', Color(0xFF0284C7)),
  AlertKind.field: ('field_risk', 'sat.riskTitle', Color(0xFFD97706)),
  AlertKind.leaf: ('leaf_follow_up', 'lands.detail.disease', _green),
};

/// Android local notifications: no server, SMS or push service.
class LocalReminderDevice implements ReminderDevice, AlertDevice {
  LocalReminderDevice(this._i18n);

  final I18n _i18n;
  final _plugin = FlutterLocalNotificationsPlugin();
  Future<void>? _ready;

  Future<void> _init() => _ready ??= _plugin.initialize(
        const InitializationSettings(android: AndroidInitializationSettings(_smallIcon)),
      );

  @override
  Future<bool> requestPermission() async {
    await _init();
    final android = _plugin.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
    return await android?.requestNotificationsPermission() ?? false;
  }

  @override
  Future<void> show(int id, String title, String body, AlertKind kind) async {
    await _init();
    final (channel, name, color) = _channels[kind]!;
    await _plugin.show(
      id,
      title,
      body,
      NotificationDetails(
        android: AndroidNotificationDetails(
          channel,
          _i18n.t(name),
          icon: _smallIcon,
          color: color,
          largeIcon: const DrawableResourceAndroidBitmap('@mipmap/ic_launcher'),
          importance: kind == AlertKind.leaf ? Importance.defaultImportance : Importance.high,
          priority: kind == AlertKind.leaf ? Priority.defaultPriority : Priority.high,
          category: kind == AlertKind.weather ? AndroidNotificationCategory.alarm : AndroidNotificationCategory.reminder,
          styleInformation: BigTextStyleInformation(body, contentTitle: title),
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
      NotificationDetails(
        android: AndroidNotificationDetails('crop_calendar', _i18n.t('set.reminders'), icon: _smallIcon, color: _green),
      ),
      androidScheduleMode: AndroidScheduleMode.inexactAllowWhileIdle,
    );
  }
}
