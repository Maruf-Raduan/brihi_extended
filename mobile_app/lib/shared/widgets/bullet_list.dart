import 'package:flutter/material.dart';

import 'package:brihi/core/theme/app_theme.dart';

/// Plain bulleted list of strings.
class BulletList extends StatelessWidget {
  const BulletList(this.items, {super.key, this.small = false});

  final List<String> items;
  final bool small;

  @override
  Widget build(BuildContext context) {
    final style = TextStyle(fontSize: small ? 12 : 14, color: context.brihi.mutedForeground);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (final item in items)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Padding(
                  padding: const EdgeInsets.only(top: 7, right: 8),
                  child: Container(
                    width: 5,
                    height: 5,
                    decoration: BoxDecoration(color: context.brihi.lime, shape: BoxShape.circle),
                  ),
                ),
                Expanded(child: Text(item, style: style)),
              ],
            ),
          ),
      ],
    );
  }
}
