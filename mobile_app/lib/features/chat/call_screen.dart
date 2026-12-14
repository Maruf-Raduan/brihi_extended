import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_pcm_sound/flutter_pcm_sound.dart';
import 'package:provider/provider.dart';
import 'package:record/record.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import 'package:brihi/core/i18n/i18n.dart';
import 'package:brihi/core/theme/app_theme.dart';
import 'package:brihi/data/api/agri_api.dart';

enum _Phase { connecting, listening, thinking, speaking, ended }

const _micRate = 16000; // what the Live API takes
const _voiceRate = 24000; // what it sends back
// mic loudness (RMS of 16-bit samples) needed to talk over brihi; a voice close to the phone is well above it,
// echo after cancellation and a fan or distant talk mostly below
const _bargeInLevel = 1200.0;
// answer audio arrives in small bursts; playing each at once leaves gaps on a slow network, so a short head start is
// collected first (bytes of 16-bit mono: 0.4 s), and flushed after a short wait if the answer is shorter than that
const _headStartBytes = _voiceRate * 2 * 4 ~/ 10;
const _headStartWait = Duration(milliseconds: 300);

/// A live two-way voice call with brihi: the farmer can speak at any time, also over the answer.
class CallScreen extends StatefulWidget {
  const CallScreen({super.key, this.landId, this.sessionId, this.onSession});

  final String? landId;
  final String? sessionId;
  final ValueChanged<String>? onSession;

  static Future<void> open(BuildContext context, {String? landId, String? sessionId, ValueChanged<String>? onSession}) =>
      Navigator.of(context, rootNavigator: true).push(MaterialPageRoute(
        fullscreenDialog: true,
        builder: (_) => CallScreen(landId: landId, sessionId: sessionId, onSession: onSession),
      ));

  @override
  State<CallScreen> createState() => _CallScreenState();
}

class _CallScreenState extends State<CallScreen> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse = AnimationController(vsync: this, duration: const Duration(milliseconds: 1600))..repeat();
  final _mic = AudioRecorder();
  WebSocketChannel? _socket;
  StreamSubscription<Uint8List>? _micSub;
  _Phase _phase = _Phase.connecting;
  String _heard = '';
  String _said = '';
  String? _problem;
  bool _over = false;
  final _head = BytesBuilder(copy: false);
  bool _primed = false;
  Timer? _headTimer;
  late String? _session = widget.sessionId;

  @override
  void initState() {
    super.initState();
    unawaited(_connect());
  }

  void _set(_Phase phase) {
    if (mounted && !_over) setState(() => _phase = phase);
  }

  Future<void> _connect() async {
    _over = false;
    setState(() {
      _phase = _Phase.connecting;
      _problem = null;
      _heard = '';
      _said = '';
    });
    final api = context.read<AgriApi>();
    final lang = context.read<I18n>().lang.code;
    if (!await _mic.hasPermission()) return _fail('mic');
    try {
      await FlutterPcmSound.setup(sampleRate: _voiceRate, channelCount: 1);
      await FlutterPcmSound.setFeedThreshold(_voiceRate ~/ 10);
      FlutterPcmSound.setFeedCallback((remaining) {
        if (remaining == 0 && _phase == _Phase.speaking) {
          _primed = false;
          _set(_Phase.listening);
        }
      });
      final socket = WebSocketChannel.connect(api.liveUri);
      _socket = socket;
      await socket.ready;
      socket.sink.add(jsonEncode({'token': await api.token(), 'land_id': widget.landId, 'session_id': _session, 'lang': lang}));
      socket.stream.listen(_onMessage, onDone: () => _hangUp(ended: true), onError: (_) => _fail('failed'));
    } catch (_) {
      _fail('failed');
    }
  }

  Future<void> _onMessage(dynamic data) async {
    if (_over) return;
    if (data is List<int>) {
      _set(_Phase.speaking);
      if (_primed) return _play(Uint8List.fromList(data));
      _head.add(data);
      if (_head.length >= _headStartBytes) return _flushHead();
      _headTimer ??= Timer(_headStartWait, _flushHead);
      return;
    }
    final m = jsonDecode(data as String) as Map<String, dynamic>;
    switch (m['type']) {
      case 'ready':
        await _startMic();
        _set(_Phase.listening);
      case 'heard':
        if (mounted) setState(() => _heard = '${m['text'] ?? ''}');
      case 'said':
        if (mounted) setState(() => _said = '${m['text'] ?? ''}');
      case 'thinking':
        _set(_Phase.thinking);
      case 'interrupted':
        await _hush();
        _set(_Phase.listening);
      case 'turn':
        final id = m['session_id'];
        if (id is String) {
          _session = id;
          widget.onSession?.call(id);
        }
      case 'error':
        _fail('${m['code'] ?? 'failed'}');
    }
  }

  Future<void> _play(Uint8List bytes) => FlutterPcmSound.feed(PcmArrayInt16(bytes: bytes.buffer.asByteData()));

  Future<void> _flushHead() async {
    _headTimer?.cancel();
    _headTimer = null;
    if (_over || _head.isEmpty) return;
    _primed = true;
    await _play(_head.takeBytes());
  }

  Future<void> _startMic() async {
    final stream = await _mic.startStream(const RecordConfig(
      encoder: AudioEncoder.pcm16bits,
      sampleRate: _micRate,
      numChannels: 1,
      echoCancel: true,
      noiseSuppress: true,
      // Android only cancels the phone's own echo well in call mode: with the default source the answer coming out of
      // the speaker reached the model as the farmer talking, and it kept stopping to listen
      androidConfig: AndroidRecordConfig(
        audioSource: AndroidAudioSource.voiceCommunication,
        audioManagerMode: AudioManagerMode.modeInCommunication,
        speakerphone: true,
      ),
    ));
    _micSub = stream.listen((chunk) {
      if (_over) return;
      // while brihi talks, only clear speech gets through so leftover echo and light noise do not cut the answer off;
      // silence is sent in its place to keep the stream steady
      if (_phase == _Phase.speaking && _loudness(chunk) < _bargeInLevel) chunk = Uint8List(chunk.length);
      _socket?.sink.add(chunk);
    });
  }

  /// Root mean square of 16-bit little-endian PCM, 0 to 32768.
  static double _loudness(Uint8List chunk) {
    final samples = chunk.buffer.asByteData(chunk.offsetInBytes, chunk.lengthInBytes);
    final n = chunk.lengthInBytes ~/ 2;
    if (n == 0) return 0;
    var sum = 0.0;
    for (var i = 0; i < n; i++) {
      final s = samples.getInt16(i * 2, Endian.little);
      sum += s * s;
    }
    return math.sqrt(sum / n);
  }

  /// Stops what is playing at once, when the farmer talks over brihi.
  Future<void> _hush() async {
    _headTimer?.cancel();
    _headTimer = null;
    _head.clear();
    _primed = false;
    await FlutterPcmSound.release();
    await FlutterPcmSound.setup(sampleRate: _voiceRate, channelCount: 1);
  }

  void _fail(String code) {
    if (_over) return;
    _hangUp();
    if (mounted) setState(() => _problem = code);
  }

  void _hangUp({bool ended = false}) {
    if (_over) return;
    _over = true;
    _headTimer?.cancel();
    unawaited(_micSub?.cancel());
    unawaited(_mic.stop().catchError((_) => null));
    unawaited(_socket?.sink.close());
    unawaited(FlutterPcmSound.release().catchError((_) {}));
    if (mounted) setState(() => _phase = _Phase.ended);
  }

  @override
  void dispose() {
    _hangUp();
    _pulse.dispose();
    unawaited(_mic.dispose());
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final i18n = context.i18n;
    final live = _phase != _Phase.ended;
    return Scaffold(
      backgroundColor: BrihiPalette.leafDeep,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            children: [
              Text(i18n.t('call.title'), style: const TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.w800)),
              const Spacer(),
              SizedBox.square(
                dimension: 220,
                child: AnimatedBuilder(
                  animation: _pulse,
                  builder: (_, __) => Stack(
                    alignment: Alignment.center,
                    children: [
                      if (_phase == _Phase.listening || _phase == _Phase.speaking)
                        for (final shift in [0.0, 0.5])
                          Container(
                            width: 130 + 90 * ((_pulse.value + shift) % 1),
                            height: 130 + 90 * ((_pulse.value + shift) % 1),
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              color: BrihiPalette.lime.withValues(alpha: 0.18 * (1 - (_pulse.value + shift) % 1)),
                            ),
                          ),
                      Container(
                        width: 130,
                        height: 130,
                        decoration: const BoxDecoration(
                          shape: BoxShape.circle,
                          gradient: LinearGradient(colors: [Color(0xFF22C55E), Color(0xFF15803D)]),
                        ),
                        child: Icon(
                          _phase == _Phase.speaking ? Icons.graphic_eq_rounded : Icons.mic_rounded,
                          color: Colors.white,
                          size: 60,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 20),
              Text(
                i18n.t('call.${_phase.name}'),
                style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w700),
              ),
              if (_heard.isNotEmpty) ...[
                const SizedBox(height: 10),
                Text('“$_heard”', textAlign: TextAlign.center, style: const TextStyle(color: Color(0xB3FFFFFF))),
              ],
              if (_said.isNotEmpty) ...[
                const SizedBox(height: 14),
                Container(
                  constraints: const BoxConstraints(maxHeight: 180),
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.1), borderRadius: BorderRadius.circular(16)),
                  child: SingleChildScrollView(child: Text(_said, style: const TextStyle(color: Colors.white, height: 1.45))),
                ),
              ],
              if (_problem != null) ...[
                const SizedBox(height: 12),
                Text(i18n.tx('call.err.$_problem', i18n.t('call.err.failed')), textAlign: TextAlign.center, style: const TextStyle(color: Color(0xFFFCA5A5), fontWeight: FontWeight.w700)),
              ],
              const Spacer(),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  if (!live) ...[
                    FilledButton.icon(
                      style: FilledButton.styleFrom(backgroundColor: const Color(0xFF22C55E)),
                      onPressed: _connect,
                      icon: const Icon(Icons.call_rounded),
                      label: Text(i18n.t('call.again')),
                    ),
                    const SizedBox(width: 16),
                  ],
                  FloatingActionButton.large(
                    heroTag: 'end-call',
                    backgroundColor: const Color(0xFFDC2626),
                    foregroundColor: Colors.white,
                    shape: const CircleBorder(),
                    tooltip: i18n.t('call.end'),
                    onPressed: () => Navigator.of(context).pop(),
                    child: const Icon(Icons.call_end_rounded, size: 36),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
