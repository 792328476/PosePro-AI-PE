package com.example.poseonnxdemo.pose

import kotlin.math.*
import kotlin.collections.ArrayDeque
import com.example.poseonnxdemo.util.SessionLogger

/**
 * 帧率补偿器 - 解决低帧率下角度检测缺失的问题
 * 通过历史数据预测当前角度，改善计数准确性
 */
class FrameRateCompensator {

    private val angleHistory = ArrayDeque<TimestampedAngle>()
    private val maxHistorySize = 15 // 增加历史缓存大小
    private var lastValidAngle: Double? = null
    private var isDescending = false
    private var peakAngleDetected = false
    private var movementPhase = MovementPhase.IDLE

    enum class MovementPhase {
        IDLE,        // 静止状态
        ASCENDING,   // 上升阶段（角度增大）
        DESCENDING,  // 下降阶段（角度减小）
        HOLDING      // 保持阶段
    }

    data class TimestampedAngle(
        val angle: Double,
        val timestamp: Long,
        val isValid: Boolean,
        val confidence: Float = 1.0f
    )

    /**
     * 添加新的角度数据
     */
    fun addAngle(angle: Double, timestamp: Long, confidence: Float = 1.0f) {
        val newEntry = TimestampedAngle(angle, timestamp, !angle.isNaN(), confidence)

        angleHistory.addLast(newEntry)
        if (angleHistory.size > maxHistorySize) {
            angleHistory.removeFirst()
        }

        if (!angle.isNaN()) {
            lastValidAngle = angle
            updateMovementState(angle)
        }
    }

    /**
     * 更新运动状态
     */
    private fun updateMovementState(angle: Double) {
        if (lastValidAngle == null) return

        val angleDiff = angle - lastValidAngle!!
        val currentTime = System.currentTimeMillis()

        // 获取最近的角度变化率来判断运动状态
        val recentAngles = angleHistory.filter {
            it.isValid && (currentTime - it.timestamp) < 200L // 最近200ms
        }.map { it.angle }

        if (recentAngles.size >= 2) {
            val recentTrend = recentAngles.last() - recentAngles[recentAngles.size - 2]

            when {
                recentTrend > 3.0 -> { // 快速上升
                    movementPhase = MovementPhase.ASCENDING
                    isDescending = false
                    peakAngleDetected = false
                }
                recentTrend < -3.0 -> { // 快速下降
                    movementPhase = MovementPhase.DESCENDING
                    isDescending = true
                }
                abs(recentTrend) <= 3.0 -> { // 保持或缓慢变化
                    if (movementPhase == MovementPhase.ASCENDING && angle > 60.0) {
                        // 在高角度保持状态，可能是峰值
                        movementPhase = MovementPhase.HOLDING
                    }
                }
            }
        }
    }

    /**
     * 预测当前角度
     */
    fun predictCurrentAngle(): Double? {
        if (angleHistory.isEmpty()) return null

        val currentTime = System.currentTimeMillis()
        val recentValidAngles = angleHistory.filter {
            it.isValid && (currentTime - it.timestamp) < 500L // 最近500ms的有效数据
        }

        if (recentValidAngles.isNotEmpty()) {
            // 有最近的有效数据，使用加权平均
            return weightedAverage(recentValidAngles, currentTime)
        }

        // 没有最近的有效数据，使用历史预测
        return predictFromTrend(currentTime)
    }

    /**
     * 基于历史趋势预测角度
     */
    private fun predictFromTrend(currentTime: Long): Double? {
        if (angleHistory.size < 3) return lastValidAngle

        // 获取最近的有效角度数据
        val recentValid = angleHistory.filter { it.isValid }.takeLast(5)
        if (recentValid.size < 2) return lastValidAngle

        // 使用线性回归预测趋势
        val angles = recentValid.map { it.angle.toDouble() }
        val times = recentValid.map { it.timestamp.toDouble() }

        try {
            // 计算线性回归系数
            val n = angles.size.toDouble()
            val sumX = times.sum()
            val sumY = angles.sum()
            val sumXY = times.zip(angles) { x, y -> x * y }.sum()
            val sumX2 = times.map { x -> x * x }.sum()

            val slope = (n * sumXY - sumX * sumY) / (n * sumX2 - sumX * sumX)
            val intercept = (sumY - slope * sumX) / n

            // 预测当前角度
            val predictedAngle = slope * currentTime + intercept

            // 限制预测角度的合理性
            return predictedAngle.coerceIn(0.0, 180.0)
        } catch (e: Exception) {
            return lastValidAngle
        }
    }

    /**
     * 加权平均计算
     */
    private fun weightedAverage(angles: List<TimestampedAngle>, currentTime: Long): Double {
        var weightedSum = 0.0
        var totalWeight = 0.0

        angles.forEach { entry ->
            // 时间权重：越新的数据权重越高
            val timeWeight = 1.0 - (currentTime - entry.timestamp) / 500.0
            // 置信度权重：如果有的话
            val confidenceWeight = entry.confidence.toDouble()
            // 最终权重
            val finalWeight = (timeWeight * confidenceWeight).coerceAtLeast(0.1)

            weightedSum += entry.angle * finalWeight
            totalWeight += finalWeight
        }

        return if (totalWeight > 0) weightedSum / totalWeight else lastValidAngle ?: 0.0
    }

    /**
     * 检测是否应该计数一个重复动作
     */
    fun shouldCountRepetition(maxThreshold: Double, minThreshold: Double): Boolean {
        val currentAngle = predictCurrentAngle() ?: return false

        // 检测是否达到或超过最大角度（峰值）
        if (currentAngle >= maxThreshold && !peakAngleDetected) {
            peakAngleDetected = true
            movementPhase = MovementPhase.HOLDING
            SessionLogger.append("FrameRateCompensator", "检测到峰值角度: $currentAngle")
        }

        // 检测是否完成一个完整动作（从峰值下降到谷值）
        if (peakAngleDetected && movementPhase == MovementPhase.DESCENDING && currentAngle <= minThreshold) {
            peakAngleDetected = false
            movementPhase = MovementPhase.IDLE
            SessionLogger.append("FrameRateCompensator", "完成一个动作周期，最终角度: $currentAngle")
            return true
        }

        // 如果在峰值状态且角度开始下降，切换到下降阶段
        if (peakAngleDetected && movementPhase == MovementPhase.HOLDING) {
            val recentTrend = getRecentTrend()
            if (recentTrend < -2.0) { // 开始下降
                movementPhase = MovementPhase.DESCENDING
                SessionLogger.append("FrameRateCompensator", "开始下降阶段")
            }
        }

        return false
    }

    /**
     * 获取最近的角度变化趋势
     */
    private fun getRecentTrend(): Double {
        val recentAngles = angleHistory.filter {
            it.isValid && (System.currentTimeMillis() - it.timestamp) < 300L
        }.map { it.angle }

        return if (recentAngles.size >= 2) {
            recentAngles.last() - recentAngles[recentAngles.size - 2]
        } else {
            0.0
        }
    }

    /**
     * 获取当前运动阶段
     */
    fun getCurrentPhase(): MovementPhase = movementPhase

    /**
     * 获取数据质量指标（0-1，越高表示数据质量越好）
     */
    fun getDataQuality(): Float {
        if (angleHistory.isEmpty()) return 0f

        val currentTime = System.currentTimeMillis()
        val recentData = angleHistory.filter {
            (currentTime - it.timestamp) < 1000L // 最近1秒的数据
        }

        if (recentData.isEmpty()) return 0f

        val validDataCount = recentData.count { it.isValid }
        val recencyScore = recentData.size.toFloat() / maxHistorySize.toFloat()
        val validityScore = validDataCount.toFloat() / recentData.size.toFloat()

        return (recencyScore * 0.3f + validityScore * 0.7f).coerceIn(0f, 1f)
    }

    /**
     * 重置所有状态
     */
    fun reset() {
        angleHistory.clear()
        lastValidAngle = null
        isDescending = false
        peakAngleDetected = false
        movementPhase = MovementPhase.IDLE
        SessionLogger.append("FrameRateCompensator", "状态已重置")
    }

    /**
     * 获取调试信息
     */
    fun getDebugInfo(): String {
        val currentAngle = predictCurrentAngle()
        val dataQuality = getDataQuality()
        val phase = movementPhase.name
        val historySize = angleHistory.size

        return "角度: ${currentAngle?.let { "%.1f".format(it) } ?: "无"}, " +
                "质量: ${"%.0f%%".format(dataQuality * 100)}, " +
                "阶段: $phase, " +
                "历史: $historySize"
    }
}