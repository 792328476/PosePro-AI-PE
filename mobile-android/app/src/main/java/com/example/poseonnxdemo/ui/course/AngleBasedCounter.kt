package com.example.poseonnxdemo.ui.course

import com.example.poseonnxdemo.data.AppRepository
import com.example.poseonnxdemo.util.SessionLogger
import com.google.mediapipe.tasks.components.containers.NormalizedLandmark
import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.atan2
import kotlin.math.max
import kotlin.math.pow
import kotlin.math.sqrt

/**
 * 纯角度计数器 - 不使用 LSTM，仅依赖角度阈值完成计数与评分
 */
class AngleBasedCounter {

    private var actionName: String = ""
    private var maxAngle: Double = 160.0
    private var minAngle: Double = 60.0
    private var jointPoints: List<String> = emptyList()
    private var direction: String = "vertical"  // 2点模式方向：horizontal 或 vertical

    private var state = CountState.IDLE
    private var count = 0
    private var lastAngle = 0.0
    private val angleHistory = mutableListOf<Double>()

    private val tolerance = 10.0 // 角度容差

    // 【新增】关键点平滑滤波（降噪）
    private val smoothingEnabled = true
    private val smoothingAlpha = 0.1  // 平滑系数（0-1，越小越平滑，加强到0.1）
    private var smoothedLandmarks: MutableList<FloatArray>? = null  // 保存平滑后的坐标

    // 【新增】测量值平滑（二级平滑）
    private val measurementSmoothingEnabled = true
    private val measurementAlpha = 0.15  // 测量值平滑系数
    private var smoothedMeasurement: Double? = null  // 保存平滑后的测量值

    enum class CountState {
        IDLE,           // 初始状态
        AT_MAX,         // 达到最大角度
        AT_MIN,         // 达到最小角度
        TRANSITIONING   // 过渡阶段
    }

    /**
     * 配置计数器
     */
    fun configure(actionName: String, requirement: CourseRequirement) {
        this.actionName = actionName

        // 从 angle_settings.json 获取配置
        AppRepository.angles[actionName]?.let { angleSetting ->
            maxAngle = angleSetting.maxAngle
            minAngle = angleSetting.minAngle
            jointPoints = angleSetting.jointPoints
            direction = angleSetting.direction ?: "vertical"  // 读取direction配置，默认纵向
        }

        // 【调试】输出配置信息
        SessionLogger.append("AngleCounter", "配置 [$actionName]: maxAngle=$maxAngle, minAngle=$minAngle, jointPoints=$jointPoints, direction=$direction")

        // 切换动作时清空所有缓存
        reset()
    }

    /**
     * 处理一帧数据
     */
    fun processFrame(landmarks: List<NormalizedLandmark>): CountResult {
        if (jointPoints.isEmpty() || landmarks.isEmpty()) {
            return CountResult(
                isNewCount = false,
                currentCount = count,
                score = 0.0,
                hint = "等待检测..."
            )
        }

        // 【新增】应用平滑滤波，降低关键点抖动
        val smoothedLandmarks = if (smoothingEnabled) {
            smoothLandmarks(landmarks)
        } else {
            landmarks
        }

        // 计算关节角度
        var angle = calculateAngle(smoothedLandmarks)

        // 【新增】对测量值进行二级平滑，进一步减少抖动
        if (measurementSmoothingEnabled) {
            if (smoothedMeasurement == null) {
                smoothedMeasurement = angle
            } else {
                smoothedMeasurement = measurementAlpha * angle + (1 - measurementAlpha) * smoothedMeasurement!!
            }
            angle = smoothedMeasurement!!
        }

        lastAngle = angle
        angleHistory += angle
        if (angleHistory.size > 30) {
            angleHistory.removeAt(0)
        }

        // 📊 输出调试信息到日志窗口
        SessionLogger.append("AngleCounter", String.format(
            "[%s] 角度:%.1f° | 范围:[%.1f-%.1f] | 状态:%s | 计数:%d | 关键点:%s",
            actionName,
            angle,
            minAngle,
            maxAngle,
            state.name,
            count,
            jointPoints.joinToString(",")
        ))

        // 状态机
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

        val score = evaluateScore(angle)
        val hint = generateHint(angle)

        return CountResult(
            isNewCount = isNewCount,
            currentCount = count,
            score = score,
            hint = hint
        )
    }

    /**
     * 计算角度 - 支持1点、2点、3点、4点四种模式（与桌面端一致）
     */
    private fun calculateAngle(landmarks: List<NormalizedLandmark>): Double {
        return when (jointPoints.size) {
            // 1点模式：单点高度测量
            1 -> {
                val coord = getSmoothedCoord(landmarks, jointPoints[0])
                if (coord != null) {
                    // Y坐标转换为高度百分比（Y轴从上到下，所以用1减去）
                    (1.0 - coord[1]) * 100.0
                } else {
                    0.0
                }
            }

            // 2点模式：高度差/水平距离测量（根据direction配置决定）
            2 -> {
                val coord1 = getSmoothedCoord(landmarks, jointPoints[0])
                val coord2 = getSmoothedCoord(landmarks, jointPoints[1])
                if (coord1 != null && coord2 != null) {
                    if (direction == "horizontal") {
                        // 横向模式：计算X轴水平距离
                        abs(coord1[0] - coord2[0]).toDouble() * 100.0
                    } else {
                        // 纵向模式：计算Y轴高度差
                        abs(coord1[1] - coord2[1]).toDouble() * 100.0
                    }
                } else {
                    0.0
                }
            }

            // 3点模式：三点角度测量
            3 -> {
                val coord1 = getSmoothedCoord(landmarks, jointPoints[0])
                val coordVertex = getSmoothedCoord(landmarks, jointPoints[1])
                val coord2 = getSmoothedCoord(landmarks, jointPoints[2])

                if (coord1 != null && coordVertex != null && coord2 != null) {
                    val angle = calculateThreePointAngleFromCoords(coord1, coordVertex, coord2)

                    // 【调试】输出三点坐标和计算结果
                    SessionLogger.append("AngleCounter", "三点角度计算: " +
                        "${jointPoints[0]}(${coord1[0]},${coord1[1]}) -> " +
                        "${jointPoints[1]}(${coordVertex[0]},${coordVertex[1]}) -> " +
                        "${jointPoints[2]}(${coord2[0]},${coord2[1]}) = ${angle}°")

                    angle
                } else {
                    SessionLogger.append("AngleCounter", "三点角度计算失败: 无法获取关键点坐标")
                    0.0
                }
            }

            // 4点模式：双线段夹角测量
            4 -> {
                val coord1 = getSmoothedCoord(landmarks, jointPoints[0])
                val coord2 = getSmoothedCoord(landmarks, jointPoints[1])
                val coord3 = getSmoothedCoord(landmarks, jointPoints[2])
                val coord4 = getSmoothedCoord(landmarks, jointPoints[3])

                if (coord1 != null && coord2 != null && coord3 != null && coord4 != null) {
                    calculateFourPointAngleFromCoords(coord1, coord2, coord3, coord4)
                } else {
                    SessionLogger.append("AngleCounter", "四点角度计算失败: 无法获取关键点坐标")
                    0.0
                }
            }

            else -> {
                SessionLogger.append("AngleCounter", "错误: 不支持的关键点数量 ${jointPoints.size}")
                0.0
            }
        }
    }

    /**
     * 获取平滑后的关键点坐标
     */
    private fun getSmoothedCoord(landmarks: List<NormalizedLandmark>, name: String): FloatArray? {
        val index = LANDMARK_MAP[name] ?: return null
        if (index >= landmarks.size) return null

        // 如果有平滑数据，使用平滑坐标；否则使用原始坐标
        return if (smoothedLandmarks != null && index < smoothedLandmarks!!.size) {
            smoothedLandmarks!![index]
        } else {
            val lm = landmarks[index]
            floatArrayOf(lm.x(), lm.y(), lm.z())
        }
    }

    /**
     * 使用坐标数组计算三点角度
     */
    private fun calculateThreePointAngleFromCoords(
        coord1: FloatArray,
        coordVertex: FloatArray,
        coord2: FloatArray
    ): Double {
        val v1x = coord1[0] - coordVertex[0]
        val v1y = coord1[1] - coordVertex[1]
        val v2x = coord2[0] - coordVertex[0]
        val v2y = coord2[1] - coordVertex[1]

        val angle = atan2(v2y.toDouble(), v2x.toDouble()) -
            atan2(v1y.toDouble(), v1x.toDouble())
        var result = abs(angle * 180 / Math.PI)
        if (result > 180.0) {
            result = 360.0 - result
        }
        return result
    }

    /**
     * 使用坐标数组计算四点夹角
     */
    private fun calculateFourPointAngleFromCoords(
        coord1: FloatArray,
        coord2: FloatArray,
        coord3: FloatArray,
        coord4: FloatArray
    ): Double {
        // 计算两条向量
        val vec1x = coord2[0] - coord1[0]
        val vec1y = coord2[1] - coord1[1]
        val vec2x = coord4[0] - coord3[0]
        val vec2y = coord4[1] - coord3[1]

        // 计算向量的模长
        val norm1 = sqrt((vec1x * vec1x + vec1y * vec1y).toDouble())
        val norm2 = sqrt((vec2x * vec2x + vec2y * vec2y).toDouble())

        // 避免除零错误
        if (norm1 < 0.001 || norm2 < 0.001) {
            return 0.0
        }

        // 计算点积
        val dotProduct = (vec1x * vec2x + vec1y * vec2y).toDouble()

        // 计算余弦值并限制在[-1, 1]范围内
        val cosAngle = (dotProduct / (norm1 * norm2)).coerceIn(-1.0, 1.0)

        // 计算角度（弧度转角度）
        return acos(cosAngle) * 180.0 / Math.PI
    }


    /**
     * 评估动作得分
     */
    private fun evaluateScore(currentAngle: Double): Double {
        val targetRange = (maxAngle - minAngle) / 2 + minAngle
        val deviation = abs(currentAngle - targetRange)
        val maxDeviation = max(abs(maxAngle - targetRange), abs(minAngle - targetRange))

        val angleScore = if (maxDeviation <= 0.0) {
            0.0
        } else {
            ((maxDeviation - deviation) / maxDeviation * 100).coerceIn(0.0, 100.0)
        }

        val stability = if (angleHistory.size > 10) {
            val mean = angleHistory.average()
            val variance = angleHistory.map { (it - mean).pow(2) }.average()
            (100 - sqrt(variance)).coerceIn(0.0, 100.0)
        } else {
            50.0
        }

        return angleScore * 0.7 + stability * 0.3
    }

    /**
     * 生成提示
     */
    private fun generateHint(currentAngle: Double): String {
        return when {
            currentAngle > maxAngle + 15 -> "角度过大，稍微收回一些"
            currentAngle < minAngle - 15 -> "角度过小，再展开一些"
            abs(currentAngle - maxAngle) < 15 -> "展开标准，保持！"
            abs(currentAngle - minAngle) < 15 -> "收缩标准，保持！"
            state == CountState.TRANSITIONING -> "继续保持节奏"
            else -> "准备下一次动作..."
        }
    }

    /**
     * 对关键点坐标进行指数平滑滤波，降低抖动噪声
     *
     * 简化版：直接修改getLandmark方法使用平滑坐标，而不是创建新的landmark对象
     */
    private fun smoothLandmarks(landmarks: List<NormalizedLandmark>): List<NormalizedLandmark> {
        // 提取当前帧坐标
        val currentCoords = landmarks.map {
            floatArrayOf(it.x(), it.y(), it.z())
        }

        // 如果是第一帧，直接保存
        if (smoothedLandmarks == null) {
            smoothedLandmarks = currentCoords.toMutableList()
            return landmarks
        }

        // 指数平滑：smoothed = α * current + (1-α) * previous
        val alpha = smoothingAlpha.toFloat()
        val smoothed = mutableListOf<FloatArray>()

        for (i in currentCoords.indices) {
            val smoothedCoord = floatArrayOf(
                alpha * currentCoords[i][0] + (1 - alpha) * smoothedLandmarks!![i][0],  // x
                alpha * currentCoords[i][1] + (1 - alpha) * smoothedLandmarks!![i][1],  // y
                alpha * currentCoords[i][2] + (1 - alpha) * smoothedLandmarks!![i][2]   // z
            )
            smoothed.add(smoothedCoord)
        }

        // 保存本帧平滑结果
        smoothedLandmarks = smoothed

        // 直接返回原始landmarks，在getLandmark中使用平滑坐标
        return landmarks
    }

    /**
     * 重置计数器
     */
    fun reset() {
        state = CountState.IDLE
        count = 0
        angleHistory.clear()
        smoothedLandmarks = null  // 清空关键点平滑缓存
        smoothedMeasurement = null  // 清空测量值平滑缓存
    }

    fun getCurrentCount(): Int = count

    companion object {
        // MediaPipe 关键点索引映射
        val LANDMARK_MAP = mapOf(
            "NOSE" to 0,
            "LEFT_EYE_INNER" to 1,
            "LEFT_EYE" to 2,
            "LEFT_EYE_OUTER" to 3,
            "RIGHT_EYE_INNER" to 4,
            "RIGHT_EYE" to 5,
            "RIGHT_EYE_OUTER" to 6,
            "LEFT_EAR" to 7,
            "RIGHT_EAR" to 8,
            "MOUTH_LEFT" to 9,
            "MOUTH_RIGHT" to 10,
            "LEFT_SHOULDER" to 11,
            "RIGHT_SHOULDER" to 12,
            "LEFT_ELBOW" to 13,
            "RIGHT_ELBOW" to 14,
            "LEFT_WRIST" to 15,
            "RIGHT_WRIST" to 16,
            "LEFT_PINKY" to 17,
            "RIGHT_PINKY" to 18,
            "LEFT_INDEX" to 19,
            "RIGHT_INDEX" to 20,
            "LEFT_THUMB" to 21,
            "RIGHT_THUMB" to 22,
            "LEFT_HIP" to 23,
            "RIGHT_HIP" to 24,
            "LEFT_KNEE" to 25,
            "RIGHT_KNEE" to 26,
            "LEFT_ANKLE" to 27,
            "RIGHT_ANKLE" to 28,
            "LEFT_HEEL" to 29,
            "RIGHT_HEEL" to 30,
            "LEFT_FOOT_INDEX" to 31,
            "RIGHT_FOOT_INDEX" to 32
        )
    }
}

/**
 * 计数结果
 */
data class CountResult(
    val isNewCount: Boolean,
    val currentCount: Int,
    val score: Double,
    val hint: String
)
