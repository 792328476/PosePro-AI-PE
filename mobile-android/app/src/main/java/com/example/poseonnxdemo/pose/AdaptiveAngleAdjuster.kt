package com.example.poseonnxdemo.pose

import com.example.poseonnxdemo.data.AngleSetting
import com.example.poseonnxdemo.util.SessionLogger
import kotlin.math.*

/**
 * 自适应角度调整器
 * 根据设备性能（帧率）自动调整动作角度阈值，提高识别成功率
 */
class AdaptiveAngleAdjuster {

    companion object {
        private const val TAG = "AdaptiveAngleAdjuster"

        // 性能等级定义
        private enum class PerformanceLevel {
            HIGH,    // > 25 FPS，几乎不需要调整
            MEDIUM,  // 15-25 FPS，轻微调整
            LOW,     // 8-15 FPS，中度调整
            VERY_LOW // < 8 FPS，大幅调整
        }

        // 各性能等级的调整系数
        private const val HIGH_ADJUSTMENT = 0.95f    // 5%调整
        private const val MEDIUM_ADJUSTMENT = 0.85f  // 15%调整
        private const val LOW_ADJUSTMENT = 0.75f     // 25%调整
        private const val VERY_LOW_ADJUSTMENT = 0.65f // 35%调整
    }

    // 性能监控变量
    private var frameCount = 0
    private var lastFpsCheckTime = 0L
    private var currentFps = 30.0
    private var performanceLevel = PerformanceLevel.HIGH

    // 调整统计
    private var adjustmentCount = 0
    private var totalAdjustmentAmount = 0.0

    /**
     * 调整角度设置
     * @param originalSetting 原始角度设置
     * @return 调整后的角度设置
     */
    fun adjustAngleSetting(originalSetting: AngleSetting): AngleSetting {
        val adjustmentFactor = getAdjustmentFactor()

        val adjustedMaxAngle = adjustMaxAngle(originalSetting.maxAngle, adjustmentFactor)
        val adjustedMinAngle = adjustMinAngle(originalSetting.minAngle, adjustmentFactor)

        // 记录调整信息
        val maxDiff = originalSetting.maxAngle - adjustedMaxAngle
        val minDiff = adjustedMinAngle - originalSetting.minAngle
        val totalDiff = maxDiff + minDiff

        if (totalDiff > 0) {
            adjustmentCount++
            totalAdjustmentAmount += totalDiff

            SessionLogger.append(TAG, "角度调整: 最大角度 ${originalSetting.maxAngle}→$adjustedMaxAngle " +
                    "(减小${maxDiff.toInt()}°), 最小角度 ${originalSetting.minAngle}→$adjustedMinAngle " +
                    "(增大${minDiff.toInt()}°), 当前FPS: $currentFps, 性能等级: $performanceLevel")
        }

        return AngleSetting(
            maxAngle = adjustedMaxAngle,
            minAngle = adjustedMinAngle,
            jointPoints = originalSetting.jointPoints,
            angleWeight = originalSetting.angleWeight,
            stabilityWeight = originalSetting.stabilityWeight,
            scoreItems = originalSetting.scoreItems
        )
    }

    /**
     * 更新帧率信息
     * @param currentTimestamp 当前时间戳
     */
    fun updateFrameRate(currentTimestamp: Long) {
        frameCount++

        // 每秒计算一次FPS
        if (lastFpsCheckTime == 0L) {
            lastFpsCheckTime = currentTimestamp
            return
        }

        val timeDiff = currentTimestamp - lastFpsCheckTime
        if (timeDiff >= 1000L) { // 每1000ms计算一次
            currentFps = (frameCount * 1000.0) / timeDiff
            val newPerformanceLevel = determinePerformanceLevel(currentFps)

            if (newPerformanceLevel != performanceLevel) {
                SessionLogger.append(TAG, "性能等级变化: $performanceLevel → $newPerformanceLevel " +
                        "(FPS: ${String.format("%.1f", currentFps)})")
                performanceLevel = newPerformanceLevel
            }

            SessionLogger.append(TAG, "当前FPS: ${String.format("%.1f", currentFps)}, 性能等级: $performanceLevel")

            // 重置计数器
            frameCount = 0
            lastFpsCheckTime = currentTimestamp
        }
    }

    /**
     * 获取调整系数
     */
    private fun getAdjustmentFactor(): Double {
        return when (performanceLevel) {
            PerformanceLevel.HIGH -> HIGH_ADJUSTMENT.toDouble()
            PerformanceLevel.MEDIUM -> MEDIUM_ADJUSTMENT.toDouble()
            PerformanceLevel.LOW -> LOW_ADJUSTMENT.toDouble()
            PerformanceLevel.VERY_LOW -> VERY_LOW_ADJUSTMENT.toDouble()
        }
    }

    /**
     * 调整最大角度（向下调整）
     */
    private fun adjustMaxAngle(originalMaxAngle: Double, factor: Double): Double {
        val angleRange = 180.0 - originalMaxAngle
        val adjustedAngle = originalMaxAngle + (angleRange * (1.0 - factor))
        return maxOf(originalMaxAngle * 0.7, adjustedAngle) // 最小不小于原始值的70%
    }

    /**
     * 调整最小角度（向上调整）
     */
    private fun adjustMinAngle(originalMinAngle: Double, factor: Double): Double {
        val adjustedAngle = originalMinAngle * factor
        return minOf(originalMinAngle * 1.5, adjustedAngle) // 最大不超过原始值的150%
    }

    /**
     * 根据FPS确定性能等级
     */
    private fun determinePerformanceLevel(fps: Double): PerformanceLevel {
        return when {
            fps > 25.0 -> PerformanceLevel.HIGH
            fps > 15.0 -> PerformanceLevel.MEDIUM
            fps > 8.0 -> PerformanceLevel.LOW
            else -> PerformanceLevel.VERY_LOW
        }
    }

    /**
     * 获取当前性能统计信息
     */
    fun getPerformanceStats(): String {
        val avgAdjustment = if (adjustmentCount > 0) totalAdjustmentAmount / adjustmentCount else 0.0
        return "FPS: ${String.format("%.1f", currentFps)}, 性能: $performanceLevel, " +
                "调整次数: $adjustmentCount, 平均调整: ${String.format("%.1f", avgAdjustment)}°"
    }

    /**
     * 重置统计信息
     */
    fun reset() {
        frameCount = 0
        lastFpsCheckTime = 0L
        currentFps = 30.0
        performanceLevel = PerformanceLevel.HIGH
        adjustmentCount = 0
        totalAdjustmentAmount = 0.0
        SessionLogger.append(TAG, "统计信息已重置")
    }

    /**
     * 获取建议的调整说明（用于UI显示）
     */
    fun getAdjustmentExplanation(): String {
        return when (performanceLevel) {
            PerformanceLevel.HIGH -> "设备性能优秀，使用标准角度要求"
            PerformanceLevel.MEDIUM -> "设备性能中等，角度要求已放宽15%"
            PerformanceLevel.LOW -> "设备性能较低，角度要求已放宽25%"
            PerformanceLevel.VERY_LOW -> "设备性能很低，角度要求已放宽35%"
        }
    }
}