import 'package:audioplayers/audioplayers.dart';
import 'package:flutter/foundation.dart';
import 'package:speech_to_text/speech_to_text.dart';

/// Voice in chat: the phone turns speech into the message box, the server reads answers aloud.
class Voice extends ChangeNotifier {
  Voice(this._fetchSpeech);

  final Future<Uint8List> Function(String text) _fetchSpeech;
  final _speech = SpeechToText();
  AudioPlayer? _player;
  bool _ready = false;
  bool _disposed = false;

  bool listening = false;

  /// The answer being read aloud.
  String? speaking;

  /// Starts or stops dictation. Returns false when the phone cannot take voice input.
  Future<bool> toggleListening({required bool bangla, required ValueChanged<String> onText}) async {
    if (listening) {
      await _speech.stop();
      _setListening(false);
      return true;
    }
    try {
      _ready = _ready ||
          await _speech.initialize(
            onStatus: (status) => _setListening(status == 'listening'),
            onError: (_) => _setListening(false),
          );
      if (!_ready) return false;
      await stopSpeaking();
      _setListening(true);
      await _speech.listen(
        onResult: (result) => onText(result.recognizedWords),
        listenOptions: SpeechListenOptions(localeId: bangla ? 'bn_BD' : 'en_US'),
      );
      return true;
    } catch (e) {
      debugPrint('voice input failed: $e');
      _setListening(false);
      return false;
    }
  }

  /// Reads [text] aloud, or stops when it is already being read. Returns false when that failed.
  Future<bool> toggleSpeaking(String text) async {
    final stop = speaking == text;
    await stopSpeaking();
    if (stop) return true;
    _setSpeaking(text);
    try {
      final sound = await _fetchSpeech(text);
      if (_disposed || speaking != text) return true;
      final player = _player ??= AudioPlayer()..onPlayerComplete.listen((_) => _setSpeaking(null));
      await player.play(BytesSource(sound, mimeType: 'audio/wav'));
      return true;
    } catch (e) {
      debugPrint('read aloud failed: $e');
      _setSpeaking(null);
      return false;
    }
  }

  Future<void> stopSpeaking() async {
    if (speaking == null) return;
    _setSpeaking(null);
    await _player?.stop();
  }

  void _setListening(bool value) {
    if (_disposed || listening == value) return;
    listening = value;
    notifyListeners();
  }

  void _setSpeaking(String? text) {
    if (_disposed) return;
    speaking = text;
    notifyListeners();
  }

  @override
  void dispose() {
    _disposed = true;
    if (listening) _speech.cancel();
    _player?.dispose();
    super.dispose();
  }
}
