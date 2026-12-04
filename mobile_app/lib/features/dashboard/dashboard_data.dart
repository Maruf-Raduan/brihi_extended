import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/advice_record.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/data/models/reference.dart';

/// Recent advice and variety names for the home screen; both are best-effort extras.
class DashboardExtras {
  const DashboardExtras({required this.varieties, required this.recent});

  final Map<String, VarietyRow> varieties;
  final List<RecentAdvice> recent;

  static const empty = DashboardExtras(varieties: {}, recent: []);

  static Future<DashboardExtras> load(AgriApi api, List<LandWithCrop> lands) async {
    final varieties = await api.listVarieties().catchError((_) => <VarietyRow>[]);
    final perLand = await Future.wait(lands.map((item) async {
      final records = await api.adviceHistory(item.land.id, limit: 5).catchError((_) => <AdviceRecord>[]);
      return [
        for (final r in records) RecentAdvice(record: r, landId: item.land.id, landName: item.land.name),
      ];
    }));
    final recent = perLand.expand((x) => x).toList()
      ..sort((a, b) => b.record.createdAt.compareTo(a.record.createdAt));
    return DashboardExtras(
      varieties: {for (final v in varieties) v.id: v},
      recent: recent.take(6).toList(),
    );
  }
}
