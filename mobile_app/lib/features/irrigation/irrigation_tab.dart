import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/data/models/enums.dart';
import 'package:brihi/data/models/irrigation.dart';
import 'package:brihi/features/advice_messages.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/irrigation/irrigation_result.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/shared/widgets/confirm_dialog.dart';
import 'package:brihi/shared/widgets/form_fields.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/states.dart';
import 'package:brihi/shared/widgets/toast.dart';

final _needsLandDetails = RegExp('soil|bund|percolation', caseSensitive: false);

class IrrigationTab extends StatefulWidget {
  const IrrigationTab({
    super.key,
    required this.land,
    required this.active,
    required this.onEditLand,
    required this.onGoToCrops,
  });

  final Land land;
  final CropCycle? active;
  final VoidCallback onEditLand;
  final VoidCallback onGoToCrops;

  @override
  State<IrrigationTab> createState() => _IrrigationTabState();
}

class _IrrigationTabState extends State<IrrigationTab> with AutomaticKeepAliveClientMixin {
  late final AgriApi _api = context.read<AgriApi>();
  late final Resource<List<IrrigationLog>> _logs = Resource(() => _api.listIrrigationLogs(widget.land.id));
  IrrigationAdvice? _advice;

  @override
  bool get wantKeepAlive => true;

  @override
  void dispose() {
    _logs.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    final i18n = context.i18n;
    if (widget.active == null) {
      return ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Notice(
            title: i18n.t('irr.needCrop'),
            icon: Icons.water_drop_outlined,
            action: FilledButton(onPressed: widget.onGoToCrops, child: Text(i18n.t('crops.new'))),
          ),
        ],
      );
    }
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        _AdviceCard(
          land: widget.land,
          advice: _advice,
          onAdvice: (a) => setState(() => _advice = a),
          onEditLand: widget.onEditLand,
          onLogged: _logs.reload,
        ),
        const SizedBox(height: 16),
        _ObservationCard(land: widget.land, onSaved: () => setState(() => _advice = null)),
        const SizedBox(height: 16),
        _LogCard(land: widget.land, onSaved: _logs.reload),
        const SizedBox(height: 16),
        _HistoryCard(landId: widget.land.id, logs: _logs),
      ],
    );
  }
}

class _AdviceCard extends StatefulWidget {
  const _AdviceCard({
    required this.land,
    required this.advice,
    required this.onAdvice,
    required this.onEditLand,
    required this.onLogged,
  });

  final Land land;
  final IrrigationAdvice? advice;
  final ValueChanged<IrrigationAdvice?> onAdvice;
  final VoidCallback onEditLand;
  final Future<void> Function() onLogged;

  @override
  State<_AdviceCard> createState() => _AdviceCardState();
}

class _AdviceCardState extends State<_AdviceCard> {
  late final AgriApi _api = context.read<AgriApi>();
  String _date = todayIso();
  bool _flowering = false;
  PercolationScenario _scenario = PercolationScenario.typical;
  bool _busy = false;
  bool _logging = false;
  bool _logged = false;
  String? _error;

  Future<void> _run() async {
    final i18n = context.i18nRead;
    setState(() {
      _busy = true;
      _error = null;
      _logged = false;
    });
    try {
      widget.onAdvice(await _api.irrigationAdvice(
        widget.land.id,
        on: _date,
        flowering: _flowering,
        scenario: _scenario,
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

  Future<void> _logFollowed(IrrigationAdvice advice) async {
    if (_logged) return;
    final i18n = context.i18nRead;
    setState(() => _logging = true);
    try {
      await _api.addIrrigationLog(
        widget.land.id,
        irrigatedOn: advice.date,
        amountMm: advice.irrigationMm,
        method: IrrigationMethod.awd,
        followedAdvice: true,
      );
      if (!mounted) return;
      setState(() => _logged = true);
      showToast(context, i18n.t('irr.log.saved'));
      unawaited(widget.onLogged());
    } catch (e) {
      if (mounted) {
        showToast(
          context,
          errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong')),
          isError: true,
        );
      }
    } finally {
      if (mounted) setState(() => _logging = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final advice = widget.advice;
    return SectionCard(
      title: i18n.t('irr.title'),
      subtitle: i18n.t('irr.sub'),
      child: FormColumn(
        spacing: 16,
        children: [
          DateField(label: i18n.t('irr.date'), value: _date, onChanged: (v) => setState(() => _date = v)),
          SelectField<PercolationScenario>(
            label: i18n.t('irr.scenario'),
            helper: i18n.t('irr.scenarioHint'),
            value: _scenario,
            items: [
              for (final s in PercolationScenario.values) DropdownMenuItem(value: s, child: Text(i18n.t(s.labelKey))),
            ],
            onChanged: (s) => setState(() => _scenario = s ?? _scenario),
          ),
          DecoratedBox(
            decoration: BoxDecoration(
              color: context.brihi.muted,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: context.scheme.outlineVariant),
            ),
            child: SwitchListTile(
              contentPadding: const EdgeInsets.symmetric(horizontal: 12),
              title: Text(i18n.t('irr.flowering'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
              subtitle: Text(i18n.t('irr.floweringHint'), style: const TextStyle(fontSize: 12)),
              value: _flowering,
              onChanged: (v) => setState(() => _flowering = v),
            ),
          ),
          BusyButton(
            label: _busy ? i18n.t('irr.running') : i18n.t('irr.get'),
            icon: Icons.water_drop_outlined,
            busy: _busy,
            expand: true,
            onPressed: _date.isEmpty ? null : _run,
          ),
          if (_error != null)
            Notice(
              tone: NoticeTone.error,
              message: adviceMessage(i18n, _error!),
              action: _needsLandDetails.hasMatch(_error!)
                  ? OutlinedButton(onPressed: widget.onEditLand, child: Text(i18n.t('common.edit')))
                  : null,
            ),
          if (advice != null)
            IrrigationResult(
              advice: advice,
              land: widget.land,
              logging: _logging,
              logged: _logged,
              onLogFollowed: () => _logFollowed(advice),
            ),
        ],
      ),
    );
  }
}

class _ObservationCard extends StatefulWidget {
  const _ObservationCard({required this.land, required this.onSaved});

  final Land land;
  final VoidCallback onSaved;

  @override
  State<_ObservationCard> createState() => _ObservationCardState();
}

class _ObservationCardState extends State<_ObservationCard> {
  late final AgriApi _api = context.read<AgriApi>();
  final _level = TextEditingController();
  String _date = todayIso();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _level.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final i18n = context.i18nRead;
    final level = parseNum(_level.text);
    if (level == null || level.isNaN) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = await _api.addWaterObservation(widget.land.id, observedOn: _date, zObsMm: level);
      if (!mounted) return;
      showToast(context, '${i18n.t('irr.obs.saved')}. ${i18n.t('irr.obs.result', {'s': i18n.n(result.storeMm, 1)})}');
      _level.clear();
      widget.onSaved();
    } catch (e) {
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
    return SectionCard(
      title: i18n.t('irr.obs.title'),
      subtitle: i18n.t('irr.obs.sub'),
      child: FormColumn(
        children: [
          DateField(label: i18n.t('common.date'), value: _date, onChanged: (v) => setState(() => _date = v)),
          NumberField(
            controller: _level,
            label: i18n.t('irr.obs.z'),
            helper: i18n.t('irr.obs.zHint'),
            hint: '-150',
            signed: true,
            onChanged: (_) => setState(() {}),
          ),
          if (_error != null) Notice(tone: NoticeTone.error, message: _error),
          BusyButton(
            label: i18n.t('common.save'),
            busy: _busy,
            expand: true,
            onPressed: _level.text.trim().isEmpty || _date.isEmpty ? null : _submit,
          ),
        ],
      ),
    );
  }
}

class _LogCard extends StatefulWidget {
  const _LogCard({required this.land, required this.onSaved});

  final Land land;
  final Future<void> Function() onSaved;

  @override
  State<_LogCard> createState() => _LogCardState();
}

class _LogCardState extends State<_LogCard> {
  late final AgriApi _api = context.read<AgriApi>();
  final _amount = TextEditingController();
  final _tube = TextEditingController();
  String _date = todayIso();
  IrrigationMethod _method = IrrigationMethod.awd;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _amount.dispose();
    _tube.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final i18n = context.i18nRead;
    final amount = parseNum(_amount.text);
    if (amount == null || amount.isNaN || amount < 0) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await _api.addIrrigationLog(
        widget.land.id,
        irrigatedOn: _date,
        amountMm: amount,
        method: _method,
        tubeLevelBeforeMm: parseOptionalNum(_tube.text),
      );
      if (!mounted) return;
      showToast(context, i18n.t('irr.log.saved'));
      _amount.clear();
      _tube.clear();
      unawaited(widget.onSaved());
    } catch (e) {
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
    return SectionCard(
      title: i18n.t('irr.log.title'),
      child: FormColumn(
        children: [
          DateField(label: i18n.t('common.date'), value: _date, onChanged: (v) => setState(() => _date = v)),
          NumberField(controller: _amount, label: i18n.t('irr.log.amount'), onChanged: (_) => setState(() {})),
          SelectField<IrrigationMethod>(
            label: i18n.t('irr.log.method'),
            value: _method,
            items: [
              for (final m in IrrigationMethod.values) DropdownMenuItem(value: m, child: Text(i18n.t(m.labelKey))),
            ],
            onChanged: (m) => setState(() => _method = m ?? _method),
          ),
          NumberField(
            controller: _tube,
            label: '${i18n.t('irr.log.tube')} (${i18n.t('common.optional')})',
            signed: true,
          ),
          if (_error != null) Notice(tone: NoticeTone.error, message: _error),
          BusyButton(
            label: i18n.t('common.add'),
            busy: _busy,
            expand: true,
            onPressed: _amount.text.trim().isEmpty ? null : _submit,
          ),
        ],
      ),
    );
  }
}

class _HistoryCard extends StatelessWidget {
  const _HistoryCard({required this.landId, required this.logs});

  final String landId;
  final Resource<List<IrrigationLog>> logs;

  Future<void> _remove(BuildContext context, IrrigationLog log) async {
    final i18n = context.i18nRead;
    final api = context.read<AgriApi>();
    if (!await confirmDestructive(context, title: i18n.t('common.confirmDelete'))) return;
    try {
      await api.deleteIrrigationLog(landId, log.id);
      if (context.mounted) showToast(context, i18n.t('common.deleted'));
      await logs.reload();
    } catch (e) {
      if (context.mounted) {
        showToast(
          context,
          errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong')),
          isError: true,
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return SectionCard(
      title: i18n.t('irr.history'),
      padding: 8,
      child: ListenableBuilder(
        listenable: logs,
        builder: (context, _) {
          final items = logs.data;
          if (items == null) {
            return logs.error != null
                ? ErrorState(error: logs.error!, onRetry: logs.reload)
                : const LoadingView();
          }
          if (items.isEmpty) {
            return Padding(padding: const EdgeInsets.all(8), child: Caption(i18n.t('irr.history.empty')));
          }
          return Column(
            children: [
              for (final log in items)
                ListTile(
                  dense: true,
                  title: Row(
                    children: [
                      Text(i18n.d(log.irrigatedOn), style: const TextStyle(fontWeight: FontWeight.w700)),
                      if (log.followedAdvice) ...[
                        const SizedBox(width: 8),
                        const AppBadge('brihi', tone: BadgeTone.lime),
                      ],
                    ],
                  ),
                  subtitle: Text(
                    '${i18n.n(log.amountMm, 1)} ${i18n.t('unit.mm')} · ${i18n.t(log.method.labelKey)}'
                    '${log.tubeLevelBeforeMm == null ? '' : ' · ${i18n.t('irr.log.tube')}: ${i18n.n(log.tubeLevelBeforeMm, 0)}'}',
                  ),
                  trailing: IconButton(
                    tooltip: i18n.t('common.delete'),
                    icon: const Icon(Icons.delete_outline),
                    onPressed: () => _remove(context, log),
                  ),
                ),
            ],
          );
        },
      ),
    );
  }
}
