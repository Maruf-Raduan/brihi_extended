import 'package:brihi/core/utils/json_utils.dart';
import 'package:brihi/data/models/enums.dart';

class NutrientDose {
  const NutrientDose({
    required this.nutrient,
    this.soilClass,
    this.minKgHa,
    this.maxKgHa,
    this.product,
    this.productMinKgHa,
    this.productMaxKgHa,
    this.forLandNutrientKgMin,
    this.forLandNutrientKgMax,
    this.forLandProductKgMin,
    this.forLandProductKgMax,
    this.appliedKgHa,
    this.enoughApplied = false,
    this.forLandStillNeededProductKgMin,
    this.forLandStillNeededProductKgMax,
  });

  factory NutrientDose.fromJson(Map<String, dynamic> json) => NutrientDose(
        nutrient: asString(json['nutrient']),
        soilClass: asStringOrNull(json['soil_class']),
        minKgHa: asDoubleOrNull(json['min_kg_ha']),
        maxKgHa: asDoubleOrNull(json['max_kg_ha']),
        product: asStringOrNull(json['product']),
        productMinKgHa: asDoubleOrNull(json['product_min_kg_ha']),
        productMaxKgHa: asDoubleOrNull(json['product_max_kg_ha']),
        forLandNutrientKgMin: asDoubleOrNull(json['for_land_nutrient_kg_min']),
        forLandNutrientKgMax: asDoubleOrNull(json['for_land_nutrient_kg_max']),
        forLandProductKgMin: asDoubleOrNull(json['for_land_product_kg_min']),
        forLandProductKgMax: asDoubleOrNull(json['for_land_product_kg_max']),
        appliedKgHa: asDoubleOrNull(json['applied_kg_ha']),
        enoughApplied: json['enough_applied'] == true,
        forLandStillNeededProductKgMin: asDoubleOrNull(json['for_land_still_needed_product_kg_min']),
        forLandStillNeededProductKgMax: asDoubleOrNull(json['for_land_still_needed_product_kg_max']),
      );

  final String nutrient;
  final String? soilClass;
  final double? minKgHa;
  final double? maxKgHa;
  final String? product;
  final double? productMinKgHa;
  final double? productMaxKgHa;
  final double? forLandNutrientKgMin;
  final double? forLandNutrientKgMax;
  final double? forLandProductKgMin;
  final double? forLandProductKgMax;

  /// Nutrient already logged for this crop (kg/ha); null when the logs do not record this nutrient.
  final double? appliedKgHa;

  /// The logged amount reaches the guide's season dose: apply no more.
  final bool enoughApplied;

  /// What is left of the season dose, as product kg for this land.
  final double? forLandStillNeededProductKgMin;
  final double? forLandStillNeededProductKgMax;

  /// Something was applied, so the remaining amount is worth showing.
  bool get hasApplied => (appliedKgHa ?? 0) > 0;

  /// The book prints no dose: no response to fertilizer is expected.
  bool get hasNoDose => minKgHa == null && maxKgHa == null;
}

class FertilizerOption {
  const FertilizerOption({
    required this.doses,
    required this.pages,
    required this.warnings,
    this.patterns = const [],
    this.yieldGoalTHa,
    this.organicTHaAsPrinted,
  });

  factory FertilizerOption.fromJson(Map<String, dynamic> json) => FertilizerOption(
        doses: mapList(json['doses'], NutrientDose.fromJson),
        pages: asStringList(json['pages']),
        warnings: asStringList(json['warnings']).toSet().toList(),
        patterns: asStringList(json['patterns']),
        yieldGoalTHa: asDoubleOrNull(json['yield_goal_t_ha']),
        organicTHaAsPrinted: asStringOrNull(json['organic_t_ha_as_printed']),
      );

  final List<NutrientDose> doses;
  final List<String> pages;
  final List<String> warnings;

  /// FRG-2024 Chapter 8 cropping patterns that print this same dose (zone-pattern advice only).
  final List<String> patterns;
  final double? yieldGoalTHa;
  final String? organicTHaAsPrinted;
}

class FertilizerAdvice {
  const FertilizerAdvice({
    required this.season,
    required this.method,
    required this.appliedSoFarKgHa,
    required this.options,
    required this.engineVersion,
    required this.source,
    this.aezNo,
  });

  factory FertilizerAdvice.fromJson(Map<String, dynamic> json) => FertilizerAdvice(
        season: Season.tryParse(json['season']) ?? Season.boro,
        method: asString(json['method']),
        appliedSoFarKgHa: {
          for (final e in asMap(json['applied_so_far_kg_ha']).entries) e.key: asDouble(e.value),
        },
        options: mapList(json['options'], FertilizerOption.fromJson),
        engineVersion: asString(json['engine_version']),
        source: asString(json['source']),
        aezNo: asIntOrNull(json['aez_no']),
      );

  final Season season;

  /// `soil_test` or `zone_pattern`.
  final String method;
  final Map<String, double> appliedSoFarKgHa;
  final List<FertilizerOption> options;
  final String engineVersion;
  final String source;
  final int? aezNo;

  bool get fromSoilTest => method == 'soil_test';
}

class FertilizerLog {
  const FertilizerLog({
    required this.id,
    required this.appliedOn,
    required this.materialName,
    required this.amountKg,
    required this.nutrientsKg,
    this.purpose,
    this.nutrientBasis,
  });

  factory FertilizerLog.fromJson(Map<String, dynamic> json) => FertilizerLog(
        id: asString(json['id']),
        appliedOn: asString(json['applied_on']),
        materialName: asString(json['material_name']),
        amountKg: asDouble(json['amount_kg']),
        purpose: asStringOrNull(json['purpose']),
        nutrientBasis: asStringOrNull(json['nutrient_basis']),
        nutrientsKg: {
          'N': asDouble(json['n_kg']),
          'P': asDouble(json['p_kg']),
          'K': asDouble(json['k_kg']),
          'S': asDouble(json['s_kg']),
          'Zn': asDouble(json['zn_kg']),
        },
      );

  final String id;
  final String appliedOn;
  final String materialName;
  final double amountKg;
  final String? purpose;
  final String? nutrientBasis;

  /// Nutrient kg by symbol (N, P, K, S, Zn); 0 when not applied.
  final Map<String, double> nutrientsKg;
}

class FertilizerLogInput {
  const FertilizerLogInput({
    required this.appliedOn,
    required this.organic,
    required this.materialName,
    required this.amountKg,
    this.purpose,
    this.nutrientsKg = const {},
  });

  final String appliedOn;
  final bool organic;
  final String materialName;
  final double amountKg;
  final String? purpose;

  /// Only for manure / mixed products; listed chemicals are calculated by the server.
  final Map<String, double?> nutrientsKg;

  Map<String, Object?> toJson() => {
        'applied_on': appliedOn,
        'material_kind': organic ? 'organic' : 'chemical',
        'material_name': materialName,
        'amount_kg': amountKg,
        'purpose': purpose,
        'n_kg': nutrientsKg['N'],
        'p_kg': nutrientsKg['P'],
        'k_kg': nutrientsKg['K'],
        's_kg': nutrientsKg['S'],
        'zn_kg': nutrientsKg['Zn'],
      };
}

/// The soil-test values a farmer can enter; absent keys are not sent.
typedef SoilTest = Map<String, double>;
