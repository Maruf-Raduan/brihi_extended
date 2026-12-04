import 'package:flutter/material.dart';

import 'package:brihi/core/theme/app_theme.dart';

/// Card with a bold title, an optional subtitle and a body.
class SectionCard extends StatelessWidget {
  const SectionCard({super.key, this.title, this.subtitle, required this.child, this.padding = 16});

  final String? title;
  final String? subtitle;
  final Widget child;
  final double padding;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: EdgeInsets.all(padding),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (title != null)
              Text(title!, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
            if (subtitle != null)
              Padding(
                padding: const EdgeInsets.only(top: 2),
                child: Text(subtitle!, style: TextStyle(color: context.brihi.mutedForeground, fontSize: 13)),
              ),
            if (title != null || subtitle != null) const SizedBox(height: 14),
            child,
          ],
        ),
      ),
    );
  }
}

/// Muted caption under a form or result.
class Caption extends StatelessWidget {
  const Caption(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) =>
      Text(text, style: TextStyle(color: context.brihi.mutedForeground, fontSize: 12));
}

/// Label above a value, used in detail grids.
class LabeledValue extends StatelessWidget {
  const LabeledValue({super.key, required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Caption(label),
          const SizedBox(height: 2),
          Text(value, style: const TextStyle(fontWeight: FontWeight.w700)),
        ],
      );
}

/// Label/value tiles laid out two per row.
class MetricGrid extends StatelessWidget {
  const MetricGrid({super.key, required this.items});

  final List<(String, String)> items;

  static const _gap = 8.0;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
        builder: (context, constraints) {
          final width = (constraints.maxWidth - _gap) / 2;
          return Wrap(
            spacing: _gap,
            runSpacing: _gap,
            children: [
              for (final (label, value) in items)
                SizedBox(
                  width: width,
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      color: context.scheme.surface,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: context.scheme.outlineVariant),
                    ),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                      child: LabeledValue(label: label, value: value),
                    ),
                  ),
                ),
            ],
          );
        },
      );
}
