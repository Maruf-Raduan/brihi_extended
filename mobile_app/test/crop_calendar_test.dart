import 'package:flutter_test/flutter_test.dart';

import 'package:brihi/data/models/crop_calendar.dart';

CalendarEvent event(String? from, [String? to]) =>
    CalendarEvent.fromJson({'key': 'urea_3', 'date_from': from, 'date_to': to ?? from, 'estimated': true});

void main() {
  test('parses the API response', () {
    final cal = CropCalendar.fromJson({
      'cycle': {'id': 'c1', 'season': 'Boro', 'variety_name': null},
      'crop_day': 51,
      'notes': ['see_fertilizer_tab'],
      'events': [
        {
          'key': 'basal',
          'date_from': '2026-02-10',
          'date_to': '2026-02-10',
          'estimated': false,
          'source_page': '72',
          'products': [
            {'product': 'Urea', 'kg_min': 8, 'kg_max': '9.5'}
          ],
          'notes': ['light_soil_k'],
        }
      ],
    });
    expect(cal.season, 'Boro');
    expect(cal.cropDay, 51);
    expect(cal.notes, ['see_fertilizer_tab']);
    expect(cal.events.single.products.single.kgMax, 9.5);
    expect(CropCalendar.fromJson({'cycle': null, 'events': []}).season, isNull);
  });

  test('groups events around today', () {
    const today = '2026-03-10';
    expect(event('2026-03-09').group(today), EventGroup.past);
    expect(event('2026-03-08', '2026-03-10').group(today), EventGroup.thisWeek);
    expect(event('2026-03-16').group(today), EventGroup.thisWeek);
    expect(event('2026-03-17').group(today), EventGroup.later);
    expect(event(null).group(today), EventGroup.undated);
  });
}
