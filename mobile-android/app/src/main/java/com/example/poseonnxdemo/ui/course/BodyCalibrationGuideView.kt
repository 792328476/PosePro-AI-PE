package com.example.poseonnxdemo.ui.course

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.util.AttributeSet
import android.view.View

class BodyCalibrationGuideView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    private val guidePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 8f
        color = Color.argb(235, 76, 175, 80)
        strokeCap = Paint.Cap.ROUND
        strokeJoin = Paint.Join.ROUND
    }
    private val softPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
        color = Color.argb(28, 76, 175, 80)
    }
    private val centerPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 3f
        color = Color.argb(120, 255, 255, 255)
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        val h = height.toFloat()
        val cx = w / 2f
        val top = h * 0.13f
        val headRadius = w * 0.085f
        val shoulderY = h * 0.31f
        val hipY = h * 0.58f
        val footY = h * 0.86f
        val shoulderHalf = w * 0.26f
        val handHalf = w * 0.40f
        val hipHalf = w * 0.16f
        val footHalf = w * 0.13f

        val bodyPath = Path().apply {
            addCircle(cx, top + headRadius, headRadius, Path.Direction.CW)
            moveTo(cx - shoulderHalf, shoulderY)
            lineTo(cx + shoulderHalf, shoulderY)
            moveTo(cx - handHalf, shoulderY)
            lineTo(cx + handHalf, shoulderY)
            moveTo(cx, shoulderY)
            lineTo(cx, hipY)
            moveTo(cx - hipHalf, hipY)
            lineTo(cx + hipHalf, hipY)
            moveTo(cx - hipHalf, hipY)
            lineTo(cx - footHalf, footY)
            moveTo(cx + hipHalf, hipY)
            lineTo(cx + footHalf, footY)
        }

        val silhouette = RectF(cx - shoulderHalf, top, cx + shoulderHalf, footY)
        canvas.drawRoundRect(silhouette, 120f, 120f, softPaint)
        canvas.drawPath(bodyPath, guidePaint)
        canvas.drawLine(cx, h * 0.08f, cx, h * 0.9f, centerPaint)
    }
}
