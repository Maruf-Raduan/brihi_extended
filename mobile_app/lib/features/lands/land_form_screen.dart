import 'dart:async';

import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/lands_store.dart';
import 'package:brihi/data/models/enums.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/data/models/reference.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/aez_widgets.dart';
import 'package:brihi/shared/widgets/busy_button.dart';
import 'package:brihi/shared/widgets/form_fields.dart';
import 'package:brihi/shared/widgets/notice.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/toast.dart';

const _stepKeys = ['lands.step.location', 'lands.step.field', 'lands.step.water'];
const _lastStep = 2;
const _zoneLookupDelay = Duration(milliseconds: 450);

/// Three short steps (location, field, soil & water) to add a land, or to edit [land].
class LandFormScreen extends StatefulWidget {
  const LandFormScreen({super.key, this.land});

  final Land? land;

  @override
  State<LandFormScreen> createState() => _LandFormScreenState();
}

class _LandFormScreenState extends State<LandFormScreen> {
  late final AgriApi _api = context.read<AgriApi>();
  late final Resource<List<SoilType>> _soils = Resource(_api.listSoilTypes);

  late final _name = TextEditingController(text: widget.land?.name);
  late final _area = TextEditingController(text: _text(widget.land?.areaDecimal));
  late final _lat = TextEditingController(text: _text(widget.land?.latitude));
  late final _lon = TextEditingController(text: _text(widget.land?.longitude));
  late final _bund = TextEditingController(text: _text(widget.land?.bundHeightMm));
  late final _perc = TextEditingController(text: _text(widget.land?.percolationMmDay));
  late final _elev = TextEditingController(text: _text(widget.land?.elevationM));
  late LandType? _landType = widget.land?.landType;
  late String? _soilId = widget.land?.soilTypeId;

  int _step = 0;
  bool _busy = false;
  bool _locating = false;
  String? _error;
  AezLookup? _aez;
  bool _aezChecking = false;
  Timer? _zoneTimer;
  int _zoneRequest = 0;

  bool get _isEdit => widget.land != null;

  static String _text(num? v) => v == null ? '' : '$v';

  List<bool> get _stepValid => [
        _name.text.trim().isNotEmpty && isValidNumber(_lat.text) && isValidNumber(_lon.text),
        isValidNumber(_area.text),
        true,
      ];

  bool _canReach(int step) => _stepValid.take(step).every((ok) => ok);

  @override
  void initState() {
    super.initState();
    // start loading the soil list now and redraw when it arrives (it was only read in build, so it never showed up)
    _soils.addListener(_onSoils);
    if (_isEdit) _scheduleZoneLookup();
  }

  void _onSoils() {
    if (mounted) setState(() {});
  }

  @override
  void dispose() {
    _zoneTimer?.cancel();
    _soils
      ..removeListener(_onSoils)
      ..dispose();
    for (final c in [_name, _area, _lat, _lon, _bund, _perc, _elev]) {
      c.dispose();
    }
    super.dispose();
  }

  /// Debounced zone lookup while the coordinates are valid.
  void _scheduleZoneLookup() {
    _zoneTimer?.cancel();
    final lat = parseNum(_lat.text);
    final lon = parseNum(_lon.text);
    if (lat == null || lon == null || lat.isNaN || lon.isNaN) {
      setState(() => _aez = null);
      return;
    }
    final request = ++_zoneRequest;
    _zoneTimer = Timer(_zoneLookupDelay, () async {
      if (!mounted) return;
      setState(() => _aezChecking = true);
      AezLookup? result;
      try {
        result = await _api.lookupAez(lat, lon);
      } catch (_) {
        result = null;
      }
      if (!mounted || request != _zoneRequest) return;
      setState(() {
        _aez = result;
        _aezChecking = false;
      });
    });
  }

  void _goTo(int step) {
    if (step == _step || !_canReach(step)) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _error = null;
      _step = step;
    });
  }

  Future<void> _fillFromGps() async {
    final i18n = context.i18nRead;
    setState(() => _locating = true);
    try {
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) permission = await Geolocator.requestPermission();
      if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) {
        throw StateError('permission denied');
      }
      final position = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, timeLimit: Duration(seconds: 15)),
      );
      _lat.text = position.latitude.toStringAsFixed(6);
      _lon.text = position.longitude.toStringAsFixed(6);
      _scheduleZoneLookup();
    } catch (_) {
      if (mounted) showToast(context, i18n.t('lands.form.locationDenied'), isError: true);
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  Future<void> _next() async {
    if (_step < _lastStep) {
      if (_stepValid[_step]) {
        _goTo(_step + 1);
      } else if (_step == 0) {
        setState(() => _error = context.i18nRead.t('lands.form.coordsHint'));
      }
      return;
    }
    await _save();
  }

  Future<void> _save() async {
    final i18n = context.i18nRead;
    final lands = context.read<LandsStore>();
    final input = LandInput(
      name: _name.text.trim(),
      latitude: parseNum(_lat.text)!,
      longitude: parseNum(_lon.text)!,
      areaDecimal: parseNum(_area.text)!,
      landType: _landType,
      soilTypeId: _soilId,
      bundHeightMm: parseOptionalNum(_bund.text),
      percolationMmDay: parseOptionalNum(_perc.text),
      elevationM: parseOptionalNum(_elev.text),
    );
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      if (_isEdit) {
        await _api.updateLand(widget.land!.id, input);
      } else {
        await _api.createLand(input);
      }
      unawaited(lands.reload());
      if (!mounted) return;
      showToast(context, i18n.t(_isEdit ? 'lands.updated' : 'lands.created'));
      context.pop(true);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = errorText(
            e,
            networkMessage: i18n.t('common.networkError'),
            fallback: i18n.t('common.somethingWrong'),
          ));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final valid = _stepValid;
    return Scaffold(
      appBar: AppBar(title: Text(_isEdit ? i18n.t('common.edit') : i18n.t('lands.new'))),
      body: Column(
        children: [
          _StepHeader(current: _step, valid: valid, canReach: _canReach, onSelect: _goTo),
          Expanded(
            child: SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  switch (_step) {
                    0 => _locationStep(i18n),
                    1 => _fieldStep(i18n),
                    _ => _waterStep(i18n),
                  },
                  if (_error != null) ...[const SizedBox(height: 14), Notice(tone: NoticeTone.error, message: _error)],
                ],
              ),
            ),
          ),
          _buildFooter(i18n, valid),
        ],
      ),
    );
  }

  Widget _buildFooter(I18n i18n, List<bool> valid) {
    final isLast = _step == _lastStep;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
        child: Row(
          children: [
            Expanded(
              child: OutlinedButton(
                onPressed: _busy ? null : (_step == 0 ? () => context.pop() : () => _goTo(_step - 1)),
                child: Text(_step == 0 ? i18n.t('common.cancel') : i18n.t('common.back')),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: BusyButton(
                label: isLast ? i18n.t('common.save') : i18n.t('common.next'),
                busy: _busy,
                onPressed: (isLast ? valid.every((ok) => ok) : valid[_step]) ? _next : null,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _locationStep(I18n i18n) {
    return FormColumn(
      children: [
        TextField(
          controller: _name,
          maxLength: 120,
          textCapitalization: TextCapitalization.words,
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(labelText: i18n.t('lands.form.name'), helperText: i18n.t('lands.form.name.hint')),
        ),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: NumberField(
                controller: _lat,
                label: i18n.t('lands.form.lat'),
                hint: '24.600000',
                signed: true,
                onChanged: (_) {
                  setState(() {});
                  _scheduleZoneLookup();
                },
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: NumberField(
                controller: _lon,
                label: i18n.t('lands.form.lon'),
                hint: '90.400000',
                signed: true,
                onChanged: (_) {
                  setState(() {});
                  _scheduleZoneLookup();
                },
              ),
            ),
          ],
        ),
        Align(
          alignment: Alignment.centerLeft,
          child: OutlinedButton.icon(
            onPressed: _locating ? null : _fillFromGps,
            icon: _locating
                ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.my_location),
            label: Text(_locating ? i18n.t('lands.form.locating') : i18n.t('lands.form.useLocation')),
          ),
        ),
        Caption(i18n.t('lands.form.coordsHint')),
        if (_aezChecking)
          Caption(i18n.t('lands.zone.checking'))
        else if (_aez != null)
          AezNotice(lookup: _aez!),
      ],
    );
  }

  Widget _fieldStep(I18n i18n) {
    return FormColumn(
      children: [
        NumberField(
          controller: _area,
          label: i18n.t('lands.form.area'),
          helper: i18n.t('lands.form.area.hint'),
          onChanged: (_) => setState(() {}),
        ),
        SelectField<LandType?>(
          label: '${i18n.t('lands.form.landType')} (${i18n.t('common.optional')})',
          value: _landType,
          items: [
            DropdownMenuItem(value: null, child: Text(i18n.t('landType.unknown'))),
            for (final type in LandType.values) DropdownMenuItem(value: type, child: Text(i18n.t(type.labelKey))),
          ],
          onChanged: (v) => setState(() => _landType = v),
        ),
      ],
    );
  }

  Widget _waterStep(I18n i18n) {
    final soils = _soils.data ?? const <SoilType>[];
    return FormColumn(
      children: [
        Text(i18n.t('lands.step.waterNote'), style: TextStyle(color: context.brihi.mutedForeground)),
        SelectField<String?>(
          label: i18n.t('lands.form.soil'),
          helper: i18n.t('lands.form.soilHint'),
          value: soils.any((s) => s.id == _soilId) ? _soilId : null,
          items: [
            DropdownMenuItem(value: null, child: Text(i18n.t('landType.unknown'))),
            for (final soil in soils) DropdownMenuItem(value: soil.id, child: Text(i18n.tx('soil.${soil.id}', soil.displayName))),
          ],
          onChanged: (v) => setState(() => _soilId = v),
        ),
        NumberField(
          controller: _bund,
          label: i18n.t('lands.form.bund'),
          helper: i18n.t('lands.form.bundHint'),
          hint: '100',
        ),
        NumberField(controller: _elev, label: i18n.t('lands.form.elevation'), signed: true),
        NumberField(
          controller: _perc,
          label: i18n.t('lands.form.perc'),
          helper: i18n.t('lands.form.percHint'),
        ),
      ],
    );
  }
}

class _StepHeader extends StatelessWidget {
  const _StepHeader({required this.current, required this.valid, required this.canReach, required this.onSelect});

  final int current;
  final List<bool> valid;
  final bool Function(int) canReach;
  final ValueChanged<int> onSelect;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final scheme = context.scheme;
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              for (var i = 0; i < _stepKeys.length; i++) ...[
                _StepDot(
                  index: i,
                  current: i == current,
                  done: i < current && valid[i],
                  enabled: canReach(i),
                  label: i18n.t(_stepKeys[i]),
                  onTap: () => onSelect(i),
                ),
                if (i < _stepKeys.length - 1)
                  Expanded(
                    child: Container(
                      height: 1.5,
                      margin: const EdgeInsets.symmetric(horizontal: 8),
                      color: i < current ? scheme.primary : scheme.outlineVariant,
                    ),
                  ),
              ],
            ],
          ),
          const SizedBox(height: 8),
          Caption(i18n.t('lands.step.of', {'n': i18n.n(current + 1, 0), 'total': i18n.n(_stepKeys.length, 0)})),
        ],
      ),
    );
  }
}

class _StepDot extends StatelessWidget {
  const _StepDot({
    required this.index,
    required this.current,
    required this.done,
    required this.enabled,
    required this.label,
    required this.onTap,
  });

  final int index;
  final bool current;
  final bool done;
  final bool enabled;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final scheme = context.scheme;
    final Color background = current ? scheme.primary : (done ? scheme.primary.withValues(alpha: 0.12) : scheme.secondary);
    final Color foreground = current ? scheme.onPrimary : (done ? scheme.primary : context.brihi.mutedForeground);
    return InkWell(
      borderRadius: BorderRadius.circular(99),
      onTap: enabled ? onTap : null,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          CircleAvatar(
            radius: 14,
            backgroundColor: background,
            child: done
                ? Icon(Icons.check, size: 16, color: foreground)
                : Text(i18n.n(index + 1, 0), style: TextStyle(color: foreground, fontWeight: FontWeight.w800, fontSize: 12)),
          ),
          if (current) ...[
            const SizedBox(width: 6),
            Text(label, style: const TextStyle(fontWeight: FontWeight.w700)),
          ],
        ],
      ),
    );
  }
}
