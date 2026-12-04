import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/router/app_router.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/shared/widgets/aez_widgets.dart';
import 'package:brihi/shared/widgets/app_badge.dart';

class LandCard extends StatelessWidget {
  const LandCard({super.key, required this.item, this.varietyName});

  final LandWithCrop item;
  final String? varietyName;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final land = item.land;
    final active = item.active;
    final muted = TextStyle(fontSize: 13, color: context.brihi.mutedForeground);
    final startDate = active?.transplantingDate != null
        ? '${i18n.t('crops.transplanting')}: ${i18n.d(active!.transplantingDate)}'
        : active?.sowingDate != null
            ? '${i18n.t('crops.sowing')}: ${i18n.d(active!.sowingDate)}'
            : null;

    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: () => context.push(Routes.land(land.id)),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          land.name,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          '${i18n.n(land.areaDecimal, 2)} ${i18n.t('unit.decimal')}'
                          '${land.landType == null ? '' : ' · ${i18n.t(land.landType!.labelKey)}'}',
                          style: muted,
                        ),
                      ],
                    ),
                  ),
                  CircleAvatar(
                    backgroundColor: context.brihi.accent,
                    child: Icon(Icons.grass, color: context.scheme.primary),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 6,
                children: [
                  AezBadge(aezNo: land.aezNo, status: land.aezStatus),
                  if (active != null)
                    AppBadge(
                      '${i18n.t(active.season.labelKey)}${varietyName == null ? '' : ' · $varietyName'}',
                      tone: BadgeTone.success,
                    )
                  else
                    AppBadge(i18n.t('dash.noActiveCrop'), tone: BadgeTone.outline),
                ],
              ),
              if (startDate != null) ...[const SizedBox(height: 8), Text(startDate, style: muted)],
            ],
          ),
        ),
      ),
    );
  }
}
