import 'package:flutter_test/flutter_test.dart';

import 'package:brihi/core/notifications/reminder_plan.dart';
import 'package:brihi/data/models/crop_calendar.dart';

CalendarEvent event(String key, String? from, {bool estimated = false}) =>
    CalendarEvent(key: key, dateFrom: from, dateTo: from, estimated: estimated);

void main() {
  final now = DateTime(2026, 3, 10, 8);

  test('07:00 on the start date; past, today-after-7 and undated events are skipped', () {
    final plan = planReminders([
      (
        landId: 'l1',
        land: 'North plot',
        calendar: CropCalendar(season: 'Boro', events: [
          event('basal', '2026-02-10'),
          event('urea_2', '2026-03-10'),
          event('urea_3', '2026-03-11', estimated: true),
          event('harvest', null),
        ]),
      ),
    ], now);
    expect(plan.length, 1);
    expect(plan.single.at, DateTime(2026, 3, 11, 7));
    expect(plan.single.eventKey, 'urea_3');
    expect(plan.single.land, 'North plot');
    expect(plan.single.estimated, isTrue);
  });

  test('ids are unique and the soonest come first within the limit', () {
    final events = [for (var i = 1; i <= 40; i++) event('task$i', '2026-05-${(i % 28 + 1).toString().padLeft(2, '0')}')];
    final plan = planReminders([
      (landId: 'a', land: 'A', calendar: CropCalendar(season: 'Boro', events: events)),
      (landId: 'b', land: 'B', calendar: CropCalendar(season: 'Boro', events: events)),
    ], now);
    expect(plan.length, maxReminders);
    expect(plan.map((r) => r.id).toSet().length, maxReminders);
    expect(plan.first.at.isBefore(plan.last.at), isTrue);
  });

  test('an id belongs to its land, task and date, whatever else is planned', () {
    final one = (landId: 'a', land: 'A', calendar: CropCalendar(season: 'Boro', events: [event('harvest', '2026-05-01')]));
    final two = (landId: 'b', land: 'B', calendar: CropCalendar(season: 'Boro', events: [event('basal', '2026-04-01')]));
    final alone = planReminders([one], now).single.id;
    expect(planReminders([two, one], now).last.id, alone);
    expect(alone, reminderId('a', 'harvest', '2026-05-01'));
  });
}
