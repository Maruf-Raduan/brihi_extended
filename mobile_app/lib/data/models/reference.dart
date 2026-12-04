import 'package:brihi/core/utils/json_utils.dart';
import 'package:brihi/data/models/enums.dart';

class SoilType {
  const SoilType({
    required this.id,
    required this.displayName,
    required this.drainablePorosity,
    this.percolationMin,
    this.percolationTypical,
    this.percolationMax,
    this.percolationStatus,
  });

  factory SoilType.fromJson(Map<String, dynamic> json) => SoilType(
        id: asString(json['soil_type_id']),
        displayName: asString(json['display_name']),
        drainablePorosity: asDouble(json['drainable_porosity']),
        percolationMin: asDoubleOrNull(json['percolation_min_mm_day']),
        percolationTypical: asDoubleOrNull(json['percolation_typical_mm_day']),
        percolationMax: asDoubleOrNull(json['percolation_max_mm_day']),
        percolationStatus: asStringOrNull(json['percolation_status']),
      );

  final String id;
  final String displayName;
  final double drainablePorosity;
  final double? percolationMin;
  final double? percolationTypical;
  final double? percolationMax;
  final String? percolationStatus;
}

class PercolationEvidence {
  const PercolationEvidence({
    required this.id,
    required this.soilTypeId,
    this.low,
    this.typical,
    this.high,
    this.method,
    this.location,
    this.inBangladesh,
    this.citation,
    this.url,
    this.status,
    this.note,
  });

  factory PercolationEvidence.fromJson(Map<String, dynamic> json) => PercolationEvidence(
        id: asString(json['evidence_id']),
        soilTypeId: asString(json['soil_type_id']),
        low: asDoubleOrNull(json['low_mm_day']),
        typical: asDoubleOrNull(json['typical_mm_day']),
        high: asDoubleOrNull(json['high_mm_day']),
        method: asStringOrNull(json['method']),
        location: asStringOrNull(json['location']),
        inBangladesh: json['in_bangladesh'] as bool?,
        citation: asStringOrNull(json['citation']),
        url: asStringOrNull(json['url']),
        status: asStringOrNull(json['status']),
        note: asStringOrNull(json['note']),
      );

  final String id;
  final String soilTypeId;
  final double? low;
  final double? typical;
  final double? high;
  final String? method;
  final String? location;
  final bool? inBangladesh;
  final String? citation;
  final String? url;
  final String? status;
  final String? note;
}

class VarietyRow {
  const VarietyRow({required this.id, required this.name, this.nameBn, this.season, this.maturityDays});

  factory VarietyRow.fromJson(Map<String, dynamic> json) => VarietyRow(
        id: asString(json['variety_id']),
        name: asString(json['variety_name']),
        nameBn: asStringOrNull(json['variety_name_bn']),
        season: Season.tryParse(json['season']),
        maturityDays: asIntOrNull(json['maturity_days']),
      );

  final String id;
  final String name;
  final String? nameBn;
  final Season? season;
  final int? maturityDays;

  String label({required bool bangla}) => bangla && nameBn != null && nameBn!.isNotEmpty ? nameBn! : name;
}
