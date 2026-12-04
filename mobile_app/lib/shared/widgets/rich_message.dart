import 'package:flutter/material.dart';

/// Minimal, safe rendering of the assistant's text: paragraphs, bullet lists and **bold**.
class RichMessage extends StatelessWidget {
  const RichMessage(this.text, {super.key, this.color});

  final String text;
  final Color? color;

  static final _bullet = RegExp(r'^\s*(?:[-*•]|\d+[.)])\s+(.*)$');

  @override
  Widget build(BuildContext context) {
    final style = TextStyle(fontSize: 15, height: 1.4, color: color);
    final blocks = <Widget>[];
    for (final raw in text.split('\n')) {
      final line = raw.trimRight();
      final match = _bullet.firstMatch(line);
      if (match != null) {
        blocks.add(Padding(
          padding: const EdgeInsets.only(top: 3, left: 4),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('•  ', style: style),
              Expanded(child: Text.rich(_inline(match.group(1)!, style))),
            ],
          ),
        ));
      } else if (line.trim().isNotEmpty) {
        blocks.add(Padding(
          padding: const EdgeInsets.only(top: 6),
          child: Text.rich(_inline(line, style)),
        ));
      }
    }
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: blocks);
  }

  static TextSpan _inline(String s, TextStyle style) => TextSpan(
        style: style,
        children: [
          for (final part in _tokens(s))
            part.startsWith('**') && part.endsWith('**') && part.length > 4
                ? TextSpan(text: part.substring(2, part.length - 2), style: const TextStyle(fontWeight: FontWeight.w800))
                : TextSpan(text: part),
        ],
      );

  /// Splits [s] into plain and `**bold**` tokens, keeping the bold markers.
  static List<String> _tokens(String s) =>
      RegExp(r'\*\*[^*]+\*\*|[^*]+|\*').allMatches(s).map((m) => m[0]!).toList();
}
