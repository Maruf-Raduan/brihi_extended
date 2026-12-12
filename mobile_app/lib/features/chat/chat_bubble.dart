import 'package:flutter/material.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/models/chat.dart';
import 'package:brihi/shared/widgets/app_badge.dart';
import 'package:brihi/shared/widgets/rich_message.dart';

/// One message on screen. Stored tool-call rows are folded into the answer that used them.
class ChatBubbleData {
  const ChatBubbleData._({required this.fromUser, required this.text, this.tools = const []});

  factory ChatBubbleData.user(String text) => ChatBubbleData._(fromUser: true, text: text);

  factory ChatBubbleData.assistant(String text, List<String> tools) =>
      ChatBubbleData._(fromUser: false, text: text, tools: tools);

  final bool fromUser;
  final String text;
  final List<String> tools;

  static List<ChatBubbleData> fromMessages(List<ChatMessage> messages) {
    final bubbles = <ChatBubbleData>[];
    var pendingTools = <String>[];
    for (final m in messages) {
      if (m.role == 'user') {
        bubbles.add(ChatBubbleData.user(m.content));
        pendingTools = [];
      } else if (m.role == 'assistant' && m.toolNames.isNotEmpty) {
        pendingTools.addAll(m.toolNames);
      } else if (m.role == 'assistant') {
        bubbles.add(ChatBubbleData.assistant(m.content, pendingTools.toSet().toList()));
        pendingTools = [];
      }
    }
    return bubbles;
  }
}

class ChatBubble extends StatelessWidget {
  const ChatBubble({super.key, required this.data, this.speaking = false, this.onListen});

  final ChatBubbleData data;
  final bool speaking;
  final VoidCallback? onListen;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final scheme = context.scheme;
    final fromUser = data.fromUser;
    final bubble = Container(
      constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.8),
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
      decoration: BoxDecoration(
        color: fromUser ? scheme.primary : context.brihi.muted,
        borderRadius: BorderRadius.only(
          topLeft: const Radius.circular(18),
          topRight: const Radius.circular(18),
          bottomLeft: Radius.circular(fromUser ? 18 : 4),
          bottomRight: Radius.circular(fromUser ? 4 : 18),
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          fromUser
              ? Text(data.text, style: TextStyle(fontSize: 15, color: scheme.onPrimary))
              : RichMessage(data.text),
          if (onListen != null)
            TextButton.icon(
              onPressed: onListen,
              icon: Icon(speaking ? Icons.stop : Icons.volume_up_outlined, size: 18),
              label: Text(i18n.t(speaking ? 'chat.stopListen' : 'chat.listen')),
            ),
          if (data.tools.isNotEmpty) ...[
            const SizedBox(height: 8),
            Wrap(
              spacing: 6,
              runSpacing: 4,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text('${i18n.t('chat.tools')}:', style: TextStyle(fontSize: 12, color: context.brihi.mutedForeground)),
                for (final tool in data.tools)
                  AppBadge(i18n.tx('chat.tool.$tool', tool), tone: BadgeTone.outline),
              ],
            ),
          ],
        ],
      ),
    );

    return Row(
      mainAxisAlignment: fromUser ? MainAxisAlignment.end : MainAxisAlignment.start,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (!fromUser) ...[
          CircleAvatar(
            radius: 15,
            backgroundColor: scheme.primary,
            child: Icon(Icons.smart_toy_outlined, size: 17, color: scheme.onPrimary),
          ),
          const SizedBox(width: 8),
        ],
        Flexible(child: bubble),
      ],
    );
  }
}
