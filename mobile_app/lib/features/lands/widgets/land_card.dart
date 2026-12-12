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
          padding: const EdgeInsets.all(14),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: context.scheme.primaryContainer,
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Icon(Icons.grass_rounded, color: context.scheme.onPrimaryContainer),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      land.name,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      '${i18n.n(land.areaDecimal, 2)} ${i18n.t('unit.decimal')}'
                      '${land.landType == null ? '' : ' · ${i18n.t(land.landType!.labelKey)}'}',
                      style: muted,
                    ),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 6,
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
                    if (startDate != null) ...[const SizedBox(height: 6), Text(startDate, style: muted)],
                  ],
                ),
              ),
              Icon(Icons.chevron_right_rounded, color: context.brihi.mutedForeground),
            ],
          ),
        ),
      ),
    );
  }
}
