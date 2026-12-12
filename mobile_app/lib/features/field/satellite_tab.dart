import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/field.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/states.dart';

const stateColor = {
  'water': Color(0xFF2B7BBB),
  'bare': Color(0xFFB08968),
  'some': Color(0xFFC9A227),
  'growing': Color(0xFF7CB342),
  'dense': Color(0xFF1B5E20),
  'falling': Color(0xFFE07B24),
};

/// The land seen from Sentinel-2: its state now, risks, the last year and the pictures.
class SatelliteTab extends StatefulWidget {
  const SatelliteTab({super.key, required this.land});

  final Land land;

  @override
  State<SatelliteTab> createState() => _SatelliteTabState();
}

class _SatelliteTabState extends State<SatelliteTab> with AutomaticKeepAliveClientMixin {
  late final Resource<SatelliteObservation> _sat = Resource(() => context.read<AgriApi>().satellite(widget.land.id));
  int? _picked;

  @override
  bool get wantKeepAlive => true;

  @override
  void dispose() {
    _sat.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    final i18n = context.i18n;
    return RefreshIndicator(
      onRefresh: _sat.reload,
      child: ListenableBuilder(
        listenable: _sat,
        builder: (context, _) {
          final s = _sat.data;
          if (s == null) {
            return ListView(padding: const EdgeInsets.all(16), children: [
              if (_sat.error != null) ErrorState(error: _sat.error!, onRetry: _sat.reload) else ...[
                Text(i18n.t('sat.loading'), textAlign: TextAlign.center),
                const SizedBox(height: 16),
                const LoadingView(),
              ],
            ]);
          }
          if (s.points.isEmpty) {
            return ListView(padding: const EdgeInsets.all(16), children: [
              EmptyState(icon: Icons.satellite_alt_rounded, title: i18n.t('sat.status.no_data')),
            ]);
          }
          final latest = s.points.last;
          final shown = s.points[_picked ?? s.points.length - 1];
          final box = s.sideM / s.contextM;
          return ListView(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
            children: [
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('${i18n.t('sat.latest')}: ${i18n.d(latest.date)}', style: TextStyle(color: context.brihi.mutedForeground, fontSize: 13)),
                      const SizedBox(height: 8),
                      Row(children: [
                        CircleAvatar(radius: 9, backgroundColor: stateColor[latest.state] ?? Colors.grey),
                        const SizedBox(width: 10),
                        Expanded(child: Text(i18n.t('sat.state.${latest.state}'), style: context.textStyles.titleLarge)),
                      ]),
                      const SizedBox(height: 6),
                      Text(i18n.t('sat.meaning.${latest.state}')),
                      if (s.behind == true) ...[
                        const SizedBox(height: 8),
                        Text(i18n.t('health.behind.advice'), style: TextStyle(color: context.scheme.error, fontWeight: FontWeight.w700)),
                      ],
                      if (s.inspect != null) ...[
                        const SizedBox(height: 10),
                        Row(children: [
                          Icon(s.inspect! ? Icons.warning_amber_rounded : Icons.check_circle_rounded,
                              color: s.inspect! ? context.scheme.error : context.scheme.primary),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(i18n.t(s.inspect! ? 'health.inspect' : 'health.fine'),
                                style: TextStyle(fontWeight: FontWeight.w700, color: s.inspect! ? context.scheme.error : context.scheme.primary)),
                          ),
                        ]),
                      ],
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 12),
              for (final risk in const ['flood', 'waterlogging', 'decline'])
                Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: _RiskRow(risk: risk, found: s.risks.contains(risk)),
                ),
              const SizedBox(height: 8),
              Text(i18n.t('sat.story'), style: context.textStyles.titleMedium),
              const SizedBox(height: 8),
              ClipRRect(
                borderRadius: BorderRadius.circular(10),
                child: SizedBox(
                  height: 28,
                  child: Row(children: [
                    for (final p in s.periods)
                      Expanded(
                        flex: (DateTime.parse(p.to).difference(DateTime.parse(p.from)).inDays + 1).clamp(1, 400),
                        child: Tooltip(
                          message: '${i18n.t('sat.state.${p.state}')} · ${i18n.d(p.from)}',
                          child: Container(color: stateColor[p.state] ?? Colors.grey),
                        ),
                      ),
                  ]),
                ),
              ),
              const SizedBox(height: 16),
              Text(i18n.t('sat.pictures'), style: context.textStyles.titleMedium),
              const SizedBox(height: 8),
              SizedBox(
                height: 40,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: s.points.length,
                  separatorBuilder: (_, __) => const SizedBox(width: 6),
                  itemBuilder: (context, i) {
                    final on = identical(s.points[i], shown);
                    return ChoiceChip(
                      selected: on,
                      onSelected: (_) => setState(() => _picked = i),
                      avatar: CircleAvatar(radius: 6, backgroundColor: stateColor[s.points[i].state]),
                      label: Text(i18n.d(s.points[i].date)),
                    );
                  },
                ),
              ),
              const SizedBox(height: 10),
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Expanded(child: _Picture(url: shown.image, caption: i18n.t('sat.trueColor'), box: box)),
                const SizedBox(width: 10),
                Expanded(child: _Picture(url: shown.ndviImage, caption: i18n.t('sat.ndviColor'), box: box)),
              ]),
            ],
          );
        },
      ),
    );
  }
}

class _RiskRow extends StatelessWidget {
  const _RiskRow({required this.risk, required this.found});

  final String risk;
  final bool found;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final tone = found ? context.scheme.error : context.scheme.primary;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: found ? tone.withValues(alpha: 0.08) : context.scheme.surface,
        border: Border.all(color: found ? tone.withValues(alpha: 0.35) : context.scheme.outlineVariant),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(found ? Icons.warning_amber_rounded : Icons.check_circle_outline_rounded, color: tone, size: 20),
          const SizedBox(width: 10),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('${i18n.t('sat.risk.$risk')}: ${i18n.t(found ? 'sat.risk.found' : 'sat.risk.none')}', style: const TextStyle(fontWeight: FontWeight.w700)),
              if (found) Text(i18n.t('sat.risk.$risk.advice'), style: const TextStyle(fontSize: 13)),
            ]),
          ),
        ],
      ),
    );
  }
}

/// The picture is centred on the land, so its outline sits in the middle.
class _Picture extends StatelessWidget {
  const _Picture({required this.url, required this.caption, required this.box});

  final String url;
  final String caption;
  final double box;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          AspectRatio(
            aspectRatio: 1,
            child: ClipRRect(
              borderRadius: BorderRadius.circular(12),
              child: LayoutBuilder(
                builder: (context, c) => Stack(fit: StackFit.expand, children: [
                  Image.network(url, fit: BoxFit.cover, errorBuilder: (_, __, ___) => ColoredBox(color: context.scheme.surfaceContainerHighest)),
                  Center(
                    child: Container(
                      width: c.maxWidth * box,
                      height: c.maxWidth * box,
                      decoration: BoxDecoration(border: Border.all(color: Colors.white, width: 2)),
                    ),
                  ),
                ]),
              ),
            ),
          ),
          const SizedBox(height: 4),
          Text(caption, style: TextStyle(fontSize: 11.5, color: context.brihi.mutedForeground)),
        ],
      );
}
