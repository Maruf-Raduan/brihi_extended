import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/models/irrigation.dart';

/// Water store per day (line), the irrigation trigger (dashed) and irrigation days (gold dots).
class WaterChart extends StatelessWidget {
  const WaterChart({super.key, required this.days, required this.triggerMm});

  final List<ReplayDay> days;
  final double triggerMm;

  static const _steps = [10, 20, 25, 50, 100, 200, 500];

  @override
  Widget build(BuildContext context) {
    if (days.length < 2) return const SizedBox.shrink();
    final i18n = context.i18n;
    final scheme = context.scheme;
    final colors = context.brihi;

    final values = [for (final d in days) d.storeMm, triggerMm, 0.0];
    final low = ((values.reduce(math.min) - 5) / 10).floor() * 10.0;
    final high = ((values.reduce(math.max) + 5) / 10).ceil() * 10.0;
    final step = _steps.firstWhere((s) => (high - low) / s <= 6, orElse: () => 1000).toDouble();
    final labelIndexes = {0, (days.length - 1) ~/ 2, days.length - 1};

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(
          height: 220,
          child: LineChart(
            LineChartData(
              minY: low,
              maxY: high,
              minX: 0,
              maxX: (days.length - 1).toDouble(),
              borderData: FlBorderData(show: false),
              gridData: FlGridData(
                drawVerticalLine: false,
                horizontalInterval: step,
                getDrawingHorizontalLine: (v) => FlLine(
                  color: scheme.outlineVariant,
                  strokeWidth: v == 0 ? 1.5 : 1,
                ),
              ),
              extraLinesData: ExtraLinesData(horizontalLines: [
                HorizontalLine(y: triggerMm, color: scheme.error, strokeWidth: 1.5, dashArray: [6, 4]),
              ]),
              titlesData: FlTitlesData(
                topTitles: const AxisTitles(),
                rightTitles: const AxisTitles(),
                leftTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 40,
                    interval: step,
                    getTitlesWidget: (v, meta) => SideTitleWidget(
                      axisSide: meta.axisSide,
                      child: Text(i18n.n(v, 0), style: TextStyle(fontSize: 11, color: colors.mutedForeground)),
                    ),
                  ),
                ),
                bottomTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 28,
                    interval: 1,
                    getTitlesWidget: (v, meta) => labelIndexes.contains(v.toInt())
                        ? SideTitleWidget(
                            axisSide: meta.axisSide,
                            child: Text(
                              i18n.d(days[v.toInt()].date),
                              style: TextStyle(fontSize: 10, color: colors.mutedForeground),
                            ),
                          )
                        : const SizedBox.shrink(),
                  ),
                ),
              ),
              lineTouchData: LineTouchData(
                touchTooltipData: LineTouchTooltipData(
                  getTooltipItems: (spots) => [
                    for (final spot in spots)
                      LineTooltipItem(
                        '${i18n.d(days[spot.x.toInt()].date)}\n${i18n.n(spot.y, 1)} ${i18n.t('unit.mm')}',
                        TextStyle(color: scheme.onPrimary, fontWeight: FontWeight.w700, fontSize: 12),
                      ),
                  ],
                ),
              ),
              lineBarsData: [
                LineChartBarData(
                  spots: [for (var i = 0; i < days.length; i++) FlSpot(i.toDouble(), days[i].storeMm)],
                  color: scheme.primary,
                  barWidth: 2.5,
                  isCurved: false,
                  dotData: FlDotData(
                    getDotPainter: (spot, _, __, index) {
                      final irrigated = days[index].irrigationMm > 0;
                      return FlDotCirclePainter(
                        radius: irrigated ? 5 : 3,
                        color: irrigated ? colors.gold : scheme.surface,
                        strokeWidth: 2,
                        strokeColor: scheme.primary,
                      );
                    },
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 16,
          runSpacing: 4,
          children: [
            _LegendItem(color: scheme.primary, label: i18n.t('irr.chart.store')),
            _LegendItem(
              color: scheme.error,
              label: '${i18n.t('irr.chart.trigger')} (${i18n.n(triggerMm, 1)} ${i18n.t('unit.mm')})',
            ),
            _LegendItem(color: colors.gold, label: i18n.t('irr.chart.irrigated'), dot: true),
          ],
        ),
      ],
    );
  }
}

class _LegendItem extends StatelessWidget {
  const _LegendItem({required this.color, required this.label, this.dot = false});

  final Color color;
  final String label;
  final bool dot;

  @override
  Widget build(BuildContext context) => Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: dot ? 10 : 18,
            height: dot ? 10 : 3,
            decoration: BoxDecoration(color: color, shape: dot ? BoxShape.circle : BoxShape.rectangle),
          ),
          const SizedBox(width: 6),
          Text(label, style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground)),
        ],
      );
}
