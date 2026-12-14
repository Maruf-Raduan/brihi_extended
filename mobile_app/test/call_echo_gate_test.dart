import 'dart:typed_data';

import 'package:brihi/features/chat/call_echo_gate.dart';
import 'package:flutter_test/flutter_test.dart';

Uint8List _pcm(int level) =>
    Uint8List(4)
      ..buffer.asByteData().setInt16(0, level, Endian.little)
      ..buffer.asByteData().setInt16(2, -level, Endian.little);

void main() {
  testWidgets(
    'a drained software queue still allows time for speaker audio to finish',
    (tester) async {
      var drained = 0;
      final gate = CallEchoGate(onPlaybackDrained: () => drained++);
      final echo = _pcm(900);

      gate.onAudioQueued();
      gate.onQueueEmpty();
      await tester.pump(const Duration(milliseconds: 299));

      expect(gate.filterMic(echo), orderedEquals([0, 0, 0, 0]));
      expect(drained, 0);

      await tester.pump(const Duration(milliseconds: 1));

      expect(gate.filterMic(echo), same(echo));
      expect(drained, 1);
    },
  );

  testWidgets('loud speech can interrupt while the speaker is still draining', (
    tester,
  ) async {
    final gate = CallEchoGate(onPlaybackDrained: () {});
    final speech = _pcm(1800);

    gate.onAudioQueued();
    gate.onQueueEmpty();

    expect(gate.filterMic(speech), same(speech));
    await tester.pump(const Duration(milliseconds: 300));
  });

  testWidgets('new audio keeps the guard active across a gap between chunks', (
    tester,
  ) async {
    var drained = 0;
    final gate = CallEchoGate(onPlaybackDrained: () => drained++);
    final echo = _pcm(900);

    gate.onAudioQueued();
    gate.onQueueEmpty();
    await tester.pump(const Duration(milliseconds: 200));
    gate.onAudioQueued();
    await tester.pump(const Duration(milliseconds: 200));

    expect(gate.filterMic(echo), orderedEquals([0, 0, 0, 0]));
    expect(drained, 0);

    gate.onQueueEmpty();
    await tester.pump(const Duration(milliseconds: 300));

    expect(drained, 1);
  });

  testWidgets('reset discards a pending drain notification', (tester) async {
    var drained = 0;
    final gate = CallEchoGate(onPlaybackDrained: () => drained++);
    final speech = _pcm(900);

    gate.onAudioQueued();
    gate.onQueueEmpty();
    gate.reset();
    await tester.pump(const Duration(milliseconds: 300));

    expect(gate.filterMic(speech), same(speech));
    expect(drained, 0);
  });
}
