package com.example.poseonnxdemo.ui.course

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.util.AttributeSet
import android.view.View
import kotlin.math.min

class LevelIndicatorView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    private val ringPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 6f
        color = Color.argb(210, 255, 255, 255)
    }
    private val centerPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 3f
        color = Color.argb(140, 255, 255, 255)
    }
    private val bubblePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
        color = Color.rgb(255, 193, 7)
    }
    private val readyPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
        color = Color.rgb(76, 175, 80)
    }

    private var pitchDegrees = 0f
    private var rollDegrees = 0f
    private var leveled = false

    fun update(pitch: Float, roll: Float, isLeveled: Boolean) {
        pitchDegrees = pitch.coerceIn(-30f, 30f)
        rollDegrees = roll.coerceIn(-30f, 30f)
        leveled = isLeveled
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val cx = width / 2f
        val cy = height / 2f
        val radius = min(width, height) * 0.34f
        val targetRadius = radius * 0.18f

        canvas.drawCircle(cx, cy, radius, ringPaint)
        canvas.drawCircle(cx, cy, targetRadius, centerPaint)
        canvas.drawLine(cx - radius, cy, cx + radius, cy, centerPaint)
        canvas.drawLine(cx, cy - radius, cx, cy + radius, centerPaint)

        val maxOffset = radius - targetRadius
        val x = cx + (rollDegrees / 30f) * maxOffset
        val y = cy + (pitchDegrees / 30f) * maxOffset
        canvas.drawCircle(x, y, targetRadius, if (leveled) readyPaint else bubblePaint)
    }
}
