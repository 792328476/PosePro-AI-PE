package com.example.poseonnxdemo.ui.course

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.util.AttributeSet
import android.view.View
import androidx.core.graphics.withSave
import kotlin.math.min

class HandCursorView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : View(context, attrs) {

    private var handX = 0f
    private var handY = 0f
    private var isHandVisible = false

    // 平滑滤波参数
    private var smoothedX = 0f
    private var smoothedY = 0f
    private var isFirstUpdate = true

    // 悬停进度（0.0 - 1.0）
    private var hoverProgress = 0f

    private val cursorPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#FFFFFF")
        style = Paint.Style.FILL
        setShadowLayer(8f, 0f, 0f, Color.parseColor("#80000000"))
    }

    // 倒计时圈画笔
    private val progressRingPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#4CAF50")
        style = Paint.Style.STROKE
        strokeWidth = 32f
        strokeCap = Paint.Cap.ROUND
    }

    init {
        setLayerType(LAYER_TYPE_SOFTWARE, null)
    }

    fun updateHandPosition(x: Float, y: Float) {
        // 简单的轻量级平滑
        if (isFirstUpdate) {
            smoothedX = x
            smoothedY = y
            isFirstUpdate = false
        } else {
            // 使用固定的轻度平滑因子，提高响应速度
            val smoothFactor = 0.3f
            smoothedX = smoothedX * smoothFactor + x * (1f - smoothFactor)
            smoothedY = smoothedY * smoothFactor + y * (1f - smoothFactor)
        }

        handX = smoothedX
        handY = smoothedY
        isHandVisible = true
        postInvalidateOnAnimation()
    }

    fun updateHoverProgress(progress: Float) {
        hoverProgress = progress
        postInvalidateOnAnimation()
    }

    fun hideHand() {
        if (isHandVisible) {
            isHandVisible = false
            isFirstUpdate = true
            hoverProgress = 0f
            postInvalidateOnAnimation()
        }
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (!isHandVisible) return

        canvas.withSave {
            // 绘制光标中心点（白色圆点）
            drawCircle(handX, handY, 40f, cursorPaint)

            // 如果有悬停进度，绘制倒计时圈
            if (hoverProgress > 0f) {
                val progressRadius = 100f
                val rectF = android.graphics.RectF(
                    handX - progressRadius,
                    handY - progressRadius,
                    handX + progressRadius,
                    handY + progressRadius
                )

                // 绘制绿色进度弧（从顶部开始，顺时针）
                val sweepAngle = 360f * hoverProgress
                drawArc(rectF, -90f, sweepAngle, false, progressRingPaint)
            }
        }
    }
}
