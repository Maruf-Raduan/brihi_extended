import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/models/irrigation.dart';
import 'package:brihi/features/advice_messages.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/irrigation/water_chart.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/bullet_list.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';

/// The answer to "do I irrigate today?" with the numbers behind it.
class IrrigationResult extends StatelessWidget {
  const IrrigationResult({
    super.key,
    required this.advice,
    required this.land,
    required this.logging,
    required this.onLogFollowed,
    this.logged = false,
  });

  final IrrigationAdvice advice;
  final Land land;
  final bool logging;
  final VoidCallback onLogFollowed;

  /// The followed advice has been logged; the button turns into "Logged".
  final bool logged;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final tube = advice.expectedTubeLevelAfterMm;
    final metrics = <(String, String)>[
      (i18n.t('irr.stage'), '${i18n.tx('irr.stage.${advice.stage}', advice.stage)} (${i18n.n(advice.dayOfStageClock, 0)})'),
      (i18n.t('irr.et0'), '${i18n.n(advice.et0Mm, 2)} ${i18n.t('unit.mmDay')}'),
      (i18n.t('irr.kc'), i18n.n(advice.kc, 2)),
      (i18n.t('irr.etc'), '${i18n.n(advice.etcMm, 2)} ${i18n.t('unit.mmDay')}'),
      (i18n.t('irr.rain'), '${i18n.n(advice.rainMm, 1)} ${i18n.t('unit.mm')}'),
      (i18n.t('irr.effRain'), '${i18n.n(advice.effectiveRainMm, 1)} ${i18n.t('unit.mm')}'),
      (
        i18n.t('irr.perc'),
        advice.percolationMm == null ? '—' : '${i18n.n(advice.percolationMm, 1)} ${i18n.t('unit.mmDay')}',
      ),
      (i18n.t('irr.storage'), '${i18n.n(advice.storeProvisionalMm, 1)} ${i18n.t('unit.mm')}'),
      (i18n.t('irr.trigger'), '${i18n.n(advice.storeTriggerMm, 1)} ${i18n.t('unit.mm')}'),
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _Verdict(advice: advice, land: land),
        if (advice.irrigate) ...[
          const SizedBox(height: 12),
          _TubeAfter(
            tube: tube,
            logging: logging,
            logged: logged,
            // an irrigation can be logged only once it has happened: advice for a later day is a forecast
            isFuture: advice.date.compareTo(todayIso()) > 0,
            onLogFollowed: onLogFollowed,
          ),
        ],
        const SizedBox(height: 20),
        Text(i18n.t('irr.why'), style: const TextStyle(fontWeight: FontWeight.w800)),
        const SizedBox(height: 8),
        MetricGrid(items: metrics),
        const SizedBox(height: 6),
        Caption(i18n.t('irr.volumeNote')),
        if (advice.replayedDays.length > 1) ...[
          const SizedBox(height: 20),
          Text(i18n.t('irr.chart'), style: const TextStyle(fontWeight: FontWeight.w800)),
          const SizedBox(height: 10),
          WaterChart(days: advice.replayedDays, triggerMm: advice.storeTriggerMm),
        ],
        const SizedBox(height: 16),
        Wrap(
          spacing: 8,
          runSpacing: 6,
          children: [
            AppBadge(
              '${i18n.t('irr.perc')}: ${i18n.tx('irr.percBasis.${advice.percolationBasis}', advice.percolationBasis)}',
              tone: BadgeTone.outline,
            ),
            if (advice.soilStatus != null)
              AppBadge(i18n.tx('ref.status.${advice.soilStatus}', advice.soilStatus)),
            AppBadge(advice.protocolId, tone: advice.protocolVerified ? BadgeTone.success : BadgeTone.warning),
          ],
        ),
        if (advice.warnings.isNotEmpty) ...[
          const SizedBox(height: 14),
          Notice(
            tone: NoticeTone.warning,
            title: i18n.t('common.warnings'),
            child: BulletList([
              for (final w in advice.warnings) adviceMessage(i18n, w),
            ]),
          ),
        ],
        const SizedBox(height: 14),
        _Assumptions(advice: advice),
      ],
    );
  }
}

class _Verdict extends StatelessWidget {
  const _Verdict({required this.advice, required this.land});

  final IrrigationAdvice advice;
  final Land land;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final scheme = context.scheme;
    final colors = context.brihi;
    final irrigate = advice.irrigate;
    final foreground = irrigate ? scheme.onPrimary : colors.onAccent;
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: irrigate ? scheme.primary : colors.accent,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        children: [
          CircleAvatar(
            radius: 26,
            backgroundColor: irrigate ? Colors.white.withValues(alpha: 0.15) : scheme.surface,
            child: Icon(irrigate ? Icons.waves : Icons.check_circle_outline, size: 28, color: irrigate ? foreground : scheme.primary),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  irrigate ? i18n.t('irr.yes') : i18n.t('irr.no'),
                  style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800, color: foreground),
                ),
                Text(i18n.d(advice.date), style: TextStyle(color: foreground.withValues(alpha: 0.8))),
              ],
            ),
          ),
          if (irrigate)
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(i18n.t('irr.amount'), style: TextStyle(fontSize: 11, color: foreground.withValues(alpha: 0.8))),
                Text(
                  '${i18n.n(advice.irrigationMm, 0)} ${i18n.t('unit.mm')}',
                  style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: foreground),
                ),
                Text(
                  i18n.t('irr.litres', {
                    'l': i18n.n(litres(advice.irrigationMm, land.areaDecimal), 0),
                    'area': i18n.n(land.areaDecimal, 2),
                  }),
                  style: TextStyle(fontSize: 11, color: foreground.withValues(alpha: 0.9)),
                ),
              ],
            ),
        ],
      ),
    );
  }
}

class _TubeAfter extends StatelessWidget {
  const _TubeAfter({
    required this.tube,
    required this.logging,
    required this.logged,
    required this.isFuture,
    required this.onLogFollowed,
  });

  final double tube;
  final bool logging;
  final bool logged;
  final bool isFuture;
  final VoidCallback onLogFollowed;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final level = tube >= 0
        ? i18n.t('irr.tubeAbove', {'mm': i18n.n(tube, 0)})
        : i18n.t('irr.tubeBelow', {'mm': i18n.n(tube.abs(), 0)});
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text.rich(
              TextSpan(
                text: '${i18n.t('irr.tubeAfter')}: ',
                style: TextStyle(color: context.brihi.mutedForeground),
                children: [
                  TextSpan(
                    text: level,
                    style: TextStyle(fontWeight: FontWeight.w800, color: context.scheme.onSurface),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 10),
            if (isFuture)
              Caption(i18n.t('irr.log.future'))
            else
              BusyButton(
                label: logged ? i18n.t('irr.log.done') : i18n.t('irr.log.followed'),
                icon: logged ? Icons.check_circle : Icons.check_circle_outline,
                busy: logging,
                onPressed: logged ? null : onLogFollowed,
              ),
          ],
        ),
      ),
    );
  }
}

class _Assumptions extends StatelessWidget {
  const _Assumptions({required this.advice});

  final IrrigationAdvice advice;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return DecoratedBox(
      decoration: BoxDecoration(
        color: context.brihi.muted,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: context.scheme.outlineVariant),
      ),
      child: Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          title: Text(i18n.t('common.assumptions'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
          childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 14),
          expandedCrossAxisAlignment: CrossAxisAlignment.start,
          children: [
            BulletList([
              ...advice.assumptions,
              if (advice.soilNote != null) advice.soilNote!,
            ]),
          ],
        ),
      ),
    );
  }
}
