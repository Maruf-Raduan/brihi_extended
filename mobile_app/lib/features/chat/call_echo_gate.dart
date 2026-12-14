import 'dart:async';
import 'dart:math' as math;
import 'dart:typed_data';

// Residual speaker echo and light background noise are usually below this PCM level.
const _bargeInLevel = 1200.0;
// The plugin reports its own queue size after writing to the native player.
// The native output buffer and speaker can still be playing those samples.
const _playbackTail = Duration(milliseconds: 300);

class CallEchoGate {
  CallEchoGate({required this.onPlaybackDrained});

  final void Function() onPlaybackDrained;
  bool _playing = false;
  Timer? _drainTimer;

  void onAudioQueued() {
    _cancelDrain();
    _playing = true;
  }

  void onQueueEmpty() {
    if (!_playing) return;
    _drainTimer ??= Timer(_playbackTail, () {
      reset();
      onPlaybackDrained();
    });
  }

  void reset() {
    _cancelDrain();
    _playing = false;
  }

  void _cancelDrain() {
    _drainTimer?.cancel();
    _drainTimer = null;
  }

  Uint8List filterMic(Uint8List chunk) {
    if (!_playing || _loudness(chunk) >= _bargeInLevel) return chunk;
    return Uint8List(chunk.length);
  }

  /// Root mean square of 16-bit little-endian PCM, 0 to 32768.
  static double _loudness(Uint8List chunk) {
    final samples = ByteData.sublistView(chunk);
    final count = chunk.lengthInBytes ~/ 2;
    if (count == 0) return 0;
    var sum = 0.0;
    for (var i = 0; i < count; i++) {
      final sample = samples.getInt16(i * 2, Endian.little);
      sum += sample * sample;
    }
    return math.sqrt(sum / count);
  }
}
