import 'package:brihi/core/utils/json_utils.dart';
import 'package:brihi/data/models/enums.dart';

// Models for weather, satellite, the field check, money records and selling.
// Kept small: only what the screens read.

class WeatherDay {
  const WeatherDay(this.date, this.code, this.tMax, this.tMin, this.rainMm, this.rainChance, this.gustKmh, this.warnings);

  final String date;
  final int code;
  final double tMax, tMin, rainMm, rainChance, gustKmh;
  final List<String> warnings;

  factory WeatherDay.fromJson(Map<String, dynamic> j) => WeatherDay(
        asString(j['date']),
        asInt(j['code']),
        asDouble(j['t_max']),
        asDouble(j['t_min']),
        asDouble(j['rain_mm']),
        asDouble(j['rain_chance']),
        asDouble(j['gust_kmh']),
        asStringList(j['warnings']),
      );
}

class WeatherOutlook {
  const WeatherOutlook({required this.temperature, required this.humidity, required this.windKmh, required this.code, required this.days});

  final double temperature, humidity, windKmh;
  final int code;
  final List<WeatherDay> days;

  factory WeatherOutlook.fromJson(Map<String, dynamic> j) {
    final now = asMap(j['now']);
    return WeatherOutlook(
      temperature: asDouble(now['temperature']),
      humidity: asDouble(now['humidity']),
      windKmh: asDouble(now['wind_kmh']),
      code: asInt(now['code']),
      days: mapList(j['days'], WeatherDay.fromJson),
    );
  }

  /// Each kind of warning once, with the index of the first day it happens.
  Map<String, int> get coming {
    final out = <String, int>{};
    for (var i = 0; i < days.length; i++) {
      for (final w in days[i].warnings) {
        out.putIfAbsent(w, () => i);
      }
    }
    return out;
  }
}

class SatellitePoint {
  const SatellitePoint(this.date, this.state, this.ndvi, this.ndwi, this.image, this.ndviImage);

  final String date, state, image, ndviImage;
  final double ndvi, ndwi;

  factory SatellitePoint.fromJson(Map<String, dynamic> j) => SatellitePoint(
        asString(j['date']),
        asString(j['state']),
        asDouble(j['ndvi']),
        asDouble(j['ndwi']),
        asString(j['image']),
        asString(j['ndvi_image']),
      );
}

class SatelliteObservation {
  const SatelliteObservation({
    required this.status,
    required this.sideM,
    required this.contextM,
    required this.behind,
    required this.inspect,
    required this.risks,
    required this.points,
    required this.periods,
  });

  final String status;
  final double sideM, contextM;
  final bool? behind, inspect;
  final List<String> risks;
  final List<SatellitePoint> points;
  final List<({String state, String from, String to})> periods;

  factory SatelliteObservation.fromJson(Map<String, dynamic> j) => SatelliteObservation(
        status: asString(j['status']),
        sideM: asDouble(j['side_m']),
        contextM: asDouble(j['context_m'], 1),
        behind: j['behind'] as bool?,
        inspect: j['inspect'] as bool?,
        risks: asStringList(j['risks']),
        points: mapList(j['points'], SatellitePoint.fromJson),
        periods: [
          for (final p in (j['periods'] as List? ?? const []))
            (state: asString(asMap(p)['state']), from: asString(asMap(p)['from']), to: asString(asMap(p)['to'])),
        ],
      );
}

class DiseaseReport {
  const DiseaseReport({
    required this.id,
    required this.disease,
    required this.confidence,
    required this.seen,
    required this.change,
    required this.action,
    required this.followUpOn,
    required this.createdAt,
    required this.spots,
    required this.sign,
    required this.spread,
    required this.adviceBn,
    required this.adviceEn,
    this.parentId,
    this.image,
  });

  final String id, disease, confidence, seen, action, createdAt;
  final String? change, followUpOn, sign, spread, parentId;

  /// A data URL of the leaf photo, when one was sent.
  final String? image;
  final List<String>? spots;
  final List<String> adviceBn, adviceEn;

  factory DiseaseReport.fromJson(Map<String, dynamic> j) {
    final advice = asMap(j['advice']);
    return DiseaseReport(
      id: asString(j['id']),
      disease: asString(j['disease'], 'unsure'),
      confidence: asString(j['confidence'], 'low'),
      seen: asString(j['seen']),
      change: asStringOrNull(j['change']),
      action: asString(j['action'], 'none'),
      followUpOn: asStringOrNull(j['follow_up_on']),
      createdAt: asString(j['created_at']),
      spots: j['spots'] is List ? asStringList(j['spots']) : null,
      sign: asStringOrNull(j['sign']),
      spread: asStringOrNull(j['spread']),
      adviceBn: asStringList(advice['bn']),
      adviceEn: asStringList(advice['en']),
      parentId: asStringOrNull(j['parent_id']),
      image: asStringOrNull(j['image']),
    );
  }
}

class DiseaseFollowUp {
  const DiseaseFollowUp(this.reportId, this.landId, this.landName, this.disease, this.followUpOn);

  final String reportId, landId, landName, disease, followUpOn;

  factory DiseaseFollowUp.fromJson(Map<String, dynamic> j) => DiseaseFollowUp(
        asString(j['report_id']),
        asString(j['land_id']),
        asString(j['land_name']),
        asString(j['disease']),
        asString(j['follow_up_on']),
      );
}

const farmCategories = ['seed', 'fertilizer', 'pesticide', 'irrigation', 'labor', 'land_prep', 'transport', 'other'];

class FarmRow {
  const FarmRow({required this.kind, this.category, required this.item, this.entryDate, this.qtyKg, this.amountBdt, this.uncertain = false});

  final String kind; // expense | income | harvest
  final String? category;
  final String item;
  final String? entryDate;
  final double? qtyKg, amountBdt;
  final bool uncertain;

  factory FarmRow.fromJson(Map<String, dynamic> j) => FarmRow(
        kind: asString(j['kind'], 'expense'),
        category: asStringOrNull(j['category']),
        item: asString(j['item']),
        entryDate: asStringOrNull(j['entry_date']),
        qtyKg: asDoubleOrNull(j['qty_kg']),
        amountBdt: asDoubleOrNull(j['amount_bdt']),
        uncertain: j['uncertain'] == true,
      );

  Map<String, Object?> toJson() => {
        'kind': kind,
        'category': kind == 'expense' ? (category ?? 'other') : null,
        'item': item,
        'entry_date': entryDate,
        'qty_kg': qtyKg,
        'amount_bdt': amountBdt,
      };
}

class FarmEntry {
  const FarmEntry(this.id, this.season, this.year, this.source, this.row);

  final String id;
  final Season season;
  final int year;
  final String source;
  final FarmRow row;

  factory FarmEntry.fromJson(Map<String, dynamic> j) =>
      FarmEntry(asString(j['id']), Season.tryParse(j['season']) ?? Season.boro, asInt(j['year']), asString(j['source']), FarmRow.fromJson(j));
}

class FarmSeason {
  const FarmSeason(this.season, this.year, this.cost, this.byCategory, this.harvestKg, this.revenue, this.profit);

  final Season season;
  final int year;
  final double? cost, harvestKg, revenue, profit;
  final Map<String, double> byCategory;

  String get label => '${season.wire} $year';

  factory FarmSeason.fromJson(Map<String, dynamic> j) => FarmSeason(
        Season.tryParse(j['season']) ?? Season.boro,
        asInt(j['year']),
        asDoubleOrNull(j['cost']),
        {for (final e in asMap(j['by_category']).entries) e.key: asDouble(e.value)},
        asDoubleOrNull(j['harvest_kg']),
        asDoubleOrNull(j['revenue']),
        asDoubleOrNull(j['profit']),
      );
}

typedef ShapEffect = ({String factor, double pct});

List<ShapEffect> _effects(Object? v) => [
      for (final e in (v as List? ?? const [])) (factor: asString(asMap(e)['factor']), pct: asDouble(asMap(e)['pct'])),
    ];

class FarmForecast {
  const FarmForecast(this.low, this.expected, this.high, this.confidence, this.synthetic, this.start, this.startIsOwn, this.effects);

  final double low, expected, high, start;
  final String confidence;
  final bool synthetic, startIsOwn;
  final List<ShapEffect> effects;

  factory FarmForecast.fromJson(Map<String, dynamic> j) {
    final total = asMap(j['total']);
    final why = asMap(j['why']);
    return FarmForecast(
      asDouble(total['low']),
      asDouble(total['expected']),
      asDouble(total['high']),
      asString(j['confidence'], 'low'),
      j['synthetic'] == true,
      asDouble(why['start']),
      why['start_is_own'] == true,
      _effects(why['effects']),
    );
  }
}

class RicePrices {
  const RicePrices(this.until, this.history);

  final String until;
  final List<({String month, double price})> history;

  factory RicePrices.fromJson(Map<String, dynamic> j) => RicePrices(asString(j['until']), [
        for (final h in (j['history'] as List? ?? const [])) (month: asString(asMap(h)['month']), price: asDouble(asMap(h)['taka_per_kg'])),
      ]);
}

class SellAdvice {
  const SellAdvice(this.verdict, this.months, this.needed, this.later, this.costPerMaund, this.marginNow, this.why);

  final String verdict; // sell | keep | unsure | no_model
  final int months;
  final double needed;
  final ({double low, double expected, double high})? later;
  final double? costPerMaund, marginNow;
  final List<ShapEffect>? why;

  factory SellAdvice.fromJson(Map<String, dynamic> j) {
    final later = j['later'] is Map ? asMap(j['later']) : null;
    return SellAdvice(
      asString(j['verdict'], 'unsure'),
      asInt(j['months']),
      asDouble(j['needed']),
      later == null ? null : (low: asDouble(later['low']), expected: asDouble(later['expected']), high: asDouble(later['high'])),
      asDoubleOrNull(j['cost_per_maund']),
      asDoubleOrNull(j['margin_now']),
      j['why'] is List ? _effects(j['why']) : null,
    );
  }
}
