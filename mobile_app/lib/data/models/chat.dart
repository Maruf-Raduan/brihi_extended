import 'package:brihi/core/utils/json_utils.dart';

class ChatSession {
  const ChatSession({required this.id, required this.createdAt, this.landId, this.title});

  factory ChatSession.fromJson(Map<String, dynamic> json) => ChatSession(
        id: asString(json['id']),
        createdAt: asString(json['created_at']),
        landId: asStringOrNull(json['land_id']),
        title: asStringOrNull(json['title']),
      );

  final String id;
  final String createdAt;
  final String? landId;
  final String? title;
}

/// A stored message, including the assistant rows that only carry tool calls.
class ChatMessage {
  const ChatMessage({required this.id, required this.role, required this.content, required this.toolNames});

  factory ChatMessage.fromJson(Map<String, dynamic> json) => ChatMessage(
        id: asInt(json['id']),
        role: asString(json['role']),
        content: asString(json['content']),
        toolNames: json['tool_calls'] is List
            ? (json['tool_calls'] as List).map((c) => asString(asMap(c)['name'])).toList()
            : const [],
      );

  final int id;
  final String role;
  final String content;
  final List<String> toolNames;
}

class ChatReply {
  const ChatReply({required this.sessionId, required this.reply, required this.tools});

  factory ChatReply.fromJson(Map<String, dynamic> json) => ChatReply(
        sessionId: asString(json['session_id']),
        reply: asString(json['reply']),
        tools: (json['tools_used'] is List ? json['tools_used'] as List : const [])
            .map((t) => asString(asMap(t)['tool']))
            .toSet()
            .toList(),
      );

  final String sessionId;
  final String reply;
  final List<String> tools;
}
