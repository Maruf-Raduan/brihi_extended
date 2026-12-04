import 'package:brihi/core/utils/json_utils.dart';
import 'package:brihi/data/models/enums.dart';

class ReplayDay {
  const ReplayDay({required this.date, required this.storeMm, required this.irrigationMm});

  factory ReplayDay.fromJson(Map<String, dynamic> json) => ReplayDay(
        date: asString(json['date']),
        storeMm: asDouble(json['s_end']),
        irrigationMm: asDouble(json['irrigation_mm']),
      );

  final String date;

  /// Water store at the end of the day (`s_end`).
  final double storeMm;
  final double irrigationMm;
}

class IrrigationAdvice {
  const IrrigationAdvice({
    required this.date,
    required this.stage,
    required this.dayOfStageClock,
    required this.et0Mm,
    required this.kc,
    required this.etcMm,
    required this.percolationMm,
    required this.percolationBasis,
    required this.soilStatus,
    required this.soilNote,
    required this.rainMm,
    required this.effectiveRainMm,
    required this.storeProvisionalMm,
    required this.storeTriggerMm,
    required this.irrigate,
    required this.irrigationMm,
    required this.expectedTubeLevelAfterMm,
    required this.protocolId,
    required this.protocolVerified,
    required this.protocolSource,
    required this.replayedDays,
    required this.warnings,
    required this.assumptions,
    required this.engineVersion,
  });

  factory IrrigationAdvice.fromJson(Map<String, dynamic> json) {
    final percolation = asMap(json['percolation']);
    final protocol = asMap(json['protocol']);
    return IrrigationAdvice(
      date: asString(json['date']),
      stage: asString(json['stage']),
      dayOfStageClock: asInt(json['day_of_stage_clock']),
      et0Mm: asDouble(json['et0_mm']),
      kc: asDouble(json['kc']),
      etcMm: asDouble(json['etc_mm']),
      percolationMm: asDoubleOrNull(json['percolation_mm']),
      percolationBasis: asString(percolation['basis'], 'none'),
      soilStatus: asStringOrNull(percolation['soil_status']),
      soilNote: asStringOrNull(percolation['soil_note']),
      rainMm: asDouble(json['rain_mm']),
      effectiveRainMm: asDouble(json['effective_rain_mm']),
      storeProvisionalMm: asDouble(json['s_provisional_mm']),
      storeTriggerMm: asDouble(json['s_trigger_mm']),
      irrigate: json['irrigate'] == true,
      irrigationMm: asDouble(json['irrigation_mm']),
      expectedTubeLevelAfterMm: asDouble(json['expected_tube_level_after_mm']),
      protocolId: asString(protocol['id']),
      protocolVerified: protocol['verified'] == true,
      protocolSource: asString(protocol['source']),
      replayedDays: mapList(json['replayed_days'], ReplayDay.fromJson),
      warnings: asStringList(json['warnings']),
      assumptions: asStringList(json['assumptions']),
      engineVersion: asString(json['engine_version']),
    );
  }

  final String date;
  final String stage;
  final int dayOfStageClock;
  final double et0Mm;
  final double kc;
  final double etcMm;
  final double? percolationMm;
  final String percolationBasis;
  final String? soilStatus;
  final String? soilNote;
  final double rainMm;
  final double effectiveRainMm;
  final double storeProvisionalMm;
  final double storeTriggerMm;
  final bool irrigate;
  final double irrigationMm;
  final double expectedTubeLevelAfterMm;
  final String protocolId;
  final bool protocolVerified;
  final String protocolSource;
  final List<ReplayDay> replayedDays;
  final List<String> warnings;
  final List<String> assumptions;
  final String engineVersion;
}

class IrrigationLog {
  const IrrigationLog({
    required this.id,
    required this.irrigatedOn,
    required this.amountMm,
    required this.method,
    required this.followedAdvice,
    this.tubeLevelBeforeMm,
  });

  factory IrrigationLog.fromJson(Map<String, dynamic> json) => IrrigationLog(
        id: asString(json['id']),
        irrigatedOn: asString(json['irrigated_on']),
        amountMm: asDouble(json['amount_mm']),
        method: IrrigationMethod.parse(json['method']),
        followedAdvice: json['source'] == 'advice_followed',
        tubeLevelBeforeMm: asDoubleOrNull(json['tube_level_before_mm']),
      );

  final String id;
  final String irrigatedOn;
  final double amountMm;
  final IrrigationMethod method;
  final bool followedAdvice;
  final double? tubeLevelBeforeMm;
}

class WaterObservationResult {
  const WaterObservationResult({required this.storeMm});

  factory WaterObservationResult.fromJson(Map<String, dynamic> json) =>
      WaterObservationResult(storeMm: asDouble(json['s_mm']));

  final double storeMm;
}
