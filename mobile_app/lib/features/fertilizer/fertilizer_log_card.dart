import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/fertilizer.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/features/fertilizer/fertilizer_advice_card.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/shared/widgets/confirm_dialog.dart';
import 'package:brihi/shared/widgets/form_fields.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/states.dart';
import 'package:brihi/shared/widgets/toast.dart';

// Suggestions for the material name (free text). Chemical names match the engine's conversion table; organic names are
// the manures listed in FRG-2024 Appendix 4 (p.213). Same lists as the web app.
const _chemicalMaterials = [
  'Urea',
  'TSP or DAP',
  'Potassium chloride (MoP)',
  'Gypsum',
  'Zinc sulphate monohydrate',
  'Diammonium phosphate (DAP)',
  'Triple super phosphate (TSP)',
];
/// FRG-2024 Appendix 6 (p.214): kg of N, P, K that one tonne of each manure supplies to the crop (after
/// mineralization). Pre-fills N, P, K for an organic log; the backend applies the same table when they are left empty.
const Map<String, List<double?>> _organicSupply = {
  'Cowdung (decomposed)': [5.0, 1.5, 2.3],
  'Farmyard manure': [3.0, 0.7, 2.5],
  'Poultry manure (decomposed)': [6.0, 3.5, 4.8],
  'Compost (rural)': [2.5, 1.0, 3.0],
  'Mustard oilcake': [25.5, 4.0, 5.0],
  'Linseed oilcake': [28.0, 3.0, 5.0],
  'Sesame oilcake': [31.5, 4.5, 5.0],
  'Groundnut oilcake': [36.0, 3.5, 5.5],
  'Bone meal': [19.5, 52.0, null],
  'Dried blood': [59.5, 2.5, 3.0],
  'Dhaincha (Sesbania)': [2.5, 0.3, 2.0],
  'Mungbean residues': [4.5, 0.5, 4.5],
  'Rice straw': [2.0, 0.5, 6.5],
  'Wheat straw': [3.0, 0.5, 5.5],
};
final List<String> _organicMaterials = _organicSupply.keys.toList();

/// N, P, K (kg) that [amountKg] of a listed manure supplies; null if the manure is not in the table.
Map<String, double?>? organicNutrientFill(String name, double? amountKg) {
  final key = _organicSupply.keys.where((k) => k.toLowerCase() == name.trim().toLowerCase()).firstOrNull;
  if (key == null || amountKg == null || amountKg.isNaN || amountKg <= 0) return null;
  final rates = _organicSupply[key]!;
  double? kg(double? perT) => perT == null ? null : (perT * amountKg / 1000 * 1000).round() / 1000;
  return {'N': kg(rates[0]), 'P': kg(rates[1]), 'K': kg(rates[2])};
}
const _purposes = ['basal', 'top_dress_1', 'top_dress_2', 'top_dress_3'];

class FertilizerLogForm extends StatefulWidget {
  const FertilizerLogForm({super.key, required this.land, required this.onSaved});

  final Land land;
  final Future<void> Function() onSaved;

  @override
  State<FertilizerLogForm> createState() => _FertilizerLogFormState();
}

class _FertilizerLogFormState extends State<FertilizerLogForm> {
  late final AgriApi _api = context.read<AgriApi>();
  final _name = TextEditingController();
  final _amount = TextEditingController();
  final _nutrients = {for (final k in soilTestNutrients) k: TextEditingController()};
  String _date = todayIso();
  bool _organic = false;
  bool _nutEdited = false; // the farmer typed N/P/K: stop pre-filling
  bool _autoFilled = false;
  String? _purpose;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _amount.dispose();
    for (final c in _nutrients.values) {
      c.dispose();
    }
    super.dispose();
  }

  /// Fill N, P, K from the guide's table while the farmer has not typed them.
  void _refill() {
    if (!_organic || _nutEdited) return;
    final fill = organicNutrientFill(_name.text, parseOptionalNum(_amount.text));
    _autoFilled = fill != null;
    for (final k in const ['N', 'P', 'K']) {
      final v = fill?[k];
      _nutrients[k]?.text = v == null ? '' : _plain(v);
    }
  }

  static String _plain(double v) => v == v.roundToDouble() ? v.toStringAsFixed(0) : v.toString();

  bool get _canSubmit => _name.text.trim().isNotEmpty && _amount.text.trim().isNotEmpty;

  Future<void> _submit() async {
    final i18n = context.i18nRead;
    final amount = parseNum(_amount.text);
    if (amount == null || amount.isNaN || amount <= 0) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final saved = await _api.addFertilizerLog(
        widget.land.id,
        FertilizerLogInput(
          appliedOn: _date,
          organic: _organic,
          materialName: _name.text.trim(),
          amountKg: amount,
          purpose: _purpose,
          nutrientsKg: _organic
              ? {for (final e in _nutrients.entries) e.key: parseOptionalNum(e.value.text)}
              : const {},
        ),
      );
      if (!mounted) return;
      final basis = saved.nutrientBasis;
      showToast(context, basis == null ? i18n.t('fert.log.saved') : '${i18n.t('fert.log.saved')}\n$basis');
      _name.clear();
      _amount.clear();
      for (final c in _nutrients.values) {
        c.clear();
      }
      _nutEdited = false;
      _autoFilled = false;
      await widget.onSaved();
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
      title: i18n.t('fert.log.title'),
      subtitle: i18n.t('fert.log.nutrientsHint'),
      child: FormColumn(
        children: [
          DateField(label: i18n.t('common.date'), value: _date, onChanged: (v) => setState(() => _date = v)),
          SegmentedButton<bool>(
            showSelectedIcon: false,
            segments: [
              ButtonSegment(value: false, label: Text(i18n.t('fert.log.chemical'))),
              ButtonSegment(value: true, label: Text(i18n.t('fert.log.organic'))),
            ],
            selected: {_organic},
            onSelectionChanged: (s) => setState(() {
              _organic = s.first;
              _refill();
            }),
          ),
          _MaterialField(
            controller: _name,
            organic: _organic,
            onChanged: () => setState(() {
              _nutEdited = false; // a new material: fill again
              _refill();
            }),
          ),
          NumberField(
            controller: _amount,
            label: i18n.t('fert.log.amount'),
            onChanged: (_) => setState(_refill),
          ),
          SelectField<String?>(
            label: '${i18n.t('fert.log.purpose')} (${i18n.t('common.optional')})',
            value: _purpose,
            items: [
              DropdownMenuItem(value: null, child: Text(i18n.t('common.none'))),
              for (final p in _purposes) DropdownMenuItem(value: p, child: Text(i18n.t('fert.log.purpose.$p'))),
            ],
            onChanged: (p) => setState(() => _purpose = p),
          ),
          if (_organic) ...[
            for (final k in soilTestNutrients)
              NumberField(
                controller: _nutrients[k]!,
                label: '$k (${i18n.t('unit.kg')})',
                onChanged: (_) => setState(() {
                  _nutEdited = true;
                  _autoFilled = false;
                }),
              ),
            if (_autoFilled && !_nutEdited) Caption(i18n.t('fert.log.autoFilled')),
          ],
          if (_error != null) Notice(tone: NoticeTone.error, message: _error),
          BusyButton(
            label: i18n.t('common.add'),
            busy: _busy,
            expand: true,
            onPressed: _canSubmit ? _submit : null,
          ),
        ],
      ),
    );
  }
}

/// Free text with fertilizer names as suggestions.
class _MaterialField extends StatefulWidget {
  const _MaterialField({required this.controller, required this.organic, required this.onChanged});

  final TextEditingController controller;
  final bool organic;
  final VoidCallback onChanged;

  @override
  State<_MaterialField> createState() => _MaterialFieldState();
}

class _MaterialFieldState extends State<_MaterialField> {
  final _focus = FocusNode();

  @override
  void dispose() {
    _focus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return RawAutocomplete<String>(
      textEditingController: widget.controller,
      focusNode: _focus,
      optionsBuilder: (value) {
        final query = value.text.trim().toLowerCase();
        return (widget.organic ? _organicMaterials : _chemicalMaterials).where((m) => m.toLowerCase().contains(query));
      },
      onSelected: (_) => widget.onChanged(),
      fieldViewBuilder: (context, textController, focusNode, _) => TextField(
        controller: textController,
        focusNode: focusNode,
        onChanged: (_) => widget.onChanged(),
        // phones keep the focus (and the suggestion list) on an outside tap unless told otherwise
        onTapOutside: (_) => focusNode.unfocus(),
        decoration: InputDecoration(labelText: i18n.t('fert.log.name'), helperText: i18n.t(widget.organic ? 'fert.log.nameHintOrganic' : 'fert.log.nameHint')),
      ),
      optionsViewBuilder: (context, onSelected, options) => Align(
        alignment: Alignment.topLeft,
        // taps on a suggestion belong to the field, so choosing one does not count as an outside tap
        child: TextFieldTapRegion(
          child: Material(
            elevation: 4,
            borderRadius: BorderRadius.circular(12),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxHeight: 220, maxWidth: 360),
              child: ListView(
                padding: EdgeInsets.zero,
                shrinkWrap: true,
                children: [
                  for (final option in options)
                    ListTile(dense: true, title: Text(option), onTap: () => onSelected(option)),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class FertilizerLogHistory extends StatelessWidget {
  const FertilizerLogHistory({super.key, required this.landId, required this.logs});

  final String landId;
  final Resource<List<FertilizerLog>> logs;

  Future<void> _remove(BuildContext context, FertilizerLog log) async {
    final i18n = context.i18nRead;
    final api = context.read<AgriApi>();
    if (!await confirmDestructive(context, title: i18n.t('common.confirmDelete'))) return;
    try {
      await api.deleteFertilizerLog(landId, log.id);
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

  String _nutrientSummary(I18n i18n, FertilizerLog log) => log.nutrientsKg.entries
      .where((e) => e.value > 0)
      .map((e) => '${e.key} ${i18n.n(e.value, 2)}')
      .join(' · ');

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return SectionCard(
      title: i18n.t('fert.history'),
      padding: 8,
      child: ListenableBuilder(
        listenable: logs,
        builder: (context, _) {
          final items = logs.data;
          if (items == null) {
            return logs.error != null ? ErrorState(error: logs.error!, onRetry: logs.reload) : const LoadingView();
          }
          if (items.isEmpty) {
            return Padding(padding: const EdgeInsets.all(8), child: Caption(i18n.t('fert.history.empty')));
          }
          return Column(
            children: [
              for (final log in items)
                ListTile(
                  dense: true,
                  title: Text(log.materialName, style: const TextStyle(fontWeight: FontWeight.w700)),
                  subtitle: Text(
                    [
                      i18n.d(log.appliedOn),
                      '${i18n.n(log.amountKg, 2)} ${i18n.t('unit.kg')}',
                      if (log.purpose != null) i18n.tx('fert.log.purpose.${log.purpose}', log.purpose),
                      _nutrientSummary(i18n, log),
                    ].where((s) => s.isNotEmpty).join(' · '),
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
