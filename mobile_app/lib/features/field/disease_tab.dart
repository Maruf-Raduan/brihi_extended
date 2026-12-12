import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/field.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/states.dart';
import 'package:brihi/shared/widgets/toast.dart';

const _levelColor = {'g': Color(0xFF16A34A), 'y': Color(0xFFF59E0B), 'r': Color(0xFFDC2626)};
const _places = [(0.14, 0.16), (0.86, 0.16), (0.5, 0.5), (0.14, 0.84), (0.86, 0.84)];
const _signIcons = {
  'spot': Icons.blur_on_rounded,
  'burn': Icons.local_fire_department_rounded,
  'yellow': Icons.eco_rounded,
  'bug': Icons.bug_report_rounded,
};
const _signColors = {'spot': Color(0xFF8B5A2B), 'burn': Color(0xFFC08A2E), 'yellow': Color(0xFFE8B830), 'bug': Color(0xFF3B2A1A)};
const _maxTubeCm = 60.0;
const _awdTriggerMm = -150.0;

/// Leaf check: a short walk over five places, then (when something looks wrong) one leaf photo.
class DiseaseTab extends StatefulWidget {
  const DiseaseTab({super.key, required this.land});

  final Land land;

  @override
  State<DiseaseTab> createState() => _DiseaseTabState();
}

class _DiseaseTabState extends State<DiseaseTab> with AutomaticKeepAliveClientMixin {
  late final AgriApi _api = context.read<AgriApi>();
  late final Resource<List<DiseaseReport>> _history = Resource(() => _api.diseaseReports(widget.land.id));
  late final Resource<SatelliteObservation> _field = Resource(() => _api.satellite(widget.land.id));

  @override
  bool get wantKeepAlive => true;

  @override
  void dispose() {
    _history.dispose();
    _field.dispose();
    super.dispose();
  }

  Future<void> _walk(String? parent) async {
    final done = await Navigator.of(context).push<bool>(MaterialPageRoute(
      fullscreenDialog: true,
      builder: (_) => ScoutWalk(api: _api, landId: widget.land.id, parentId: parent),
    ));
    if (done == true) await _history.reload();
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    final i18n = context.i18n;
    return RefreshIndicator(
      onRefresh: _history.reload,
      child: ListenableBuilder(
        listenable: Listenable.merge([_history, _field]),
        builder: (context, _) {
          final reports = _history.data;
          if (reports == null) {
            return ListView(padding: const EdgeInsets.all(16), children: [
              if (_history.error != null) ErrorState(error: _history.error!, onRetry: _history.reload) else const LoadingView(),
            ]);
          }
          final answered = {for (final r in reports) r.parentId};
          return ListView(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
            children: [
              if (_field.data?.inspect ?? false) ...[
                _Banner(icon: Icons.satellite_alt_rounded, text: i18n.t('leaf.satellite')),
                const SizedBox(height: 12),
              ],
              _StartCard(onStart: () => _walk(null)),
              const SizedBox(height: 16),
              for (final r in reports) ...[
                _ReportCard(
                  report: r,
                  waiting: r.followUpOn != null && !answered.contains(r.id),
                  onFollow: () => _walk(r.id),
                ),
                const SizedBox(height: 12),
              ],
              Text(i18n.t('leaf.note'), style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground)),
            ],
          );
        },
      ),
    );
  }
}

class _Banner extends StatelessWidget {
  const _Banner({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: scheme.errorContainer, borderRadius: BorderRadius.circular(AppTheme.radius)),
      child: Row(children: [
        Icon(icon, color: scheme.onErrorContainer),
        const SizedBox(width: 12),
        Expanded(child: Text(text, style: TextStyle(color: scheme.onErrorContainer, fontWeight: FontWeight.w600))),
      ]),
    );
  }
}

class _StartCard extends StatelessWidget {
  const _StartCard({required this.onStart});

  final VoidCallback onStart;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(AppTheme.radius + 4),
        gradient: const LinearGradient(
          colors: [Color(0xFF166534), Color(0xFF15803D), Color(0xFF65A30D)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
      ),
      child: Row(children: [
        Container(
          width: 52,
          height: 52,
          decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.18), borderRadius: BorderRadius.circular(14)),
          child: const Icon(Icons.directions_walk_rounded, color: Colors.white, size: 28),
        ),
        const SizedBox(width: 14),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(i18n.t('leaf.walk.title'), style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w800, fontSize: 16)),
            const SizedBox(height: 4),
            Text(i18n.t('leaf.walk.look'), style: TextStyle(color: Colors.white.withValues(alpha: 0.85), fontSize: 13)),
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: onStart,
              style: FilledButton.styleFrom(backgroundColor: Colors.white, foregroundColor: const Color(0xFF166534)),
              icon: const Icon(Icons.play_arrow_rounded),
              label: Text(i18n.t('leaf.walk.start')),
            ),
          ]),
        ),
      ]),
    );
  }
}

class _ReportCard extends StatelessWidget {
  const _ReportCard({required this.report, required this.waiting, required this.onFollow});

  final DiseaseReport report;
  final bool waiting;
  final VoidCallback onFollow;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final r = report;
    final muted = context.brihi.mutedForeground;
    final healthy = r.disease == 'healthy';
    final advice = i18n.lang == Lang.bn ? r.adviceBn : r.adviceEn;
    final bytes = _photoBytes(r.image);
    final due = r.followUpOn != null && r.followUpOn!.compareTo(todayIso()) <= 0;
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        if (bytes != null) Image.memory(bytes, height: 170, fit: BoxFit.cover, semanticLabel: i18n.t('leaf.photo')),
        Padding(
          padding: const EdgeInsets.all(16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Icon(healthy ? Icons.check_circle_rounded : Icons.coronavirus_rounded,
                  color: healthy ? context.brihi.success : context.brihi.warning),
              const SizedBox(width: 10),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(i18n.tx('leaf.disease.${r.disease}'), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
                  Text(i18n.d(r.createdAt, withTime: true), style: TextStyle(fontSize: 12, color: muted)),
                ]),
              ),
              if (r.spots != null) _MiniMap(spots: r.spots!),
            ]),
            const SizedBox(height: 10),
            Wrap(spacing: 6, runSpacing: 6, children: [
              if (r.image != null) _Chip(text: i18n.tx('leaf.confidence.${r.confidence}'), warn: r.confidence != 'high'),
              if (r.spread != null) _Chip(text: i18n.tx('leaf.spread.${r.spread}')),
              if (r.change != null) _Chip(text: i18n.tx('leaf.change.${r.change}'), warn: r.change == 'worse'),
            ]),
            if (r.seen.isNotEmpty) ...[const SizedBox(height: 10), Text(r.seen)],
            if (r.disease == 'unsure' && r.sign == 'bug') ...[
              const SizedBox(height: 8),
              Text(i18n.t('leaf.pest'), style: const TextStyle(fontWeight: FontWeight.w600)),
            ],
            if (advice.isNotEmpty) ...[
              const SizedBox(height: 12),
              Text(i18n.t('leaf.advice'), style: const TextStyle(fontWeight: FontWeight.w700)),
              const SizedBox(height: 4),
              for (final step in advice)
                Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Padding(padding: const EdgeInsets.only(top: 7, right: 8), child: CircleAvatar(radius: 2.5, backgroundColor: muted)),
                    Expanded(child: Text(step)),
                  ]),
                ),
            ],
            const SizedBox(height: 8),
            Text(i18n.tx('leaf.action.${r.action}'), style: const TextStyle(fontWeight: FontWeight.w600)),
            if (waiting && r.followUpOn != null) ...[
              const SizedBox(height: 12),
              Row(children: [
                Icon(Icons.event_rounded, size: 18, color: due ? context.scheme.error : muted),
                const SizedBox(width: 6),
                Expanded(
                  child: Text('${i18n.t('leaf.followOn')} ${i18n.d(r.followUpOn)}',
                      style: TextStyle(color: due ? context.scheme.error : muted, fontWeight: due ? FontWeight.w700 : null)),
                ),
              ]),
              const SizedBox(height: 8),
              OutlinedButton.icon(onPressed: onFollow, icon: const Icon(Icons.directions_walk_rounded), label: Text(i18n.t('leaf.follow'))),
            ],
          ]),
        ),
      ]),
    );
  }
}

Uint8List? _photoBytes(String? url) {
  if (url == null || url.isEmpty) return null;
  try {
    return url.startsWith('data:') ? UriData.parse(url).contentAsBytes() : base64Decode(url);
  } catch (_) {
    return null;
  }
}

class _Chip extends StatelessWidget {
  const _Chip({required this.text, this.warn = false});

  final String text;
  final bool warn;

  @override
  Widget build(BuildContext context) {
    final color = warn ? context.brihi.warning : context.scheme.primary;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(99)),
      child: Text(text, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: color)),
    );
  }
}

class _MiniMap extends StatelessWidget {
  const _MiniMap({required this.spots});

  final List<String> spots;

  @override
  Widget build(BuildContext context) => SizedBox(width: 64, height: 48, child: FieldMap(spots: spots, small: true));
}

/// The field from above with the five places to stop at.
class FieldMap extends StatelessWidget {
  const FieldMap({super.key, required this.spots, this.onPick, this.picked, this.small = false});

  final List<String?> spots;
  final ValueChanged<int>? onPick;
  final int? picked;
  final bool small;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final next = spots.indexOf(null);
    final dot = small ? 12.0 : 46.0;
    return ClipRRect(
      borderRadius: BorderRadius.circular(small ? 8 : 20),
      child: DecoratedBox(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            colors: [Color(0xFF4D8A3C), Color(0xFF3F7A33), Color(0xFF346A2B)],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
        ),
        child: LayoutBuilder(builder: (context, box) {
          return Stack(children: [
            Positioned.fill(child: CustomPaint(painter: _RowsPainter(small: small))),
            for (var i = 0; i < _places.length; i++)
              Positioned(
                left: box.maxWidth * _places[i].$1 - dot / 2,
                top: box.maxHeight * _places[i].$2 - dot / 2,
                child: _Spot(
                  size: dot,
                  number: i18n.n(i + 1, 0),
                  level: spots[i],
                  isNext: onPick != null && i == next && picked == null,
                  isPicked: picked == i,
                  small: small,
                  label: '${i18n.t('leaf.spot')} ${i18n.n(i + 1, 0)}${spots[i] != null ? ': ${i18n.t('leaf.level.${spots[i]}')}' : ''}',
                  onTap: onPick == null ? null : () => onPick!(i),
                ),
              ),
          ]);
        }),
      ),
    );
  }
}

class _RowsPainter extends CustomPainter {
  const _RowsPainter({required this.small});

  final bool small;

  @override
  void paint(Canvas canvas, Size size) {
    final rows = Paint()
      ..color = Colors.white.withValues(alpha: 0.10)
      ..strokeWidth = 2;
    for (var x = 0.0; x < size.width; x += small ? 6 : 14) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), rows);
    }
    final inset = small ? 3.0 : 12.0;
    final bund = Paint()
      ..color = Colors.white.withValues(alpha: 0.4)
      ..style = PaintingStyle.stroke
      ..strokeWidth = small ? 1 : 2;
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTRB(inset, inset, size.width - inset, size.height - inset), const Radius.circular(10)), bund);
  }

  @override
  bool shouldRepaint(covariant _RowsPainter old) => old.small != small;
}

class _Spot extends StatefulWidget {
  const _Spot({
    required this.size,
    required this.number,
    required this.level,
    required this.isNext,
    required this.isPicked,
    required this.small,
    required this.label,
    this.onTap,
  });

  final double size;
  final String number, label;
  final String? level;
  final bool isNext, isPicked, small;
  final VoidCallback? onTap;

  @override
  State<_Spot> createState() => _SpotState();
}

class _SpotState extends State<_Spot> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400));

  @override
  void initState() {
    super.initState();
    _sync();
  }

  @override
  void didUpdateWidget(covariant _Spot old) {
    super.didUpdateWidget(old);
    _sync();
  }

  void _sync() {
    final reduce = WidgetsBinding.instance.platformDispatcher.accessibilityFeatures.disableAnimations;
    if (widget.isNext && !reduce) {
      if (!_pulse.isAnimating) _pulse.repeat();
    } else {
      _pulse.stop();
      _pulse.value = 0;
    }
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final level = widget.level;
    final fill = level == null ? Colors.white.withValues(alpha: 0.95) : _levelColor[level]!;
    final child = widget.small
        ? null
        : level != null
            ? const Icon(Icons.check_rounded, color: Colors.white, size: 24)
            : Text(widget.number, style: const TextStyle(fontWeight: FontWeight.w800, color: Color(0xFF1E293B), fontSize: 16));
    return Semantics(
      button: widget.onTap != null,
      selected: widget.isPicked,
      label: widget.label,
      excludeSemantics: true,
      child: GestureDetector(
        onTap: widget.onTap,
        child: AnimatedBuilder(
          animation: _pulse,
          builder: (context, _) => Stack(alignment: Alignment.center, clipBehavior: Clip.none, children: [
            if (widget.isNext)
              Transform.scale(
                scale: 1 + _pulse.value * 0.7,
                child: Container(
                  width: widget.size,
                  height: widget.size,
                  decoration: BoxDecoration(shape: BoxShape.circle, color: Colors.white.withValues(alpha: 0.6 * (1 - _pulse.value))),
                ),
              ),
            AnimatedScale(
              scale: widget.isPicked ? 1.12 : 1,
              duration: const Duration(milliseconds: 160),
              child: Container(
                width: widget.size,
                height: widget.size,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: fill,
                  border: widget.isPicked ? Border.all(color: Colors.white, width: 4) : null,
                  boxShadow: widget.small ? null : const [BoxShadow(color: Color(0x40000000), blurRadius: 8, offset: Offset(0, 3))],
                ),
                child: child,
              ),
            ),
          ]),
        ),
      ),
    );
  }
}

/// The guided walk, shown full screen. Pops `true` once a report was saved.
class ScoutWalk extends StatefulWidget {
  const ScoutWalk({super.key, required this.api, required this.landId, this.parentId});

  final AgriApi api;
  final String landId;
  final String? parentId;

  @override
  State<ScoutWalk> createState() => _ScoutWalkState();
}

enum _Step { map, tube, sign, photo }

class _ScoutWalkState extends State<ScoutWalk> {
  final _spots = List<String?>.filled(5, null);
  final _depth = TextEditingController();
  _Step _step = _Step.map;
  int? _at;
  String? _sign;
  bool _below = true;
  double? _tubeMm;
  bool _busy = false;
  String? _problem;

  @override
  void dispose() {
    _depth.dispose();
    super.dispose();
  }

  int get _worst => _spots.contains('r') ? _spots.indexOf('r') : _spots.indexOf('y');

  void _afterTube(double? mm) {
    _tubeMm = mm;
    if (_spots.every((s) => s == 'g')) {
      _send(null);
    } else {
      setState(() => _step = _Step.sign);
    }
  }

  Future<void> _send(String? image) async {
    final i18n = context.i18nRead;
    setState(() {
      _busy = true;
      _problem = null;
    });
    try {
      await widget.api.diagnose(widget.landId, spots: _spots.cast<String>(), sign: _sign, image: image, parentId: widget.parentId);
      final mm = _tubeMm;
      if (mm != null) {
        try {
          await widget.api.addWaterObservation(widget.landId, observedOn: todayIso(), zObsMm: mm);
          if (mounted) showToast(context, mm <= _awdTriggerMm ? i18n.t('leaf.tube.low') : i18n.t('irr.obs.saved'));
        } catch (e) {
          if (mounted) {
            showToast(context, '${i18n.t('leaf.tube.failed')} ${errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong'))}',
                isError: true);
          }
        }
      }
      if (mounted) Navigator.of(context).pop(true);
    } catch (e) {
      if (!mounted) return;
      final code = e is ApiException ? e.message : '';
      setState(() {
        _busy = false;
        _problem = i18n.tx('leaf.err.$code',
            errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong')));
      });
    }
  }

  Future<void> _photo(ImageSource source) async {
    final i18n = context.i18nRead;
    try {
      final file = await ImagePicker().pickImage(source: source, maxWidth: 1280, maxHeight: 1280, imageQuality: 85);
      if (file == null) return;
      final bytes = await file.readAsBytes();
      await _send(base64Encode(bytes));
    } catch (_) {
      if (mounted) setState(() => _problem = i18n.t('leaf.err.bad_image'));
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final stepNo = _step.index;
    return PopScope(
      canPop: !_busy,
      child: Scaffold(
        appBar: AppBar(
          leading: IconButton(
            icon: const Icon(Icons.close_rounded),
            tooltip: i18n.t('leaf.walk.cancel'),
            onPressed: _busy ? null : () => Navigator.of(context).pop(false),
          ),
          title: Text(i18n.t('leaf.walk.title')),
          bottom: PreferredSize(
            preferredSize: const Size.fromHeight(40),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 10),
              child: Row(children: [
                for (final s in _Step.values) ...[
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      AnimatedContainer(
                        duration: const Duration(milliseconds: 250),
                        height: 5,
                        decoration: BoxDecoration(
                          color: s.index <= stepNo ? context.scheme.primary : context.brihi.muted,
                          borderRadius: BorderRadius.circular(99),
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(i18n.t('leaf.step.${s.name}'),
                          style: TextStyle(
                            fontSize: 11,
                            fontWeight: s.index == stepNo ? FontWeight.w700 : FontWeight.w500,
                            color: s.index == stepNo ? context.scheme.onSurface : context.brihi.mutedForeground,
                          )),
                    ]),
                  ),
                  if (s != _Step.photo) const SizedBox(width: 6),
                ],
              ]),
            ),
          ),
        ),
        body: SafeArea(
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 32),
            children: [
              if (_problem != null) ...[
                _Banner(icon: Icons.error_outline_rounded, text: _problem!),
                const SizedBox(height: 12),
              ],
              AnimatedSwitcher(
                duration: const Duration(milliseconds: 220),
                child: KeyedSubtree(key: ValueKey('$_step$_at'), child: _body(i18n)),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _guide(String title, String text) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(title, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
        const SizedBox(height: 4),
        Text(text, style: TextStyle(color: context.brihi.mutedForeground)),
      ]);

  Widget _body(I18n i18n) {
    switch (_step) {
      case _Step.map:
        final checked = _spots.whereType<String>().length;
        final at = _at;
        return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          AspectRatio(aspectRatio: 4 / 3, child: FieldMap(spots: _spots, picked: at, onPick: (i) => setState(() => _at = i))),
          const SizedBox(height: 20),
          if (at == null) ...[
            _guide(i18n.t('leaf.walk.title'), i18n.t('leaf.walk.text')),
            const SizedBox(height: 16),
            Row(children: [
              Expanded(child: Text(i18n.t('leaf.walk.progress'), style: TextStyle(fontSize: 13, color: context.brihi.mutedForeground))),
              Text('${i18n.n(checked, 0)}/${i18n.n(5, 0)}', style: const TextStyle(fontWeight: FontWeight.w700)),
            ]),
            const SizedBox(height: 6),
            ClipRRect(
              borderRadius: BorderRadius.circular(99),
              child: LinearProgressIndicator(value: checked / 5, minHeight: 8, backgroundColor: context.brihi.muted),
            ),
            const SizedBox(height: 20),
            FilledButton(onPressed: _spots.contains(null) ? null : () => setState(() => _step = _Step.tube), child: Text(i18n.t('leaf.walk.done'))),
          ] else ...[
            _guide('${i18n.t('leaf.spot')} ${i18n.n(at + 1, 0)}', i18n.t('leaf.walk.look')),
            const SizedBox(height: 14),
            for (final level in const ['g', 'y', 'r']) ...[
              _Choice(
                selected: _spots[at] == level,
                leading: CircleAvatar(radius: 9, backgroundColor: _levelColor[level]),
                label: i18n.t('leaf.level.$level'),
                onTap: () => setState(() {
                  _spots[at] = level;
                  _at = null;
                }),
              ),
              const SizedBox(height: 8),
            ],
            TextButton.icon(
              onPressed: () => setState(() => _at = null),
              icon: const Icon(Icons.chevron_left_rounded),
              label: Text(i18n.t('common.back')),
            ),
          ],
        ]);
      case _Step.tube:
        final cm = parseNum(_depth.text);
        final ok = cm != null && cm >= 0 && cm <= _maxTubeCm;
        return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Center(child: Icon(Icons.water_drop_rounded, size: 56, color: BrihiPalette.sky)),
          const SizedBox(height: 12),
          _guide(i18n.t('leaf.tube.title'), i18n.t('leaf.tube.text')),
          const SizedBox(height: 16),
          SegmentedButton<bool>(
            segments: [
              ButtonSegment(value: false, label: Text(i18n.t('leaf.tube.above'))),
              ButtonSegment(value: true, label: Text(i18n.t('leaf.tube.below'))),
            ],
            selected: {_below},
            showSelectedIcon: false,
            onSelectionChanged: (v) => setState(() => _below = v.first),
          ),
          const SizedBox(height: 14),
          TextField(
            controller: _depth,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(labelText: i18n.t('leaf.tube.cm'), suffixText: 'cm'),
            onChanged: (_) => setState(() {}),
          ),
          const SizedBox(height: 18),
          FilledButton(
            onPressed: _busy || !ok ? null : () => _afterTube((_below ? -1 : 1) * (cm * 10).roundToDouble()),
            child: _busy ? const _Spinner() : Text(i18n.t('leaf.walk.next')),
          ),
          const SizedBox(height: 8),
          OutlinedButton(onPressed: _busy ? null : () => _afterTube(null), child: Text(i18n.t('leaf.tube.skip'))),
        ]);
      case _Step.sign:
        return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          _guide(i18n.t('leaf.sign.title'), i18n.t('leaf.sign.text')),
          const SizedBox(height: 16),
          GridView.count(
            crossAxisCount: 2,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 10,
            crossAxisSpacing: 10,
            childAspectRatio: 1.25,
            children: [
              for (final key in _signIcons.keys)
                _SignTile(
                  icon: _signIcons[key]!,
                  color: _signColors[key]!,
                  label: i18n.t('leaf.sign.$key'),
                  selected: _sign == key,
                  onTap: () => setState(() => _sign = key),
                ),
            ],
          ),
          const SizedBox(height: 18),
          FilledButton(onPressed: _sign == null ? null : () => setState(() => _step = _Step.photo), child: Text(i18n.t('leaf.walk.next'))),
        ]);
      case _Step.photo:
        return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Center(child: SizedBox(width: 180, child: AspectRatio(aspectRatio: 4 / 3, child: FieldMap(spots: _spots)))),
          const SizedBox(height: 18),
          _guide(i18n.t('leaf.shot.title'), '${i18n.t('leaf.spot')} ${i18n.n(_worst + 1, 0)}: ${i18n.t('leaf.shot.text')}'),
          const SizedBox(height: 18),
          FilledButton.icon(
            onPressed: _busy ? null : () => _photo(ImageSource.camera),
            icon: _busy ? const _Spinner() : const Icon(Icons.photo_camera_rounded),
            label: Text(i18n.t('leaf.take')),
          ),
          const SizedBox(height: 8),
          OutlinedButton.icon(
            onPressed: _busy ? null : () => _photo(ImageSource.gallery),
            icon: const Icon(Icons.photo_library_rounded),
            label: Text(i18n.t('common.gallery')),
          ),
        ]);
    }
  }
}

class _Spinner extends StatelessWidget {
  const _Spinner();

  @override
  Widget build(BuildContext context) => const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2.5));
}

class _Choice extends StatelessWidget {
  const _Choice({required this.selected, required this.leading, required this.label, required this.onTap});

  final bool selected;
  final Widget leading;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    return Material(
      color: scheme.surfaceContainerLow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: BorderSide(color: selected ? scheme.primary : scheme.outlineVariant, width: selected ? 2 : 1),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 56),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14),
            child: Row(children: [
              leading,
              const SizedBox(width: 12),
              Expanded(child: Text(label, style: const TextStyle(fontWeight: FontWeight.w600))),
            ]),
          ),
        ),
      ),
    );
  }
}

class _SignTile extends StatelessWidget {
  const _SignTile({required this.icon, required this.color, required this.label, required this.selected, required this.onTap});

  final IconData icon;
  final Color color;
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = context.scheme;
    return Semantics(
      selected: selected,
      button: true,
      child: Material(
        color: selected ? scheme.primaryContainer.withValues(alpha: 0.5) : scheme.surfaceContainerLow,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(16),
          side: BorderSide(color: selected ? scheme.primary : scheme.outlineVariant, width: selected ? 2 : 1),
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(16),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(color: color.withValues(alpha: 0.15), shape: BoxShape.circle),
                child: Icon(icon, color: color, size: 26),
              ),
              const SizedBox(height: 8),
              Text(label, textAlign: TextAlign.center, maxLines: 2, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
            ]),
          ),
        ),
      ),
    );
  }
}
