import 'package:brihi/data/models/crop_calendar.dart';

/// Android keeps a limited number of pending alarms per app; the soonest ones matter.
const maxReminders = 50;
const reminderHour = 7;

typedef LandCalendar = ({String landId, String land, CropCalendar calendar});

/// The same land, task and date keep the same id between runs (FNV-1a; `String.hashCode` does not promise that).
int reminderId(String landId, String eventKey, String date) {
  var hash = 0x811c9dc5;
  for (final unit in '$landId|$eventKey|$date'.codeUnits) {
    hash = ((hash ^ unit) * 0x01000193) & 0xffffffff;
  }
  return hash & 0x7fffffff;
}

/// Reminders of today whose hour has passed. Android may deliver an inexact alarm late, so they may still be pending.
Set<int> dueTodayIds(List<LandCalendar> calendars, DateTime now) {
  final today = now.toIso8601String().substring(0, 10);
  return {
    for (final (:landId, land: _, :calendar) in calendars)
      for (final event in calendar.events)
        if (event.dateFrom == today && now.hour >= reminderHour) reminderId(landId, event.key, today),
  };
}

class Reminder {
  const Reminder({required this.id, required this.at, required this.land, required this.eventKey, required this.estimated});

  final int id;
  final DateTime at;
  final String land;
  final String eventKey;
  final bool estimated;
}

/// One reminder at 07:00 on the start date of every dated event still ahead of [now].
List<Reminder> planReminders(List<LandCalendar> calendars, DateTime now) {
  final due = <({DateTime at, int id, String land, CalendarEvent event})>[];
  for (final (:landId, :land, :calendar) in calendars) {
    for (final event in calendar.events) {
      final date = event.dateFrom == null ? null : DateTime.tryParse(event.dateFrom!);
      if (date == null) continue;
      final at = DateTime(date.year, date.month, date.day, reminderHour);
      if (at.isAfter(now)) {
        due.add((at: at, id: reminderId(landId, event.key, event.dateFrom!), land: land, event: event));
      }
    }
  }
  due.sort((a, b) => a.at.compareTo(b.at));
  return [
    for (final d in due.take(maxReminders))
      Reminder(id: d.id, at: d.at, land: d.land, eventKey: d.event.key, estimated: d.event.estimated),
  ];
}
