package com.example.poseonnxdemo

import android.content.ContentResolver
import android.content.res.AssetFileDescriptor
import android.media.Image
import android.media.MediaCodec
import android.media.MediaCodecInfo
import android.media.MediaExtractor
import android.media.MediaFormat
import android.net.Uri
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import android.util.Log
import com.google.mediapipe.framework.image.MPImage
import com.google.mediapipe.framework.image.MediaImageBuilder
import java.util.ArrayDeque
import java.util.Locale
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

class HardwareVideoDecoder(
    private val contentResolver: ContentResolver,
    private val logTag: String = "HardwareVideoDecoder",
    private val queueCapacity: Int = DEFAULT_QUEUE_CAPACITY,
) {

    inner class DecodedFrame internal constructor(
        val image: Image,
        val timestampUs: Long,
        internal val bufferIndex: Int,
    ) {
        private val released = AtomicBoolean(false)

        fun release() {
            if (released.compareAndSet(false, true)) {
                releaseImage(image, bufferIndex)
            }
        }
    }

    private val frameQueue = ArrayDeque<DecodedFrame>()
    private val queueLock = java.lang.Object()
    private val running = AtomicBoolean(false)

    private var decodeThread: HandlerThread? = null
    private var decodeHandler: Handler? = null

    private val bufferInfo = MediaCodec.BufferInfo()
    private var extractor: MediaExtractor? = null
    private var codec: MediaCodec? = null
    private var decodeCompletionLatch: CountDownLatch? = null

    private var dequeuedCount = 0L
    private var droppedCount = 0L
    private var lastStatsLogMs = 0L

    fun start(uri: Uri): Boolean {
        stop()
        ensureDecodeThread()

        val initLatch = CountDownLatch(1)
        var startError: Throwable? = null

        decodeHandler?.post {
            try {
                prepareDecoder(uri)
                running.set(true)
                decodeCompletionLatch = CountDownLatch(1)
                dequeuedCount = 0L
                droppedCount = 0L
                lastStatsLogMs = SystemClock.elapsedRealtime()
            } catch (t: Throwable) {
                startError = t
                Log.e(logTag, "Failed to prepare decoder", t)
                releaseDecoder()
                running.set(false)
            } finally {
                initLatch.countDown()
            }
            if (running.get()) {
                decodeLoop()
            }
        }

        if (!initLatch.await(START_TIMEOUT_MS, TimeUnit.MILLISECONDS)) {
            Log.e(logTag, "Decoder start timeout")
            running.set(false)
            return false
        }

        if (startError != null) {
            return false
        }

        return running.get()
    }

    fun isRunning(): Boolean = running.get()

    fun dequeueFrame(targetTimestampUs: Long, toleranceUs: Long = DEFAULT_TOLERANCE_US): DecodedFrame? {
        synchronized(queueLock) {
            if (frameQueue.isEmpty()) return null

            val deadline = SystemClock.elapsedRealtime() + WAIT_TIMEOUT_MS
            while (frameQueue.isEmpty() && running.get()) {
                val remaining = deadline - SystemClock.elapsedRealtime()
                if (remaining <= 0) break
                try {
                    queueLock.wait(min(remaining, WAIT_STEP_MS))
                } catch (ie: InterruptedException) {
                    Thread.currentThread().interrupt()
                    break
                }
            }

            if (frameQueue.isEmpty()) return null

            val toDrop = mutableListOf<DecodedFrame>()
            var closest: DecodedFrame? = null
            var minDiff = Long.MAX_VALUE

            frameQueue.forEach { frame ->
                val diff = abs(frame.timestampUs - targetTimestampUs)
                if (frame.timestampUs < targetTimestampUs - toleranceUs) {
                    toDrop.add(frame)
                } else if (diff < minDiff) {
                    minDiff = diff
                    closest = frame
                }
            }

            if (toDrop.isNotEmpty()) {
                toDrop.forEach { frame ->
                    frameQueue.remove(frame)
                    frame.release()
                    droppedCount++
                }
            }

            closest?.let { frame ->
                frameQueue.remove(frame)
                dequeuedCount++
                maybeLogStats()
                return frame
            }

            return null
        }
    }

    fun dequeueLatestFrame(): DecodedFrame? {
        synchronized(queueLock) {
            if (frameQueue.isEmpty()) return null
            val latest = frameQueue.removeLast()
            while (frameQueue.isNotEmpty()) {
                val drop = frameQueue.removeLast()
                drop.release()
                droppedCount++
            }
            dequeuedCount++
            maybeLogStats()
            return latest
        }
    }

    fun stop() {
        if (!running.getAndSet(false)) {
            synchronized(queueLock) { queueLock.notifyAll() }
            return
        }
        synchronized(queueLock) { queueLock.notifyAll() }
        decodeCompletionLatch?.await(STOP_WAIT_MS, TimeUnit.MILLISECONDS)
        decodeCompletionLatch = null
        clearQueue()
    }

    fun release() {
        stop()
        decodeThread?.quitSafely()
        decodeThread = null
        decodeHandler = null
    }

    private fun decodeLoop() {
        val localExtractor = extractor
        val localCodec = codec
        if (localExtractor == null || localCodec == null) {
            finishDecode()
            return
        }

        var sawInputEos = false
        var sawOutputEos = false

        try {
            while (running.get() && !sawOutputEos) {
                if (!sawInputEos) {
                    val inputIndex = localCodec.dequeueInputBuffer(DEQUEUE_TIMEOUT_US)
                    if (inputIndex >= 0) {
                        val inputBuffer = localCodec.getInputBuffer(inputIndex)
                        if (inputBuffer != null) {
                            val sampleSize = localExtractor.readSampleData(inputBuffer, 0)
                            if (sampleSize < 0) {
                                localCodec.queueInputBuffer(
                                    inputIndex,
                                    0,
                                    0,
                                    0,
                                    MediaCodec.BUFFER_FLAG_END_OF_STREAM,
                                )
                                sawInputEos = true
                            } else {
                                val presentationTimeUs = max(localExtractor.sampleTime, 0L)
                                localCodec.queueInputBuffer(
                                    inputIndex,
                                    0,
                                    sampleSize,
                                    presentationTimeUs,
                                    localExtractor.sampleFlags,
                                )
                                localExtractor.advance()
                            }
                        }
                    }
                }

                val outputIndex = localCodec.dequeueOutputBuffer(bufferInfo, DEQUEUE_TIMEOUT_US)
                when {
                    outputIndex >= 0 -> {
                        val image = localCodec.getOutputImage(outputIndex)
                        if (image != null) {
                            enqueueFrame(DecodedFrame(image, bufferInfo.presentationTimeUs, outputIndex))
                        } else {
                            localCodec.releaseOutputBuffer(outputIndex, false)
                        }
                        if ((bufferInfo.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) {
                            sawOutputEos = true
                        }
                    }

                    outputIndex == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED -> {
                        Log.i(logTag, "Decoder output format: ")
                    }

                    outputIndex == MediaCodec.INFO_TRY_AGAIN_LATER -> {
                        Thread.sleep(1)
                    }
                }
            }
        } catch (t: Throwable) {
            Log.e(logTag, "Decode loop failed", t)
        } finally {
            running.set(false)
            finishDecode()
        }
    }

    private fun enqueueFrame(frame: DecodedFrame) {
        synchronized(queueLock) {
            while (frameQueue.size >= queueCapacity) {
                val dropped = frameQueue.removeFirst()
                dropped.release()
                droppedCount++
            }
            if (running.get()) {
                frameQueue.addLast(frame)
                queueLock.notifyAll()
            } else {
                frame.release()
            }
        }
    }

    private fun maybeLogStats() {
        val now = SystemClock.elapsedRealtime()
        if (now - lastStatsLogMs >= STATS_LOG_INTERVAL_MS && (dequeuedCount + droppedCount) > 0) {
            val dropRate = (droppedCount * 100.0) / (dequeuedCount + droppedCount)
            val formattedRate = String.format(Locale.US, "%.1f", dropRate)
            Log.i(
                logTag,
                "decoder stats dequeued= dropped= dropRate=% queueSize=",
            )
            lastStatsLogMs = now
        }
    }

    private fun finishDecode() {
        clearQueue()
        releaseDecoder()
        decodeCompletionLatch?.countDown()
        decodeCompletionLatch = null
    }

    private fun releaseDecoder() {
        try {
            codec?.stop()
        } catch (t: Throwable) {
            Log.w(logTag, "Error stopping codec", t)
        }
        try {
            codec?.release()
        } catch (t: Throwable) {
            Log.w(logTag, "Error releasing codec", t)
        }
        codec = null

        try {
            extractor?.release()
        } catch (t: Throwable) {
            Log.w(logTag, "Error releasing extractor", t)
        }
        extractor = null
    }

    private fun clearQueue() {
        synchronized(queueLock) {
            frameQueue.forEach { frame ->
                frame.release()
            }
            frameQueue.clear()
            queueLock.notifyAll()
        }
    }

    private fun ensureDecodeThread() {
        val thread = decodeThread
        if (thread == null || !thread.isAlive) {
            thread?.quitSafely()
            val newThread = HandlerThread("HardwareVideoDecoderThread")
            newThread.start()
            decodeThread = newThread
            decodeHandler = Handler(newThread.looper)
        }
    }

    private fun prepareDecoder(uri: Uri) {
        clearQueue()
        releaseDecoder()

        val extractor = MediaExtractor()
        val assetFd: AssetFileDescriptor = contentResolver.openAssetFileDescriptor(uri, "r")
            ?: throw IllegalStateException("Unable to open URI ")
        assetFd.use { afd ->
            if (afd.declaredLength < 0) {
                extractor.setDataSource(afd.fileDescriptor)
            } else {
                extractor.setDataSource(afd.fileDescriptor, afd.startOffset, afd.declaredLength)
            }
        }

        val trackIndex = (0 until extractor.trackCount).firstOrNull { index ->
            extractor.getTrackFormat(index)
                .getString(MediaFormat.KEY_MIME)
                ?.startsWith("video/") == true
        } ?: throw IllegalStateException("No video track found for ")

        extractor.selectTrack(trackIndex)
        val format = extractor.getTrackFormat(trackIndex)
        val mime = format.getString(MediaFormat.KEY_MIME) ?: throw IllegalStateException("Missing MIME type")

        if (!format.containsKey(MediaFormat.KEY_COLOR_FORMAT)) {
            format.setInteger(
                MediaFormat.KEY_COLOR_FORMAT,
                MediaCodecInfo.CodecCapabilities.COLOR_FormatYUV420Flexible,
            )
        }

        val codec = MediaCodec.createDecoderByType(mime)
        codec.configure(format, null, null, 0)
        codec.start()

        this.extractor = extractor
        this.codec = codec
    }

    private fun releaseImage(image: Image, bufferIndex: Int) {
        try {
            image.close()
        } catch (t: Throwable) {
            Log.w(logTag, "Error closing image", t)
        }
        codec?.let {
            try {
                it.releaseOutputBuffer(bufferIndex, false)
            } catch (t: Throwable) {
                Log.w(logTag, "Error releasing output buffer", t)
            }
        }
    }

    companion object {
        private const val DEFAULT_QUEUE_CAPACITY = 2
        private const val DEFAULT_TOLERANCE_US = 150_000L
        private const val DEQUEUE_TIMEOUT_US = 10_000L
        private const val START_TIMEOUT_MS = 1_500L
        private const val STOP_WAIT_MS = 500L
        private const val STATS_LOG_INTERVAL_MS = 5_000L
        private const val WAIT_STEP_MS = 10L
        private const val WAIT_TIMEOUT_MS = 50L
    }
}

internal fun imageToMpImage(image: Image): MPImage {
    return MediaImageBuilder(image).build()
}


