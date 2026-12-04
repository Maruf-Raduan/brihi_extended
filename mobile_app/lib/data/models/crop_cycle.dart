import 'package:brihi/core/utils/json_utils.dart';
import 'package:brihi/data/models/enums.dart';

enum CycleStatus {
  planned,
  active,
  harvested,
  abandoned;

  String get labelKey => 'crops.status.$name';

  static CycleStatus parse(Object? v) => values.firstWhere((s) => s.name == v, orElse: () => CycleStatus.planned);
}

class CropCycle {
  const CropCycle({
    required this.id,
    required this.season,
    required this.establishment,
    required this.status,
    this.varietyId,
    this.sowingDate,
    this.transplantingDate,
    this.harvestedOn,
    this.yieldGoalTHa,
  });

  factory CropCycle.fromJson(Map<String, dynamic> json) => CropCycle(
        id: asString(json['id']),
        season: Season.tryParse(json['season']) ?? Season.boro,
        establishment: Establishment.parse(json['establishment']),
        status: CycleStatus.parse(json['status']),
        varietyId: asStringOrNull(json['variety_id']),
        sowingDate: asStringOrNull(json['sowing_date']),
        transplantingDate: asStringOrNull(json['transplanting_date']),
        harvestedOn: asStringOrNull(json['harvested_on']),
        yieldGoalTHa: asDoubleOrNull(json['yield_goal_t_ha']),
      );

  final String id;
  final Season season;
  final Establishment establishment;
  final CycleStatus status;
  final String? varietyId;
  final String? sowingDate;
  final String? transplantingDate;
  final String? harvestedOn;
  final double? yieldGoalTHa;

  bool get isActive => status == CycleStatus.active;
}

class CycleInput {
  const CycleInput({
    required this.season,
    required this.establishment,
    required this.status,
    this.varietyId,
    this.sowingDate,
    this.transplantingDate,
    this.yieldGoalTHa,
  });

  final Season season;
  final Establishment establishment;
  final CycleStatus status;
  final String? varietyId;
  final String? sowingDate;
  final String? transplantingDate;
  final double? yieldGoalTHa;

  Map<String, Object?> toJson() => {
        'season': season.wire,
        'establishment': establishment.wire,
        'status': status.name,
        'variety_id': varietyId,
        'sowing_date': sowingDate,
        'transplanting_date': transplantingDate,
        'yield_goal_t_ha': yieldGoalTHa,
      };
}
