import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/models/advice_record.dart';
import 'package:brihi/features/history/advice_summary.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/section_card.dart';
import 'package:brihi/shared/widgets/states.dart';

const _historyLimit = 30;

class AdviceHistoryTab extends StatefulWidget {
  const AdviceHistoryTab({super.key, required this.landId});

  final String landId;

  @override
  State<AdviceHistoryTab> createState() => _AdviceHistoryTabState();
}

class _AdviceHistoryTabState extends State<AdviceHistoryTab> {
  late final AgriApi _api = context.read<AgriApi>();
  late Resource<List<AdviceRecord>> _records = _load();
  AdviceKind? _kind;

  Resource<List<AdviceRecord>> _load() =>
      Resource(() => _api.adviceHistory(widget.landId, kind: _kind, limit: _historyLimit));

  void _select(AdviceKind? kind) {
    _records.dispose();
    setState(() {
      _kind = kind;
      _records = _load();
    });
  }

  @override
  void dispose() {
    _records.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Wrap(
          spacing: 8,
          children: [
            ChoiceChip(
              label: Text(i18n.t('hist.filter.all')),
              selected: _kind == null,
              onSelected: (_) => _select(null),
            ),
            for (final kind in AdviceKind.values)
              ChoiceChip(
                label: Text(i18n.t(kind.labelKey)),
                selected: _kind == kind,
                onSelected: (_) => _select(kind),
              ),
          ],
        ),
        const SizedBox(height: 14),
        ListenableBuilder(
          listenable: _records,
          builder: (context, _) {
            final items = _records.data;
            if (items == null) {
              return _records.error != null
                  ? ErrorState(error: _records.error!, onRetry: _records.reload)
                  : const LoadingView();
            }
            if (items.isEmpty) return Caption(i18n.t('hist.empty'));
            return Column(
              children: [
                for (final record in items) ...[_RecordCard(record: record), const SizedBox(height: 10)],
              ],
            );
          },
        ),
      ],
    );
  }
}

class _RecordCard extends StatelessWidget {
  const _RecordCard({required this.record});

  final AdviceRecord record;

  static const _json = JsonEncoder.withIndent('  ');

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return Card(
      child: Theme(
        data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
        child: ExpansionTile(
          tilePadding: const EdgeInsets.symmetric(horizontal: 14),
          childrenPadding: const EdgeInsets.fromLTRB(14, 0, 14, 14),
          expandedCrossAxisAlignment: CrossAxisAlignment.start,
          title: Row(
            children: [
              AppBadge(i18n.t(record.kind.labelKey), tone: adviceKindTone(record.kind)),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  adviceSummary(i18n, record),
                  style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
                ),
              ),
            ],
          ),
          subtitle: Caption(i18n.d(record.createdAt, withTime: true)),
          children: [
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(color: context.brihi.muted, borderRadius: BorderRadius.circular(10)),
              child: SelectableText(
                _json.convert({'input': record.input, 'engine': record.engineVersion}),
                style: const TextStyle(fontFamily: 'monospace', fontSize: 11),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
