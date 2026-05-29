package com.example.poseonnxdemo.ui.course

import android.graphics.RectF
import android.os.SystemClock

/**
 * 检测光标在指定区域悬停3秒
 */
class HoverDetector(
    private val hoverDurationMs: Long = 3000L  // 悬停3秒触发
) {
    private var hoverStartTime = 0L
    private var isHovering = false
    private var lastHoverRect: RectF? = null

    /**
     * 更新光标位置，返回是否完成悬停
     * @param x 光标X坐标
     * @param y 光标Y坐标
     * @param targetRect 目标区域
     * @return 是否完成悬停（停留3秒）
     */
    fun updatePosition(x: Float, y: Float, targetRect: RectF): Boolean {
        val now = SystemClock.uptimeMillis()

        // 检查光标是否在目标区域内
        val isInside = targetRect.contains(x, y)

        if (isInside) {
            // 如果刚进入区域或区域改变，重新开始计时
            if (!isHovering || lastHoverRect != targetRect) {
                isHovering = true
                hoverStartTime = now
                lastHoverRect = targetRect
            }

            // 检查是否已经悬停足够时间
            val elapsedTime = now - hoverStartTime
            if (elapsedTime >= hoverDurationMs) {
                // 触发后重置，避免重复触发
                reset()
                return true
            }
        } else {
            // 离开区域，重置状态
            if (isHovering) {
                reset()
            }
        }

        return false
    }

    /**
     * 获取当前悬停进度（0.0 - 1.0）
     */
    fun getHoverProgress(): Float {
        if (!isHovering) return 0f
        val elapsed = SystemClock.uptimeMillis() - hoverStartTime
        return (elapsed.toFloat() / hoverDurationMs).coerceIn(0f, 1f)
    }

    /**
     * 是否正在悬停
     */
    fun isCurrentlyHovering(): Boolean = isHovering

    /**
     * 重置悬停状态
     */
    fun reset() {
        isHovering = false
        hoverStartTime = 0L
        lastHoverRect = null
    }

    /**
     * 当手消失时调用
     */
    fun onHandLost() {
        reset()
    }
}
