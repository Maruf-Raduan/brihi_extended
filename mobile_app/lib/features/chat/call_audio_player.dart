import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_pcm_sound/flutter_pcm_sound.dart';

class CallAudioPlayer {
  CallAudioPlayer({
    required this.sampleRate,
    required this.onDrained,
    required this.onError,
  });

  static const _channel = MethodChannel('org.brihi.brihi/call_audio');
  final int sampleRate;
  final VoidCallback onDrained;
  final VoidCallback onError;

  final _isAndroid = !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  Future<void> setup() async {
    if (_isAndroid) {
      _channel.setMethodCallHandler((call) async {
        switch (call.method) {
          case 'drained':
            onDrained();
          case 'error':
            onError();
        }
      });
      await _channel.invokeMethod<void>('setup', {'sampleRate': sampleRate});
      return;
    }

    await FlutterPcmSound.setup(sampleRate: sampleRate, channelCount: 1);
    await FlutterPcmSound.setFeedThreshold(sampleRate ~/ 10);
    FlutterPcmSound.setFeedCallback((remaining) {
      if (remaining == 0) onDrained();
    });
  }

  Future<void> routeCall() async {
    if (_isAndroid) await _channel.invokeMethod<void>('routeCall');
  }

  Future<void> feed(Uint8List bytes) =>
      _isAndroid
          ? _channel.invokeMethod<void>('feed', bytes)
          : FlutterPcmSound.feed(
            PcmArrayInt16(bytes: ByteData.sublistView(bytes)),
          );

  Future<void> interrupt() async {
    if (_isAndroid) return _channel.invokeMethod<void>('interrupt');
    await FlutterPcmSound.release();
    await FlutterPcmSound.setup(sampleRate: sampleRate, channelCount: 1);
  }

  Future<void> release() async {
    if (_isAndroid) {
      _channel.setMethodCallHandler(null);
      await _channel.invokeMethod<void>('release');
      return;
    }
    FlutterPcmSound.setFeedCallback(null);
    await FlutterPcmSound.release();
  }
}
