package com.example.poseonnxdemo.ui.course

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.util.AttributeSet
import android.view.LayoutInflater
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.TextView
import androidx.annotation.DrawableRes
import androidx.core.view.isVisible
import com.example.poseonnxdemo.R
import kotlin.math.min

class CourseActionButton @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : FrameLayout(context, attrs) {

    private val titleView: TextView
    private val subtitleView: TextView
    private val iconView: ImageView

    private var hoverProgress: Float = 0f

    private val progressPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeWidth = 8f.dp
        color = Color.parseColor("#4CAF50")
    }

    private val countdownPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textSize = 24f.dp
        textAlign = Paint.Align.CENTER
        isFakeBoldText = true
    }

    private val progressBounds = RectF()

    init {
        LayoutInflater.from(context).inflate(R.layout.view_course_action_button, this, true)
        titleView = findViewById(R.id.tvCourseTitle)
        subtitleView = findViewById(R.id.tvCourseSubtitle)
        iconView = findViewById(R.id.ivCourseIcon)
        background = context.getDrawable(R.drawable.bg_course_action_button)
        foreground = context.getDrawable(R.drawable.ripple_course_action_button)
        clipToPadding = false
        setWillNotDraw(false)
    }

    fun setTitle(text: String) {
        titleView.text = text
    }

    fun setSubtitle(text: String) {
        subtitleView.isVisible = text.isNotBlank()
        subtitleView.text = text
    }

    fun setIcon(@DrawableRes iconRes: Int?) {
        if (iconRes != null) {
            iconView.setImageResource(iconRes)
            iconView.isVisible = true
        } else {
            iconView.isVisible = false
        }
    }

    fun setHoverProgress(progress: Float) {
        val value = progress.coerceIn(0f, 1f)
        if (hoverProgress != value) {
            hoverProgress = value
            invalidate()
        }
    }

    override fun dispatchDraw(canvas: Canvas) {
        super.dispatchDraw(canvas)
        drawHoverProgress(canvas)
    }

    private fun drawHoverProgress(canvas: Canvas) {
        if (hoverProgress <= 0f) return

        val diameter = min(width, height).toFloat() - 20f.dp
        val radius = diameter / 2f
        val cx = width / 2f
        val cy = height / 2f

        progressBounds.set(
            cx - radius,
            cy - radius,
            cx + radius,
            cy + radius
        )

        val sweepAngle = hoverProgress * 360f
        canvas.drawArc(progressBounds, -90f, sweepAngle, false, progressPaint)

        if (hoverProgress < 1f) {
            val remainingSeconds = (3 - hoverProgress * 3f).toInt().coerceAtLeast(1)
            val textBaseline = cy - (countdownPaint.descent() + countdownPaint.ascent()) / 2f
            canvas.drawText(remainingSeconds.toString(), cx, textBaseline, countdownPaint)
        } else {
            val textBaseline = cy - (countdownPaint.descent() + countdownPaint.ascent()) / 2f
            canvas.drawText("✔", cx, textBaseline, countdownPaint)
        }
    }

    private val Float.dp: Float
        get() = this * resources.displayMetrics.density
}
