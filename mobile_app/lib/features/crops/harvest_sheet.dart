import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/crop_cycle.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/shared/widgets/form_fields.dart';
import 'package:brihi/shared/widgets/toast.dart';

/// Asks for the harvest date and marks [cycle] harvested; resolves to `true` on success.
Future<bool?> showHarvestSheet(BuildContext context, {required String landId, required CropCycle cycle}) =>
    showModalBottomSheet<bool>(
      context: context,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => _HarvestForm(landId: landId, cycle: cycle),
    );

class _HarvestForm extends StatefulWidget {
  const _HarvestForm({required this.landId, required this.cycle});

  final String landId;
  final CropCycle cycle;

  @override
  State<_HarvestForm> createState() => _HarvestFormState();
}

class _HarvestFormState extends State<_HarvestForm> {
  String _date = todayIso();
  bool _busy = false;

  Future<void> _submit() async {
    final i18n = context.i18nRead;
    final api = context.read<AgriApi>();
    setState(() => _busy = true);
    try {
      await api.harvestCycle(widget.landId, widget.cycle.id, _date);
      if (!mounted) return;
      showToast(context, i18n.t('crops.harvested'));
      Navigator.pop(context, true);
    } catch (e) {
      if (!mounted) return;
      showToast(
        context,
        errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong')),
        isError: true,
      );
      setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 20),
      child: FormColumn(
        children: [
          Text(i18n.t('crops.harvest'), style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
          DateField(label: i18n.t('crops.harvestedOn'), value: _date, onChanged: (v) => setState(() => _date = v)),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: _busy ? null : () => Navigator.pop(context),
                  child: Text(i18n.t('common.cancel')),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: BusyButton(
                  label: i18n.t('common.save'),
                  icon: Icons.check_circle_outline,
                  busy: _busy,
                  onPressed: _date.isEmpty ? null : _submit,
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
