import 'package:brihi/core/utils/json_utils.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/data/models/enums.dart';

class Land {
  const Land({
    required this.id,
    required this.name,
    required this.latitude,
    required this.longitude,
    required this.areaDecimal,
    this.landType,
    this.soilTypeId,
    this.percolationMmDay,
    this.bundHeightMm,
    this.elevationM,
    this.aezNo,
    this.aezStatus,
  });

  factory Land.fromJson(Map<String, dynamic> json) => Land(
        id: asString(json['id']),
        name: asString(json['name']),
        latitude: asDouble(json['latitude']),
        longitude: asDouble(json['longitude']),
        areaDecimal: asDouble(json['area_decimal']),
        landType: LandType.tryParse(json['land_type']),
        soilTypeId: asStringOrNull(json['soil_type_id']),
        percolationMmDay: asDoubleOrNull(json['percolation_mm_day']),
        bundHeightMm: asDoubleOrNull(json['bund_height_mm']),
        elevationM: asDoubleOrNull(json['elevation_m']),
        aezNo: asIntOrNull(json['aez_no']),
        aezStatus: asStringOrNull(json['aez_status']),
      );

  final String id;
  final String name;
  final double latitude;
  final double longitude;
  final double areaDecimal;
  final LandType? landType;
  final String? soilTypeId;
  final double? percolationMmDay;
  final double? bundHeightMm;
  final double? elevationM;
  final int? aezNo;
  final String? aezStatus;

  /// Irrigation advice needs the soil type and the bund height.
  bool get readyForIrrigation => soilTypeId != null && bundHeightMm != null;
}

class LandInput {
  const LandInput({
    required this.name,
    required this.latitude,
    required this.longitude,
    required this.areaDecimal,
    this.landType,
    this.soilTypeId,
    this.percolationMmDay,
    this.bundHeightMm,
    this.elevationM,
  });

  final String name;
  final double latitude;
  final double longitude;
  final double areaDecimal;
  final LandType? landType;
  final String? soilTypeId;
  final double? percolationMmDay;
  final double? bundHeightMm;
  final double? elevationM;

  Map<String, Object?> toJson() => {
        'name': name,
        'latitude': latitude,
        'longitude': longitude,
        'area_decimal': areaDecimal,
        'land_type': landType?.wire,
        'soil_type_id': soilTypeId,
        'percolation_mm_day': percolationMmDay,
        'bund_height_mm': bundHeightMm,
        'elevation_m': elevationM,
      };
}

class AezLookup {
  const AezLookup({
    required this.status,
    this.aezNo,
    this.aezName,
    this.message,
    this.neighbor,
    this.nearestAez,
    this.nearestAezName,
    this.nearestAezKm,
  });

  factory AezLookup.fromJson(Map<String, dynamic> json) => AezLookup(
        status: asString(json['status']),
        aezNo: asIntOrNull(json['aez_no']),
        aezName: asStringOrNull(json['aez_name']),
        message: asStringOrNull(json['message']),
        neighbor: asStringOrNull(json['neighbor']),
        nearestAez: asIntOrNull(json['nearest_aez']),
        nearestAezName: asStringOrNull(json['nearest_aez_name']),
        nearestAezKm: asDoubleOrNull(json['nearest_aez_km']),
      );

  final String status;
  final int? aezNo;
  final String? aezName;
  final String? message;
  final String? neighbor;
  final int? nearestAez;
  final String? nearestAezName;
  final double? nearestAezKm;
}

/// A land together with its active crop (one extra request per land; farmers have a handful).
class LandWithCrop {
  const LandWithCrop({required this.land, this.active});

  final Land land;
  final CropCycle? active;
}
