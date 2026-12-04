import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/data/models/fertilizer.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/fertilizer/fertilizer_advice_card.dart';
import 'package:brihi/features/fertilizer/fertilizer_log_card.dart';
import 'package:brihi/shared/resource.dart';

class FertilizerTab extends StatefulWidget {
  const FertilizerTab({super.key, required this.land, required this.active});

  final Land land;
  final CropCycle? active;

  @override
  State<FertilizerTab> createState() => _FertilizerTabState();
}

class _FertilizerTabState extends State<FertilizerTab> with AutomaticKeepAliveClientMixin {
  late final AgriApi _api = context.read<AgriApi>();
  late final Resource<List<FertilizerLog>> _logs = Resource(() => _api.listFertilizerLogs(widget.land.id));
  FertilizerAdvice? _advice;

  @override
  bool get wantKeepAlive => true;

  @override
  void dispose() {
    _logs.dispose();
    super.dispose();
  }

  /// A new application changes "already applied", so the shown advice is out of date.
  Future<void> _onLogged() async {
    setState(() => _advice = null);
    await _logs.reload();
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        FertilizerAdviceCard(
          land: widget.land,
          active: widget.active,
          advice: _advice,
          onAdvice: (a) => setState(() => _advice = a),
        ),
        const SizedBox(height: 16),
        FertilizerLogForm(land: widget.land, onSaved: _onLogged),
        const SizedBox(height: 16),
        FertilizerLogHistory(landId: widget.land.id, logs: _logs),
      ],
    );
  }
}
