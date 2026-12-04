import 'package:brihi/core/utils/json_utils.dart';
import 'package:brihi/data/models/enums.dart';

class VarietyCandidate {
  const VarietyCandidate({
    required this.id,
    required this.name,
    required this.windowStatus,
    required this.reasons,
    this.nameBn,
    this.yieldTHa,
    this.maturityDays,
    this.seedlingAge,
    this.transplantingWindow,
    this.sourceUrl,
  });

  factory VarietyCandidate.fromJson(Map<String, dynamic> json) => VarietyCandidate(
        id: asString(json['variety_id']),
        name: asString(json['name']),
        nameBn: asStringOrNull(json['name_bn']),
        windowStatus: asString(json['window_status']),
        reasons: asStringList(json['reasons']),
        yieldTHa: asDoubleOrNull(json['yield_t_ha']),
        maturityDays: asIntOrNull(json['maturity_days']),
        seedlingAge: asStringOrNull(json['seedling_age']),
        transplantingWindow: asStringOrNull(json['transplanting_window']),
        sourceUrl: asStringOrNull(json['source_url']),
      );

  final String id;
  final String name;
  final String? nameBn;
  final String windowStatus;
  final List<String> reasons;
  final double? yieldTHa;
  final int? maturityDays;
  final String? seedlingAge;
  final String? transplantingWindow;
  final String? sourceUrl;
}

class VarietyAdvice {
  const VarietyAdvice({
    required this.candidates,
    required this.recommended,
    required this.excludedCounts,
    required this.notes,
    required this.landType,
  });

  factory VarietyAdvice.fromJson(Map<String, dynamic> json) => VarietyAdvice(
        candidates: asInt(json['candidates']),
        recommended: mapList(json['recommended'], VarietyCandidate.fromJson),
        excludedCounts: {
          for (final e in asMap(json['excluded_counts']).entries) e.key: asInt(e.value),
        },
        notes: asStringList(json['notes']),
        landType: LandType.tryParse(json['land_type']),
      );

  final int candidates;
  final List<VarietyCandidate> recommended;
  final Map<String, int> excludedCounts;
  final List<String> notes;
  final LandType? landType;
}
