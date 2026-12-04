import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/data/models/enums.dart';
import 'package:brihi/data/models/fertilizer.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/fertilizer/fertilizer_result.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/features/advice_messages.dart';
import 'package:brihi/shared/widgets/form_fields.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';

/// Yield goals the FRG-2024 prints; only suggestions (the API validates and lists the valid ones).
const _goalSuggestions = ['2.5', '3.0', '4.0', '5.0', '6.0', '7.5'];
const soilTestNutrients = ['N', 'P', 'K', 'S', 'Zn'];
const _amanTypes = ['T.Aman', 'B.Aman'];

class FertilizerAdviceCard extends StatefulWidget {
  const FertilizerAdviceCard({
    super.key,
    required this.land,
    required this.active,
    required this.advice,
    required this.onAdvice,
  });

  final Land land;
  final CropCycle? active;
  final FertilizerAdvice? advice;
  final ValueChanged<FertilizerAdvice?> onAdvice;

  @override
  State<FertilizerAdviceCard> createState() => _FertilizerAdviceCardState();
}

class _FertilizerAdviceCardState extends State<FertilizerAdviceCard> {
  late final AgriApi _api = context.read<AgriApi>();
  late final _goal = TextEditingController(text: widget.active?.yieldGoalTHa?.toString() ?? '');
  final _soil = {for (final k in soilTestNutrients) k: TextEditingController()};
  late Season _season = widget.active?.season ?? Season.boro;
  String _amanType = _amanTypes.first;
  bool _useSoil = false;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _goal.dispose();
    for (final c in _soil.values) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _run() async {
    final i18n = context.i18nRead;
    final goal = parseOptionalNum(_goal.text);
    SoilTest? soilTest;
    if (_useSoil) {
      final entered = <String, double>{};
      for (final e in _soil.entries) {
        final v = parseOptionalNum(e.value.text);
        if (v != null) entered[e.key] = v;
      }
      if (entered.isNotEmpty) {
        if (goal == null) {
          setState(() => _error = i18n.t('fert.needGoal'));
          return;
        }
        soilTest = entered;
      }
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      widget.onAdvice(await _api.fertilizerAdvice(
        widget.land.id,
        season: _season,
        yieldGoalTHa: goal,
        soilTest: soilTest,
        amanType: _amanType,
      ));
    } catch (e) {
      widget.onAdvice(null);
      if (mounted) {
        setState(() => _error = errorText(
              e,
              networkMessage: i18n.t('common.networkError'),
              fallback: i18n.t('common.somethingWrong'),
            ));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final advice = widget.advice;
    return SectionCard(
      title: i18n.t('fert.title'),
      subtitle: i18n.t('fert.sub'),
      child: FormColumn(
        spacing: 16,
        children: [
          SelectField<Season>(
            label: i18n.t('common.season'),
            value: _season,
            items: [for (final s in Season.values) DropdownMenuItem(value: s, child: Text(i18n.t(s.labelKey)))],
            onChanged: (s) => setState(() => _season = s ?? _season),
          ),
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              NumberField(
                controller: _goal,
                label: '${i18n.t('fert.yieldGoal')} (${i18n.t('common.optional')})',
                hint: i18n.t('fert.yieldGoal.any'),
              ),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                children: [
                  for (final g in _goalSuggestions)
                    ActionChip(label: Text(i18n.n(double.parse(g), 1)), onPressed: () => setState(() => _goal.text = g)),
                ],
              ),
            ],
          ),
          if (_season == Season.aman && _useSoil)
            SelectField<String>(
              label: i18n.t('fert.amanType'),
              value: _amanType,
              items: [
                for (final t in _amanTypes) DropdownMenuItem(value: t, child: Text(t.replaceFirst('.', '. '))),
              ],
              onChanged: (t) => setState(() => _amanType = t ?? _amanType),
            ),
          _SoilTestBox(
            useSoil: _useSoil,
            controllers: _soil,
            onToggle: (v) => setState(() => _useSoil = v),
          ),
          BusyButton(
            label: i18n.t('fert.get'),
            icon: Icons.science_outlined,
            busy: _busy,
            expand: true,
            onPressed: _run,
          ),
          if (_error != null) Notice(tone: NoticeTone.error, message: adviceMessage(i18n, _error!)),
          if (advice != null) FertilizerResult(advice: advice),
        ],
      ),
    );
  }
}

class _SoilTestBox extends StatelessWidget {
  const _SoilTestBox({required this.useSoil, required this.controllers, required this.onToggle});

  final bool useSoil;
  final Map<String, TextEditingController> controllers;
  final ValueChanged<bool> onToggle;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return DecoratedBox(
      decoration: BoxDecoration(
        color: context.brihi.muted,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: context.scheme.outlineVariant),
      ),
      child: Column(
        children: [
          SwitchListTile(
            contentPadding: const EdgeInsets.symmetric(horizontal: 12),
            title: Text(i18n.t('fert.haveSoilTest'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
            subtitle: Text(i18n.t('fert.soilTestHint'), style: const TextStyle(fontSize: 12)),
            value: useSoil,
            onChanged: onToggle,
          ),
          if (useSoil)
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 0, 12, 12),
              child: FormColumn(
                children: [
                  for (final k in soilTestNutrients)
                    NumberField(controller: controllers[k]!, label: i18n.t('fert.soil.$k')),
                ],
              ),
            ),
        ],
      ),
    );
  }
}
