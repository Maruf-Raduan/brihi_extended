import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/crop_calendar.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/states.dart';

class CalendarTab extends StatefulWidget {
  const CalendarTab({
    super.key,
    required this.land,
    required this.onGoToCrops,
    required this.onGoToIrrigation,
    required this.onGoToFertilizer,
  });

  final Land land;
  final VoidCallback onGoToCrops;
  final VoidCallback onGoToIrrigation;
  final VoidCallback onGoToFertilizer;

  @override
  State<CalendarTab> createState() => _CalendarTabState();
}

class _CalendarTabState extends State<CalendarTab> {
  late final Resource<CropCalendar> _calendar = Resource(() => context.read<AgriApi>().cropCalendar(widget.land.id));

  @override
  void dispose() {
    _calendar.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: _calendar,
        builder: (context, _) => RefreshIndicator(
          onRefresh: _calendar.reload,
          child: ListView(padding: const EdgeInsets.all(16), children: _children(context)),
        ),
      );

  List<Widget> _children(BuildContext context) {
    final i18n = context.i18n;
    final crops = FilledButton(onPressed: widget.onGoToCrops, child: Text(i18n.t('lands.detail.crops')));
    final data = _calendar.data;
    final error = _calendar.error;
    if (error != null) {
      final known = error is ApiException ? i18n.tx('cal.err.${error.message}', '') : '';
      return [
        known.isEmpty
            ? ErrorState(error: error, onRetry: _calendar.reload)
            : EmptyState(icon: Icons.event_busy, title: known, action: crops),
      ];
    }
    if (data == null) return const [LoadingView()];
    final season = data.season;
    if (season == null) return [EmptyState(icon: Icons.calendar_month, title: i18n.t('cal.noCycle'), action: crops)];

    final today = todayIso();
    final name = i18n.isBangla && (data.varietyNameBn?.isNotEmpty ?? false) ? data.varietyNameBn : data.varietyName;
    final variety = name == null ? '' : ' · $name';
    final day = data.cropDay == null ? '' : ' · ${i18n.t('cal.cropDay')} ${i18n.n(data.cropDay, 0)}';
    return [
      Text(
        '${i18n.t('season.$season')}$variety$day',
        style: TextStyle(color: context.brihi.mutedForeground, fontWeight: FontWeight.w700),
      ),
      const SizedBox(height: 8),
      OutlinedButton.icon(
        onPressed: widget.onGoToIrrigation,
        icon: const Icon(Icons.water_drop_outlined),
        label: Text(i18n.t('cal.todayIrrigation')),
      ),
      for (final note in data.notes) ...[
        const SizedBox(height: 10),
        Notice(
          message: i18n.t('cal.note.$note'),
          action: TextButton(onPressed: widget.onGoToFertilizer, child: Text(i18n.t('lands.detail.fertilizer'))),
        ),
      ],
      for (final group in EventGroup.values)
        if (data.events.any((e) => e.group(today) == group)) ...[
          const SizedBox(height: 14),
          SectionCard(
            title: i18n.t('cal.group.${group.name}'),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                for (final e in data.events.where((e) => e.group(today) == group)) _EventRow(event: e),
              ],
            ),
          ),
        ],
    ];
  }
}

class _EventRow extends StatelessWidget {
  const _EventRow({required this.event});

  final CalendarEvent event;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final muted = TextStyle(color: context.brihi.mutedForeground, fontSize: 12);
    final from = event.dateFrom;
    final when = from == null
        ? i18n.t('cal.noDate')
        : event.dateTo != null && event.dateTo != from
            ? '${i18n.d(from)} – ${i18n.d(event.dateTo)}'
            : i18n.d(from);
    return Padding(
      padding: const EdgeInsets.only(bottom: 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Text(i18n.t('cal.event.${event.key}'), style: const TextStyle(fontWeight: FontWeight.w800)),
              if (event.estimated) AppBadge(i18n.t('cal.estimated'), tone: BadgeTone.warning),
            ],
          ),
          Text(when, style: const TextStyle(fontWeight: FontWeight.w700)),
          for (final p in event.products)
            Text('${i18n.tx('cal.product.${p.product}', p.product)}: ${i18n.range(p.kgMin, p.kgMax, 2)} ${i18n.t('cal.kg')}'),
          for (final note in event.notes) Text(i18n.t('cal.note.$note'), style: muted),
          if (event.sourcePage != null)
            Text(i18n.t('cal.source.${event.sourcePage == '72' ? 'frg' : 'awd'}'), style: muted),
        ],
      ),
    );
  }
}
