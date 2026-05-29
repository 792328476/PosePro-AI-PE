package com.example.poseonnxdemo.ui.course

import android.os.SystemClock
import kotlin.math.abs

/**
 * 检测挥手手势方向（左/右/上/下）
 * 基于右手食指尖的移动轨迹
 */
class SwipeGestureDetector(
    private val screenWidth: Int,
    private val screenHeight: Int
) {
    // 历史位置记录（用于计算移动距离）
    private var lastX = 0f
    private var lastY = 0f
    private var lastUpdateTime = 0L

    // 起始位置（用于检测完整挥手动作）
    private var startX = 0f
    private var startY = 0f
    private var swipeStartTime = 0L

    // 累积移动距离
    private var accumulatedDeltaX = 0f
    private var accumulatedDeltaY = 0f

    // 冷却时间（防止重复触发）
    private var lastGestureTime = 0L
    private val cooldownMs = 1200L  // 1200ms 冷却时间（防止手归位时误触发）

    // ✅ 灵敏度配置：调整这些值来控制触发难度（横屏优化）
    // 使用较短边作为基准，在横屏模式下更合理
    private val minDimension = kotlin.math.min(screenWidth, screenHeight)
    private val minSwipeDistance = minDimension * 0.18f  // 最小挥动距离：屏幕较短边的18%（平衡灵敏度和准确性）
    private val maxSwipeTime = 1000L  // 最大挥动时长：1000ms（允许稍慢的挥手）
    private val directionRatio = 0.65f  // 方向容错比例：主方向需是次要方向的65%以上（允许适度斜向，约51度）

    /**
     * 更新手部位置，返回检测到的手势（如果有）
     * @param x 归一化的 x 坐标 (0-1)
     * @param y 归一化的 y 坐标 (0-1)
     */
    fun updatePosition(x: Float, y: Float): SwipeDirection? {
        val now = SystemClock.uptimeMillis()

        // 检查冷却时间
        if (now - lastGestureTime < cooldownMs) {
            return null
        }

        val screenX = x * screenWidth
        val screenY = y * screenHeight

        // 初始化
        if (lastUpdateTime == 0L) {
            reset(screenX, screenY, now)
            return null
        }

        // 计算移动增量
        val deltaX = screenX - lastX
        val deltaY = screenY - lastY
        val deltaTime = now - lastUpdateTime

        // 更新历史位置
        lastX = screenX
        lastY = screenY
        lastUpdateTime = now

        // 如果移动太慢或时间间隔太长，重置起点
        if (deltaTime > 150) {  // 超过150ms没更新，视为新的挥动开始
            reset(screenX, screenY, now)
            return null
        }

        // 累积移动距离
        accumulatedDeltaX += deltaX
        accumulatedDeltaY += deltaY

        // 检查是否超时
        val swipeDuration = now - swipeStartTime
        if (swipeDuration > maxSwipeTime) {
            reset(screenX, screenY, now)
            return null
        }

        // ✅ 检测挥手方向（允许斜向挥手，容错性更强）
        val absX = abs(accumulatedDeltaX)
        val absY = abs(accumulatedDeltaY)

        // 水平挥动（左/右）- 允许有垂直分量，只要水平是主要方向
        if (absX > absY * directionRatio && absX > minSwipeDistance) {
            val direction = if (accumulatedDeltaX > 0) {
                SwipeDirection.RIGHT  // 向右挥手
            } else {
                SwipeDirection.LEFT   // 向左挥手
            }
            lastGestureTime = now
            reset(screenX, screenY, now)
            return direction
        }

        // 垂直挥动（上/下）- 允许有水平分量，只要垂直是主要方向
        if (absY > absX * directionRatio && absY > minSwipeDistance) {
            val direction = if (accumulatedDeltaY > 0) {
                SwipeDirection.DOWN   // 向下挥手
            } else {
                SwipeDirection.UP     // 向上挥手
            }
            lastGestureTime = now
            reset(screenX, screenY, now)
            return direction
        }

        return null
    }

    /**
     * 当手消失时调用
     */
    fun onHandLost() {
        lastUpdateTime = 0L
        swipeStartTime = 0L
        accumulatedDeltaX = 0f
        accumulatedDeltaY = 0f
    }

    private fun reset(x: Float, y: Float, time: Long) {
        startX = x
        startY = y
        lastX = x
        lastY = y
        swipeStartTime = time
        lastUpdateTime = time
        accumulatedDeltaX = 0f
        accumulatedDeltaY = 0f
    }
}

/**
 * 挥手方向枚举
 */
enum class SwipeDirection {
    LEFT,   // 向左挥手
    RIGHT,  // 向右挥手
    UP,     // 向上挥手
    DOWN    // 向下挥手
}
