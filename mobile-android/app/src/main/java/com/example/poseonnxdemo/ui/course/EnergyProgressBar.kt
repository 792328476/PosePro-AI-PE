package com.example.poseonnxdemo.ui.course

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.*
import android.util.AttributeSet
import android.view.View
import kotlin.math.*

/**
 * 3D 能量进度条 - 带渐变、粒子特效、脉冲光效
 */
class EnergyProgressBar @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null
) : View(context, attrs) {

    private var progress = 0f  // 当前动作进度 0.0 ~ 1.0
    private var overallProgress = 0f  // 整体课程进度 0.0 ~ 1.0

    // 粒子列表
    private val particles = mutableListOf<Particle>()
    private var lastParticleTime = 0L

    // 渐变色
    private val gradientColors = intArrayOf(
        Color.parseColor("#FF6B35"),  // 橙红
        Color.parseColor("#FFA726"),  // 橙
        Color.parseColor("#FFEB3B"),  // 黄
        Color.parseColor("#66BB6A")   // 绿
    )

    // Paint对象
    private val trackPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#2C2C2C")
        style = Paint.Style.FILL
    }

    private val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
    }

    private val pulsePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
        alpha = 60
    }

    private val particlePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        style = Paint.Style.FILL
    }

    private val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        textSize = 24f * resources.displayMetrics.density
        textAlign = Paint.Align.CENTER
        isFakeBoldText = true
    }

    private val milestonePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.WHITE
        alpha = 80
        strokeWidth = 2f
    }

    init {
        setLayerType(LAYER_TYPE_SOFTWARE, null)
    }

    /**
     * 设置当前动作进度
     */
    fun setProgress(current: Int, target: Int) {
        val newProgress = (current.toFloat() / target.coerceAtLeast(1)).coerceIn(0f, 1f)
        animateProgress(newProgress)

        // 每5次计数爆发粒子
        if (current > 0 && current % 5 == 0) {
            burstParticles()
        }
    }

    /**
     * 设置整体课程进度
     */
    fun setOverallProgress(progress: Float) {
        overallProgress = progress.coerceIn(0f, 1f)
    }

    /**
     * 动画更新进度
     */
    private fun animateProgress(target: Float) {
        ValueAnimator.ofFloat(progress, target).apply {
            duration = 300
            addUpdateListener {
                progress = it.animatedValue as Float
                invalidate()
            }
            start()
        }
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)

        val w = width.toFloat()
        val h = height.toFloat()
        val barHeight = h * 0.4f
        val barTop = (h - barHeight) / 2

        // 1. 绘制背景轨道
        canvas.drawRoundRect(
            0f, barTop, w, barTop + barHeight,
            barHeight / 2, barHeight / 2,
            trackPaint
        )

        // 2. 绘制填充条（渐变）
        val fillWidth = w * progress
        if (fillWidth > 0) {
            val gradient = LinearGradient(
                0f, 0f, fillWidth, 0f,
                gradientColors,
                null,
                Shader.TileMode.CLAMP
            )
            fillPaint.shader = gradient

            canvas.drawRoundRect(
                0f, barTop, fillWidth, barTop + barHeight,
                barHeight / 2, barHeight / 2,
                fillPaint
            )

            // 脉冲光效
            val pulseAlpha = (60 + 40 * sin(System.currentTimeMillis() / 300.0)).toInt()
            pulsePaint.alpha = pulseAlpha
            pulsePaint.shader = gradient

            canvas.drawRoundRect(
                0f, barTop, fillWidth, barTop + barHeight,
                barHeight / 2, barHeight / 2,
                pulsePaint
            )
        }

        // 3. 绘制粒子
        updateAndDrawParticles(canvas)

        // 4. 绘制百分比文字
        val percentage = (progress * 100).toInt()
        canvas.drawText(
            "$percentage%",
            w / 2,
            barTop + barHeight / 2 + textPaint.textSize / 3,
            textPaint
        )

        // 5. 绘制里程碑标记（8个动作的分段点）
        drawMilestones(canvas, w, barTop, barHeight)

        // 持续刷新
        if (particles.isNotEmpty() || progress > 0) {
            postInvalidateOnAnimation()
        }
    }

    /**
     * 更新并绘制粒子
     */
    private fun updateAndDrawParticles(canvas: Canvas) {
        val now = System.currentTimeMillis()

        // 在进度条末端生成粒子
        if (progress > 0 && now - lastParticleTime > 100) {
            val endX = width * progress
            val endY = height / 2f
            if (Math.random() < 0.5) {
                particles.add(Particle(
                    x = endX,
                    y = endY,
                    vx = (Math.random() * 4 - 2).toFloat(),
                    vy = (Math.random() * 4 - 2).toFloat(),
                    life = 30
                ))
            }
            lastParticleTime = now
        }

        // 更新并绘制粒子
        val iterator = particles.iterator()
        while (iterator.hasNext()) {
            val p = iterator.next()
            p.update()
            if (p.isDead()) {
                iterator.remove()
            } else {
                particlePaint.alpha = (p.life * 255 / 30).coerceIn(0, 255)
                canvas.drawCircle(p.x, p.y, 4f, particlePaint)
            }
        }
    }

    /**
     * 爆发粒子特效
     */
    private fun burstParticles() {
        val endX = width * progress
        val endY = height / 2f

        // 爆发30个粒子
        repeat(30) {
            val angle = Math.random() * 2 * PI
            val speed = 3 + Math.random() * 5
            particles.add(Particle(
                x = endX,
                y = endY,
                vx = (cos(angle) * speed).toFloat(),
                vy = (sin(angle) * speed).toFloat(),
                life = 40
            ))
        }
        invalidate()
    }

    /**
     * 绘制里程碑标记
     */
    private fun drawMilestones(canvas: Canvas, width: Float, top: Float, height: Float) {
        // 8个动作，绘制7个分割线
        for (i in 1..7) {
            val x = width * i / 8
            canvas.drawLine(x, top, x, top + height, milestonePaint)
        }
    }

    /**
     * 粒子数据类
     */
    private data class Particle(
        var x: Float,
        var y: Float,
        val vx: Float,
        val vy: Float,
        var life: Int
    ) {
        fun update() {
            x += vx
            y += vy
            life--
        }
        fun isDead() = life <= 0
    }
}
