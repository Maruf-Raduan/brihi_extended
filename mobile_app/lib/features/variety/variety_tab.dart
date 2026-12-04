import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/enums.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/data/models/variety.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/bullet_list.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/shared/widgets/form_fields.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';

const _defaultLimit = 5;
const _maxLimit = 20;

class VarietyTab extends StatefulWidget {
  const VarietyTab({super.key, required this.land});

  final Land land;

  @override
  State<VarietyTab> createState() => _VarietyTabState();
}

class _VarietyTabState extends State<VarietyTab> with AutomaticKeepAliveClientMixin {
  late final AgriApi _api = context.read<AgriApi>();
  final _maxDays = TextEditingController();
  final _limit = TextEditingController(text: '$_defaultLimit');
  Season _season = Season.boro;
  String _date = todayIso();
  final Set<StressNeed> _needs = {};
  bool _busy = false;
  String? _error;
  VarietyAdvice? _result;

  @override
  bool get wantKeepAlive => true;

  @override
  void dispose() {
    _maxDays.dispose();
    _limit.dispose();
    super.dispose();
  }

  Future<void> _run() async {
    final i18n = context.i18nRead;
    final limit = parseOptionalNum(_limit.text)?.round() ?? _defaultLimit;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await _api.varietyAdvice(
        widget.land.id,
        season: _season,
        on: _date,
        needs: _needs.toList(),
        maxDurationDays: parseOptionalNum(_maxDays.text)?.round(),
        limit: limit.clamp(1, _maxLimit),
      );
      if (mounted) setState(() => _result = result);
    } catch (e) {
      if (mounted) {
        setState(() {
          _result = null;
          _error = errorText(
            e,
            networkMessage: i18n.t('common.networkError'),
            fallback: i18n.t('common.somethingWrong'),
          );
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    final i18n = context.i18n;
    final result = _result;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        SectionCard(
          title: i18n.t('var.title'),
          subtitle: i18n.t('var.sub'),
          child: FormColumn(
            spacing: 16,
            children: [
              SelectField<Season>(
                label: i18n.t('common.season'),
                value: _season,
                items: [
                  for (final s in Season.values)
                    DropdownMenuItem(value: s, child: Text('${i18n.t(s.labelKey)} — ${i18n.t(s.hintKey)}')),
                ],
                onChanged: (s) => setState(() => _season = s ?? _season),
              ),
              DateField(label: i18n.t('var.date'), value: _date, onChanged: (v) => setState(() => _date = v)),
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(i18n.t('var.needs'), style: const TextStyle(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 8,
                    runSpacing: 4,
                    children: [
                      for (final need in StressNeed.values)
                        FilterChip(
                          label: Text(i18n.t(need.labelKey)),
                          selected: _needs.contains(need),
                          onSelected: (on) => setState(() => on ? _needs.add(need) : _needs.remove(need)),
                        ),
                    ],
                  ),
                ],
              ),
              NumberField(
                controller: _maxDays,
                label: '${i18n.t('var.maxDays')} (${i18n.t('common.optional')})',
                hint: '145',
                integer: true,
              ),
              NumberField(controller: _limit, label: i18n.t('var.limit'), integer: true),
              BusyButton(
                label: i18n.t('var.get'),
                icon: Icons.grass,
                busy: _busy,
                expand: true,
                onPressed: _date.isEmpty ? null : _run,
              ),
              if (_error != null) Notice(tone: NoticeTone.error, message: _error),
              if (result != null) _VarietyResult(result: result),
            ],
          ),
        ),
      ],
    );
  }
}

class _VarietyResult extends StatelessWidget {
  const _VarietyResult({required this.result});

  final VarietyAdvice result;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final excluded = result.excludedCounts.entries.where((e) => e.value > 0).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (result.landType == null) ...[
          Notice(tone: NoticeTone.warning, message: i18n.t('var.noLandType')),
          const SizedBox(height: 12),
        ],
        Text(
          i18n.t('var.candidates', {'n': i18n.n(result.candidates, 0)}),
          style: TextStyle(fontWeight: FontWeight.w700, color: context.brihi.mutedForeground),
        ),
        const SizedBox(height: 12),
        if (result.recommended.isEmpty)
          Notice(message: i18n.t('var.none'))
        else
          for (var i = 0; i < result.recommended.length; i++) ...[
            _CandidateCard(rank: i + 1, candidate: result.recommended[i]),
            const SizedBox(height: 12),
          ],
        if (excluded.isNotEmpty)
          _Collapsible(
            title: i18n.t('var.excluded'),
            child: Column(
              children: [
                for (final e in excluded)
                  Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Row(
                      children: [
                        Expanded(
                          child: Text(
                            i18n.tx('var.excl.${e.key}', e.key),
                            style: TextStyle(color: context.brihi.mutedForeground),
                          ),
                        ),
                        Text(i18n.n(e.value, 0), style: const TextStyle(fontWeight: FontWeight.w800)),
                      ],
                    ),
                  ),
              ],
            ),
          ),
        if (result.notes.isNotEmpty) ...[const SizedBox(height: 12), BulletList(result.notes, small: true)],
      ],
    );
  }
}

class _CandidateCard extends StatelessWidget {
  const _CandidateCard({required this.rank, required this.candidate});

  final int rank;
  final VarietyCandidate candidate;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final scheme = context.scheme;
    final bn = candidate.nameBn;
    final String title;
    final String? subtitle;
    if (i18n.isBangla && bn != null) {
      title = bn;
      subtitle = candidate.name;
    } else {
      title = candidate.name;
      subtitle = bn;
    }

    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: scheme.surface,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: scheme.outlineVariant),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              CircleAvatar(
                radius: 17,
                backgroundColor: scheme.primary,
                child: Text(
                  i18n.n(rank, 0),
                  style: TextStyle(color: scheme.onPrimary, fontWeight: FontWeight.w800),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
                    if (subtitle != null) Caption(subtitle),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              if (candidate.yieldTHa != null)
                AppBadge(
                  '${i18n.t('var.yield')}: ${i18n.n(candidate.yieldTHa, 2)} ${i18n.t('unit.tHa')}',
                  tone: BadgeTone.success,
                ),
              if (candidate.maturityDays != null)
                AppBadge('${i18n.t('var.duration')}: ${i18n.n(candidate.maturityDays, 0)} ${i18n.t('unit.days')}'),
            ],
          ),
          const SizedBox(height: 12),
          LabeledValue(label: i18n.t('var.window'), value: candidate.transplantingWindow ?? '—'),
          const SizedBox(height: 8),
          LabeledValue(label: i18n.t('var.seedling'), value: candidate.seedlingAge ?? '—'),
          const SizedBox(height: 10),
          Align(
            alignment: Alignment.centerLeft,
            child: AppBadge(
              i18n.tx('var.window.${candidate.windowStatus}', candidate.windowStatus),
              tone: candidate.windowStatus == 'no_window_data' ? BadgeTone.warning : BadgeTone.lime,
            ),
          ),
          if (candidate.reasons.isNotEmpty)
            _Collapsible(title: i18n.t('var.reasons'), child: BulletList(candidate.reasons)),
          if (candidate.sourceUrl != null)
            TextButton.icon(
              onPressed: () => unawaited(launchUrl(Uri.parse(candidate.sourceUrl!), mode: LaunchMode.externalApplication)),
              icon: const Icon(Icons.open_in_new, size: 16),
              label: Text(i18n.t('var.fromBrri')),
            ),
        ],
      ),
    );
  }
}

class _Collapsible extends StatelessWidget {
  const _Collapsible({required this.title, required this.child});

  final String title;
  final Widget child;

  @override
  Widget build(BuildContext context) => Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          tilePadding: EdgeInsets.zero,
          childrenPadding: const EdgeInsets.only(bottom: 8),
          expandedCrossAxisAlignment: CrossAxisAlignment.start,
          title: Text(title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
          children: [child],
        ),
      );
}
