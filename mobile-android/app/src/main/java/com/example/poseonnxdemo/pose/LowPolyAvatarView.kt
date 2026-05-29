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
import kotlin.math.hypot

class LowPolyAvatarView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    init {
        setBackgroundColor(Color.TRANSPARENT)
        setLayerType(LAYER_TYPE_HARDWARE, null)
    }

    private val fillPaint = Paint().apply {
        style = Paint.Style.FILL
        isAntiAlias = true
    }

    private val strokePaint = Paint().apply {
        style = Paint.Style.STROKE
        strokeWidth = 3f
        color = Color.argb(180, 0, 220, 255)
        isAntiAlias = true
    }

    private val jointPaint = Paint().apply {
        style = Paint.Style.FILL
        color = Color.parseColor("#FFD54F")
        isAntiAlias = true
    }

    private var renderMode: RenderMode = RenderMode.SKELETON
    private var landmarks: List<NormalizedLandmark>? = null
    // 保留 mesh 抽象，未来切换成 3D 骨骼或复杂网格时可直接替换数据源。
    private var mesh: LowPolyMesh = LowPolyMesh.DEFAULT
    private var contentLeft = 0f
    private var contentTop = 0f
    private var contentWidth = 0f
    private var contentHeight = 0f
    private var inputRotationDeg = 0
    private var mirrorHorizontally = false
    private var onFrameDrawn: (() -> Unit)? = null

    fun setContentBounds(left: Float, top: Float, right: Float, bottom: Float) {
        val newWidth = (right - left).coerceAtLeast(0f)
        val newHeight = (bottom - top).coerceAtLeast(0f)
        if (abs(contentLeft - left) < 0.5f && abs(contentTop - top) < 0.5f &&
            abs(contentWidth - newWidth) < 0.5f && abs(contentHeight - newHeight) < 0.5f
        ) {
            return
        }
        contentLeft = left
        contentTop = top
        contentWidth = newWidth
        contentHeight = newHeight
        postInvalidateOnAnimation()
    }

    fun setInputRotationDegrees(deg: Int) {
        val normalized = ((deg % 360) + 360) % 360
        if (inputRotationDeg == normalized) return
        inputRotationDeg = normalized
        postInvalidateOnAnimation()
    }

    fun setMirrorHorizontally(mirror: Boolean) {
        if (mirrorHorizontally == mirror) return
        mirrorHorizontally = mirror
        postInvalidateOnAnimation()
    }

    fun updateLandmarks(landmarks: List<NormalizedLandmark>?) {
        this.landmarks = landmarks
        postInvalidateOnAnimation()
    }

    fun setMesh(newMesh: LowPolyMesh?) {
        val applied = newMesh ?: LowPolyMesh.DEFAULT
        if (mesh == applied) return
        mesh = applied
        postInvalidateOnAnimation()
        if (renderMode == RenderMode.MESH && mesh.polygons.isEmpty()) {
            renderMode = RenderMode.SKELETON
        }
    }

    fun setRenderMode(mode: RenderMode) {
        val resolved = if (mode == RenderMode.MESH && mesh.polygons.isEmpty()) {
            RenderMode.SKELETON
        } else {
            mode
        }
        if (renderMode == resolved) return
        renderMode = resolved
        postInvalidateOnAnimation()
    }

    fun clear() {
        landmarks = null
        postInvalidateOnAnimation()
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
            drawSkeleton(canvas, points)
        }
        PerfTracer.tick("t_draw_avatar", (System.nanoTime() - startNs) / 1_000_000.0)
        onFrameDrawn?.invoke()
    }

    private fun drawBody(canvas: Canvas, points: List<NormalizedLandmark>) {
        val path = android.graphics.Path()
        var colorIndex = 0
        val palette = mesh.palette.ifEmpty { LowPolyMesh.DEFAULT.palette }
        if (palette.isEmpty()) return
        for (polygon in mesh.polygons) {
            path.reset()
            var hasAllPoints = true
            for ((i, landmarkIndex) in polygon.withIndex()) {
                val lm = points.getOrNull(landmarkIndex)
                if (lm == null) {
                    hasAllPoints = false
                    break
                }
                val (tx, ty) = transformPoint(lm.x(), lm.y())
                val x = contentLeft + tx * contentWidth
                val y = contentTop + ty * contentHeight
                if (i == 0) {
                    path.moveTo(x, y)
                } else {
                    path.lineTo(x, y)
                }
            }
            if (!hasAllPoints) continue
            path.close()
            fillPaint.color = palette[colorIndex % palette.size]
            canvas.drawPath(path, fillPaint)
            canvas.drawPath(path, strokePaint)
            colorIndex++
        }
    }

    private fun drawHead(canvas: Canvas, points: List<NormalizedLandmark>) {
        val nose = points.getOrNull(0) ?: return
        val leftEar = points.getOrNull(7) ?: return
        val rightEar = points.getOrNull(8) ?: return

        val leftPoint = transformPoint(leftEar.x(), leftEar.y())
        val rightPoint = transformPoint(rightEar.x(), rightEar.y())
        val dx = (leftPoint.first - rightPoint.first) * contentWidth
        val dy = (leftPoint.second - rightPoint.second) * contentHeight
        val radius = (hypot(dx.toDouble(), dy.toDouble()).toFloat() * 0.4f).coerceAtLeast(2f)

        val centerX = (leftPoint.first + rightPoint.first) / 2f
        val centerY = (leftPoint.second + rightPoint.second) / 2f - (radius / contentHeight) * 0.15f
        val cx = contentLeft + centerX * contentWidth
        val cy = contentTop + centerY * contentHeight

        canvas.drawCircle(cx, cy, radius, jointPaint)
        canvas.drawCircle(cx, cy, radius, strokePaint)

        val nosePoint = transformPoint(nose.x(), nose.y())
        val noseX = contentLeft + nosePoint.first * contentWidth
        val noseY = contentTop + nosePoint.second * contentHeight
        canvas.drawCircle(noseX, noseY, radius * 0.12f, strokePaint)
    }

    private fun drawSkeleton(canvas: Canvas, points: List<NormalizedLandmark>) {
        for ((start, end) in SKELETON_CONNECTIONS) {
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
                    strokePaint
                )
            }
        }

        for (lm in points) {
            val (rx, ry) = transformPoint(lm.x(), lm.y())
            canvas.drawCircle(
                contentLeft + rx * contentWidth,
                contentTop + ry * contentHeight,
                JOINT_RADIUS,
                jointPaint
            )
        }
    }

    private fun transformPoint(x: Float, y: Float): Pair<Float, Float> {
        val rotated = when (inputRotationDeg % 360) {
            90 -> Pair(1f - y, x)
            180 -> Pair(1f - x, 1f - y)
            270 -> Pair(y, 1f - x)
            else -> Pair(x, y)
        }
        val mirroredX = if (mirrorHorizontally) 1f - rotated.first else rotated.first
        return mirroredX to rotated.second
    }

    enum class RenderMode {
        MESH,
        SKELETON
    }

    companion object {
        private const val JOINT_RADIUS = 8f
        private val SKELETON_CONNECTIONS = arrayOf(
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
}
