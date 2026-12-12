import 'package:brihi/core/notifications/risk_alerts.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';

/// Weather warnings this far ahead are worth a notification; later days can still change a lot.
const _weatherDays = 2;

/// Today's flags of every land: satellite risks, near weather warnings and leaf re-checks that are due.
/// One land or one source failing (cloudy, service down) must not silence the others.
Future<List<LandRisks>> loadRisks(AgriApi api) async {
  final lands = await api.listLands();
  Future<List<String>?> safely(Future<List<String>?> Function() load) async {
    try {
      return await load();
    } catch (_) {
      return null;
    }
  }

  final today = todayIso();
  final due = await safely(() async => [
        for (final f in await api.diseaseFollowUps())
          if (f.followUpOn.compareTo(today) <= 0) f.landId,
      ]);

  final perLand = await Future.wait(lands.map((land) async {
    final (sat, weather) = await (
      safely(() => api.satelliteRisks(land.id)),
      safely(() async => [
            for (final e in (await api.landWeather(land.id)).coming.entries)
              if (e.value < _weatherDays) e.key,
          ]),
    ).wait;
    return <LandRisks>[
      (landId: land.id, land: land.name, kind: AlertKind.field, flags: sat),
      (landId: land.id, land: land.name, kind: AlertKind.weather, flags: weather),
      (landId: land.id, land: land.name, kind: AlertKind.leaf, flags: due == null ? null : [if (due.contains(land.id)) 'due']),
    ];
  }));
  return perLand.expand((x) => x).toList();
}
