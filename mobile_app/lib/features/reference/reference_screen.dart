import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/reference.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/bullet_list.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/states.dart';

class ReferenceScreen extends StatefulWidget {
  const ReferenceScreen({super.key});

  @override
  State<ReferenceScreen> createState() => _ReferenceScreenState();
}

class _ReferenceScreenState extends State<ReferenceScreen> {
  late final AgriApi _api = context.read<AgriApi>();
  late final Resource<List<SoilType>> _soils = Resource(_api.listSoilTypes);
  late final Resource<List<PercolationEvidence>> _evidence = Resource(_api.listPercolationEvidence);

  @override
  void dispose() {
    _soils.dispose();
    _evidence.dispose();
    super.dispose();
  }

  Future<void> _refresh() => Future.wait([_soils.reload(), _evidence.reload()]);

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return Scaffold(
      appBar: AppBar(title: Text(i18n.t('ref.title'))),
      body: RefreshIndicator(
        onRefresh: _refresh,
        child: ListenableBuilder(
          listenable: Listenable.merge([_soils, _evidence]),
          builder: (context, _) => ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Caption(i18n.t('ref.sub')),
              const SizedBox(height: 12),
              SectionCard(
                title: i18n.t('ref.principles'),
                child: BulletList([for (final k in const ['ref.p1', 'ref.p2', 'ref.p3', 'ref.p4']) i18n.t(k)]),
              ),
              const SizedBox(height: 14),
              SectionCard(
                title: i18n.t('ref.soil'),
                child: _soilList(i18n),
              ),
              const SizedBox(height: 14),
              SectionCard(
                title: i18n.t('ref.evidence'),
                subtitle: i18n.t('ref.evidence.sub'),
                child: _evidenceList(i18n),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _soilList(I18n i18n) {
    final soils = _soils.data;
    if (soils == null) {
      return _soils.error != null ? ErrorState(error: _soils.error!, onRetry: _soils.reload) : const LoadingView();
    }
    String value(double? v) => v == null ? '—' : i18n.n(v, 2);
    return Column(
      children: [
        for (final soil in soils)
          Padding(
            padding: const EdgeInsets.only(bottom: 14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(child: Text(i18n.tx('soil.${soil.id}', soil.displayName), style: const TextStyle(fontWeight: FontWeight.w800))),
                    if (soil.percolationStatus != null)
                      AppBadge(
                        i18n.tx('ref.status.${soil.percolationStatus}', soil.percolationStatus),
                        tone: soil.percolationStatus == 'no_data' ? BadgeTone.destructive : BadgeTone.warning,
                      ),
                  ],
                ),
                const SizedBox(height: 4),
                Caption('${i18n.t('ref.soil.porosity')}: ${i18n.n(soil.drainablePorosity, 2)}'),
                Caption(
                  '${i18n.t('ref.soil.perc')}: ${i18n.t('ref.soil.low')} ${value(soil.percolationMin)} / '
                  '${i18n.t('ref.soil.typical')} ${value(soil.percolationTypical)} / '
                  '${i18n.t('ref.soil.high')} ${value(soil.percolationMax)}',
                ),
              ],
            ),
          ),
      ],
    );
  }

  Widget _evidenceList(I18n i18n) {
    final items = _evidence.data;
    if (items == null) {
      return _evidence.error != null
          ? ErrorState(error: _evidence.error!, onRetry: _evidence.reload)
          : const LoadingView();
    }
    final soilNames = {for (final s in _soils.data ?? const <SoilType>[]) s.id: i18n.tx('soil.${s.id}', s.displayName)};
    return Column(
      children: [
        for (final e in items) ...[
          _EvidenceCard(evidence: e, soilName: soilNames[e.soilTypeId] ?? e.soilTypeId),
          const SizedBox(height: 10),
        ],
      ],
    );
  }
}

class _EvidenceCard extends StatelessWidget {
  const _EvidenceCard({required this.evidence, required this.soilName});

  final PercolationEvidence evidence;
  final String soilName;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final e = evidence;
    String value(double? v) => v == null ? '—' : i18n.n(v, 2);
    final meta = [
      if (e.method != null) '${i18n.t('ref.evidence.method')}: ${e.method}',
      if (e.location != null) '${i18n.t('ref.evidence.where')}: ${e.location}',
    ].join(' · ');

    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: context.scheme.surface,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: context.scheme.outlineVariant),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(soilName, style: const TextStyle(fontWeight: FontWeight.w800)),
          const SizedBox(height: 6),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              AppBadge(
                e.inBangladesh == true ? i18n.t('ref.evidence.bd') : i18n.t('ref.evidence.abroad'),
                tone: e.inBangladesh == true ? BadgeTone.success : BadgeTone.secondary,
              ),
              if (e.status != null) AppBadge(i18n.tx('ref.status.${e.status}', e.status), tone: BadgeTone.outline),
            ],
          ),
          const SizedBox(height: 8),
          Text(
            '${value(e.low)} / ${value(e.typical)} / ${value(e.high)} ${i18n.t('unit.mmDay')}',
            style: const TextStyle(fontWeight: FontWeight.w800),
          ),
          if (e.citation != null) ...[
            const SizedBox(height: 6),
            Text(e.citation!, style: TextStyle(fontSize: 13, color: context.brihi.mutedForeground)),
          ],
          if (meta.isNotEmpty) ...[const SizedBox(height: 4), Caption(meta)],
          if (e.note != null) ...[const SizedBox(height: 4), Text(e.note!, style: const TextStyle(fontSize: 12))],
          if (e.url != null)
            TextButton.icon(
              style: TextButton.styleFrom(padding: EdgeInsets.zero, minimumSize: const Size(0, 36)),
              onPressed: () => unawaited(launchUrl(Uri.parse(e.url!), mode: LaunchMode.externalApplication)),
              icon: const Icon(Icons.open_in_new, size: 16),
              label: Text(i18n.t('common.source')),
            ),
        ],
      ),
    );
  }
}
