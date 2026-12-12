import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/lands_store.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/data/models/reference.dart';
import 'package:brihi/features/crops/harvest_sheet.dart';
import 'package:brihi/features/crops/new_cycle_sheet.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/states.dart';

class CropsTab extends StatefulWidget {
  const CropsTab({super.key, required this.land, required this.cycles});

  final Land land;
  final Resource<List<CropCycle>> cycles;

  @override
  State<CropsTab> createState() => _CropsTabState();
}

class _CropsTabState extends State<CropsTab> with AutomaticKeepAliveClientMixin {
  late final Resource<List<VarietyRow>> _varieties = Resource(context.read<AgriApi>().listVarieties);

  @override
  bool get wantKeepAlive => true;

  @override
  void dispose() {
    _varieties.dispose();
    super.dispose();
  }

  Future<void> _startCrop(List<CropCycle> cycles) async {
    final saved = await showNewCycleSheet(context, land: widget.land, hasActive: cycles.any((c) => c.isActive));
    if (saved == true) _cyclesChanged();
  }

  Future<void> _harvest(CropCycle cycle) async {
    final saved = await showHarvestSheet(context, landId: widget.land.id, cycle: cycle);
    if (saved == true) _cyclesChanged();
  }

  /// The lands store holds each land's active crop (dashboard, reminders), so it reloads with the list here.
  void _cyclesChanged() {
    if (!mounted) return;
    unawaited(widget.cycles.reload());
    unawaited(context.read<LandsStore>().reload());
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    final i18n = context.i18n;
    return ListenableBuilder(
      listenable: Listenable.merge([widget.cycles, _varieties]),
      builder: (context, _) {
        final cycles = widget.cycles.data;
        final varieties = {for (final v in _varieties.data ?? const <VarietyRow>[]) v.id: v};
        final startButton = FilledButton.icon(
          onPressed: cycles == null ? null : () => _startCrop(cycles),
          icon: const Icon(Icons.add),
          label: Text(i18n.t('crops.new')),
        );

        return RefreshIndicator(
          onRefresh: widget.cycles.reload,
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(i18n.t('crops.title'), style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
                  ),
                  startButton,
                ],
              ),
              const SizedBox(height: 8),
              Caption(i18n.t('crops.clockNote')),
              const SizedBox(height: 14),
              if (cycles == null && widget.cycles.error != null)
                ErrorState(error: widget.cycles.error!, onRetry: widget.cycles.reload)
              else if (cycles == null)
                const LoadingView()
              else if (cycles.isEmpty)
                EmptyState(icon: Icons.agriculture_outlined, title: i18n.t('crops.empty'), action: startButton)
              else
                for (final cycle in cycles) ...[
                  _CycleCard(
                    cycle: cycle,
                    variety: varieties[cycle.varietyId],
                    onHarvest: () => _harvest(cycle),
                  ),
                  const SizedBox(height: 10),
                ],
            ],
          ),
        );
      },
    );
  }
}

class _CycleCard extends StatelessWidget {
  const _CycleCard({required this.cycle, required this.variety, required this.onHarvest});

  final CropCycle cycle;
  final VarietyRow? variety;
  final VoidCallback onHarvest;

  BadgeTone get _tone => switch (cycle.status) {
        CycleStatus.active => BadgeTone.success,
        CycleStatus.planned => BadgeTone.lime,
        _ => BadgeTone.secondary,
      };

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final muted = TextStyle(fontSize: 13, color: context.brihi.mutedForeground);
    final dates = [
      i18n.t(cycle.establishment.labelKey),
      if (cycle.sowingDate != null) '${i18n.t('crops.sowing')}: ${i18n.d(cycle.sowingDate)}',
      if (cycle.transplantingDate != null) '${i18n.t('crops.transplanting')}: ${i18n.d(cycle.transplantingDate)}',
    ].join(' · ');
    final goals = [
      if (cycle.yieldGoalTHa != null) '${i18n.t('crops.goal')}: ${i18n.n(cycle.yieldGoalTHa, 2)}',
      if (cycle.harvestedOn != null) '${i18n.t('crops.harvestedOn')}: ${i18n.d(cycle.harvestedOn)}',
    ].join(' · ');

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: 8,
                    runSpacing: 4,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Text(
                        '${i18n.t(cycle.season.labelKey)}'
                        '${variety == null ? '' : ' · ${variety!.label(bangla: i18n.isBangla)}'}',
                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
                      ),
                      AppBadge(i18n.t(cycle.status.labelKey), tone: _tone),
                    ],
                  ),
                  const SizedBox(height: 4),
                  Text(dates, style: muted),
                  if (goals.isNotEmpty) Text(goals, style: muted),
                ],
              ),
            ),
            if (cycle.isActive)
              OutlinedButton.icon(
                onPressed: onHarvest,
                icon: const Icon(Icons.check_circle_outline, size: 18),
                label: Text(i18n.t('crops.harvest')),
              ),
          ],
        ),
      ),
    );
  }
}
