import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';

class Logo extends StatelessWidget {
  const Logo({super.key, this.size = 40});

  final double size;

  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(size * 0.22),
        child: Image.asset('assets/images/logo.png', width: size, height: size),
      );
}

/// Logo plus the "ব্রীহি brihi" wordmark.
class Brand extends StatelessWidget {
  const Brand({super.key});

  @override
  Widget build(BuildContext context) => Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Logo(size: 36),
          const SizedBox(width: 10),
          Text(
            'ব্রীহি',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: context.scheme.onSurface),
          ),
          const SizedBox(width: 6),
          Text(
            'brihi',
            style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: context.brihi.mutedForeground),
          ),
        ],
      );
}

/// বাংলা | EN switch.
class LangToggle extends StatelessWidget {
  const LangToggle({super.key});

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return SegmentedButton<Lang>(
      showSelectedIcon: false,
      style: SegmentedButton.styleFrom(
        visualDensity: VisualDensity.compact,
        foregroundColor: Theme.of(context).colorScheme.onSurface,
      ),
      segments: const [
        ButtonSegment(value: Lang.bn, label: Text('বাংলা')),
        ButtonSegment(value: Lang.en, label: Text('EN')),
      ],
      selected: {i18n.lang},
      onSelectionChanged: (selection) => i18n.setLang(selection.first),
    );
  }
}
