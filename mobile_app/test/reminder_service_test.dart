import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:brihi/core/notifications/reminder_plan.dart';
import 'package:brihi/core/notifications/reminder_service.dart';
import 'package:brihi/data/models/crop_calendar.dart';

class FakeDevice implements ReminderDevice {
  bool permitted = true;
  final pending = <int, Reminder?>{};
  int cancelledAll = 0;

  Iterable<Reminder> get scheduled => pending.values.nonNulls;

  @override
  Future<bool> requestPermission() async => permitted;

  @override
  Future<List<int>> pendingIds() async => pending.keys.toList();

  @override
  Future<void> cancel(int id) async => pending.remove(id);

  @override
  Future<void> cancelAll() async {
    cancelledAll++;
    pending.clear();
  }

  @override
  Future<void> schedule(Reminder reminder) async => pending[reminder.id] = reminder;
}

List<LandCalendar> calendars() => [
      (
        landId: 'l1',
        land: 'Plot',
        calendar: const CropCalendar(
          season: 'Boro',
          events: [CalendarEvent(key: 'harvest', dateFrom: '2099-05-01', estimated: true)],
        ),
      ),
    ];

Future<ReminderService> service(FakeDevice device, Future<List<LandCalendar>> Function() load) async {
  SharedPreferences.setMockInitialValues({});
  return ReminderService(await SharedPreferences.getInstance(), device, load);
}

void main() {
  test('off by default: nothing is scheduled', () async {
    final device = FakeDevice();
    final s = await service(device, () async => calendars());
    await s.sync();
    expect(s.enabled, isFalse);
    expect(device.scheduled, isEmpty);
  });

  test('a refused permission leaves it off', () async {
    final device = FakeDevice()..permitted = false;
    final s = await service(device, () async => calendars());
    expect(await s.setEnabled(true), isFalse);
    expect(s.enabled, isFalse);
  });

  test('switching on schedules, switching off removes', () async {
    final device = FakeDevice();
    final s = await service(device, () async => calendars());
    expect(await s.setEnabled(true), isTrue);
    expect(device.scheduled.length, 1);
    await s.setEnabled(false);
    expect(device.scheduled, isEmpty);
  });

  test('a failed load keeps the reminders already on the phone', () async {
    final device = FakeDevice();
    var fail = false;
    final s = await service(device, () async => fail ? throw Exception('offline') : calendars());
    await s.setEnabled(true);
    fail = true;
    await s.sync();
    expect(device.scheduled.length, 1);
  });

  test('sign-out during a load wins over the load', () async {
    final device = FakeDevice();
    final gate = Completer<List<LandCalendar>>();
    var first = true;
    final s = await service(device, () {
      if (!first) return gate.future;
      first = false;
      return Future.value(calendars());
    });
    await s.setEnabled(true);
    final running = s.sync();
    await s.clear();
    gate.complete(calendars());
    await running;
    expect(device.scheduled, isEmpty);
  });

  test('a resync drops stale reminders only, and never clears the tray', () async {
    final device = FakeDevice();
    final s = await service(device, () async => calendars());
    await s.setEnabled(true);
    device.pending[999] = null;
    await s.sync();
    expect(device.pending.keys, [reminderId('l1', 'harvest', '2099-05-01')]);
    expect(device.cancelledAll, 0);
  });

  test('a resync keeps a reminder of today that has not arrived yet', () async {
    final today = DateTime.now().toIso8601String().substring(0, 10);
    final device = FakeDevice();
    final s = await service(
      device,
      () async => [
        (
          landId: 'l1',
          land: 'Plot',
          calendar: CropCalendar(season: 'Boro', events: [CalendarEvent(key: 'basal', dateFrom: today, estimated: false)]),
        ),
      ],
    );
    final id = reminderId('l1', 'basal', today);
    device.pending[id] = null; // scheduled earlier, Android has not delivered it yet
    await s.setEnabled(true);
    expect(device.pending.containsKey(id), isTrue);
  });
}
