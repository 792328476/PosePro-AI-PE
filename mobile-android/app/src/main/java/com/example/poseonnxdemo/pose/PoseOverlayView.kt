package com.example.poseonnxdemo.pose

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.PorterDuff
import android.util.AttributeSet
import android.view.View
import com.example.poseonnxdemo.util.PerfTracer
import com.google.mediapipe.tasks.components.containers.NormalizedLandmark
import kotlin.math.abs

class PoseOverlayView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    init {
        setBackgroundColor(Color.TRANSPARENT)
        setLayerType(LAYER_TYPE_HARDWARE, null)
    }

    private val pointPaint = Paint().apply {
        color = Color.YELLOW
        style = Paint.Style.FILL
        isAntiAlias = true
    }

    private val linePaint = Paint().apply {
        color = Color.CYAN
        style = Paint.Style.STROKE
        strokeWidth = 4f
        isAntiAlias = true
    }

    private var landmarks: List<NormalizedLandmark>? = null
    private var contentLeft = 0f
    private var contentTop = 0f
    private var contentWidth = 0f
    private var contentHeight = 0f
    private var inputRotationDeg = 0
    private var mirrorHorizontally = false
    private var flipVertically = true
    private var onFrameDrawn: (() -> Unit)? = null

    fun setContentBounds(left: Float, top: Float, right: Float, bottom: Float) {
        val newWidth = (right - left).coerceAtLeast(0f)
        val newHeight = (bottom - top).coerceAtLeast(0f)
        if (abs(contentLeft - left) < 0.5f && abs(contentTop - top) < 0.5f &&
            abs(contentWidth - newWidth) < 0.5f && abs(contentHeight - newHeight) < 0.5f) {
            return
        }
        contentLeft = left
        contentTop = top
        contentWidth = newWidth
        contentHeight = newHeight
        postInvalidateOnAnimation()
    }

    fun updateLandmarks(landmarks: List<NormalizedLandmark>?) {
        this.landmarks = landmarks
        postInvalidateOnAnimation()
    }

    fun clear() {
        landmarks = null
        postInvalidateOnAnimation()
    }

    fun setInputRotationDegrees(deg: Int) {
        val normalized = ((deg % 360) + 360) % 360
        if (inputRotationDeg == normalized) {
            return
        }
        inputRotationDeg = normalized
        postInvalidateOnAnimation()
    }

    fun setMirrorHorizontally(mirror: Boolean) {
        if (mirrorHorizontally != mirror) {
            mirrorHorizontally = mirror
            postInvalidateOnAnimation()
        }
    }

    fun setFlipVertically(flip: Boolean) {
        if (flipVertically != flip) {
            flipVertically = flip
            postInvalidateOnAnimation()
        }
    }

    fun setOnFrameDrawnListener(listener: (() -> Unit)?) {
        onFrameDrawn = listener
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        setContentBounds(0f, 0f, w.toFloat(), h.toFloat())
    }

    override fun onDraw(canvas: Canvas) {
        val startNs = System.nanoTime()
        super.onDraw(canvas)
        canvas.drawColor(Color.TRANSPARENT, PorterDuff.Mode.CLEAR)
        val points = landmarks
        if (points != null && points.isNotEmpty() && contentWidth > 0f && contentHeight > 0f) {
            for ((start, end) in CONNECTIONS) {
                val s = points.getOrNull(start)
                val e = points.getOrNull(end)
                if (s != null && e != null) {
                    val (sx, sy) = transformPoint(s.x(), s.y())
                    val (ex, ey) = transformPoint(e.x(), e.y())
                    canvas.drawLine(
                        contentLeft + sx * contentWidth,
                        contentTop + sy * contentHeight,
                        contentLeft + ex * contentWidth,
                        contentTop + ey * contentHeight,
                        linePaint
                    )
                }
            }

            for (lm in points) {
                val (rx, ry) = transformPoint(lm.x(), lm.y())
                canvas.drawCircle(
                    contentLeft + rx * contentWidth,
                    contentTop + ry * contentHeight,
                    POINT_RADIUS,
                    pointPaint
                )
            }
        }
        PerfTracer.tick("t_draw", (System.nanoTime() - startNs) / 1_000_000.0)
        onFrameDrawn?.invoke()
    }


    companion object {
        private const val POINT_RADIUS = 6f
        private val CONNECTIONS = arrayOf(
            11 to 12, 12 to 24, 24 to 23, 11 to 23,
            11 to 13, 13 to 15, 12 to 14, 14 to 16,
            23 to 25, 25 to 27, 24 to 26, 26 to 28,
            15 to 17, 16 to 18, 15 to 19, 16 to 20,
            17 to 19, 18 to 20, 27 to 29, 29 to 31,
            28 to 30, 30 to 32, 11 to 7, 12 to 6,
            5 to 6, 4 to 5, 1 to 2, 2 to 3, 3 to 4,
            7 to 9, 8 to 10, 7 to 8
        )
    }

    private fun transformPoint(x: Float, y: Float): Pair<Float, Float> {
        // 【关键修复】前置摄像头的完整坐标变换
        // 首先处理旋转
        val rotated = when (inputRotationDeg % 360) {
            90  -> Pair(y, 1f - x)   // 顺时针90度
            180 -> Pair(1f - x, 1f - y)  // 180度
            270 -> Pair(1f - y, x)   // 顺时针270度
            else -> Pair(x, y)       // 0度或360度
        }
        
        // 【修复】前置摄像头坐标变换
        var finalX = rotated.first
        var finalY = rotated.second
        
        if (flipVertically) {
            finalY = 1f - finalY
        }
        
        return finalX to finalY
    }
}

