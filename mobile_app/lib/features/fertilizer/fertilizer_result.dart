import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/crop_names.dart';
import 'package:brihi/features/advice_messages.dart';
import 'package:brihi/data/models/fertilizer.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/bullet_list.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';

/// Dose options from the FRG-2024 for one season, with the book page of every number.
class FertilizerResult extends StatelessWidget {
  const FertilizerResult({super.key, required this.advice});

  final FertilizerAdvice advice;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final applied = advice.appliedSoFarKgHa.entries.where((e) => e.value > 0).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Wrap(
          spacing: 8,
          runSpacing: 6,
          children: [
            AppBadge(
              i18n.t('fert.method.${advice.method}'),
              tone: advice.fromSoilTest ? BadgeTone.success : BadgeTone.lime,
            ),
            AppBadge(i18n.t(advice.season.labelKey), tone: BadgeTone.outline),
            if (advice.aezNo != null) AppBadge(i18n.t('lands.aez', {'no': i18n.n(advice.aezNo, 0)})),
          ],
        ),
        if (applied.isNotEmpty) ...[
          const SizedBox(height: 14),
          Notice(
            title: i18n.t('fert.applied'),
            child: Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: 8,
                    runSpacing: 6,
                    children: [
                      for (final e in applied)
                        AppBadge('${e.key}: ${i18n.n(e.value, 1)} ${i18n.t('unit.kgHa')}', tone: BadgeTone.lime),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Caption(i18n.t('fert.appliedNote')),
                ],
              ),
            ),
          ),
        ],
        for (var i = 0; i < advice.options.length; i++) ...[
          const SizedBox(height: 14),
          _OptionCard(
            option: advice.options[i],
            index: i,
            showIndex: advice.options.length > 1,
            showClass: advice.fromSoilTest,
          ),
        ],
        const SizedBox(height: 10),
        Caption('${advice.source} · ${i18n.t('common.engine')} ${advice.engineVersion}'),
      ],
    );
  }
}

class _OptionCard extends StatelessWidget {
  const _OptionCard({required this.option, required this.index, required this.showIndex, required this.showClass});

  final FertilizerOption option;
  final int index;
  final bool showIndex;
  final bool showClass;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final scheme = context.scheme;
    final heading = [
      if (showIndex) i18n.t('fert.option', {'n': i18n.n(index + 1, 0)}),
      if (option.yieldGoalTHa != null) '${i18n.n(option.yieldGoalTHa, 1)} ${i18n.t('unit.tHa')}',
    ].join(' · ');
    final pages = option.pages.isEmpty
        ? ''
        : i18n.t('fert.pageRef', {'page': option.pages.map((p) => i18n.n(p, 0)).join(', ')});

    return Container(
      clipBehavior: Clip.antiAlias,
      decoration: BoxDecoration(
        color: scheme.surface,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: scheme.outlineVariant),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Container(
            color: context.brihi.accent.withValues(alpha: 0.6),
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            child: Row(
              children: [
                Expanded(child: Text(heading, style: const TextStyle(fontWeight: FontWeight.w800))),
                Caption(pages),
              ],
            ),
          ),
          if (option.patterns.isNotEmpty)
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 10, 14, 6),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text.rich(
                    TextSpan(
                      text: '${i18n.t('fert.patterns')}: ',
                      style: const TextStyle(fontWeight: FontWeight.w700),
                      children: [
                        TextSpan(
                          text: option.patterns.map((p) => patternLabel(p, i18n.lang)).join(' / '),
                          style: const TextStyle(fontWeight: FontWeight.w400),
                        ),
                      ],
                    ),
                    style: const TextStyle(fontSize: 13),
                  ),
                  if (option.patterns.length > 1) Caption(i18n.t('fert.patternsSame')),
                ],
              ),
            ),
          if (option.patterns.isNotEmpty) const Divider(),
          for (final dose in option.doses) ...[
            _DoseTile(dose: dose, showClass: showClass),
            const Divider(),
          ],
          if (option.organicTHaAsPrinted != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 10, 14, 4),
              child: Caption('${i18n.t('fert.organic')}: ${i18n.t('fert.tonnes', {'n': option.organicTHaAsPrinted})}'),
            ),
          if (option.warnings.isNotEmpty)
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 4, 14, 10),
              child: BulletList(
                [for (final w in option.warnings) adviceMessage(i18n, w)],
                small: true,
              ),
            ),
        ],
      ),
    );
  }
}

class _DoseTile extends StatelessWidget {
  const _DoseTile({required this.dose, required this.showClass});

  final NutrientDose dose;
  final bool showClass;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final perHa = dose.hasNoDose
        ? i18n.t('fert.noResponse')
        : '${i18n.range(dose.minKgHa, dose.maxKgHa)} ${i18n.t('unit.kgHa')}';

    final String? product = dose.product == null
        ? null
        : '${i18n.tx('fert.product.${dose.product}', dose.product)}: '
            '${i18n.range(dose.productMinKgHa, dose.productMaxKgHa, 0)} ${i18n.t('unit.kgHa')}';

    final String? forLand = dose.product != null && dose.forLandProductKgMax != null
        ? i18n.range(dose.forLandProductKgMin, dose.forLandProductKgMax, 2)
        : dose.forLandNutrientKgMax != null
            ? i18n.range(dose.forLandNutrientKgMin, dose.forLandNutrientKgMax, 2)
            : null;

    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 10, 14, 0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  i18n.tx('fert.nutrientName.${dose.nutrient}', dose.nutrient),
                  style: const TextStyle(fontWeight: FontWeight.w800),
                ),
              ),
              if (showClass && dose.soilClass != null)
                AppBadge(
                  i18n.tx('fert.class.${dose.soilClass}', dose.soilClass),
                  tone: dose.hasNoDose ? BadgeTone.secondary : BadgeTone.warning,
                ),
            ],
          ),
          const SizedBox(height: 4),
          _DoseLine(label: i18n.t('fert.perHa'), value: perHa),
          if (product != null) _DoseLine(label: i18n.t('fert.product'), value: product),
          if (forLand != null)
            _DoseLine(label: i18n.t('fert.forLand'), value: '$forLand ${i18n.t('unit.kg')}', emphasize: true),
          // what is left of the season dose after the logged applications
          if (dose.hasApplied && dose.enoughApplied)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Text(
                i18n.t('fert.enough'),
                style: TextStyle(fontSize: 13, fontWeight: FontWeight.w700, color: context.scheme.error),
              ),
            )
          else if (dose.hasApplied && dose.forLandStillNeededProductKgMax != null)
            _DoseLine(
              label: i18n.t('fert.stillNeeded'),
              value: '${i18n.range(dose.forLandStillNeededProductKgMin, dose.forLandStillNeededProductKgMax, 2)} '
                  '${i18n.t('unit.kg')}',
              emphasize: true,
            ),
        ],
      ),
    );
  }
}

class _DoseLine extends StatelessWidget {
  const _DoseLine({required this.label, required this.value, this.emphasize = false});

  final String label;
  final String value;
  final bool emphasize;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 4),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SizedBox(width: 110, child: Caption(label)),
            Expanded(
              child: Text(
                value,
                style: TextStyle(fontSize: 14, fontWeight: emphasize ? FontWeight.w800 : FontWeight.w600),
              ),
            ),
          ],
        ),
      );
}
