package com.example.poseonnxdemo.pose

import android.content.Context
import android.util.Log
import com.google.mediapipe.framework.image.MPImage
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.core.Delegate
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.poselandmarker.PoseLandmarker
import com.google.mediapipe.tasks.vision.poselandmarker.PoseLandmarkerResult
import java.io.Closeable

class PoseLandmarkerWrapper(
    context: Context
) : Closeable {

    private val landmarker: PoseLandmarker
    private val delegateLabelInternal: String
    private var lastTimestampMs = -1L
    private var lastProcessedTimestampMs = -1L
    private val maxTimestampJumpMs = 500L

    val delegateLabel: String
        get() = delegateLabelInternal

    init {
        val (created, label) = createLandmarker(context)
        landmarker = created
        delegateLabelInternal = label
    }

    private fun createLandmarker(context: Context): Pair<PoseLandmarker, String> {
        val cpuLandmarker = PoseLandmarker.createFromOptions(context, buildOptions(Delegate.CPU)).also {
            Log.i(TAG, "PoseLandmarker initialized with CPU delegate")
        }
        return cpuLandmarker to "CPU"
    }

    private fun buildOptions(delegate: Delegate): PoseLandmarker.PoseLandmarkerOptions {
        val baseOptions = BaseOptions.builder()
            .setModelAssetPath(MODEL_FILE)
            .setDelegate(delegate)
            .build()
        return PoseLandmarker.PoseLandmarkerOptions.builder()
            .setBaseOptions(baseOptions)
            .setNumPoses(1)
            .setRunningMode(RunningMode.VIDEO)
            .setMinPoseDetectionConfidence(0.5f)
            .setMinPosePresenceConfidence(0.5f)
            .setMinTrackingConfidence(0.5f)
            .build()
    }

    fun detect(image: MPImage, timestampUs: Long): PoseLandmarkerResult {
        val timestampMs = (timestampUs / 1_000L).coerceAtLeast(0L)
        if (timestampMs <= lastTimestampMs) {
            Log.w(TAG, "Non-monotonic timestamp: $timestampMs <= $lastTimestampMs")
        }
        if (lastProcessedTimestampMs > 0) {
            val jump = timestampMs - lastProcessedTimestampMs
            if (jump > maxTimestampJumpMs) {
                Log.w(TAG, "Large timestamp jump detected: ${jump} ms (from ${lastProcessedTimestampMs} to ${timestampMs})")
            }
        }
        lastTimestampMs = timestampMs
        lastProcessedTimestampMs = timestampMs
        return landmarker.detectForVideo(image, timestampMs)
    }

    fun reset() {
        lastTimestampMs = -1L
        lastProcessedTimestampMs = -1L
        Log.d(TAG, "PoseLandmarker timestamps reset")
    }

    override fun close() {
        landmarker.close()
    }

    companion object {
        private const val MODEL_FILE = "models/pose_landmarker_lite.task"
        private const val TAG = "PoseLandmarkerWrapper"
    }
}





