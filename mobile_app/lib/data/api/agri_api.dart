import 'dart:typed_data';

import 'package:brihi/core/network/api_client.dart';
import 'package:brihi/core/utils/json_utils.dart';
import 'package:brihi/data/models/advice_record.dart';
import 'package:brihi/data/models/chat.dart';
import 'package:brihi/data/models/crop_calendar.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/data/models/enums.dart';
import 'package:brihi/data/models/fertilizer.dart';
import 'package:brihi/data/models/field.dart';
import 'package:brihi/data/models/irrigation.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/data/models/reference.dart';
import 'package:brihi/data/models/user.dart';
import 'package:brihi/data/models/variety.dart';

/// One method per backend endpoint; nothing else talks to the network.
class AgriApi {
  AgriApi(this._client);

  final ApiClient _client;

  Future<Map<String, dynamic>> _public(String method, String path, {Object? body, Map<String, Object?>? query}) async =>
      asMap(await _client.publicCall(method, path, body: body, query: query));

  Future<Map<String, dynamic>> _private(String method, String path, {Object? body, Map<String, Object?>? query}) async =>
      asMap(await _client.privateCall(method, path, body: body, query: query));

  Future<List<T>> _publicList<T>(String path, T Function(Map<String, dynamic>) fromJson, {Map<String, Object?>? query}) async =>
      mapList(await _client.publicCall('GET', path, query: query), fromJson);

  Future<List<T>> _privateList<T>(String path, T Function(Map<String, dynamic>) fromJson, {Map<String, Object?>? query}) async =>
      mapList(await _client.privateCall('GET', path, query: query), fromJson);

  static String _id(String id) => Uri.encodeComponent(id);

  // ---- auth ---------------------------------------------------------------------------------------------
  Future<AuthResult> register({
    required String phone,
    required String fullName,
    required String password,
    required String language,
  }) async =>
      AuthResult.fromJson(await _public('POST', '/auth/register', body: {
        'phone': phone,
        'full_name': fullName,
        'password': password,
        'language': language,
      }));

  Future<AuthResult> login({required String phone, required String password}) async =>
      AuthResult.fromJson(await _public('POST', '/auth/login', body: {'phone': phone, 'password': password}));

  Future<User> me() async => User.fromJson(await _private('GET', '/auth/me'));

  Future<Health> health() async => Health.fromJson(await _public('GET', '/health'));

  // ---- reference ----------------------------------------------------------------------------------------
  Future<AezLookup> lookupAez(double lat, double lon) async =>
      AezLookup.fromJson(await _public('GET', '/reference/aez', query: {'lat': lat, 'lon': lon}));

  Future<List<VarietyRow>> listVarieties([Season? season]) =>
      _publicList('/reference/varieties', VarietyRow.fromJson, query: {'season': season?.wire});

  Future<List<SoilType>> listSoilTypes() => _publicList('/reference/soil-types', SoilType.fromJson);

  Future<List<PercolationEvidence>> listPercolationEvidence() =>
      _publicList('/reference/percolation-evidence', PercolationEvidence.fromJson);

  // ---- lands --------------------------------------------------------------------------------------------
  Future<List<Land>> listLands() => _privateList('/lands', Land.fromJson);

  Future<Land> getLand(String id) async => Land.fromJson(await _private('GET', '/lands/${_id(id)}'));

  Future<Land> createLand(LandInput input) async =>
      Land.fromJson(await _private('POST', '/lands', body: input.toJson()));

  Future<Land> updateLand(String id, LandInput input) async =>
      Land.fromJson(await _private('PATCH', '/lands/${_id(id)}', body: input.toJson()));

  Future<void> deleteLand(String id) async {
    await _client.privateCall('DELETE', '/lands/${_id(id)}');
  }

  Future<CropCalendar> cropCalendar(String landId) async =>
      CropCalendar.fromJson(await _private('GET', '/lands/${_id(landId)}/calendar'));

  // ---- crop cycles --------------------------------------------------------------------------------------
  Future<List<CropCycle>> listCycles(String landId) => _privateList('/lands/${_id(landId)}/cycles', CropCycle.fromJson);

  Future<CropCycle> createCycle(String landId, CycleInput input) async =>
      CropCycle.fromJson(await _private('POST', '/lands/${_id(landId)}/cycles', body: input.toJson()));

  Future<CropCycle> harvestCycle(String landId, String cycleId, String harvestedOn) async => CropCycle.fromJson(
        await _private('POST', '/lands/${_id(landId)}/cycles/${_id(cycleId)}/harvest', body: {'harvested_on': harvestedOn}),
      );

  // ---- irrigation history -------------------------------------------------------------------------------
  Future<List<IrrigationLog>> listIrrigationLogs(String landId) =>
      _privateList('/lands/${_id(landId)}/irrigation-logs', IrrigationLog.fromJson);

  Future<void> addIrrigationLog(
    String landId, {
    required String irrigatedOn,
    required double amountMm,
    required IrrigationMethod method,
    double? tubeLevelBeforeMm,
    bool followedAdvice = false,
  }) async {
    await _client.privateCall('POST', '/lands/${_id(landId)}/irrigation-logs', body: {
      'irrigated_on': irrigatedOn,
      'amount_mm': amountMm,
      'method': method.wire,
      'tube_level_before_mm': tubeLevelBeforeMm,
      'source': followedAdvice ? 'advice_followed' : 'farmer',
    });
  }

  Future<void> deleteIrrigationLog(String landId, String logId) async {
    await _client.privateCall('DELETE', '/lands/${_id(landId)}/irrigation-logs/${_id(logId)}');
  }

  Future<WaterObservationResult> addWaterObservation(String landId, {required String observedOn, required double zObsMm}) async =>
      WaterObservationResult.fromJson(await _private(
        'POST',
        '/lands/${_id(landId)}/water-observations',
        body: {'observed_on': observedOn, 'z_obs_mm': zObsMm},
      ));

  // ---- fertilizer history -------------------------------------------------------------------------------
  Future<List<FertilizerLog>> listFertilizerLogs(String landId) =>
      _privateList('/lands/${_id(landId)}/fertilizer-logs', FertilizerLog.fromJson);

  Future<FertilizerLog> addFertilizerLog(String landId, FertilizerLogInput input) async =>
      FertilizerLog.fromJson(await _private('POST', '/lands/${_id(landId)}/fertilizer-logs', body: input.toJson()));

  Future<void> deleteFertilizerLog(String landId, String logId) async {
    await _client.privateCall('DELETE', '/lands/${_id(landId)}/fertilizer-logs/${_id(logId)}');
  }

  // ---- advice -------------------------------------------------------------------------------------------
  Future<IrrigationAdvice> irrigationAdvice(
    String landId, {
    required String on,
    required bool flowering,
    required PercolationScenario scenario,
  }) async =>
      IrrigationAdvice.fromJson(await _private('POST', '/lands/${_id(landId)}/advice/irrigation', body: {
        'on': on,
        'flowering': flowering,
        'percolation_scenario': scenario.wire,
      }));

  Future<FertilizerAdvice> fertilizerAdvice(
    String landId, {
    required Season season,
    double? yieldGoalTHa,
    SoilTest? soilTest,
    String amanType = 'T.Aman',
  }) async =>
      FertilizerAdvice.fromJson(await _private('POST', '/lands/${_id(landId)}/advice/fertilizer', body: {
        'season': season.wire,
        'yield_goal_t_ha': yieldGoalTHa,
        'soil_test': soilTest,
        'aman_type': amanType,
      }));

  Future<VarietyAdvice> varietyAdvice(
    String landId, {
    required Season season,
    required String on,
    required List<StressNeed> needs,
    int? maxDurationDays,
    int limit = 5,
  }) async =>
      VarietyAdvice.fromJson(await _private('POST', '/lands/${_id(landId)}/advice/variety', body: {
        'season': season.wire,
        'on': on,
        'needs': needs.map((n) => n.wire).toList(),
        'max_duration_days': maxDurationDays,
        'limit': limit,
      }));

  Future<List<AdviceRecord>> adviceHistory(String landId, {AdviceKind? kind, int limit = 20}) =>
      _privateList('/lands/${_id(landId)}/advice', AdviceRecord.fromJson, query: {'kind': kind?.name, 'limit': limit});

  // ---- chat ---------------------------------------------------------------------------------------------
  Future<ChatReply> chatSend({required String message, String? sessionId, String? landId}) async =>
      ChatReply.fromJson(await _private('POST', '/chat', body: {
        'message': message,
        'session_id': sessionId,
        'land_id': landId,
      }));

  /// Today's satellite risk flags of a land, or null when there is no recent clear image to judge by.
  Future<List<String>?> satelliteRisks(String landId) async {
    final body = asMap(await _client.privateCall('GET', '/lands/${_id(landId)}/satellite'));
    return body['status'] == 'ok' ? asStringList(body['risks']) : null;
  }

  /// The answer read aloud, as a WAV file.
  Future<Uint8List> chatSpeech(String text) =>
      _client.privateBytes('POST', '/chat/speech', body: {'text': text.length > 4000 ? text.substring(0, 4000) : text});

  Future<List<ChatSession>> listChatSessions() => _privateList('/chat/sessions', ChatSession.fromJson);

  Future<List<ChatMessage>> listChatMessages(String sessionId) =>
      _privateList('/chat/sessions/${_id(sessionId)}/messages', ChatMessage.fromJson);

  // ---- weather, satellite, field check -----------------------------------------------------------------
  Future<WeatherOutlook> landWeather(String landId) async =>
      WeatherOutlook.fromJson(await _private('GET', '/lands/${_id(landId)}/weather'));

  Future<SatelliteObservation> satellite(String landId) async =>
      SatelliteObservation.fromJson(await _private('GET', '/lands/${_id(landId)}/satellite'));

  Future<List<DiseaseReport>> diseaseReports(String landId) =>
      _privateList('/lands/${_id(landId)}/disease', DiseaseReport.fromJson);

  /// [image] is a base64 JPEG, or null when the field looked healthy.
  Future<DiseaseReport> diagnose(String landId, {required List<String> spots, String? sign, String? image, String? parentId}) async =>
      DiseaseReport.fromJson(await _private('POST', '/lands/${_id(landId)}/disease', body: {
        'spots': spots,
        'sign': sign,
        'image': image,
        'parent_id': parentId,
      }));

  Future<List<DiseaseFollowUp>> diseaseFollowUps() => _privateList('/disease/follow-ups', DiseaseFollowUp.fromJson);

  // ---- money records and selling -----------------------------------------------------------------------
  Future<({List<FarmEntry> entries, List<FarmSeason> seasons})> farmRecords(String landId) async {
    final body = await _private('GET', '/lands/${_id(landId)}/farm');
    return (entries: mapList(body['entries'], FarmEntry.fromJson), seasons: mapList(body['seasons'], FarmSeason.fromJson));
  }

  Future<void> addFarmEntries(String landId, {required Season season, required int year, required String source, required List<FarmRow> rows}) =>
      _client.privateCall('POST', '/lands/${_id(landId)}/farm/entries', body: {
        'season': season.wire,
        'year': year,
        'source': source,
        'entries': [for (final r in rows) r.toJson()],
      });

  Future<void> deleteFarmEntry(String landId, String id) =>
      _client.privateCall('DELETE', '/lands/${_id(landId)}/farm/entries/${_id(id)}');

  /// Reads a memo, receipt photo or voice note into rows for the farmer to check. Nothing is saved.
  Future<List<FarmRow>> readMemo(String landId, {required int year, required String text, String? file, String? mime}) async {
    final body = await _private('POST', '/lands/${_id(landId)}/farm/extract', body: {'year': year, 'text': text, 'file': file, 'mime': mime});
    return mapList(body['rows'], FarmRow.fromJson);
  }

  Future<FarmForecast> farmForecast(String landId, Season season, int year) async =>
      FarmForecast.fromJson(await _private('GET', '/lands/${_id(landId)}/farm/forecast', query: {'season': season.wire, 'year': year}));

  Future<RicePrices> ricePrices() async => RicePrices.fromJson(await _private('GET', '/market/rice'));

  Future<SellAdvice> sellOrKeep(String landId, {required double price, required int months, required double storage, required double loss, required double interest}) async =>
      SellAdvice.fromJson(await _private('GET', '/lands/${_id(landId)}/farm/sell', query: {
        'price': price,
        'months': months,
        'storage': storage,
        'loss': loss,
        'interest': interest,
      }));

  // ---- live call ----------------------------------------------------------------------------------------
  /// WebSocket address of the live voice call and the token its first message carries.
  Uri get liveUri => Uri.parse('${_client.baseUrl.replaceFirst(RegExp('^http', caseSensitive: false), 'ws')}/chat/live');

  Future<String?> token() => _client.token();

  // ---- composed -----------------------------------------------------------------------------------------
  /// Lands plus the active crop of each. A land whose crops cannot be read shows none, unless [strict].
  Future<List<LandWithCrop>> listLandsWithCrops({bool strict = false}) async {
    final lands = await listLands();
    final cycles = await Future.wait(
      lands.map((l) => strict ? listCycles(l.id) : listCycles(l.id).catchError((_) => <CropCycle>[])),
    );
    return [
      for (var i = 0; i < lands.length; i++)
        LandWithCrop(land: lands[i], active: cycles[i].where((c) => c.isActive).firstOrNull),
    ];
  }
}
