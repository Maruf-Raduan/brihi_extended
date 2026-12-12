import 'package:brihi/core/notifications/risk_alerts.dart';
import 'package:brihi/data/api/agri_api.dart';

/// Today's flags of every land. One land failing (cloudy, service down) must not silence the others.
Future<List<LandRisks>> loadRisks(AgriApi api) async {
  final lands = await api.listLands();
  return Future.wait(lands.map((land) async {
    try {
      return (landId: land.id, land: land.name, risks: await api.satelliteRisks(land.id));
    } catch (_) {
      return (landId: land.id, land: land.name, risks: null);
    }
  }));
}
