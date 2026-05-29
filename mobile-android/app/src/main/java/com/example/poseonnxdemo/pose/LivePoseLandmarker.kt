package com.example.poseonnxdemo.pose

import android.content.Context
import android.util.Log
import com.example.poseonnxdemo.util.SessionLogger
import com.google.mediapipe.framework.image.MPImage
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.core.Delegate
import com.google.mediapipe.tasks.vision.core.ImageProcessingOptions
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.poselandmarker.PoseLandmarker
import com.google.mediapipe.tasks.vision.poselandmarker.PoseLandmarkerResult
import java.io.Closeable
import java.util.concurrent.ConcurrentLinkedQueue
import java.util.concurrent.atomic.AtomicLong
import java.util.concurrent.atomic.AtomicReference

class LivePoseLandmarker(
    context: Context
) : Closeable {

    private val landmarker: PoseLandmarker
    private val delegateLabelInternal: String
    private val latestResultRef = AtomicReference<PoseLandmarkerResult?>(null)
    private val pendingReleases = ConcurrentLinkedQueue<() -> Unit>()
    private val inferenceStartNs = AtomicLong(0L)
    private var lastDetectionTime = 0L
    private val detectionInterval = 33L // 恢复30fps，保证角度识别准确性

    val delegateLabel: String
        get() = delegateLabelInternal

    init {
        val (created, label) = createLandmarker(context)
        landmarker = created
        delegateLabelInternal = label
    }

    private fun createLandmarker(context: Context): Pair<PoseLandmarker, String> {
        return try {
            val gpuLandmarker = PoseLandmarker.createFromOptions(context, buildOptions(Delegate.GPU)).also {
                Log.i(TAG, "PoseLandmarker initialized with GPU delegate")
            }
            gpuLandmarker to "GPU"
        } catch (e: Exception) {
            Log.w(TAG, "GPU initialization failed, falling back to CPU: ${e.message}")
            val cpuLandmarker = PoseLandmarker.createFromOptions(context, buildOptions(Delegate.CPU)).also {
                Log.i(TAG, "PoseLandmarker initialized with CPU delegate")
            }
            cpuLandmarker to "CPU"
        }
    }

    private fun buildOptions(delegate: Delegate): PoseLandmarker.PoseLandmarkerOptions {
        val baseOptions = BaseOptions.builder()
            .setModelAssetPath(MODEL_FILE)
            .setDelegate(delegate)
            .build()

        return PoseLandmarker.PoseLandmarkerOptions.builder()
            .setBaseOptions(baseOptions)
            .setNumPoses(1)
            .setRunningMode(RunningMode.LIVE_STREAM)
            .setMinPoseDetectionConfidence(0.5f)  // 与视频识别保持一致
            .setMinPosePresenceConfidence(0.5f)   // 与视频识别保持一致
            .setMinTrackingConfidence(0.5f)       // 与视频识别保持一致
            .setResultListener { result: PoseLandmarkerResult, image: MPImage ->
                latestResultRef.set(result)
                val landmarks = result.landmarks()
                val landmarkCount = landmarks?.firstOrNull()?.size ?: 0
                SessionLogger.append("LivePoseLandmarker", "result poses=${landmarks?.size ?: 0} points=$landmarkCount")
                val start = inferenceStartNs.get()
                if (start != 0L) {
                    val durationMs = (System.nanoTime() - start) / 1_000_000.0
                    PERF_LISTENER?.invoke(durationMs)
                }
                pendingReleases.poll()?.invoke()
            }
            .setErrorListener { error ->
                SessionLogger.append("LivePoseLandmarker", "error: ${error.message}")
            }
            .build()
    }

    fun detectAsync(image: MPImage, timestampUs: Long, onRelease: (() -> Unit)? = null) {
        inferenceStartNs.set(System.nanoTime())
        onRelease?.let { pendingReleases.add(it) }
        landmarker.detectAsync(image, timestampUs)
    }

    fun detectOptimized(image: MPImage, timestampUs: Long, onRelease: (() -> Unit)? = null) {
        // 帧率控制：限制检测频率提升性能
        val currentTime = System.currentTimeMillis()
        if (currentTime - lastDetectionTime < detectionInterval) return

        lastDetectionTime = currentTime
        detectAsync(image, timestampUs, onRelease)
    }

    fun detectAsync(
        image: MPImage,
        options: ImageProcessingOptions,
        timestampUs: Long,
        onRelease: (() -> Unit)? = null
    ) {
        inferenceStartNs.set(System.nanoTime())
        onRelease?.let { pendingReleases.add(it) }
        landmarker.detectAsync(image, options, timestampUs)
    }

    fun latestResult(): PoseLandmarkerResult? = latestResultRef.get()

    fun setPerformanceListener(listener: (Double) -> Unit) {
        PERF_LISTENER = listener
    }

    fun reset() {
        pendingReleases.clear()
        latestResultRef.set(null)
        inferenceStartNs.set(0L)
    }

    override fun close() {
        pendingReleases.clear()
        landmarker.close()
    }

    companion object {
        private const val MODEL_FILE = "models/pose_landmarker_lite.task"
        private const val TAG = "LivePoseLandmarker"
        var PERF_LISTENER: ((Double) -> Unit)? = null
    }
}
