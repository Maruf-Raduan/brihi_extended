import 'package:brihi/core/utils/json_utils.dart';

enum EventGroup { thisWeek, later, undated, past }

class CalendarProduct {
  const CalendarProduct({required this.product, required this.kgMin, required this.kgMax});

  factory CalendarProduct.fromJson(Map<String, dynamic> json) => CalendarProduct(
        product: asString(json['product']),
        kgMin: asDouble(json['kg_min']),
        kgMax: asDouble(json['kg_max']),
      );

  final String product;
  final double kgMin;
  final double kgMax;
}

class CalendarEvent {
  const CalendarEvent({
    required this.key,
    this.dateFrom,
    this.dateTo,
    required this.estimated,
    this.sourcePage,
    this.products = const [],
    this.notes = const [],
  });

  factory CalendarEvent.fromJson(Map<String, dynamic> json) => CalendarEvent(
        key: asString(json['key']),
        dateFrom: asStringOrNull(json['date_from']),
        dateTo: asStringOrNull(json['date_to']),
        estimated: json['estimated'] == true,
        sourcePage: asStringOrNull(json['source_page']),
        products: mapList(json['products'], CalendarProduct.fromJson),
        notes: asStringList(json['notes']),
      );

  final String key;
  final String? dateFrom;
  final String? dateTo;
  final bool estimated;
  final String? sourcePage;
  final List<CalendarProduct> products;
  final List<String> notes;

  /// ISO dates compare correctly as strings. "This week" is [today] and the next 6 days.
  EventGroup group(String today) {
    final from = dateFrom;
    if (from == null) return EventGroup.undated;
    if ((dateTo ?? from).compareTo(today) < 0) return EventGroup.past;
    final t = DateTime.parse(today);
    final weekEnd = DateTime.utc(t.year, t.month, t.day + 6).toIso8601String().substring(0, 10);
    return from.compareTo(weekEnd) <= 0 ? EventGroup.thisWeek : EventGroup.later;
  }
}

class CropCalendar {
  const CropCalendar({this.cycleId, this.season, this.varietyName, this.varietyNameBn, this.cropDay, this.events = const [], this.notes = const []});

  factory CropCalendar.fromJson(Map<String, dynamic> json) {
    final cycle = asMap(json['cycle']);
    return CropCalendar(
      cycleId: asStringOrNull(cycle['id']),
      season: asStringOrNull(cycle['season']),
      varietyName: asStringOrNull(cycle['variety_name']),
      varietyNameBn: asStringOrNull(cycle['variety_name_bn']),
      cropDay: asIntOrNull(json['crop_day']),
      events: mapList(json['events'], CalendarEvent.fromJson),
      notes: asStringList(json['notes']),
    );
  }

  /// Null together with [season] when the land has no active crop.
  final String? cycleId;
  final String? season;
  final String? varietyName;
  final String? varietyNameBn;
  final int? cropDay;
  final List<CalendarEvent> events;
  final List<String> notes;
}
