import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/data/models/enums.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/data/models/reference.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/shared/widgets/form_fields.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/toast.dart';

/// Opens the "start a crop" form; resolves to `true` once a crop was saved.
Future<bool?> showNewCycleSheet(BuildContext context, {required Land land, required bool hasActive}) =>
    showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => _NewCycleForm(land: land, hasActive: hasActive),
    );

/// The three steps, same as the web dialog: crop and status, planting dates, yield goal and review.
const _steps = ['crops.step.crop', 'crops.step.planting', 'crops.step.goal'];

class _NewCycleForm extends StatefulWidget {
  const _NewCycleForm({required this.land, required this.hasActive});

  final Land land;
  final bool hasActive;

  @override
  State<_NewCycleForm> createState() => _NewCycleFormState();
}

class _NewCycleFormState extends State<_NewCycleForm> {
  late final AgriApi _api = context.read<AgriApi>();
  final _goal = TextEditingController();

  int _step = 0;
  Season _season = Season.boro;
  String? _varietyId;
  Establishment _establishment = Establishment.transplanted;
  String _sowing = todayIso();
  String _transplanting = '';
  late CycleStatus _status = widget.hasActive ? CycleStatus.planned : CycleStatus.active;
  List<VarietyRow> _varieties = const [];
  int _varietyRequest = 0;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _goal.addListener(() => setState(() {}));
    unawaited(_loadVarieties());
  }

  @override
  void dispose() {
    _goal.dispose();
    super.dispose();
  }

  Future<void> _loadVarieties() async {
    final request = ++_varietyRequest;
    try {
      final rows = await _api.listVarieties(_season);
      if (mounted && request == _varietyRequest) setState(() => _varieties = rows);
    } catch (_) {
      // The variety is optional; the list simply stays empty.
    }
  }

  bool get _goalOk {
    if (_goal.text.trim().isEmpty) return true;
    final g = parseOptionalNum(_goal.text);
    return g != null && g > 0;
  }

  /// Step 2 needs a date for a crop that is in the field; step 3 a valid (or empty) yield goal.
  List<bool> get _valid => [
        true,
        _status == CycleStatus.planned || _sowing.isNotEmpty || _transplanting.isNotEmpty,
        _goalOk,
      ];

  bool _canReach(int i) => _valid.take(i).every((v) => v);

  void _goTo(int i) {
    if (i == _step || !_canReach(i)) return;
    setState(() {
      _error = null;
      _step = i;
    });
  }

  void _next() {
    final i18n = context.i18nRead;
    if (_valid[_step]) {
      _goTo(_step + 1);
    } else if (_step == 1) {
      setState(() => _error = i18n.t('crops.needDate'));
    }
  }

  Future<void> _submit() async {
    final i18n = context.i18nRead;
    if (_status == CycleStatus.active && _sowing.isEmpty && _transplanting.isEmpty) {
      setState(() => _error = i18n.t('crops.needDate'));
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await _api.createCycle(
        widget.land.id,
        CycleInput(
          season: _season,
          establishment: _establishment,
          status: _status,
          varietyId: _varietyId,
          sowingDate: _sowing.isEmpty ? null : _sowing,
          transplantingDate:
              _establishment == Establishment.transplanted && _transplanting.isNotEmpty ? _transplanting : null,
          yieldGoalTHa: parseOptionalNum(_goal.text),
        ),
      );
      if (!mounted) return;
      showToast(context, i18n.t('crops.created'));
      Navigator.pop(context, true);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e is ApiException && e.status == 409
            ? i18n.t('crops.alreadyActive')
            : errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong'));
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final optional = '(${i18n.t('common.optional')})';
    final last = _step == _steps.length - 1;
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(16, 0, 16, 20 + MediaQuery.viewInsetsOf(context).bottom),
      child: FormColumn(
        children: [
          Text(i18n.t('crops.new'), style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
          Caption(widget.land.name),
          _StepBar(step: _step, canReach: _canReach, onGo: _busy ? null : _goTo),
          if (_step == 0) ..._cropStep(i18n, optional),
          if (_step == 1) ..._plantingStep(i18n, optional),
          if (_step == 2) ..._goalStep(i18n, optional),
          if (_error != null) Notice(tone: NoticeTone.error, message: _error),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: _busy ? null : () => _step == 0 ? Navigator.pop(context) : _goTo(_step - 1),
                  child: Text(i18n.t(_step == 0 ? 'common.cancel' : 'common.back')),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: last
                    ? BusyButton(
                        label: i18n.t('common.save'),
                        busy: _busy,
                        onPressed: _valid.every((v) => v) ? _submit : null,
                      )
                    : FilledButton(onPressed: _valid[_step] ? _next : null, child: Text(i18n.t('common.next'))),
              ),
            ],
          ),
        ],
      ),
    );
  }

  List<Widget> _cropStep(I18n i18n, String optional) => [
        SelectField<Season>(
          label: i18n.t('common.season'),
          value: _season,
          items: [
            for (final s in Season.values)
              DropdownMenuItem(value: s, child: Text('${i18n.t(s.labelKey)} — ${i18n.t(s.hintKey)}')),
          ],
          onChanged: (s) {
            if (s == null) return;
            setState(() {
              _season = s;
              _varietyId = null;
              _varieties = const [];
            });
            unawaited(_loadVarieties());
          },
        ),
        SelectField<String>(
          label: '${i18n.t('crops.variety')} $optional',
          hint: i18n.t('crops.variety.pick'),
          helper: i18n.t('crops.variety.hint'),
          value: _varieties.any((v) => v.id == _varietyId) ? _varietyId : null,
          items: [
            for (final v in _varieties)
              DropdownMenuItem(
                value: v.id,
                child: Text(
                  '${v.label(bangla: i18n.isBangla)}'
                  '${v.maturityDays == null ? '' : ' · ${i18n.n(v.maturityDays, 0)} ${i18n.t('unit.days')}'}',
                  overflow: TextOverflow.ellipsis,
                ),
              ),
          ],
          onChanged: (id) => setState(() => _varietyId = id),
        ),
        Text(i18n.t('crops.statusLabel'), style: const TextStyle(fontWeight: FontWeight.w700)),
        for (final s in const [CycleStatus.active, CycleStatus.planned])
          _StatusChoice(
            label: i18n.t(s == CycleStatus.active ? 'crops.status.activeLong' : 'crops.status.plannedLong'),
            selected: _status == s,
            onTap: s == CycleStatus.active && widget.hasActive ? null : () => setState(() => _status = s),
          ),
        if (widget.hasActive) Caption(i18n.t('crops.status.hasActive')),
      ];

  List<Widget> _plantingStep(I18n i18n, String optional) => [
        SelectField<Establishment>(
          label: i18n.t('crops.establishment'),
          value: _establishment,
          items: [
            for (final e in Establishment.values) DropdownMenuItem(value: e, child: Text(i18n.t(e.labelKey))),
          ],
          onChanged: (e) => setState(() => _establishment = e ?? _establishment),
        ),
        DateField(label: i18n.t('crops.sowing'), value: _sowing, onChanged: (v) => setState(() => _sowing = v)),
        if (_establishment == Establishment.transplanted) ...[
          DateField(
            label: '${i18n.t('crops.transplanting')} $optional',
            value: _transplanting,
            clearable: true,
            onChanged: (v) => setState(() => _transplanting = v),
          ),
          Caption(i18n.t('crops.transplanting.hint')),
        ],
      ];

  List<Widget> _goalStep(I18n i18n, String optional) {
    final variety = _varieties.where((v) => v.id == _varietyId).firstOrNull;
    final vname = variety == null ? i18n.t('crops.noVariety') : variety.label(bangla: i18n.isBangla);
    final dates = [
      i18n.t(_establishment.labelKey),
      if (_sowing.isNotEmpty) '${i18n.t('crops.sowing')}: ${i18n.d(_sowing)}',
      if (_establishment == Establishment.transplanted && _transplanting.isNotEmpty)
        '${i18n.t('crops.transplanting')}: ${i18n.d(_transplanting)}',
    ].join(' · ');
    return [
      NumberField(
        controller: _goal,
        label: '${i18n.t('crops.goal')} $optional',
        hint: '6.0',
        helper: i18n.t('crops.goal.hint'),
      ),
      DecoratedBox(
        decoration: BoxDecoration(
          color: context.brihi.muted,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: context.scheme.outlineVariant),
        ),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(i18n.t('crops.review'), style: const TextStyle(fontWeight: FontWeight.w700)),
              const SizedBox(height: 4),
              Text('${i18n.t(_season.labelKey)} · $vname · ${i18n.t(_status.labelKey)}'),
              Caption(dates),
            ],
          ),
        ),
      ),
    ];
  }
}

/// Numbered step indicator; a step can be opened once every earlier step is valid.
class _StepBar extends StatelessWidget {
  const _StepBar({required this.step, required this.canReach, required this.onGo});

  final int step;
  final bool Function(int) canReach;
  final ValueChanged<int>? onGo;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final scheme = context.scheme;
    return Row(
      children: [
        for (var i = 0; i < _steps.length; i++) ...[
          if (i > 0) Expanded(child: Divider(color: i <= step ? scheme.primary : scheme.outlineVariant)),
          InkWell(
            borderRadius: BorderRadius.circular(20),
            onTap: onGo == null || !canReach(i) ? null : () => onGo!(i),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
              child: Column(
                children: [
                  CircleAvatar(
                    radius: 13,
                    backgroundColor: i <= step ? scheme.primary : scheme.surfaceContainerHighest,
                    child: i < step
                        ? Icon(Icons.check, size: 15, color: scheme.onPrimary)
                        : Text(
                            i18n.n(i + 1, 0),
                            style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w700,
                              color: i <= step ? scheme.onPrimary : scheme.onSurfaceVariant,
                            ),
                          ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    i18n.t(_steps[i]),
                    style: TextStyle(fontSize: 11, fontWeight: i == step ? FontWeight.w700 : FontWeight.w400),
                  ),
                ],
              ),
            ),
          ),
        ],
      ],
    );
  }
}

/// One answer to "Is this crop in the field now?"; `onTap` null = not allowed.
class _StatusChoice extends StatelessWidget {
  const _StatusChoice({required this.label, required this.selected, required this.onTap});

  final String label;
  final bool selected;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    return Opacity(
      opacity: onTap == null ? 0.5 : 1,
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(12),
            color: selected ? scheme.primary.withValues(alpha: 0.1) : null,
            border: Border.all(color: selected ? scheme.primary : scheme.outlineVariant),
          ),
          child: Row(
            children: [
              Icon(
                selected ? Icons.radio_button_checked : Icons.radio_button_unchecked,
                size: 20,
                color: selected ? scheme.primary : scheme.onSurfaceVariant,
              ),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  label,
                  style: TextStyle(fontWeight: selected ? FontWeight.w700 : FontWeight.w400, color: selected ? scheme.primary : null),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
