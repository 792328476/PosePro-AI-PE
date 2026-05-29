package com.example.poseonnxdemo.ui.course

import android.content.Context
import android.graphics.Bitmap
import android.media.MediaMetadataRetriever
import android.util.Log
import com.example.poseonnxdemo.data.AppRepository
import com.example.poseonnxdemo.pose.PoseLandmarkerWrapper
import com.example.poseonnxdemo.util.SessionLogger
import com.google.mediapipe.framework.image.BitmapImageBuilder
import java.io.Closeable
import java.io.File
import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.atan2
import kotlin.math.max
import kotlin.math.pow
import kotlin.math.sqrt
import com.google.mediapipe.tasks.components.containers.NormalizedLandmark

class SegmentedVideoAnalyzer(
    private val context: Context
) : Closeable {

    private val landmarker = PoseLandmarkerWrapper(context)

    fun analyze(
        actionName: String,
        requirement: CourseRequirement,
        videoFile: File,
        startMs: Long,
        endMs: Long,
        sampleIntervalMs: Long = DEFAULT_SAMPLE_INTERVAL_MS,
        loopSourceDurationMs: Long? = null,
    ): SegmentAnalysisResult {
        if (!videoFile.exists() || endMs <= startMs) {
            return SegmentAnalysisResult(startMs, endMs, 0, 0, 0, 0.0, "empty segment")
        }

        val counter = OfflineAngleCounter().apply {
            configure(actionName, requirement)
        }
        val correctionEvaluator = OfflineCorrectionEvaluator(actionName)

        var processedFrames = 0
        var detectedFrames = 0
        var lastCount = 0
        val scores = mutableListOf<Double>()
        val startedAt = System.currentTimeMillis()

        MediaMetadataRetriever().use { retriever ->
            retriever.setDataSource(videoFile.absolutePath)
            var timestampMs = startMs
            while (timestampMs <= endMs) {
                val sourceTimestampMs = loopSourceDurationMs
                    ?.takeIf { it > 0L }
                    ?.let { timestampMs % it }
                    ?: timestampMs
                val bitmap = retriever.getFrameAtTime(
                    sourceTimestampMs * 1_000L,
                    MediaMetadataRetriever.OPTION_CLOSEST
                )
                if (bitmap != null) {
                    val scaled = scaleBitmapIfNeeded(bitmap)
                    val mpImage = BitmapImageBuilder(scaled).build()
                    try {
                        val result = landmarker.detect(mpImage, timestampMs * 1_000L)
                        val landmarks = result.landmarks().firstOrNull()
                        processedFrames++
                        if (!landmarks.isNullOrEmpty()) {
                            detectedFrames++
                            val countResult = counter.processFrame(landmarks)
                            correctionEvaluator.processFrame(landmarks)
                            if (countResult.isNewCount) {
                                scores += countResult.score
                            }
                            lastCount = countResult.currentCount
                        }
                    } catch (t: Throwable) {
                        Log.w(TAG, "Failed to analyze frame at ${timestampMs}ms", t)
                    } finally {
                        if (scaled !== bitmap && !scaled.isRecycled) scaled.recycle()
                        if (!bitmap.isRecycled) bitmap.recycle()
                    }
                }
                timestampMs += sampleIntervalMs
            }
        }

        val elapsedMs = System.currentTimeMillis() - startedAt
        val averageScore = if (scores.isNotEmpty()) scores.average() else 0.0
        SessionLogger.append(
            TAG,
            "segment ${startMs}-${endMs}ms action=$actionName frames=$processedFrames detected=$detectedFrames count=$lastCount elapsed=${elapsedMs}ms"
        )
        return SegmentAnalysisResult(
            startMs,
            endMs,
            processedFrames,
            detectedFrames,
            lastCount,
            averageScore,
            note = "",
            correction = correctionEvaluator.result()
        )
    }

    override fun close() {
        landmarker.close()
    }

    private fun scaleBitmapIfNeeded(bitmap: Bitmap): Bitmap {
        val maxDim = max(bitmap.width, bitmap.height)
        if (maxDim <= MAX_ANALYSIS_EDGE) return bitmap
        val scale = MAX_ANALYSIS_EDGE.toFloat() / maxDim
        val width = max(1, (bitmap.width * scale).toInt())
        val height = max(1, (bitmap.height * scale).toInt())
        return Bitmap.createScaledBitmap(bitmap, width, height, true)
    }

    companion object {
        private const val TAG = "SegmentedVideoAnalyzer"
        private const val MAX_ANALYSIS_EDGE = 256
        private const val DEFAULT_SAMPLE_INTERVAL_MS = 100L
    }
}

data class SegmentAnalysisResult(
    val startMs: Long,
    val endMs: Long,
    val processedFrames: Int,
    val detectedFrames: Int,
    val count: Int,
    val averageScore: Double,
    val note: String = "",
    val correction: SegmentCorrectionResult? = null,
)

data class SegmentCorrectionResult(
    val ruleName: String,
    val passed: Boolean,
    val averageAngle: Double,
    val failFrames: Int,
    val successFrames: Int,
    val voicePrompt: String,
    val recoveryPrompt: String
)

private class OfflineAngleCounter {
    private var actionName: String = ""
    private var maxAngle: Double = 160.0
    private var minAngle: Double = 60.0
    private var jointPoints: List<String> = emptyList()
    private var direction: String = "vertical"
    private var state = CountState.IDLE
    private var count = 0
    private val angleHistory = mutableListOf<Double>()
    private val tolerance = 10.0
    private var smoothedLandmarks: MutableList<FloatArray>? = null
    private var smoothedMeasurement: Double? = null

    fun configure(actionName: String, requirement: CourseRequirement) {
        this.actionName = actionName
        AppRepository.angles[actionName]?.let { setting ->
            maxAngle = setting.maxAngle
            minAngle = setting.minAngle
            jointPoints = setting.jointPoints
            direction = setting.direction ?: "vertical"
        }
        reset()
        SessionLogger.append("OfflineAngleCounter", "configured action=$actionName target=${requirement.targetCount}")
    }

    fun processFrame(landmarks: List<NormalizedLandmark>): CountResult {
        if (jointPoints.isEmpty() || landmarks.isEmpty()) {
            return CountResult(false, count, 0.0, "waiting")
        }

        smoothLandmarks(landmarks)
        var angle = calculateAngle(landmarks)
        smoothedMeasurement = smoothedMeasurement?.let { MEASUREMENT_ALPHA * angle + (1 - MEASUREMENT_ALPHA) * it } ?: angle
        angle = smoothedMeasurement ?: angle

        angleHistory += angle
        if (angleHistory.size > 30) angleHistory.removeAt(0)

        var isNewCount = false
        when (state) {
            CountState.IDLE, CountState.TRANSITIONING -> {
                when {
                    angle >= maxAngle - tolerance -> state = CountState.AT_MAX
                    angle <= minAngle + tolerance -> state = CountState.AT_MIN
                }
            }
            CountState.AT_MAX -> {
                when {
                    angle <= minAngle + tolerance -> {
                        state = CountState.AT_MIN
                        count++
                        isNewCount = true
                    }
                    angle < maxAngle - tolerance * 2 -> state = CountState.TRANSITIONING
                }
            }
            CountState.AT_MIN -> {
                when {
                    angle >= maxAngle - tolerance -> {
                        state = CountState.AT_MAX
                        if (count == 0) {
                            count++
                            isNewCount = true
                        }
                    }
                    angle > minAngle + tolerance * 2 -> state = CountState.TRANSITIONING
                }
            }
        }

        return CountResult(isNewCount, count, evaluateScore(angle), "")
    }

    private fun reset() {
        state = CountState.IDLE
        count = 0
        angleHistory.clear()
        smoothedLandmarks = null
        smoothedMeasurement = null
    }

    private fun smoothLandmarks(landmarks: List<NormalizedLandmark>) {
        val current = landmarks.map { floatArrayOf(it.x(), it.y(), it.z()) }
        val previous = smoothedLandmarks
        if (previous == null) {
            smoothedLandmarks = current.toMutableList()
            return
        }
        smoothedLandmarks = current.mapIndexed { index, coord ->
            val old = previous.getOrNull(index) ?: coord
            floatArrayOf(
                SMOOTHING_ALPHA * coord[0] + (1 - SMOOTHING_ALPHA) * old[0],
                SMOOTHING_ALPHA * coord[1] + (1 - SMOOTHING_ALPHA) * old[1],
                SMOOTHING_ALPHA * coord[2] + (1 - SMOOTHING_ALPHA) * old[2],
            )
        }.toMutableList()
    }

    private fun calculateAngle(landmarks: List<NormalizedLandmark>): Double {
        return when (jointPoints.size) {
            1 -> {
                val coord = getCoord(landmarks, jointPoints[0]) ?: return 0.0
                (1.0 - coord[1]) * 100.0
            }
            2 -> {
                val coord1 = getCoord(landmarks, jointPoints[0]) ?: return 0.0
                val coord2 = getCoord(landmarks, jointPoints[1]) ?: return 0.0
                if (direction == "horizontal") {
                    abs(coord1[0] - coord2[0]).toDouble() * 100.0
                } else {
                    abs(coord1[1] - coord2[1]).toDouble() * 100.0
                }
            }
            3 -> {
                val p1 = getCoord(landmarks, jointPoints[0]) ?: return 0.0
                val vertex = getCoord(landmarks, jointPoints[1]) ?: return 0.0
                val p2 = getCoord(landmarks, jointPoints[2]) ?: return 0.0
                calculateThreePointAngle(p1, vertex, p2)
            }
            4 -> {
                val p1 = getCoord(landmarks, jointPoints[0]) ?: return 0.0
                val p2 = getCoord(landmarks, jointPoints[1]) ?: return 0.0
                val p3 = getCoord(landmarks, jointPoints[2]) ?: return 0.0
                val p4 = getCoord(landmarks, jointPoints[3]) ?: return 0.0
                calculateFourPointAngle(p1, p2, p3, p4)
            }
            else -> 0.0
        }
    }

    private fun getCoord(landmarks: List<NormalizedLandmark>, name: String): FloatArray? {
        val index = AngleBasedCounter.LANDMARK_MAP[name] ?: return null
        if (index >= landmarks.size) return null
        return smoothedLandmarks?.getOrNull(index) ?: landmarks[index].let { floatArrayOf(it.x(), it.y(), it.z()) }
    }

    private fun calculateThreePointAngle(p1: FloatArray, vertex: FloatArray, p2: FloatArray): Double {
        val v1x = p1[0] - vertex[0]
        val v1y = p1[1] - vertex[1]
        val v2x = p2[0] - vertex[0]
        val v2y = p2[1] - vertex[1]
        var angle = abs((atan2(v2y.toDouble(), v2x.toDouble()) - atan2(v1y.toDouble(), v1x.toDouble())) * 180.0 / Math.PI)
        if (angle > 180.0) angle = 360.0 - angle
        return angle
    }

    private fun calculateFourPointAngle(p1: FloatArray, p2: FloatArray, p3: FloatArray, p4: FloatArray): Double {
        val v1x = p2[0] - p1[0]
        val v1y = p2[1] - p1[1]
        val v2x = p4[0] - p3[0]
        val v2y = p4[1] - p3[1]
        val norm1 = sqrt((v1x * v1x + v1y * v1y).toDouble())
        val norm2 = sqrt((v2x * v2x + v2y * v2y).toDouble())
        if (norm1 < 0.001 || norm2 < 0.001) return 0.0
        val cosAngle = ((v1x * v2x + v1y * v2y).toDouble() / (norm1 * norm2)).coerceIn(-1.0, 1.0)
        return acos(cosAngle) * 180.0 / Math.PI
    }

    private fun evaluateScore(currentAngle: Double): Double {
        val targetMid = (maxAngle - minAngle) / 2 + minAngle
        val deviation = abs(currentAngle - targetMid)
        val maxDeviation = max(abs(maxAngle - targetMid), abs(minAngle - targetMid))
        val angleScore = if (maxDeviation <= 0.0) 0.0 else ((maxDeviation - deviation) / maxDeviation * 100).coerceIn(0.0, 100.0)
        val stability = if (angleHistory.size > 10) {
            val mean = angleHistory.average()
            val variance = angleHistory.map { (it - mean).pow(2) }.average()
            (100 - sqrt(variance)).coerceIn(0.0, 100.0)
        } else {
            50.0
        }
        return angleScore * 0.7 + stability * 0.3
    }

    private enum class CountState { IDLE, AT_MAX, AT_MIN, TRANSITIONING }

    companion object {
        private const val SMOOTHING_ALPHA = 0.1f
        private const val MEASUREMENT_ALPHA = 0.15
    }
}

private class OfflineCorrectionEvaluator(actionName: String) {
    private val rule = AppRepository.angles[actionName]?.scoreItems
        ?.firstOrNull { it.extra["enabled"] != false }
        ?.let { item ->
            CorrectionRule(
                name = item.name ?: item.extra["name"]?.toString().orEmpty(),
                jointPoints = (item.extra["joint_points"] as? List<*>)?.mapNotNull { it?.toString() }.orEmpty(),
                thresholdMode = item.extra["threshold_mode"]?.toString() ?: "max",
                targetAngle = (item.extra["target_angle"] as? Number)?.toDouble()
                    ?: item.extra["max_angle"]?.toString()?.toDoubleOrNull()
                    ?: 0.0,
                voicePrompt = item.extra["voice_prompt"]?.toString() ?: "动作幅度还可以再大一点",
                recoveryPrompt = item.extra["recovery_prompt"]?.toString() ?: "这组动作幅度已经改善了"
            )
        }

    private var failFrames = 0
    private var successFrames = 0
    private var angleSum = 0.0
    private var angleCount = 0

    fun processFrame(landmarks: List<NormalizedLandmark>) {
        val activeRule = rule ?: return
        if (activeRule.jointPoints.size < 3) return
        val p1 = coord(landmarks, activeRule.jointPoints[0]) ?: return
        val vertex = coord(landmarks, activeRule.jointPoints[1]) ?: return
        val p2 = coord(landmarks, activeRule.jointPoints[2]) ?: return
        val angle = threePointAngle(p1, vertex, p2)
        angleSum += angle
        angleCount++
        val passed = when (activeRule.thresholdMode) {
            "min" -> angle >= activeRule.targetAngle
            else -> angle <= activeRule.targetAngle
        }
        if (passed) successFrames++ else failFrames++
    }

    fun result(): SegmentCorrectionResult? {
        val activeRule = rule ?: return null
        if (angleCount == 0) return null
        val passed = successFrames >= failFrames
        return SegmentCorrectionResult(
            ruleName = activeRule.name,
            passed = passed,
            averageAngle = angleSum / angleCount,
            failFrames = failFrames,
            successFrames = successFrames,
            voicePrompt = activeRule.voicePrompt,
            recoveryPrompt = activeRule.recoveryPrompt
        )
    }

    private fun coord(landmarks: List<NormalizedLandmark>, name: String): FloatArray? {
        val index = AngleBasedCounter.LANDMARK_MAP[name] ?: return null
        val landmark = landmarks.getOrNull(index) ?: return null
        return floatArrayOf(landmark.x(), landmark.y(), landmark.z())
    }

    private fun threePointAngle(p1: FloatArray, vertex: FloatArray, p2: FloatArray): Double {
        val v1x = p1[0] - vertex[0]
        val v1y = p1[1] - vertex[1]
        val v2x = p2[0] - vertex[0]
        val v2y = p2[1] - vertex[1]
        var angle = abs((atan2(v2y.toDouble(), v2x.toDouble()) - atan2(v1y.toDouble(), v1x.toDouble())) * 180.0 / Math.PI)
        if (angle > 180.0) angle = 360.0 - angle
        return angle
    }

    private data class CorrectionRule(
        val name: String,
        val jointPoints: List<String>,
        val thresholdMode: String,
        val targetAngle: Double,
        val voicePrompt: String,
        val recoveryPrompt: String
    )
}
