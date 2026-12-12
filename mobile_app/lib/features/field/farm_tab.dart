import 'dart:convert';

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/enums.dart';
import 'package:brihi/data/models/field.dart';
import 'package:brihi/data/models/land.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/confirm_dialog.dart';
import 'package:brihi/shared/widgets/states.dart';
import 'package:brihi/shared/widgets/toast.dart';

// two series, checked for colour-blind separation on the web
const _costColor = Color(0xFF2A78D6);
const _salesColor = Color(0xFFEB6834);
const _kinds = ['expense', 'income', 'harvest'];
const _kindIcons = {'expense': Icons.south_west_rounded, 'income': Icons.north_east_rounded, 'harvest': Icons.agriculture_rounded};
const _maxFile = 8 * 1024 * 1024;

String _money(I18n i18n, num? v) => v == null ? '—' : '৳${i18n.n(v, 0)}';
String _year(I18n i18n, int y) => i18n.n(y, 0).replaceAll(',', '').replaceAll('٬', '');

/// Money records for one land: write down costs and sales, see the seasons, an estimate and sell-or-keep advice.
class FarmTab extends StatefulWidget {
  const FarmTab({super.key, required this.land});

  final Land land;

  @override
  State<FarmTab> createState() => _FarmTabState();
}

class _FarmTabState extends State<FarmTab> with AutomaticKeepAliveClientMixin {
  late final AgriApi _api = context.read<AgriApi>();
  late final Resource<({List<FarmEntry> entries, List<FarmSeason> seasons})> _records = Resource(() => _api.farmRecords(widget.land.id));
  Season _season = Season.boro;
  int _year = DateTime.now().year;
  int _version = 0;

  @override
  bool get wantKeepAlive => true;

  @override
  void dispose() {
    _records.dispose();
    super.dispose();
  }

  Future<void> _changed() async {
    await _records.reload();
    if (mounted) setState(() => _version++);
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    final i18n = context.i18n;
    return RefreshIndicator(
      onRefresh: _changed,
      child: ListenableBuilder(
        listenable: _records,
        builder: (context, _) {
          final data = _records.data;
          if (data == null) {
            return ListView(padding: const EdgeInsets.all(16), children: [
              if (_records.error != null) ErrorState(error: _records.error!, onRetry: _records.reload) else const LoadingView(),
            ]);
          }
          return ListView(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
            children: [
              Row(children: [
                Expanded(
                  child: SegmentedButton<Season>(
                    segments: [for (final s in Season.values) ButtonSegment(value: s, label: Text(i18n.t('farm.season.${s.wire}')))],
                    selected: {_season},
                    showSelectedIcon: false,
                    onSelectionChanged: (v) => setState(() => _season = v.first),
                  ),
                ),
                const SizedBox(width: 8),
                _YearPicker(year: _year, onChanged: (y) => setState(() => _year = y)),
              ]),
              const SizedBox(height: 14),
              _Entry(api: _api, landId: widget.land.id, season: _season, year: _year, onSaved: _changed),
              const SizedBox(height: 14),
              if (data.seasons.isNotEmpty) ...[
                _MoneyChart(seasons: data.seasons),
                const SizedBox(height: 14),
                _Seasons(seasons: data.seasons),
                const SizedBox(height: 14),
              ],
              _Estimate(key: ValueKey('${_season.wire}-$_year-$_version'), api: _api, landId: widget.land.id, season: _season, year: _year),
              const SizedBox(height: 14),
              _SellCard(api: _api, landId: widget.land.id),
              const SizedBox(height: 14),
              _Records(api: _api, landId: widget.land.id, entries: data.entries, onDeleted: _changed),
            ],
          );
        },
      ),
    );
  }
}

class _YearPicker extends StatelessWidget {
  const _YearPicker({required this.year, required this.onChanged});

  final int year;
  final ValueChanged<int> onChanged;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final now = DateTime.now().year;
    return PopupMenuButton<int>(
      tooltip: i18n.t('farm.year'),
      initialValue: year,
      onSelected: onChanged,
      itemBuilder: (_) => [for (var y = now + 1; y >= now - 5; y--) PopupMenuItem(value: y, child: Text(_year(i18n, y)))],
      child: Container(
        height: 40,
        padding: const EdgeInsets.symmetric(horizontal: 12),
        decoration: BoxDecoration(border: Border.all(color: context.scheme.outline), borderRadius: BorderRadius.circular(99)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          Text(_year(i18n, year), style: const TextStyle(fontWeight: FontWeight.w600)),
          const Icon(Icons.arrow_drop_down_rounded),
        ]),
      ),
    );
  }
}

class _Title extends StatelessWidget {
  const _Title(this.text, {this.icon, this.sub});

  final String text;
  final IconData? icon;
  final String? sub;

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          if (icon != null) ...[Icon(icon, size: 20, color: context.scheme.primary), const SizedBox(width: 8)],
          Expanded(child: Text(text, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16))),
        ]),
        if (sub != null) ...[
          const SizedBox(height: 2),
          Text(sub!, style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground)),
        ],
      ]);
}

// ---- entry: memo or typing ---------------------------------------------------------------------------

class _Draft {
  _Draft({this.kind = 'expense', this.category = 'fertilizer', this.item = '', this.date, this.kg, this.amount, this.uncertain = false});

  factory _Draft.from(FarmRow r) =>
      _Draft(kind: r.kind, category: r.category ?? 'other', item: r.item, date: r.entryDate, kg: r.qtyKg, amount: r.amountBdt, uncertain: r.uncertain);

  String kind, category, item;
  String? date;
  double? kg, amount;
  bool uncertain;

  bool get complete => kind == 'harvest' ? kg != null : amount != null;

  FarmRow toRow() => FarmRow(
        kind: kind,
        category: kind == 'expense' ? category : null,
        item: item.trim(),
        entryDate: date,
        qtyKg: kind == 'expense' ? null : kg,
        amountBdt: kind == 'harvest' ? null : amount,
      );
}

class _Entry extends StatefulWidget {
  const _Entry({required this.api, required this.landId, required this.season, required this.year, required this.onSaved});

  final AgriApi api;
  final String landId;
  final Season season;
  final int year;
  final Future<void> Function() onSaved;

  @override
  State<_Entry> createState() => _EntryState();
}

class _EntryState extends State<_Entry> {
  final _note = TextEditingController();
  final _rows = <_Draft>[];
  bool _fromMemo = false;
  bool _busy = false;
  String? _problem;

  @override
  void dispose() {
    _note.dispose();
    super.dispose();
  }

  String _err(Object e) {
    final i18n = context.i18nRead;
    return errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong'));
  }

  Future<void> _read({XFile? file}) async {
    final i18n = context.i18nRead;
    setState(() {
      _busy = true;
      _problem = null;
    });
    try {
      String? data;
      String? mime;
      if (file != null) {
        final bytes = await file.readAsBytes();
        if (bytes.length > _maxFile) {
          setState(() => _problem = i18n.t('farm.tooBig'));
          return;
        }
        data = base64Encode(bytes);
        mime = file.mimeType ?? 'image/jpeg';
      }
      final rows = await widget.api.readMemo(widget.landId, year: widget.year, text: _note.text, file: data, mime: mime);
      if (!mounted) return;
      setState(() {
        if (rows.isEmpty) _problem = i18n.t('farm.nothing');
        _fromMemo = true;
        _rows.addAll(rows.map(_Draft.from));
      });
    } catch (e) {
      if (mounted) setState(() => _problem = _err(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _photo() async {
    final source = await showModalBottomSheet<ImageSource>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          ListTile(leading: const Icon(Icons.photo_camera_rounded), title: Text(context.i18n.t('common.camera')), onTap: () => Navigator.pop(context, ImageSource.camera)),
          ListTile(leading: const Icon(Icons.photo_library_rounded), title: Text(context.i18n.t('common.gallery')), onTap: () => Navigator.pop(context, ImageSource.gallery)),
        ]),
      ),
    );
    if (source == null) return;
    final file = await ImagePicker().pickImage(source: source, maxWidth: 1800, imageQuality: 85);
    if (file != null) await _read(file: file);
  }

  Future<void> _edit([_Draft? row]) async {
    final draft = await showModalBottomSheet<_Draft>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _RowSheet(start: row),
    );
    if (draft == null || !mounted) return;
    setState(() {
      if (row == null) {
        _rows.add(draft);
      } else {
        _rows[_rows.indexOf(row)] = draft;
      }
    });
  }

  Future<void> _save() async {
    final i18n = context.i18nRead;
    setState(() {
      _busy = true;
      _problem = null;
    });
    try {
      await widget.api.addFarmEntries(widget.landId,
          season: widget.season, year: widget.year, source: _fromMemo ? 'memo' : 'manual', rows: [for (final r in _rows) r.toRow()]);
      if (!mounted) return;
      setState(() {
        _rows.clear();
        _note.clear();
        _fromMemo = false;
      });
      showToast(context, i18n.t('farm.saved'));
      await widget.onSaved();
    } catch (e) {
      if (mounted) setState(() => _problem = _err(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          _Title(i18n.t('farm.add'), icon: Icons.receipt_long_rounded, sub: i18n.t('farm.addSub')),
          const SizedBox(height: 12),
          TextField(
            controller: _note,
            minLines: 2,
            maxLines: 5,
            maxLength: 4000,
            decoration: InputDecoration(hintText: i18n.t('farm.note'), counterText: ''),
            onChanged: (_) => setState(() {}),
          ),
          const SizedBox(height: 10),
          Wrap(spacing: 8, runSpacing: 8, children: [
            FilledButton.icon(
              onPressed: _busy || _note.text.trim().isEmpty ? null : () => _read(),
              icon: _busy ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.auto_awesome_rounded),
              label: Text(i18n.t('farm.read')),
            ),
            OutlinedButton.icon(onPressed: _busy ? null : _photo, icon: const Icon(Icons.document_scanner_rounded), label: Text(i18n.t('farm.file'))),
            OutlinedButton.icon(onPressed: _busy ? null : () => _edit(), icon: const Icon(Icons.add_rounded), label: Text(i18n.t('farm.manual'))),
          ]),
          if (_problem != null) ...[
            const SizedBox(height: 10),
            Text(_problem!, style: TextStyle(color: context.scheme.error, fontWeight: FontWeight.w600)),
          ],
          if (_rows.isNotEmpty) ...[
            const SizedBox(height: 16),
            Text(i18n.t('farm.check'), style: const TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(height: 8),
            for (final r in _rows)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: _DraftTile(
                  row: r,
                  onTap: () => _edit(r),
                  onRemove: () => setState(() => _rows.remove(r)),
                ),
              ),
            FilledButton.icon(
              onPressed: _busy || !_rows.every((r) => r.complete) ? null : _save,
              icon: const Icon(Icons.check_rounded),
              label: Text(i18n.t('farm.confirm')),
            ),
          ],
        ]),
      ),
    );
  }
}

class _DraftTile extends StatelessWidget {
  const _DraftTile({required this.row, required this.onTap, required this.onRemove});

  final _Draft row;
  final VoidCallback onTap, onRemove;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final scheme = context.scheme;
    final bad = row.uncertain || !row.complete;
    final title = row.kind == 'expense' ? i18n.t('farm.cat.${row.category}') : i18n.t('farm.kind.${row.kind}');
    return Material(
      color: bad ? scheme.errorContainer.withValues(alpha: 0.4) : scheme.surfaceContainerLow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: bad ? scheme.error : scheme.outlineVariant),
      ),
      child: ListTile(
        onTap: onTap,
        leading: Icon(_kindIcons[row.kind]),
        title: Text([title, if (row.item.isNotEmpty) row.item].join(' · '), maxLines: 1, overflow: TextOverflow.ellipsis),
        subtitle: Text([
          if (row.amount != null && row.kind != 'harvest') _money(i18n, row.amount),
          if (row.kg != null && row.kind != 'expense') '${i18n.n(row.kg, 0)} ${i18n.t('farm.kgUnit')}',
          if (row.date != null) i18n.d(row.date),
          if (row.uncertain) i18n.t('farm.uncertain'),
        ].join(' · ')),
        trailing: IconButton(icon: const Icon(Icons.delete_outline_rounded), tooltip: i18n.t('farm.remove'), onPressed: onRemove),
      ),
    );
  }
}

class _RowSheet extends StatefulWidget {
  const _RowSheet({this.start});

  final _Draft? start;

  @override
  State<_RowSheet> createState() => _RowSheetState();
}

class _RowSheetState extends State<_RowSheet> {
  late String _kind = widget.start?.kind ?? 'expense';
  late String _category = widget.start?.category ?? 'fertilizer';
  late String? _date = widget.start?.date;
  late final _item = TextEditingController(text: widget.start?.item ?? '');
  late final _amount = TextEditingController(text: widget.start?.amount?.toStringAsFixed(0) ?? '');
  late final _kg = TextEditingController(text: widget.start?.kg?.toStringAsFixed(0) ?? '');

  @override
  void dispose() {
    _item.dispose();
    _amount.dispose();
    _kg.dispose();
    super.dispose();
  }

  double? _num(TextEditingController c) {
    final v = parseNum(c.text);
    return v == null || v < 0 ? null : v;
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final draft = _Draft(kind: _kind, category: _category, item: _item.text, date: _date, kg: _num(_kg), amount: _num(_amount));
    return Padding(
      padding: EdgeInsets.fromLTRB(16, 0, 16, MediaQuery.viewInsetsOf(context).bottom + 16),
      child: SingleChildScrollView(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
          SegmentedButton<String>(
            segments: [
              for (final k in _kinds) ButtonSegment(value: k, icon: Icon(_kindIcons[k], size: 18), label: Text(i18n.t('farm.kind.$k'))),
            ],
            selected: {_kind},
            showSelectedIcon: false,
            onSelectionChanged: (v) => setState(() => _kind = v.first),
          ),
          const SizedBox(height: 12),
          if (_kind == 'expense') ...[
            Wrap(spacing: 6, runSpacing: 6, children: [
              for (final c in farmCategories)
                ChoiceChip(label: Text(i18n.t('farm.cat.$c')), selected: _category == c, onSelected: (_) => setState(() => _category = c)),
            ]),
            const SizedBox(height: 12),
          ],
          TextField(controller: _item, maxLength: 200, decoration: InputDecoration(labelText: i18n.t('farm.item'), counterText: '')),
          const SizedBox(height: 10),
          Row(children: [
            if (_kind != 'harvest')
              Expanded(
                child: TextField(
                  controller: _amount,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: InputDecoration(labelText: i18n.t('farm.amount'), prefixText: '৳ '),
                  onChanged: (_) => setState(() {}),
                ),
              ),
            if (_kind == 'income') const SizedBox(width: 10),
            if (_kind != 'expense')
              Expanded(
                child: TextField(
                  controller: _kg,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: InputDecoration(labelText: i18n.t('farm.kg'), suffixText: i18n.t('farm.kgUnit')),
                  onChanged: (_) => setState(() {}),
                ),
              ),
          ]),
          const SizedBox(height: 10),
          OutlinedButton.icon(
            icon: const Icon(Icons.event_rounded),
            label: Text(_date == null ? '${i18n.t('common.date')} (${i18n.t('common.optional')})' : i18n.d(_date)),
            onPressed: () async {
              final now = DateTime.now();
              final picked = await showDatePicker(
                context: context,
                firstDate: DateTime(now.year - 6),
                lastDate: now,
                initialDate: _date == null ? now : DateTime.tryParse(_date!) ?? now,
              );
              if (picked != null) setState(() => _date = dateToIso(picked));
            },
          ),
          const SizedBox(height: 16),
          FilledButton(onPressed: draft.complete ? () => Navigator.pop(context, draft) : null, child: Text(i18n.t('common.save'))),
        ]),
      ),
    );
  }
}

// ---- seasons -----------------------------------------------------------------------------------------

class _MoneyChart extends StatelessWidget {
  const _MoneyChart({required this.seasons});

  final List<FarmSeason> seasons;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final shown = seasons.where((s) => s.cost != null || s.revenue != null).take(6).toList().reversed.toList();
    if (shown.isEmpty) return const SizedBox.shrink();
    final values = [for (final s in shown) ...[s.cost ?? 0, s.revenue ?? 0]];
    final top = values.reduce((a, b) => a > b ? a : b) * 1.15;
    final muted = context.brihi.mutedForeground;
    LineChartBarData line(Color color, double? Function(FarmSeason) pick) => LineChartBarData(
          spots: [
            for (var i = 0; i < shown.length; i++)
              if (pick(shown[i]) != null) FlSpot(i.toDouble(), pick(shown[i])!),
          ],
          color: color,
          barWidth: 2,
          isCurved: true,
          preventCurveOverShooting: true,
          dotData: FlDotData(getDotPainter: (_, __, ___, ____) => FlDotCirclePainter(radius: 4, color: color, strokeWidth: 2, strokeColor: context.scheme.surface)),
        );
    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 16, 16, 12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          _Title(i18n.t('farm.chart.money'), icon: Icons.show_chart_rounded),
          const SizedBox(height: 8),
          Row(children: [
            _Key(color: _costColor, label: i18n.t('farm.cost')),
            const SizedBox(width: 16),
            _Key(color: _salesColor, label: i18n.t('farm.revenue')),
          ]),
          const SizedBox(height: 12),
          SizedBox(
            height: 190,
            child: LineChart(LineChartData(
              minY: 0,
              maxY: top <= 0 ? 1 : top,
              minX: -0.3,
              maxX: shown.length - 0.7,
              borderData: FlBorderData(show: false),
              gridData: FlGridData(drawVerticalLine: false, getDrawingHorizontalLine: (_) => FlLine(color: context.scheme.outlineVariant, strokeWidth: 1)),
              titlesData: FlTitlesData(
                topTitles: const AxisTitles(),
                rightTitles: const AxisTitles(),
                leftTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 40,
                    getTitlesWidget: (v, meta) => v == meta.max
                        ? const SizedBox.shrink()
                        : SideTitleWidget(axisSide: meta.axisSide, child: Text('${i18n.n(v / 1000, 0)}k', style: TextStyle(fontSize: 11, color: muted))),
                  ),
                ),
                bottomTitles: AxisTitles(
                  sideTitles: SideTitles(
                    showTitles: true,
                    reservedSize: 30,
                    interval: 1,
                    getTitlesWidget: (v, meta) {
                      final i = v.round();
                      if (i < 0 || i >= shown.length || (v - i).abs() > 0.01) return const SizedBox.shrink();
                      final s = shown[i];
                      return SideTitleWidget(
                        axisSide: meta.axisSide,
                        child: Text('${i18n.t('farm.season.${s.season.wire}')}\n${_year(i18n, s.year)}',
                            textAlign: TextAlign.center, style: TextStyle(fontSize: 10, color: muted, height: 1.1)),
                      );
                    },
                  ),
                ),
              ),
              lineTouchData: LineTouchData(
                touchTooltipData: LineTouchTooltipData(
                  getTooltipColor: (_) => context.scheme.inverseSurface,
                  getTooltipItems: (spots) => [
                    for (final s in spots)
                      LineTooltipItem(_money(i18n, s.y), TextStyle(color: s.bar.color, fontWeight: FontWeight.w700)),
                  ],
                ),
              ),
              lineBarsData: [line(_costColor, (s) => s.cost), line(_salesColor, (s) => s.revenue)],
            )),
          ),
        ]),
      ),
    );
  }
}

class _Key extends StatelessWidget {
  const _Key({required this.color, required this.label});

  final Color color;
  final String label;

  @override
  Widget build(BuildContext context) => Row(mainAxisSize: MainAxisSize.min, children: [
        Container(width: 10, height: 10, decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(3))),
        const SizedBox(width: 6),
        Text(label, style: const TextStyle(fontSize: 12)),
      ]);
}

class _Seasons extends StatelessWidget {
  const _Seasons({required this.seasons});

  final List<FarmSeason> seasons;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    FarmSeason? before(FarmSeason s) {
      for (final o in seasons) {
        if (o.season == s.season && o.year == s.year - 1) return o;
      }
      return null;
    }

    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      _Title(i18n.t('farm.compare'), icon: Icons.compare_arrows_rounded, sub: i18n.t('farm.compareSub')),
      const SizedBox(height: 10),
      SizedBox(
        height: 150,
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          itemCount: seasons.length,
          separatorBuilder: (_, __) => const SizedBox(width: 10),
          itemBuilder: (context, i) {
            final s = seasons[i];
            final old = before(s)?.cost;
            final diff = s.cost != null && old != null && old > 0 ? (s.cost! - old) / old * 100 : null;
            final loss = (s.profit ?? 0) < 0;
            final perKg = s.cost != null && (s.harvestKg ?? 0) > 0 ? s.cost! / s.harvestKg! : null;
            return Container(
              width: 190,
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: context.scheme.surfaceContainerLow,
                borderRadius: BorderRadius.circular(AppTheme.radius),
                border: Border.all(color: context.scheme.outlineVariant),
              ),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('${i18n.t('farm.season.${s.season.wire}')} ${_year(i18n, s.year)}', style: const TextStyle(fontWeight: FontWeight.w800)),
                const Spacer(),
                Text(i18n.t('farm.profit'), style: TextStyle(fontSize: 11, color: context.brihi.mutedForeground)),
                Text(_money(i18n, s.profit),
                    style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: loss ? context.scheme.error : context.brihi.success)),
                const SizedBox(height: 6),
                Text('${i18n.t('farm.cost')} ${_money(i18n, s.cost)}${diff == null ? '' : '  (${diff > 0 ? '+' : ''}${i18n.n(diff, 1)}%)'}',
                    style: const TextStyle(fontSize: 12), maxLines: 1, overflow: TextOverflow.ellipsis),
                Text(
                  [
                    if (s.harvestKg != null) '${i18n.n(s.harvestKg, 0)} ${i18n.t('farm.kgUnit')}',
                    if (perKg != null) '৳${i18n.n(perKg, 1)}/${i18n.t('farm.kgUnit')}',
                  ].join(' · '),
                  style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                ),
              ]),
            );
          },
        ),
      ),
    ]);
  }
}

// ---- estimate and SHAP -------------------------------------------------------------------------------

/// SHAP effects as bars from a middle line: right pushes the estimate up, left pulls it down.
class WhyBars extends StatelessWidget {
  const WhyBars({super.key, required this.effects});

  final List<ShapEffect> effects;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final widest = effects.fold<double>(1, (m, e) => e.pct.abs() > m ? e.pct.abs() : m);
    return Column(children: [
      for (final e in effects)
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 3),
          child: Row(children: [
            SizedBox(width: 120, child: Text(i18n.tx('why.${e.factor}'), style: const TextStyle(fontSize: 12))),
            Expanded(
              child: SizedBox(
                height: 12,
                child: LayoutBuilder(builder: (context, box) {
                  final half = box.maxWidth / 2;
                  final w = e.pct.abs() / widest * half;
                  return Stack(children: [
                    Positioned(left: half, top: 0, bottom: 0, child: Container(width: 1, color: context.scheme.outlineVariant)),
                    Positioned(
                      left: e.pct >= 0 ? half : half - w,
                      top: 0,
                      bottom: 0,
                      child: Container(
                        width: w,
                        decoration: BoxDecoration(color: e.pct >= 0 ? _salesColor : _costColor, borderRadius: BorderRadius.circular(3)),
                      ),
                    ),
                  ]);
                }),
              ),
            ),
            SizedBox(
              width: 56,
              child: Text('${e.pct > 0 ? '+' : ''}${i18n.n(e.pct, 1)}%',
                  textAlign: TextAlign.right, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
            ),
          ]),
        ),
    ]);
  }
}

class _Why extends StatelessWidget {
  const _Why({required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          tilePadding: EdgeInsets.zero,
          childrenPadding: const EdgeInsets.only(bottom: 4),
          leading: const Icon(Icons.psychology_alt_rounded),
          title: Text(context.i18n.t('why.ask'), style: const TextStyle(fontWeight: FontWeight.w700)),
          expandedCrossAxisAlignment: CrossAxisAlignment.start,
          children: [
            ...children,
            const SizedBox(height: 6),
            Text(context.i18n.t('why.note'), style: TextStyle(fontSize: 11, color: context.brihi.mutedForeground)),
          ],
        ),
      );
}

class _Estimate extends StatefulWidget {
  const _Estimate({super.key, required this.api, required this.landId, required this.season, required this.year});

  final AgriApi api;
  final String landId;
  final Season season;
  final int year;

  @override
  State<_Estimate> createState() => _EstimateState();
}

class _EstimateState extends State<_Estimate> {
  late final Resource<FarmForecast> _forecast = Resource(() => widget.api.farmForecast(widget.landId, widget.season, widget.year));

  @override
  void dispose() {
    _forecast.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: ListenableBuilder(
          listenable: _forecast,
          builder: (context, _) {
            final f = _forecast.data;
            return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              _Title('${i18n.t('farm.estimate')}: ${i18n.t('farm.season.${widget.season.wire}')} ${_year(i18n, widget.year)}',
                  icon: Icons.insights_rounded, sub: i18n.t('farm.synthetic')),
              const SizedBox(height: 12),
              if (f == null)
                _forecast.error != null ? ErrorState(error: _forecast.error!, onRetry: _forecast.reload) : const LoadingView()
              else ...[
                Row(children: [
                  for (final (k, v) in [('low', f.low), ('expected', f.expected), ('high', f.high)]) ...[
                    Expanded(
                      child: Container(
                        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 6),
                        decoration: BoxDecoration(
                          color: k == 'expected' ? context.scheme.primaryContainer.withValues(alpha: 0.5) : context.scheme.surfaceContainerLow,
                          borderRadius: BorderRadius.circular(12),
                          border: k == 'expected' ? Border.all(color: context.scheme.primary, width: 1.5) : null,
                        ),
                        child: Column(children: [
                          Text(i18n.t('farm.$k'), style: TextStyle(fontSize: 11, color: context.brihi.mutedForeground)),
                          const SizedBox(height: 2),
                          FittedBox(child: Text(_money(i18n, v), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16))),
                        ]),
                      ),
                    ),
                    if (k != 'high') const SizedBox(width: 8),
                  ],
                ]),
                const SizedBox(height: 10),
                Align(
                  alignment: Alignment.centerLeft,
                  child: Chip(
                    avatar: Icon(Icons.info_outline_rounded, size: 16, color: context.brihi.warning),
                    label: Text(i18n.tx('farm.confidence.${f.confidence}')),
                    visualDensity: VisualDensity.compact,
                  ),
                ),
                if (f.effects.isNotEmpty)
                  _Why(children: [
                    Text('${i18n.t(f.startIsOwn ? 'why.startOwn' : 'why.startTypical')}: ${_money(i18n, f.start)}',
                        style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground)),
                    const SizedBox(height: 6),
                    WhyBars(effects: f.effects),
                  ]),
              ],
            ]);
          },
        ),
      ),
    );
  }
}

// ---- sell or keep ------------------------------------------------------------------------------------

class _SellCard extends StatefulWidget {
  const _SellCard({required this.api, required this.landId});

  final AgriApi api;
  final String landId;

  @override
  State<_SellCard> createState() => _SellCardState();
}

class _SellCardState extends State<_SellCard> {
  static const _fields = ['price', 'storage', 'loss', 'interest'];
  late final Resource<RicePrices> _prices = Resource(widget.api.ricePrices);
  late final Map<String, TextEditingController> _form = {
    'price': TextEditingController(),
    'storage': TextEditingController(text: '0'),
    'loss': TextEditingController(text: '1'), // 1% weight loss a month is our starting guess
    'interest': TextEditingController(text: '0'),
  };
  int _months = 2;
  SellAdvice? _advice;
  bool _busy = false;
  String? _problem;

  @override
  void dispose() {
    _prices.dispose();
    for (final c in _form.values) {
      c.dispose();
    }
    super.dispose();
  }

  double? _v(String k) => parseNum(_form[k]!.text);

  bool get _valid {
    final price = _v('price'), storage = _v('storage'), loss = _v('loss'), interest = _v('interest');
    return price != null && price > 0 && storage != null && storage >= 0 && loss != null && loss >= 0 && loss <= 20 && interest != null && interest >= 0 && interest <= 20;
  }

  Future<void> _check() async {
    final i18n = context.i18nRead;
    setState(() {
      _busy = true;
      _problem = null;
    });
    try {
      final a = await widget.api.sellOrKeep(widget.landId,
          price: _v('price')!, months: _months, storage: _v('storage')!, loss: _v('loss')!, interest: _v('interest')!);
      if (mounted) setState(() => _advice = a);
    } catch (e) {
      if (mounted) {
        setState(() {
          _advice = null;
          _problem = errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong'));
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final a = _advice;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          _Title(i18n.t('sell.title'), icon: Icons.storefront_rounded, sub: i18n.t('sell.sub')),
          const SizedBox(height: 14),
          TextField(
            controller: _form['price'],
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            decoration: InputDecoration(labelText: i18n.t('sell.price'), prefixText: '৳ '),
            onChanged: (_) => setState(() => _advice = null),
          ),
          const SizedBox(height: 12),
          Text(i18n.t('sell.months'), style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
          const SizedBox(height: 6),
          SegmentedButton<int>(
            segments: [for (final m in const [1, 2, 3]) ButtonSegment(value: m, label: Text(i18n.n(m, 0)))],
            selected: {_months},
            showSelectedIcon: false,
            onSelectionChanged: (v) => setState(() {
              _months = v.first;
              _advice = null;
            }),
          ),
          const SizedBox(height: 12),
          for (final k in _fields.skip(1)) ...[
            TextField(
              controller: _form[k],
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(labelText: i18n.t('sell.$k'), isDense: true),
              onChanged: (_) => setState(() => _advice = null),
            ),
            const SizedBox(height: 10),
          ],
          const SizedBox(height: 14),
          FilledButton.icon(
            onPressed: _busy || !_valid ? null : _check,
            icon: _busy ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.calculate_rounded),
            label: Text(i18n.t('sell.check')),
          ),
          if (_problem != null) ...[
            const SizedBox(height: 10),
            Text(_problem!, style: TextStyle(color: context.scheme.error, fontWeight: FontWeight.w600)),
          ],
          if (a != null) ...[
            const SizedBox(height: 14),
            _Verdict(advice: a),
          ],
          const SizedBox(height: 16),
          ListenableBuilder(
            listenable: _prices,
            builder: (context, _) => _prices.data == null ? const SizedBox.shrink() : _PriceChart(prices: _prices.data!),
          ),
        ]),
      ),
    );
  }
}

class _Verdict extends StatelessWidget {
  const _Verdict({required this.advice});

  final SellAdvice advice;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final a = advice;
    final (icon, color) = switch (a.verdict) {
      'sell' => (Icons.sell_rounded, context.brihi.success),
      'keep' => (Icons.inventory_2_rounded, BrihiPalette.sky),
      _ => (Icons.help_outline_rounded, context.brihi.warning),
    };
    final margin = a.marginNow;
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: color.withValues(alpha: 0.10), borderRadius: BorderRadius.circular(AppTheme.radius), border: Border.all(color: color.withValues(alpha: 0.4))),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(icon, color: color),
          const SizedBox(width: 10),
          Expanded(child: Text(i18n.tx('sell.verdict.${a.verdict}'), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15))),
        ]),
        const SizedBox(height: 10),
        Text(
          a.costPerMaund == null || margin == null
              ? i18n.t('sell.noCost')
              : '${i18n.t(margin >= 0 ? 'sell.gain' : 'sell.lossNow')}: ${_money(i18n, margin.abs())} (${i18n.t('sell.cost')} ${_money(i18n, a.costPerMaund)})',
          style: TextStyle(fontWeight: FontWeight.w700, color: margin != null && margin < 0 ? context.scheme.error : null),
        ),
        const SizedBox(height: 4),
        Text('${i18n.t('sell.needed')}: ${_money(i18n, a.needed)}'),
        if (a.later != null) Text('${i18n.t('sell.range')}: ${_money(i18n, a.later!.low)} – ${_money(i18n, a.later!.high)}'),
        if (a.why != null && a.why!.isNotEmpty) _Why(children: [WhyBars(effects: a.why!)]),
      ]),
    );
  }
}

class _PriceChart extends StatelessWidget {
  const _PriceChart({required this.prices});

  final RicePrices prices;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final h = prices.history;
    if (h.length < 2) return const SizedBox.shrink();
    final ys = h.map((p) => p.price);
    final lo = ys.reduce((a, b) => a < b ? a : b), hi = ys.reduce((a, b) => a > b ? a : b);
    final pad = (hi - lo) * 0.15 + 1;
    final muted = context.brihi.mutedForeground;
    String month(String m) => DateFormat('MMM yy', i18n.lang.code).format(DateTime.parse('$m-15'));
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('${i18n.t('sell.chart')} (${month(prices.until)})', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
      const SizedBox(height: 10),
      SizedBox(
        height: 160,
        child: LineChart(LineChartData(
          minY: lo - pad,
          maxY: hi + pad,
          borderData: FlBorderData(show: false),
          gridData: FlGridData(drawVerticalLine: false, getDrawingHorizontalLine: (_) => FlLine(color: context.scheme.outlineVariant, strokeWidth: 1)),
          titlesData: FlTitlesData(
            topTitles: const AxisTitles(),
            rightTitles: const AxisTitles(),
            leftTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 32,
                getTitlesWidget: (v, meta) => v == meta.max || v == meta.min
                    ? const SizedBox.shrink()
                    : SideTitleWidget(axisSide: meta.axisSide, child: Text(i18n.n(v, 0), style: TextStyle(fontSize: 11, color: muted))),
              ),
            ),
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 22,
                interval: (h.length / 4).ceilToDouble(),
                getTitlesWidget: (v, meta) {
                  final i = v.round();
                  if (i < 0 || i >= h.length) return const SizedBox.shrink();
                  return SideTitleWidget(axisSide: meta.axisSide, child: Text(month(h[i].month), style: TextStyle(fontSize: 10, color: muted)));
                },
              ),
            ),
          ),
          lineTouchData: LineTouchData(
            touchTooltipData: LineTouchTooltipData(
              getTooltipColor: (_) => context.scheme.inverseSurface,
              getTooltipItems: (spots) => [
                for (final s in spots)
                  LineTooltipItem('${month(h[s.x.round()].month)}\n৳${i18n.n(s.y, 1)} ${i18n.t('sell.perKg')}',
                      TextStyle(color: context.scheme.onInverseSurface, fontWeight: FontWeight.w600, fontSize: 12)),
              ],
            ),
          ),
          lineBarsData: [
            LineChartBarData(
              spots: [for (var i = 0; i < h.length; i++) FlSpot(i.toDouble(), h[i].price)],
              color: _costColor,
              barWidth: 2,
              isCurved: true,
              preventCurveOverShooting: true,
              dotData: const FlDotData(show: false),
              belowBarData: BarAreaData(
                show: true,
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [_costColor.withValues(alpha: 0.18), _costColor.withValues(alpha: 0)],
                ),
              ),
            ),
          ],
        )),
      ),
      const SizedBox(height: 6),
      Text(i18n.t('sell.source'), style: TextStyle(fontSize: 11, color: muted)),
    ]);
  }
}

// ---- records -----------------------------------------------------------------------------------------

class _Records extends StatefulWidget {
  const _Records({required this.api, required this.landId, required this.entries, required this.onDeleted});

  final AgriApi api;
  final String landId;
  final List<FarmEntry> entries;
  final Future<void> Function() onDeleted;

  @override
  State<_Records> createState() => _RecordsState();
}

class _RecordsState extends State<_Records> {
  static const _first = 6;
  bool _all = false;

  AgriApi get api => widget.api;
  String get landId => widget.landId;
  List<FarmEntry> get entries => widget.entries;
  Future<void> Function() get onDeleted => widget.onDeleted;

  Future<void> _remove(BuildContext context, FarmEntry e) async {
    final i18n = context.i18nRead;
    final ok = await confirmDestructive(context, title: i18n.t('farm.remove'), body: e.row.item.isEmpty ? i18n.t('farm.kind.${e.row.kind}') : e.row.item);
    if (!ok || !context.mounted) return;
    try {
      await api.deleteFarmEntry(landId, e.id);
      await onDeleted();
    } catch (err) {
      if (context.mounted) {
        showToast(context, errorText(err, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong')), isError: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    if (entries.isEmpty) {
      return EmptyState(icon: Icons.receipt_long_rounded, title: i18n.t('farm.empty'));
    }
    return Card(
      clipBehavior: Clip.antiAlias,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Padding(padding: const EdgeInsets.fromLTRB(16, 16, 16, 4), child: _Title(i18n.t('farm.records'), icon: Icons.list_alt_rounded)),
        for (final e in _all ? entries : entries.take(_first))
          ListTile(
            leading: CircleAvatar(
              backgroundColor: (e.row.kind == 'expense' ? _costColor : _salesColor).withValues(alpha: 0.12),
              child: Icon(_kindIcons[e.row.kind], size: 20, color: e.row.kind == 'expense' ? _costColor : _salesColor),
            ),
            title: Text(
              [e.row.kind == 'expense' ? i18n.t('farm.cat.${e.row.category ?? 'other'}') : i18n.t('farm.kind.${e.row.kind}'), if (e.row.item.isNotEmpty) e.row.item].join(' · '),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
            subtitle: Text(
              '${i18n.t('farm.season.${e.season.wire}')} ${_year(i18n, e.year)}${e.row.entryDate != null ? ' · ${i18n.d(e.row.entryDate)}' : ''} · ${i18n.tx('farm.source.${e.source}')}',
              style: const TextStyle(fontSize: 12),
            ),
            trailing: Row(mainAxisSize: MainAxisSize.min, children: [
              Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.end, children: [
                if (e.row.amountBdt != null) Text(_money(i18n, e.row.amountBdt), style: const TextStyle(fontWeight: FontWeight.w700)),
                if (e.row.qtyKg != null) Text('${i18n.n(e.row.qtyKg, 0)} ${i18n.t('farm.kgUnit')}', style: const TextStyle(fontSize: 12)),
              ]),
              IconButton(icon: const Icon(Icons.delete_outline_rounded), tooltip: i18n.t('farm.remove'), onPressed: () => _remove(context, e)),
            ]),
          ),
        if (entries.length > _first)
          TextButton.icon(
            onPressed: () => setState(() => _all = !_all),
            icon: Icon(_all ? Icons.expand_less_rounded : Icons.expand_more_rounded),
            label: Text(_all ? i18n.t('common.showLess') : '${i18n.t('common.showAll')} (${i18n.n(entries.length, 0)})'),
          ),
        const SizedBox(height: 8),
      ]),
    );
  }
}
