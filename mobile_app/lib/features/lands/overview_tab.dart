import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/data/models/reference.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/aez_widgets.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';

class OverviewTab extends StatefulWidget {
  const OverviewTab({super.key, required this.land, required this.active, required this.onEdit});

  final Land land;
  final CropCycle? active;
  final VoidCallback onEdit;

  @override
  State<OverviewTab> createState() => _OverviewTabState();
}

class _OverviewTabState extends State<OverviewTab> {
  late final AgriApi _api = context.read<AgriApi>();
  late Resource<AezLookup> _aez = _loadAez();
  late final Resource<List<SoilType>> _soils = Resource(_api.listSoilTypes);

  Resource<AezLookup> _loadAez() =>
      Resource(() => _api.lookupAez(widget.land.latitude, widget.land.longitude));

  @override
  void didUpdateWidget(OverviewTab old) {
    super.didUpdateWidget(old);
    final moved = old.land.latitude != widget.land.latitude || old.land.longitude != widget.land.longitude;
    if (moved) {
      _aez.dispose();
      _aez = _loadAez();
    }
  }

  @override
  void dispose() {
    _aez.dispose();
    _soils.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final land = widget.land;
    final active = widget.active;
    final notSet = i18n.t('lands.field.notSet');

    return ListenableBuilder(
      listenable: Listenable.merge([_aez, _soils]),
      builder: (context, _) {
        final soilName = land.soilTypeId == null
            ? null
            : i18n.tx('soil.${land.soilTypeId}', _soils.data?.where((s) => s.id == land.soilTypeId).firstOrNull?.displayName);
        final rows = <(String, String)>[
          (i18n.t('lands.field.location'), '${i18n.n(land.latitude, 5)}, ${i18n.n(land.longitude, 5)}'),
          (i18n.t('lands.form.area'), '${i18n.n(land.areaDecimal, 2)} ${i18n.t('unit.decimal')}'),
          (i18n.t('lands.form.landType'), land.landType == null ? notSet : i18n.t(land.landType!.labelKey)),
          (i18n.t('lands.field.soil'), land.soilTypeId == null ? notSet : (soilName ?? land.soilTypeId!)),
          (
            i18n.t('lands.field.bund'),
            land.bundHeightMm == null ? notSet : '${i18n.n(land.bundHeightMm, 0)} ${i18n.t('unit.mm')}',
          ),
          (
            i18n.t('lands.field.perc'),
            land.percolationMmDay == null ? notSet : '${i18n.n(land.percolationMmDay, 1)} ${i18n.t('unit.mmDay')}',
          ),
          (
            i18n.t('lands.field.elevation'),
            land.elevationM == null ? notSet : '${i18n.n(land.elevationM, 0)} ${i18n.t('unit.m')}',
          ),
          if (active != null)
            (
              i18n.t('dash.activeCrops'),
              '${i18n.t(active.season.labelKey)} · ${i18n.d(active.transplantingDate ?? active.sowingDate)}',
            ),
        ];

        return ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (!land.readyForIrrigation) ...[
              Notice(
                tone: NoticeTone.warning,
                message: i18n.t('lands.missingForIrrigation'),
                action: OutlinedButton(onPressed: widget.onEdit, child: Text(i18n.t('common.edit'))),
              ),
              const SizedBox(height: 14),
            ],
            if (_aez.data != null) ...[AezNotice(lookup: _aez.data!), const SizedBox(height: 14)],
            SectionCard(
              title: land.name,
              child: Column(
                children: [
                  for (final (label, value) in rows)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Align(alignment: Alignment.centerLeft, child: LabeledValue(label: label, value: value)),
                    ),
                ],
              ),
            ),
          ],
        );
      },
    );
  }
}
