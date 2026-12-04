import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/notice.dart';

const _knownStatuses = {'ok', 'near_boundary', 'non_agricultural', 'outside_map', 'check_lat_lon', 'near_map_edge'};

/// Agro-ecological zone pill: the zone number, or "zone not found".
class AezBadge extends StatelessWidget {
  const AezBadge({super.key, required this.aezNo, required this.status});

  final int? aezNo;
  final String? status;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    if (aezNo == null) {
      return AppBadge(i18n.t('lands.zone.unknown'), tone: BadgeTone.warning, icon: Icons.place_outlined);
    }
    return AppBadge(
      i18n.t('lands.aez', {'no': i18n.n(aezNo, 0)}),
      tone: status == 'ok' ? BadgeTone.lime : BadgeTone.warning,
      icon: Icons.place_outlined,
    );
  }
}

/// Explains the result of a zone lookup (land form and land overview).
class AezNotice extends StatelessWidget {
  const AezNotice({super.key, required this.lookup});

  final AezLookup lookup;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final known = _knownStatuses.contains(lookup.status);
    final tone = switch (lookup.status) {
      'ok' => NoticeTone.success,
      'check_lat_lon' => NoticeTone.error,
      _ => NoticeTone.warning,
    };
    final title = known ? i18n.t('lands.aez.${lookup.status}') : lookup.status;
    final zone = lookup.aezNo == null
        ? ''
        : '${i18n.t('lands.aez', {'no': i18n.n(lookup.aezNo, 0)})}'
            '${lookup.aezName == null ? '' : ' · ${lookup.aezName}'} — ';

    final lines = <String>[
      if (lookup.status == 'near_boundary' && lookup.neighbor != null)
        i18n.t('lands.aez.near_boundary.body', {'neighbor': lookup.neighbor}),
      if (lookup.nearestAez != null && lookup.nearestAezKm != null)
        i18n.t('lands.aez.nearest', {
          'no': i18n.n(lookup.nearestAez, 0),
          'name': lookup.nearestAezName ?? '',
          'km': i18n.n(lookup.nearestAezKm, 1),
        }),
      if (lookup.status == 'check_lat_lon' && lookup.message != null) lookup.message!,
    ];

    return Notice(
      tone: tone,
      icon: Icons.place_outlined,
      title: '$zone$title',
      child: lines.isEmpty
          ? null
          : Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [for (final line in lines) Padding(padding: const EdgeInsets.only(top: 4), child: Text(line))],
            ),
    );
  }
}
