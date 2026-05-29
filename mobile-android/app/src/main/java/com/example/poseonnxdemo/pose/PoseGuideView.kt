package com.example.poseonnxdemo.pose

import android.content.Context
import android.graphics.*
import android.util.AttributeSet
import android.view.View
import com.example.poseonnxdemo.util.SessionLogger
import com.google.mediapipe.tasks.components.containers.NormalizedLandmark
import kotlin.math.*

/**
 * 姿态引导视图 - 显示绿色人影轮廓引导用户站位
 * 实时计算用户与标准姿势的匹配度，提供站位调整建议
 */
class PoseGuideView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    // 绘制工具
    private val guidePaint = Paint().apply {
        color = Color.GREEN
        alpha = 80 // 半透明填充
        style = Paint.Style.FILL
        isAntiAlias = true
    }

    private val outlinePaint = Paint().apply {
        color = Color.GREEN
        alpha = 200 // 较不透明的轮廓
        style = Paint.Style.STROKE
        strokeWidth = 4f
        isAntiAlias = true
    }

    private val jointPaint = Paint().apply {
        color = Color.GREEN
        alpha = 255
        style = Paint.Style.FILL
        isAntiAlias = true
    }

    private val textPaint = Paint().apply {
        color = Color.WHITE
        textSize = 48f
        alpha = 255
        style = Paint.Style.FILL
        isAntiAlias = true
        textAlign = Paint.Align.CENTER
    }

    private val hintPaint = Paint().apply {
        color = Color.YELLOW
        textSize = 36f
        alpha = 230
        style = Paint.Style.FILL
        isAntiAlias = true
        textAlign = Paint.Align.CENTER
    }

    // 标准人体关键点模板（标准化站立姿势）
    private val standardPose = mapOf(
        // 头部
        "NOSE" to PointF(0.5f, 0.08f),

        // 上肢
        "LEFT_SHOULDER" to PointF(0.35f, 0.22f),
        "RIGHT_SHOULDER" to PointF(0.65f, 0.22f),
        "LEFT_ELBOW" to PointF(0.28f, 0.38f),
        "RIGHT_ELBOW" to PointF(0.72f, 0.38f),
        "LEFT_WRIST" to PointF(0.22f, 0.54f),
        "RIGHT_WRIST" to PointF(0.78f, 0.54f),

        // 躯干
        "LEFT_HIP" to PointF(0.42f, 0.45f),
        "RIGHT_HIP" to PointF(0.58f, 0.45f),

        // 下肢
        "LEFT_KNEE" to PointF(0.4f, 0.68f),
        "RIGHT_KNEE" to PointF(0.6f, 0.68f),
        "LEFT_ANKLE" to PointF(0.38f, 0.88f),
        "RIGHT_ANKLE" to PointF(0.62f, 0.88f),
        "LEFT_HEEL" to PointF(0.36f, 0.92f),
        "RIGHT_HEEL" to PointF(0.64f, 0.92f),
        "LEFT_FOOT_INDEX" to PointF(0.35f, 0.93f),
        "RIGHT_FOOT_INDEX" to PointF(0.65f, 0.93f)
    )

    // 骨架连接定义
    private val skeletonConnections = listOf(
        Pair("LEFT_SHOULDER", "RIGHT_SHOULDER"),
        Pair("LEFT_SHOULDER", "LEFT_ELBOW"),
        Pair("LEFT_ELBOW", "LEFT_WRIST"),
        Pair("RIGHT_SHOULDER", "RIGHT_ELBOW"),
        Pair("RIGHT_ELBOW", "RIGHT_WRIST"),
        Pair("LEFT_SHOULDER", "LEFT_HIP"),
        Pair("RIGHT_SHOULDER", "RIGHT_HIP"),
        Pair("LEFT_HIP", "RIGHT_HIP"),
        Pair("LEFT_HIP", "LEFT_KNEE"),
        Pair("LEFT_KNEE", "LEFT_ANKLE"),
        Pair("RIGHT_HIP", "RIGHT_KNEE"),
        Pair("RIGHT_KNEE", "RIGHT_ANKLE"),
        Pair("LEFT_ANKLE", "LEFT_HEEL"),
        Pair("RIGHT_ANKLE", "RIGHT_HEEL"),
        Pair("LEFT_HEEL", "LEFT_FOOT_INDEX"),
        Pair("RIGHT_HEEL", "RIGHT_FOOT_INDEX")
    )

    // 状态变量
    private var currentLandmarks: List<NormalizedLandmark>? = null
    private var matchScore = 0f
    private var positionQuality = PositionQuality.POOR
    private var lastUpdateTime = 0L

    enum class PositionQuality {
        EXCELLENT,  // 优秀 (90%+)
        GOOD,       // 良好 (70-90%)
        FAIR,       // 一般 (50-70%)
        POOR        // 较差 (<50%)
    }

    // 关键点权重（不同关键点的重要性不同）
    private val jointWeights = mapOf(
        "NOSE" to 0.6f,
        "LEFT_SHOULDER" to 1.0f, "RIGHT_SHOULDER" to 1.0f,
        "LEFT_ELBOW" to 0.8f, "RIGHT_ELBOW" to 0.8f,
        "LEFT_WRIST" to 0.6f, "RIGHT_WRIST" to 0.6f,
        "LEFT_HIP" to 1.0f, "RIGHT_HIP" to 1.0f,
        "LEFT_KNEE" to 0.9f, "RIGHT_KNEE" to 0.9f,
        "LEFT_ANKLE" to 0.7f, "RIGHT_ANKLE" to 0.7f
    )

    companion object {
        private val LANDMARK_INDEX = mapOf(
            "NOSE" to 0,
            "LEFT_EYE_INNER" to 1, "LEFT_EYE" to 2, "LEFT_EYE_OUTER" to 3,
            "RIGHT_EYE_INNER" to 4, "RIGHT_EYE" to 5, "RIGHT_EYE_OUTER" to 6,
            "LEFT_EAR" to 7, "RIGHT_EAR" to 8,
            "MOUTH_LEFT" to 9, "MOUTH_RIGHT" to 10,
            "LEFT_SHOULDER" to 11, "RIGHT_SHOULDER" to 12,
            "LEFT_ELBOW" to 13, "RIGHT_ELBOW" to 14,
            "LEFT_WRIST" to 15, "RIGHT_WRIST" to 16,
            "LEFT_PINKY" to 17, "RIGHT_PINKY" to 18,
            "LEFT_INDEX" to 19, "RIGHT_INDEX" to 20,
            "LEFT_THUMB" to 21, "RIGHT_THUMB" to 22,
            "LEFT_HIP" to 23, "RIGHT_HIP" to 24,
            "LEFT_KNEE" to 25, "RIGHT_KNEE" to 26,
            "LEFT_ANKLE" to 27, "RIGHT_ANKLE" to 28,
            "LEFT_HEEL" to 29, "RIGHT_HEEL" to 30,
            "LEFT_FOOT_INDEX" to 31, "RIGHT_FOOT_INDEX" to 32
        )
    }

    /**
     * 更新当前检测到的人体关键点
     */
    fun updateLandmarks(landmarks: List<NormalizedLandmark>?) {
        currentLandmarks = landmarks
        calculateMatchScore()
        updatePositionQuality()
        lastUpdateTime = System.currentTimeMillis()
        invalidate()
    }

    /**
     * 计算用户姿势与标准姿势的匹配度
     */
    private fun calculateMatchScore() {
        currentLandmarks ?: return

        var totalScore = 0f
        var totalWeight = 0f
        val detailedScores = mutableMapOf<String, Float>()

        // 计算每个关键点的匹配度
        standardPose.forEach { (jointName, standardPoint) ->
            val index = LANDMARK_INDEX[jointName]
            if (index != null && index < currentLandmarks!!.size) {
                val current = currentLandmarks!![index]

                // 考虑Z轴深度信息进行3D匹配
                val distance = calculate3DDistance(current, standardPoint)
                val score = (1f - distance.coerceAtMost(0.3f) / 0.3f).coerceAtLeast(0f)
                val weight = jointWeights[jointName] ?: 0.5f

                detailedScores[jointName] = score
                totalScore += score * weight
                totalWeight += weight
            }
        }

        matchScore = if (totalWeight > 0) totalScore / totalWeight else 0f

        // 记录调试信息
        if (matchScore > 0.8f) {
            SessionLogger.append("PoseGuideView", "良好匹配度: ${"%.0f%%".format(matchScore * 100)}")
        }
    }

    /**
     * 计算3D距离（包含Z轴深度信息）
     */
    private fun calculate3DDistance(current: NormalizedLandmark, standard: PointF): Float {
        val xDiff = (current.x() - standard.x).toFloat()
        val yDiff = (current.y() - standard.y).toFloat()
        val zDiff = current.z().toFloat() // Z轴差异

        // 简单的3D距离计算，给Z轴适当权重
        return sqrt(xDiff * xDiff + yDiff * yDiff + zDiff * zDiff * 0.3f)
    }

    /**
     * 更新位置质量等级
     */
    private fun updatePositionQuality() {
        positionQuality = when {
            matchScore >= 0.9f -> PositionQuality.EXCELLENT
            matchScore >= 0.7f -> PositionQuality.GOOD
            matchScore >= 0.5f -> PositionQuality.FAIR
            else -> PositionQuality.POOR
        }
    }

    /**
     * 检查位置是否良好
     */
    fun isPositionGood(): Boolean = positionQuality >= PositionQuality.GOOD

    /**
     * 检查位置是否优秀
     */
    fun isPositionExcellent(): Boolean = positionQuality == PositionQuality.EXCELLENT

    /**
     * 获取匹配度百分比
     */
    fun getMatchPercentage(): Int = (matchScore * 100).toInt()

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)

        val width = width.toFloat()
        val height = height.toFloat()

        if (width <= 0 || height <= 0) return

        // 绘制标准姿势轮廓
        drawPoseSkeleton(canvas, width, height)

        // 绘制当前位置的实时轮廓（如果有的话）
        currentLandmarks?.let { landmarks ->
            drawCurrentPose(canvas, landmarks, width, height)
        }

        // 绘制状态信息
        drawStatusInfo(canvas, width, height)
    }

    /**
     * 绘制标准姿势骨架
     */
    private fun drawPoseSkeleton(canvas: Canvas, width: Float, height: Float) {
        // 绘制骨架连接线
        skeletonConnections.forEach { (startName, endName) ->
            val start = standardPose[startName]
            val end = standardPose[endName]
            if (start != null && end != null) {
                canvas.drawLine(
                    start.x * width, start.y * height,
                    end.x * width, end.y * height,
                    outlinePaint
                )
            }
        }

        // 绘制关键点
        standardPose.values.forEach { point ->
            canvas.drawCircle(
                point.x * width,
                point.y * height,
                8f,
                guidePaint
            )

            // 绘制关键点边框
            canvas.drawCircle(
                point.x * width,
                point.y * height,
                8f,
                outlinePaint
            )
        }
    }

    /**
     * 绘制当前检测到的姿势
     */
    private fun drawCurrentPose(canvas: Canvas, landmarks: List<NormalizedLandmark>, width: Float, height: Float) {
        val currentPaint = Paint().apply {
            color = when (positionQuality) {
                PositionQuality.EXCELLENT -> Color.GREEN
                PositionQuality.GOOD -> Color.YELLOW
                PositionQuality.FAIR -> Color.parseColor("#FFA500") // 橙色
                PositionQuality.POOR -> Color.RED
            }
            alpha = 150
            style = Paint.Style.STROKE
            strokeWidth = 3f
            isAntiAlias = true
        }

        val currentJointPaint = Paint().apply {
            color = currentPaint.color
            alpha = 200
            style = Paint.Style.FILL
            isAntiAlias = true
        }

        // 绘制骨架连接
        skeletonConnections.forEach { (startName, endName) ->
            val startIndex = LANDMARK_INDEX[startName]
            val endIndex = LANDMARK_INDEX[endName]

            if (startIndex != null && endIndex != null &&
                startIndex < landmarks.size && endIndex < landmarks.size) {

                val start = landmarks[startIndex]
                val end = landmarks[endIndex]

                canvas.drawLine(
                    start.x() * width, start.y() * height,
                    end.x() * width, end.y() * height,
                    currentPaint
                )
            }
        }

        // 绘制关键点
        standardPose.keys.forEach { jointName ->
            val index = LANDMARK_INDEX[jointName]
            if (index != null && index < landmarks.size) {
                val landmark = landmarks[index]
                canvas.drawCircle(
                    landmark.x() * width,
                    landmark.y() * height,
                    6f,
                    currentJointPaint
                )
            }
        }
    }

    /**
     * 绘制状态信息
     */
    private fun drawStatusInfo(canvas: Canvas, width: Float, height: Float) {
        val statusText = when (positionQuality) {
            PositionQuality.EXCELLENT -> "位置完美！"
            PositionQuality.GOOD -> "位置良好"
            PositionQuality.FAIR -> "位置一般"
            PositionQuality.POOR -> "请调整站位"
        }

        val statusColor = when (positionQuality) {
            PositionQuality.EXCELLENT -> Color.GREEN
            PositionQuality.GOOD -> Color.parseColor("#90EE90") // 浅绿色
            PositionQuality.FAIR -> Color.YELLOW
            PositionQuality.POOR -> Color.RED
        }

        // 绘制匹配度背景
        val bgPaint = Paint().apply {
            color = Color.BLACK
            alpha = 120
            style = Paint.Style.FILL
        }

        val bgRect = RectF(
            width / 2 - 200f,
            height - 120f,
            width / 2 + 200f,
            height - 20f
        )
        canvas.drawRoundRect(bgRect, 20f, 20f, bgPaint)

        // 绘制状态文本
        textPaint.color = statusColor
        canvas.drawText(
            statusText,
            width / 2,
            height - 70f,
            textPaint
        )

        // 绘制匹配度百分比
        hintPaint.color = Color.WHITE
        canvas.drawText(
            "匹配度: ${getMatchPercentage()}%",
            width / 2,
            height - 30f,
            hintPaint
        )

        // 如果位置不佳，显示调整建议
        if (positionQuality == PositionQuality.POOR) {
            hintPaint.color = Color.YELLOW
            canvas.drawText(
                "请站位到绿色人影轮廓内",
                width / 2,
                height - 120f,
                hintPaint
            )
        }
    }

    /**
     * 获取调试信息
     */
    fun getDebugInfo(): String {
        return "匹配度: ${getMatchPercentage()}%, " +
                "质量: ${positionQuality.name}, " +
                "更新时间: ${if (lastUpdateTime > 0) System.currentTimeMillis() - lastUpdateTime else 0}ms前"
    }
}