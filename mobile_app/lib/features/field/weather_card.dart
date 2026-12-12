import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/field.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/states.dart';

/// WMO weather code to an icon, a colour and a name.
(IconData, Color, String) sky(int code) {
  if (code >= 95) return (Icons.thunderstorm_rounded, const Color(0xFF7C3AED), 'storm');
  if (code >= 80 || (code >= 61 && code <= 67)) return (Icons.umbrella_rounded, BrihiPalette.sky, 'rain');
  if (code >= 51) return (Icons.grain_rounded, BrihiPalette.sky, 'drizzle');
  if (code >= 45) return (Icons.foggy, const Color(0xFF64748B), 'fog');
  if (code == 3) return (Icons.cloud_rounded, const Color(0xFF64748B), 'cloudy');
  if (code >= 1) return (Icons.wb_cloudy_rounded, const Color(0xFFF59E0B), 'partly');
  return (Icons.wb_sunny_rounded, const Color(0xFFF59E0B), 'clear');
}

/// Seven-day forecast for one field, with farm warnings (storm, heavy rain, wind, heat, cold).
class WeatherCard extends StatefulWidget {
  const WeatherCard({super.key, required this.land});

  final Land land;

  @override
  State<WeatherCard> createState() => _WeatherCardState();
}

class _WeatherCardState extends State<WeatherCard> {
  late final Resource<WeatherOutlook> _weather = Resource(() => context.read<AgriApi>().landWeather(widget.land.id));

  @override
  void dispose() {
    _weather.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    String day(String date, int i) =>
        i == 0 ? i18n.t('weather.today') : DateFormat.E(i18n.lang.code).format(DateTime.parse(date));
    String deg(double v) => '${i18n.n(v, 0)}°';
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: ListenableBuilder(
          listenable: _weather,
          builder: (context, _) {
            final w = _weather.data;
            return Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(child: Text(i18n.t('weather.title'), style: context.textStyles.titleMedium)),
                    Flexible(
                      child: Text(widget.land.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(color: context.brihi.mutedForeground, fontSize: 13)),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                if (w == null && _weather.error != null)
                  ErrorState(error: _weather.error!, onRetry: _weather.reload)
                else if (w == null || w.days.isEmpty)
                  const SizedBox(height: 120, child: LoadingView())
                else ...[
                  _now(context, w, deg),
                  for (final MapEntry(key: warning, value: i) in w.coming.entries) ...[
                    const SizedBox(height: 10),
                    _Warning(warning: warning, when: day(w.days[i].date, i)),
                  ],
                  const SizedBox(height: 14),
                  SizedBox(
                    height: 116,
                    child: ListView.separated(
                      scrollDirection: Axis.horizontal,
                      itemCount: w.days.length,
                      separatorBuilder: (_, __) => const SizedBox(width: 8),
                      itemBuilder: (context, i) {
                        final d = w.days[i];
                        final (icon, tone, name) = sky(d.code);
                        return Container(
                          width: 72,
                          padding: const EdgeInsets.symmetric(vertical: 10),
                          decoration: BoxDecoration(
                            color: i == 0 ? context.scheme.primaryContainer : context.scheme.surfaceContainerHighest,
                            borderRadius: BorderRadius.circular(14),
                          ),
                          child: Column(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(day(d.date, i), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                              Icon(icon, color: tone, size: 26, semanticLabel: i18n.t('weather.sky.$name')),
                              Text('${deg(d.tMax)}/${deg(d.tMin)}', style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w800)),
                              Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  const Icon(Icons.water_drop_outlined, size: 12, color: BrihiPalette.sky),
                                  Text('${i18n.n(d.rainChance, 0)}%', style: TextStyle(fontSize: 11, color: context.brihi.mutedForeground)),
                                ],
                              ),
                            ],
                          ),
                        );
                      },
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(i18n.t('weather.source'), style: TextStyle(fontSize: 11, color: context.brihi.mutedForeground)),
                ],
              ],
            );
          },
        ),
      ),
    );
  }

  Widget _now(BuildContext context, WeatherOutlook w, String Function(double) deg) {
    final i18n = context.i18n;
    final (icon, tone, name) = sky(w.code);
    Widget chip(IconData i, String text) => Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
          decoration: BoxDecoration(border: Border.all(color: context.scheme.outlineVariant), borderRadius: BorderRadius.circular(99)),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            Icon(i, size: 14, color: BrihiPalette.sky),
            const SizedBox(width: 4),
            Text(text, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
          ]),
        );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Icon(icon, size: 56, color: tone),
            const SizedBox(width: 14),
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(deg(w.temperature), style: const TextStyle(fontSize: 40, fontWeight: FontWeight.w800, height: 1)),
                Text(i18n.t('weather.sky.$name'), style: TextStyle(color: context.brihi.mutedForeground)),
              ],
            ),
          ],
        ),
        const SizedBox(height: 10),
        Wrap(spacing: 6, runSpacing: 6, children: [
          chip(Icons.water_drop_rounded, '${i18n.t('weather.humidity')} ${i18n.n(w.humidity, 0)}%'),
          chip(Icons.air_rounded, '${i18n.t('weather.wind')} ${i18n.n(w.windKmh, 0)} ${i18n.t('weather.kmh')}'),
          chip(Icons.umbrella_rounded, '${i18n.t('weather.rain')} ${i18n.n(w.days.first.rainChance, 0)}%'),
        ]),
      ],
    );
  }
}

class _Warning extends StatelessWidget {
  const _Warning({required this.warning, required this.when});

  final String warning;
  final String when;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final bad = warning == 'storm' || warning == 'heavy_rain';
    final tone = bad ? context.scheme.error : context.brihi.warning;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: tone.withValues(alpha: 0.1),
        border: Border.all(color: tone.withValues(alpha: 0.35)),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.warning_amber_rounded, color: tone),
          const SizedBox(width: 10),
          Expanded(
            child: Text.rich(TextSpan(children: [
              TextSpan(text: '$when: ${i18n.t('weather.warn.$warning')}\n', style: const TextStyle(fontWeight: FontWeight.w800)),
              TextSpan(text: i18n.t('weather.tip.$warning')),
            ])),
          ),
        ],
      ),
    );
  }
}
