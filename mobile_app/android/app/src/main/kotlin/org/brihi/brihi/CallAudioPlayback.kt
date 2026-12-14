package org.brihi.brihi

import android.app.Activity
import android.media.AudioAttributes
import android.media.AudioDeviceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRouting
import android.media.AudioTrack
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.util.Log
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodChannel

internal class CallAudioPlayback(private val activity: Activity, messenger: BinaryMessenger) {
    private val audioManager = checkNotNull(activity.getSystemService(AudioManager::class.java))
    private val channel = MethodChannel(messenger, "org.brihi.brihi/call_audio")
    private val handler = Handler(Looper.getMainLooper())
    private val queued = ArrayDeque<ByteArray>()
    private val pump = Runnable {
        pumpPosted = false
        playQueuedAudio()
    }
    private var pumpPosted = false
    private var track: AudioTrack? = null
    private var chunkOffset = 0
    private var writtenFrames = 0L
    private var previousVolumeStream: Int? = null
    private var requestedSpeaker = false

    init {
        channel.setMethodCallHandler { call, result ->
            try {
                when (call.method) {
                    "setup" -> setup(requireNotNull(call.argument<Int>("sampleRate")))
                    "routeCall" -> routeCall()
                    "feed" -> {
                        checkNotNull(track)
                        val bytes = call.arguments as ByteArray
                        require(bytes.isNotEmpty() && bytes.size % 2 == 0)
                        queued.addLast(bytes)
                        schedulePump(0)
                    }
                    "interrupt" -> stopPlayback()
                    "release" -> release()
                    else -> {
                        result.notImplemented()
                        return@setMethodCallHandler
                    }
                }
                result.success(null)
            } catch (exception: RuntimeException) {
                result.error("call_audio", exception.message, null)
            }
        }
    }

    private fun setup(sampleRate: Int) {
        release()
        val format = AudioFormat.Builder()
            .setSampleRate(sampleRate)
            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
            .build()
        val minBuffer = AudioTrack.getMinBufferSize(sampleRate, format.channelMask, format.encoding)
        check(minBuffer > 0) { "Unsupported call audio format" }
        val player = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build(),
            )
            .setAudioFormat(format)
            .setBufferSizeInBytes(maxOf(minBuffer, sampleRate * 2 / 5))
            .setTransferMode(AudioTrack.MODE_STREAM)
            .build()
        if (player.state != AudioTrack.STATE_INITIALIZED) {
            player.release()
            error("Could not initialize call playback")
        }
        player.addOnRoutingChangedListener(AudioRouting.OnRoutingChangedListener { routing ->
            routing.routedDevice?.let { Log.i("BrihiCallAudio", "Playback output device type ${it.type}") }
        }, handler)
        track = player
    }

    private fun routeCall() {
        checkNotNull(track)
        if (previousVolumeStream == null) previousVolumeStream = activity.volumeControlStream
        activity.volumeControlStream = AudioManager.STREAM_VOICE_CALL

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            val activeType = audioManager.communicationDevice?.type
            if (activeType == null || activeType == AudioDeviceInfo.TYPE_BUILTIN_EARPIECE ||
                activeType == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER
            ) {
                audioManager.availableCommunicationDevices
                    .firstOrNull { it.type == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER }
                    ?.let { requestedSpeaker = audioManager.setCommunicationDevice(it) }
            }
        }
    }

    private fun playQueuedAudio() {
        val player = track ?: return
        try {
            while (queued.isNotEmpty()) {
                val chunk = queued.first()
                val count = player.write(chunk, chunkOffset, chunk.size - chunkOffset, AudioTrack.WRITE_NON_BLOCKING)
                check(count >= 0) { "Call playback write failed ($count)" }
                if (count == 0) break
                writtenFrames += count / 2
                chunkOffset += count
                if (chunkOffset == chunk.size) {
                    queued.removeFirst()
                    chunkOffset = 0
                }
                if (player.playState != AudioTrack.PLAYSTATE_PLAYING) player.play()
            }

            if (queued.isEmpty() && player.playbackHeadPosition.toUInt().toLong() >= writtenFrames) {
                stopPlayback()
                channel.invokeMethod("drained", null)
            } else {
                schedulePump(20)
            }
        } catch (exception: RuntimeException) {
            runCatching { release() }
            channel.invokeMethod("error", null)
        }
    }

    private fun schedulePump(delayMillis: Long) {
        if (!pumpPosted) pumpPosted = handler.postDelayed(pump, delayMillis)
    }

    private fun stopPlayback() {
        handler.removeCallbacks(pump)
        pumpPosted = false
        queued.clear()
        chunkOffset = 0
        writtenFrames = 0
        track?.let { player ->
            if (player.playState == AudioTrack.PLAYSTATE_PLAYING) player.pause()
            player.flush()
        }
    }

    private fun release() {
        try {
            stopPlayback()
        } finally {
            track?.release()
            track = null
            previousVolumeStream?.let { activity.volumeControlStream = it }
            previousVolumeStream = null
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S && requestedSpeaker) {
                requestedSpeaker = false
                audioManager.clearCommunicationDevice()
            }
        }
    }

    fun dispose() {
        channel.setMethodCallHandler(null)
        release()
    }
}
