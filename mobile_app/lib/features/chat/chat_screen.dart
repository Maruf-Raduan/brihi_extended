import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/network/api_exception.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/core/utils/helpers.dart';
import 'package:brihi/core/voice/voice.dart';
import 'package:brihi/data/api/agri_api.dart';
import 'package:brihi/data/lands_store.dart';
import 'package:brihi/data/models/chat.dart';
import 'package:brihi/features/chat/call_screen.dart';
import 'package:brihi/features/chat/chat_bubble.dart';
import 'package:brihi/features/chat/chat_history_sheet.dart';
import 'package:brihi/features/chat/land_picker.dart';
import 'package:brihi/shared/resource.dart';
import 'package:brihi/shared/widgets/notice.dart';

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key, this.initialLandId});

  /// Land the conversation is about, from `/chat?land=<id>`.
  final String? initialLandId;

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  static const _maxMessageLength = 4000;

  late final AgriApi _api = context.read<AgriApi>();
  late final Resource<List<ChatSession>> _sessions = Resource(_api.listChatSessions);
  final _input = TextEditingController();
  final _scroll = ScrollController();
  late final Voice _voice = Voice(_api.chatSpeech);

  String? _landId;
  String? _sessionId;
  List<ChatBubbleData> _bubbles = [];
  bool _busy = false;
  bool _unavailable = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _landId = widget.initialLandId;
  }

  @override
  void didUpdateWidget(ChatScreen old) {
    super.didUpdateWidget(old);
    // Opened again from another land's "ask brihi" button.
    if (old.initialLandId != widget.initialLandId && _sessionId == null) {
      setState(() => _landId = widget.initialLandId);
    }
  }

  @override
  void dispose() {
    _sessions.dispose();
    _input.dispose();
    _scroll.dispose();
    _voice.dispose();
    super.dispose();
  }

  void _scrollToEnd() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scroll.hasClients) {
        unawaited(_scroll.animateTo(
          _scroll.position.maxScrollExtent,
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeOut,
        ));
      }
    });
  }

  String _errorMessage(Object e) {
    final i18n = context.i18nRead;
    return errorText(e, networkMessage: i18n.t('common.networkError'), fallback: i18n.t('common.somethingWrong'));
  }

  /// After a voice call, the conversation it saved is shown as text.
  Future<void> _call() async {
    String? session;
    await CallScreen.open(context, landId: _landId, sessionId: _sessionId, onSession: (id) => session = id);
    if (session == null || !mounted) return;
    try {
      final found = (await _api.listChatSessions()).where((x) => x.id == session).firstOrNull;
      if (found != null && mounted) await _openSession(found);
    } catch (_) {
      // the call itself worked; the transcript shows up in the history later
    }
  }

  void _newChat() => setState(() {
        _sessionId = null;
        _bubbles = [];
        _error = null;
      });

  Future<void> _openSession(ChatSession session) async {
    setState(() {
      _error = null;
      _sessionId = session.id;
      _landId = session.landId;
    });
    try {
      final messages = await _api.listChatMessages(session.id);
      if (!mounted) return;
      setState(() => _bubbles = ChatBubbleData.fromMessages(messages));
      _scrollToEnd();
    } catch (e) {
      if (mounted) setState(() => _error = _errorMessage(e));
    }
  }

  Future<void> _send(String text) async {
    final message = text.trim();
    if (message.isEmpty || _busy || _voice.listening) return;
    setState(() {
      _error = null;
      _busy = true;
      _bubbles = [..._bubbles, ChatBubbleData.user(message)];
    });
    _input.clear();
    _scrollToEnd();
    try {
      final reply = await _api.chatSend(
        message: message,
        sessionId: _sessionId,
        landId: _sessionId == null ? _landId : null,
      );
      if (!mounted) return;
      setState(() {
        _sessionId = reply.sessionId;
        _bubbles = [..._bubbles, ChatBubbleData.assistant(reply.reply, reply.tools)];
      });
      unawaited(_sessions.reload());
    } catch (e) {
      if (!mounted) return;
      if (e is ApiException && e.status == 503) {
        setState(() => _unavailable = true);
      } else {
        setState(() => _error = _errorMessage(e));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
      _scrollToEnd();
    }
  }

  Future<void> _toggleMic() async {
    final i18n = context.i18nRead;
    final ok = await _voice.toggleListening(
      bangla: i18n.isBangla,
      onText: (text) {
        if (mounted) setState(() => _input.text = text);
      },
    );
    if (mounted) setState(() => _error = ok ? null : i18n.t('chat.voiceFailed'));
  }

  Future<void> _toggleListen(String text) async {
    final i18n = context.i18nRead;
    final ok = await _voice.toggleSpeaking(text);
    if (mounted) setState(() => _error = ok ? null : i18n.t('chat.listenFailed'));
  }

  Future<void> _showHistory() async {
    final picked = await showChatHistorySheet(context, sessions: _sessions, currentId: _sessionId);
    if (picked != null) unawaited(_openSession(picked));
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final lands = context.watch<LandsStore>().data ?? const [];
    return Scaffold(
      appBar: AppBar(
        title: Text(i18n.t('chat.title')),
        actions: [
          IconButton.filledTonal(tooltip: i18n.t('call.start'), icon: const Icon(Icons.call_rounded), onPressed: _call),
          IconButton(tooltip: i18n.t('chat.history'), icon: const Icon(Icons.history), onPressed: _showHistory),
          IconButton(tooltip: i18n.t('chat.new'), icon: const Icon(Icons.add_comment_outlined), onPressed: _newChat),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
            child: ChatLandPicker(
              lands: lands,
              landId: lands.any((x) => x.land.id == _landId) ? _landId : null,
              onChanged: _sessionId != null ? null : (id) => setState(() => _landId = id),
            ),
          ),
          Expanded(child: ListenableBuilder(listenable: _voice, builder: (_, __) => _messages(i18n))),
          if (_unavailable)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
              child: Notice(tone: NoticeTone.warning, message: i18n.t('chat.unavailable')),
            ),
          if (_error != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
              child: Notice(tone: NoticeTone.error, message: _error),
            ),
          ListenableBuilder(listenable: _voice, builder: (_, __) => _composer(i18n)),
        ],
      ),
    );
  }

  Widget _messages(I18n i18n) {
    if (_bubbles.isEmpty && !_busy) return _Suggestions(onPick: _send);
    return ListView(
      controller: _scroll,
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
      children: [
        for (final bubble in _bubbles) ...[
          ChatBubble(
            data: bubble,
            speaking: _voice.speaking == bubble.text,
            onListen: bubble.fromUser ? null : () => _toggleListen(bubble.text),
          ),
          const SizedBox(height: 12),
        ],
        if (_busy)
          Row(
            children: [
              const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2)),
              const SizedBox(width: 10),
              Text(i18n.t('chat.thinking'), style: TextStyle(color: context.brihi.mutedForeground)),
            ],
          ),
      ],
    );
  }

  Widget _composer(I18n i18n) => SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(12, 4, 12, 10),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Expanded(
                child: TextField(
                  controller: _input,
                  minLines: 1,
                  maxLines: 5,
                  maxLength: _maxMessageLength,
                  textInputAction: TextInputAction.newline,
                  onChanged: (_) => setState(() {}),
                  decoration: InputDecoration(hintText: i18n.t('chat.placeholder'), counterText: ''),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.outlined(
                tooltip: i18n.t(_voice.listening ? 'chat.stopMic' : 'chat.mic'),
                onPressed: _busy ? null : _toggleMic,
                icon: Icon(_voice.listening ? Icons.stop : Icons.mic),
              ),
              const SizedBox(width: 4),
              IconButton.filled(
                tooltip: i18n.t('chat.send'),
                onPressed: _busy || _voice.listening || _input.text.trim().isEmpty ? null : () => _send(_input.text),
                icon: const Icon(Icons.send),
              ),
            ],
          ),
        ),
      );
}

class _Suggestions extends StatelessWidget {
  const _Suggestions({required this.onPick});

  final ValueChanged<String> onPick;

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            CircleAvatar(
              radius: 30,
              backgroundColor: context.brihi.accent,
              child: Icon(Icons.auto_awesome, size: 30, color: context.scheme.primary),
            ),
            const SizedBox(height: 14),
            Text(i18n.t('chat.empty'), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
            const SizedBox(height: 4),
            Text(
              i18n.t('chat.sub'),
              textAlign: TextAlign.center,
              style: TextStyle(color: context.brihi.mutedForeground, fontSize: 13),
            ),
            const SizedBox(height: 16),
            Wrap(
              alignment: WrapAlignment.center,
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final key in const ['chat.s1', 'chat.s2', 'chat.s3'])
                  ActionChip(label: Text(i18n.t(key)), onPressed: () => onPick(i18n.t(key))),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
