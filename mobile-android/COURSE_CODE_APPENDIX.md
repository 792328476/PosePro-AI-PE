# 📚 课程训练功能 - 完整代码附录

> 本文档包含所有需要创建/修改的完整代码
> 配合 COURSE_DEVELOPMENT_PLAN.md 使用

---

## 附录A: CourseManager.kt + 数据模型

**文件路径**: `app/src/main/java/com/example/poseonnxdemo/ui/course/CourseManager.kt`

```kotlin
package com.example.poseonnxdemo.ui.course

import android.content.Context
import org.json.JSONObject

/**
 * 课程管理器 - 负责加载和管理课程数据
 */
class CourseManager(
    private val context: Context,
    private val coursePackagePath: String
) {

    private lateinit var courseManifest: CourseManifest
    private lateinit var courseConfig: CourseConfig
    private var currentProgress = CourseProgress()

    init {
        loadCourseData()
    }

    private fun loadCourseData() {
        // 加载 course_manifest.json
        val manifestJson = context.assets.open("$coursePackagePath/course_manifest.json")
            .bufferedReader().use { it.readText() }
        courseManifest = parseCourseManifest(manifestJson)

        // 加载 course_config.json
        val configJson = context.assets.open("$coursePackagePath/course_config.json")
            .bufferedReader().use { it.readText() }
        courseConfig = parseCourseConfig(configJson)
    }

    fun getCurrentAction(index: Int): CourseActionData {
        val manifest = courseManifest.actions[index]
        val requirement = courseConfig.requirements[index]
        return CourseActionData(
            index = manifest.index,
            name = manifest.name,
            coachVideoFile = if (manifest.hasCoachVideo) {
                "$coursePackagePath/${manifest.coachVideoFile}"
            } else null,
            hasCoachVideo = manifest.hasCoachVideo,
            jsonFile = "$coursePackagePath/${manifest.jsonFile}",
            requirement = requirement
        )
    }

    fun getRequirement(index: Int): CourseRequirement {
        return courseConfig.requirements[index]
    }

    fun getTotalActions(): Int = courseManifest.totalActions

    private fun parseCourseManifest(json: String): CourseManifest {
        val root = JSONObject(json)
        val actions = mutableListOf<CourseActionManifest>()
        val actionsArray = root.getJSONArray("actions")

        for (i in 0 until actionsArray.length()) {
            val obj = actionsArray.getJSONObject(i)
            actions.add(CourseActionManifest(
                index = obj.getInt("index"),
                id = obj.getString("id"),
                name = obj.getString("name"),
                coachVideoFile = obj.optString("coach_video_file", null),
                hasCoachVideo = obj.optBoolean("has_coach_video", false),
                jsonFile = obj.getString("json_file")
            ))
        }

        return CourseManifest(
            courseId = root.getString("course_id"),
            courseName = root.getString("course_name"),
            totalActions = root.getInt("total_actions"),
            actions = actions
        )
    }

    private fun parseCourseConfig(json: String): CourseConfig {
        val root = JSONObject(json)
        val requirements = mutableListOf<CourseRequirement>()
        val reqArray = root.getJSONArray("requirements")

        for (i in 0 until reqArray.length()) {
            val obj = reqArray.getJSONObject(i)

            val modeStr = obj.getString("completion_mode").uppercase()
            val completionMode = when (modeStr) {
                "COUNT" -> CompletionMode.COUNT
                "TIME" -> CompletionMode.TIME
                "HYBRID" -> CompletionMode.HYBRID
                else -> CompletionMode.HYBRID
            }

            requirements.add(CourseRequirement(
                actionIndex = obj.getInt("action_index"),
                actionName = obj.getString("action_name"),
                targetCount = if (obj.has("target_count") && !obj.isNull("target_count"))
                    obj.getInt("target_count") else null,
                durationSeconds = if (obj.has("duration_seconds") && !obj.isNull("duration_seconds"))
                    obj.getInt("duration_seconds") else null,
                completionMode = completionMode,
                restSeconds = obj.getInt("rest_seconds")
            ))
        }

        return CourseConfig(
            courseId = root.getString("course_id"),
            courseName = root.getString("course_name"),
            totalActions = root.getInt("total_actions"),
            requirements = requirements
        )
    }
}

// ==================== 数据类 ====================

/**
 * 课程清单（从 course_manifest.json 加载）
 */
data class CourseManifest(
    val courseId: String,
    val courseName: String,
    val totalActions: Int,
    val actions: List<CourseActionManifest>
)

/**
 * 单个动作清单
 */
data class CourseActionManifest(
    val index: Int,
    val id: String,
    val name: String,
    val coachVideoFile: String?,
    val hasCoachVideo: Boolean,
    val jsonFile: String
)

/**
 * 课程配置（从 course_config.json 加载）
 */
data class CourseConfig(
    val courseId: String,
    val courseName: String,
    val totalActions: Int,
    val requirements: List<CourseRequirement>
)

/**
 * 单个动作的训练要求
 */
data class CourseRequirement(
    val actionIndex: Int,
    val actionName: String,
    val targetCount: Int?,         // null 表示不计次数
    val durationSeconds: Int?,     // null 表示不计时长
    val completionMode: CompletionMode,
    val restSeconds: Int           // 动作间休息时间
)

/**
 * 动作数据（供Activity使用）
 */
data class CourseActionData(
    val index: Int,
    val name: String,
    val coachVideoFile: String?,   // 完整路径
    val hasCoachVideo: Boolean,
    val jsonFile: String,          // 完整路径
    val requirement: CourseRequirement
)

/**
 * 完成模式
 */
enum class CompletionMode {
    COUNT,      // 仅计数
    TIME,       // 仅计时
    HYBRID      // 混合（达到其一即可）
}

/**
 * 课程进度
 */
data class CourseProgress(
    val completedActions: MutableSet<Int> = mutableSetOf(),
    val actionScores: MutableMap<Int, Int> = mutableMapOf()
)
```

---

## 附录B: AngleBasedCounter.kt

**文件路径**: `app/src/main/java/com/example/poseonnxdemo/ui/course/AngleBasedCounter.kt`

```kotlin
package com.example.poseonnxdemo.ui.course

import com.example.poseonnxdemo.data.AppRepository
import com.google.mediapipe.tasks.components.containers.NormalizedLandmark
import kotlin.math.*

/**
 * 纯角度计数器 - 不使用LSTM，仅基于角度阈值
 */
class AngleBasedCounter {

    private var actionName: String = ""
    private var maxAngle: Double = 160.0
    private var minAngle: Double = 60.0
    private var jointPoints: List<String> = emptyList()

    private var state = CountState.IDLE
    private var count = 0
    private var lastAngle = 0.0
    private var angleHistory = mutableListOf<Double>()

    private val TOLERANCE = 10.0  // 角度容差

    enum class CountState {
        IDLE,           // 初始状态
        AT_MAX,         // 达到最大角度
        AT_MIN,         // 达到最小角度
        TRANSITIONING   // 过渡中
    }

    /**
     * 配置计数器
     */
    fun configure(actionName: String, requirement: CourseRequirement) {
        this.actionName = actionName

        // 从 angle_settings.json 获取配置
        val angleSetting = AppRepository.angles[actionName]
        if (angleSetting != null) {
            maxAngle = angleSetting.maxAngle
            minAngle = angleSetting.minAngle
            jointPoints = angleSetting.jointPoints
        }

        reset()
    }

    /**
     * 处理一帧数据
     */
    fun processFrame(landmarks: List<NormalizedLandmark>): CountResult {
        if (jointPoints.isEmpty() || landmarks.isEmpty()) {
            return CountResult(
                isNewCount = false,
                currentCount = count,
                score = 0.0,
                hint = "等待检测..."
            )
        }

        // 计算关节角度
        val angle = calculateAngle(landmarks)
        lastAngle = angle
        angleHistory.add(angle)
        if (angleHistory.size > 30) angleHistory.removeAt(0)

        // 状态机
        var isNewCount = false
        when (state) {
            CountState.IDLE, CountState.TRANSITIONING -> {
                if (angle >= maxAngle - TOLERANCE) {
                    state = CountState.AT_MAX
                } else if (angle <= minAngle + TOLERANCE) {
                    state = CountState.AT_MIN
                }
            }

            CountState.AT_MAX -> {
                if (angle <= minAngle + TOLERANCE) {
                    state = CountState.AT_MIN
                    count++
                    isNewCount = true
                } else if (angle < maxAngle - TOLERANCE * 2) {
                    state = CountState.TRANSITIONING
                }
            }

            CountState.AT_MIN -> {
                if (angle >= maxAngle - TOLERANCE) {
                    state = CountState.AT_MAX
                    // 某些动作从MIN开始计数
                    if (count == 0) {
                        count++
                        isNewCount = true
                    }
                } else if (angle > minAngle + TOLERANCE * 2) {
                    state = CountState.TRANSITIONING
                }
            }
        }

        // 评估标准性
        val score = evaluateScore(angle)
        val hint = generateHint(angle)

        return CountResult(
            isNewCount = isNewCount,
            currentCount = count,
            score = score,
            hint = hint
        )
    }

    /**
     * 计算角度
     */
    private fun calculateAngle(landmarks: List<NormalizedLandmark>): Double {
        if (jointPoints.size == 2) {
            // 两点距离计算（如高抬腿：左右脚踝距离）
            val point1 = getLandmark(landmarks, jointPoints[0])
            val point2 = getLandmark(landmarks, jointPoints[1])
            return if (point1 != null && point2 != null) {
                val dx = point1.x() - point2.x()
                val dy = point1.y() - point2.y()
                sqrt(dx * dx + dy * dy).toDouble() * 100
            } else {
                0.0
            }
        } else if (jointPoints.size == 3) {
            // 三点角度计算
            val point1 = getLandmark(landmarks, jointPoints[0])
            val vertex = getLandmark(landmarks, jointPoints[1])
            val point2 = getLandmark(landmarks, jointPoints[2])

            return if (point1 != null && vertex != null && point2 != null) {
                calculateThreePointAngle(point1, vertex, point2)
            } else {
                0.0
            }
        }
        return 0.0
    }

    /**
     * 三点角度计算
     */
    private fun calculateThreePointAngle(
        point1: NormalizedLandmark,
        vertex: NormalizedLandmark,
        point2: NormalizedLandmark
    ): Double {
        val v1x = point1.x() - vertex.x()
        val v1y = point1.y() - vertex.y()
        val v2x = point2.x() - vertex.x()
        val v2y = point2.y() - vertex.y()

        val angle = atan2(v2y.toDouble(), v2x.toDouble()) -
                    atan2(v1y.toDouble(), v1x.toDouble())
        return abs(angle * 180 / PI)
    }

    /**
     * 获取关键点
     */
    private fun getLandmark(landmarks: List<NormalizedLandmark>, name: String): NormalizedLandmark? {
        val index = LANDMARK_MAP[name] ?: return null
        return if (index < landmarks.size) landmarks[index] else null
    }

    /**
     * 评估动作得分
     */
    private fun evaluateScore(currentAngle: Double): Double {
        // 计算角度偏差
        val targetRange = (maxAngle - minAngle) / 2 + minAngle
        val deviation = abs(currentAngle - targetRange)
        val maxDeviation = max(abs(maxAngle - targetRange), abs(minAngle - targetRange))

        val angleScore = ((maxDeviation - deviation) / maxDeviation * 100).coerceIn(0.0, 100.0)

        // 计算稳定性（角度历史波动）
        val stability = if (angleHistory.size > 10) {
            val mean = angleHistory.average()
            val variance = angleHistory.map { (it - mean).pow(2) }.average()
            ((100 - sqrt(variance))).coerceIn(0.0, 100.0)
        } else {
            50.0
        }

        return angleScore * 0.7 + stability * 0.3
    }

    /**
     * 生成提示
     */
    private fun generateHint(currentAngle: Double): String {
        return when {
            currentAngle > maxAngle + 15 -> "⚠ 角度过大，请收回一些"
            currentAngle < minAngle - 15 -> "⚠ 角度过小，请展开一些"
            abs(currentAngle - maxAngle) < 15 -> "✓ 展开标准，保持！"
            abs(currentAngle - minAngle) < 15 -> "✓ 收缩标准，保持！"
            state == CountState.TRANSITIONING -> "继续保持节奏"
            else -> "准备中..."
        }
    }

    /**
     * 重置计数器
     */
    fun reset() {
        state = CountState.IDLE
        count = 0
        angleHistory.clear()
    }

    fun getCurrentCount() = count

    companion object {
        // MediaPipe 关键点索引映射
        val LANDMARK_MAP = mapOf(
            "NOSE" to 0,
            "LEFT_EYE_INNER" to 1,
            "LEFT_EYE" to 2,
            "LEFT_EYE_OUTER" to 3,
            "RIGHT_EYE_INNER" to 4,
            "RIGHT_EYE" to 5,
            "RIGHT_EYE_OUTER" to 6,
            "LEFT_EAR" to 7,
            "RIGHT_EAR" to 8,
            "MOUTH_LEFT" to 9,
            "MOUTH_RIGHT" to 10,
            "LEFT_SHOULDER" to 11,
            "RIGHT_SHOULDER" to 12,
            "LEFT_ELBOW" to 13,
            "RIGHT_ELBOW" to 14,
            "LEFT_WRIST" to 15,
            "RIGHT_WRIST" to 16,
            "LEFT_PINKY" to 17,
            "RIGHT_PINKY" to 18,
            "LEFT_INDEX" to 19,
            "RIGHT_INDEX" to 20,
            "LEFT_THUMB" to 21,
            "RIGHT_THUMB" to 22,
            "LEFT_HIP" to 23,
            "RIGHT_HIP" to 24,
            "LEFT_KNEE" to 25,
            "RIGHT_KNEE" to 26,
            "LEFT_ANKLE" to 27,
            "RIGHT_ANKLE" to 28,
            "LEFT_HEEL" to 29,
            "RIGHT_HEEL" to 30,
            "LEFT_FOOT_INDEX" to 31,
            "RIGHT_FOOT_INDEX" to 32
        )
    }
}

/**
 * 计数结果
 */
data class CountResult(
    val isNewCount: Boolean,       // 是否新增计数
    val currentCount: Int,         // 当前总计数
    val score: Double,             // 姿态得分 0-100
    val hint: String               // 提示信息
)
```

---

## 附录C: EnergyProgressBar.kt

**文件路径**: `app/src/main/java/com/example/poseonnxdemo/ui/course/EnergyProgressBar.kt`

```kotlin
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
```

---

## 附录D: CourseTrainingActivity.kt（第1部分 - 基础）

**文件路径**: `app/src/main/java/com/example/poseonnxdemo/ui/course/CourseTrainingActivity.kt`

由于代码较长，分为3部分展示。

### 第1部分：导入和初始化

```kotlin
package com.example.poseonnxdemo.ui.course

import android.Manifest
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.View
import android.widget.ImageButton
import android.widget.TextView
import android.widget.Toast
import androidx.annotation.OptIn
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.*
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import com.example.poseonnxdemo.R
import com.example.poseonnxdemo.data.MobilePackageManager
import com.example.poseonnxdemo.pose.LivePoseLandmarker
import com.example.poseonnxdemo.pose.PoseOverlayView
import com.google.android.exoplayer2.ExoPlayer
import com.google.android.exoplayer2.MediaItem
import com.google.android.exoplayer2.Player
import com.google.android.exoplayer2.ui.PlayerView
import com.google.mediapipe.tasks.components.containers.NormalizedLandmark
import com.google.mediapipe.tasks.vision.core.RunningMode
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

class CourseTrainingActivity : AppCompatActivity() {

    // UI组件
    private lateinit var coachVideoPlayer: PlayerView
    private lateinit var cameraPreview: PreviewView
    private lateinit var poseOverlay: PoseOverlayView
    private lateinit var energyProgressBar: EnergyProgressBar
    private lateinit var tvCount: TextView
    private lateinit var tvScore: TextView
    private lateinit var tvHint: TextView
    private lateinit var tvActionTitle: TextView
    private lateinit var tvCompletedActions: TextView
    private lateinit var tvCurrentAction: TextView
    private lateinit var tvRemainingActions: TextView
    private lateinit var restOverlay: View
    private lateinit var tvRestCountdown: TextView
    private lateinit var tvNextAction: TextView

    // 视频播放器
    private var exoPlayer: ExoPlayer? = null

    // 姿态检测
    private var livePoseLandmarker: LivePoseLandmarker? = null
    private var cameraProvider: ProcessCameraProvider? = null
    private lateinit var cameraExecutor: ExecutorService

    // 课程数据
    private lateinit var courseManager: CourseManager
    private lateinit var angleCounter: AngleBasedCounter
    private var currentActionIndex = 0
    private var currentCount = 0
    private var targetCount = 20
    private var targetDuration = 0
    private var startTime = 0L

    // 状态
    private var isTraining = false
    private var isPaused = false

    private val mainHandler = Handler(Looper.getMainLooper())

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_course_training)

        initViews()
        initCourse()
        checkCameraPermission()
    }

    private fun initViews() {
        coachVideoPlayer = findViewById(R.id.coachVideoPlayer)
        cameraPreview = findViewById(R.id.cameraPreview)
        poseOverlay = findViewById(R.id.poseOverlay)
        energyProgressBar = findViewById(R.id.energyProgressBar)
        tvCount = findViewById(R.id.tvCount)
        tvScore = findViewById(R.id.tvScore)
        tvHint = findViewById(R.id.tvHint)
        tvActionTitle = findViewById(R.id.tvActionTitle)
        tvCompletedActions = findViewById(R.id.tvCompletedActions)
        tvCurrentAction = findViewById(R.id.tvCurrentAction)
        tvRemainingActions = findViewById(R.id.tvRemainingActions)
        restOverlay = findViewById(R.id.restOverlay)
        tvRestCountdown = findViewById(R.id.tvRestCountdown)
        tvNextAction = findViewById(R.id.tvNextAction)

        findViewById<ImageButton>(R.id.btnBack).setOnClickListener {
            finish()
        }

        findViewById<ImageButton>(R.id.btnPause).setOnClickListener {
            togglePause()
        }

        cameraExecutor = Executors.newSingleThreadExecutor()
    }

    private fun initCourse() {
        val actionIndex = intent.getIntExtra(EXTRA_ACTION_INDEX, 0)

        // 加载课程配置
        courseManager = CourseManager(
            context = this,
            coursePackagePath = "courses/course_20251019051456_0_combined"
        )

        currentActionIndex = actionIndex

        // 初始化角度计数器
        angleCounter = AngleBasedCounter()
    }

    private fun checkCameraPermission() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA)
            == PackageManager.PERMISSION_GRANTED) {
            initPoseDetection()
            startCamera()
            startTraining()
        } else {
            // 请求权限
            requestPermissions(arrayOf(Manifest.permission.CAMERA), 100)
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 100 && grantResults.isNotEmpty()
            && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            initPoseDetection()
            startCamera()
            startTraining()
        } else {
            Toast.makeText(this, "需要摄像头权限", Toast.LENGTH_SHORT).show()
            finish()
        }
    }
```

### 第2部分：核心训练逻辑

```kotlin
    // 接上面的代码...

    private fun initPoseDetection() {
        try {
            livePoseLandmarker = LivePoseLandmarker(
                context = this,
                runningMode = RunningMode.LIVE_STREAM,
                resultListener = { result ->
                    mainHandler.post {
                        onPoseResult(result)
                    }
                }
            )
        } catch (e: Exception) {
            Toast.makeText(this, "姿态检测初始化失败: ${e.message}", Toast.LENGTH_SHORT).show()
        }
    }

    private fun startCamera() {
        val providerFuture = ProcessCameraProvider.getInstance(this)
        providerFuture.addListener({
            cameraProvider = providerFuture.get()
            bindCamera()
        }, ContextCompat.getMainExecutor(this))
    }

    @OptIn(ExperimentalGetImage::class)
    private fun bindCamera() {
        val provider = cameraProvider ?: return
        provider.unbindAll()

        val preview = Preview.Builder().build().also {
            it.setSurfaceProvider(cameraPreview.surfaceProvider)
        }

        val imageAnalysis = ImageAnalysis.Builder()
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
            .build()

        imageAnalysis.setAnalyzer(cameraExecutor) { imageProxy ->
            processFrame(imageProxy)
        }

        provider.bindToLifecycle(
            this,
            CameraSelector.DEFAULT_FRONT_CAMERA,
            preview,
            imageAnalysis
        )
    }

    private fun startTraining() {
        isTraining = true
        val action = courseManager.getCurrentAction(currentActionIndex)

        // 更新UI
        tvActionTitle.text = "${action.name} (${currentActionIndex + 1}/8)"

        // 播放教练视频
        if (action.hasCoachVideo && action.coachVideoFile != null) {
            playCoachVideo(action.coachVideoFile)
        } else {
            showNoVideoPlaceholder()
        }

        // 配置计数器
        currentCount = 0
        targetCount = action.requirement.targetCount ?: 20
        targetDuration = action.requirement.durationSeconds ?: 20
        startTime = System.currentTimeMillis()

        angleCounter.configure(action.name, action.requirement)

        updateProgressUI()
        tvCount.text = "计数: 0 / $targetCount"
        tvScore.text = "评分: -- 分"
        tvHint.text = "准备开始..."
    }

    private fun playCoachVideo(videoFile: String) {
        exoPlayer?.release()

        exoPlayer = ExoPlayer.Builder(this).build().also { player ->
            coachVideoPlayer.player = player

            // 从assets加载视频
            val uri = Uri.parse("asset:///$videoFile")
            val mediaItem = MediaItem.fromUri(uri)

            player.setMediaItem(mediaItem)
            player.repeatMode = Player.REPEAT_MODE_ALL
            player.prepare()
            player.play()
        }

        coachVideoPlayer.visibility = View.VISIBLE
        findViewById<TextView>(R.id.tvCoachLabel).text = "教练示范"
    }

    private fun showNoVideoPlaceholder() {
        coachVideoPlayer.visibility = View.GONE
        findViewById<TextView>(R.id.tvCoachLabel).text = "该动作暂无教练视频"
    }

    @OptIn(ExperimentalGetImage::class)
    private fun processFrame(imageProxy: ImageProxy) {
        if (!isTraining || isPaused) {
            imageProxy.close()
            return
        }

        val mediaImage = imageProxy.image
        if (mediaImage == null) {
            imageProxy.close()
            return
        }

        // MediaPipe 姿态检测
        livePoseLandmarker?.detectAsync(
            image = mediaImage,
            imageInfo = imageProxy.imageInfo,
            onComplete = { imageProxy.close() }
        )
    }

    private fun onPoseResult(result: LivePoseLandmarker.PoseResult) {
        if (result.landmarks.isEmpty()) return

        val landmarks = result.landmarks[0]

        // 1. 绘制骨骼
        poseOverlay.updatePose(
            landmarks = landmarks,
            imageWidth = result.imageWidth,
            imageHeight = result.imageHeight,
            isMirrored = true
        )

        // 2. 角度计数
        val countResult = angleCounter.processFrame(landmarks)

        if (countResult.isNewCount) {
            currentCount++
            updateCountUI()

            // 更新进度条
            energyProgressBar.setProgress(currentCount, targetCount)
        }

        // 3. 更新评分和提示
        tvScore.text = "评分: ${countResult.score.toInt()} 分"
        tvHint.text = countResult.hint

        // 4. 检查完成条件
        checkCompletion()
    }

    private fun checkCompletion() {
        val requirement = courseManager.getRequirement(currentActionIndex)
        val elapsed = (System.currentTimeMillis() - startTime) / 1000

        val isCompleted = when (requirement.completionMode) {
            CompletionMode.COUNT -> {
                targetCount > 0 && currentCount >= targetCount
            }
            CompletionMode.TIME -> {
                targetDuration > 0 && elapsed >= targetDuration
            }
            CompletionMode.HYBRID -> {
                (targetCount > 0 && currentCount >= targetCount) ||
                (targetDuration > 0 && elapsed >= targetDuration)
            }
        }

        if (isCompleted) {
            onActionCompleted()
        }
    }

    private fun onActionCompleted() {
        isTraining = false
        exoPlayer?.pause()

        if (currentActionIndex < courseManager.getTotalActions() - 1) {
            // 显示休息倒计时
            val nextAction = courseManager.getCurrentAction(currentActionIndex + 1)
            val restSeconds = courseManager.getRequirement(currentActionIndex).restSeconds

            showRestCountdown(restSeconds, nextAction.name) {
                currentActionIndex++
                startTraining()
            }
        } else {
            // 课程完成
            showCompletionDialog()
        }
    }
```

### 第3部分：UI更新和生命周期

```kotlin
    // 接上面的代码...

    private fun showRestCountdown(seconds: Int, nextActionName: String, onComplete: () -> Unit) {
        restOverlay.visibility = View.VISIBLE
        tvNextAction.text = "下一个: $nextActionName"
        var remaining = seconds

        val runnable = object : Runnable {
            override fun run() {
                if (remaining > 0) {
                    tvRestCountdown.text = remaining.toString()
                    remaining--
                    mainHandler.postDelayed(this, 1000)
                } else {
                    restOverlay.visibility = View.GONE
                    onComplete()
                }
            }
        }
        mainHandler.post(runnable)
    }

    private fun showCompletionDialog() {
        AlertDialog.Builder(this)
            .setTitle("训练完成")
            .setMessage("恭喜完成所有8个动作！")
            .setPositiveButton("返回") { _, _ ->
                finish()
            }
            .setCancelable(false)
            .show()
    }

    private fun updateCountUI() {
        tvCount.text = "计数: $currentCount / $targetCount"
    }

    private fun updateProgressUI() {
        val totalActions = courseManager.getTotalActions()
        val overallProgress = currentActionIndex.toFloat() / totalActions
        energyProgressBar.setOverallProgress(overallProgress)

        // 已完成动作
        val completedText = buildString {
            append("已完成: ")
            for (i in 0 until currentActionIndex) {
                val action = courseManager.getCurrentAction(i)
                append("${action.name} ✅ ")
            }
            if (currentActionIndex == 0) append("--")
        }
        tvCompletedActions.text = completedText

        // 当前动作
        val currentAction = courseManager.getCurrentAction(currentActionIndex)
        tvCurrentAction.text = "当前: ${currentAction.name} 🔄"

        // 剩余动作
        val remaining = totalActions - currentActionIndex - 1
        tvRemainingActions.text = "剩余: $remaining 个动作"
    }

    private fun togglePause() {
        isPaused = !isPaused
        if (isPaused) {
            exoPlayer?.pause()
            findViewById<ImageButton>(R.id.btnPause).setImageResource(
                android.R.drawable.ic_media_play
            )
        } else {
            exoPlayer?.play()
            findViewById<ImageButton>(R.id.btnPause).setImageResource(
                android.R.drawable.ic_media_pause
            )
        }
    }

    override fun onPause() {
        super.onPause()
        exoPlayer?.pause()
    }

    override fun onResume() {
        super.onResume()
        if (isTraining && !isPaused) {
            exoPlayer?.play()
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        exoPlayer?.release()
        exoPlayer = null
        cameraProvider?.unbindAll()
        cameraExecutor.shutdown()
        livePoseLandmarker?.close()
    }

    companion object {
        const val EXTRA_ACTION_INDEX = "action_index"
    }
}
```

---

## 📝 使用说明

### 1. 创建新文件顺序

```bash
1. CourseManager.kt（包含所有数据类）
2. AngleBasedCounter.kt（包含CountResult数据类）
3. EnergyProgressBar.kt
4. 重写 activity_course_training.xml（使用主文档的XML）
5. 完全替换 CourseTrainingActivity.kt（使用上面3部分代码）
```

### 2. 编译前检查

- [ ] 所有文件的 package 声明正确
- [ ] ExoPlayer 依赖已添加到 build.gradle.kts
- [ ] LivePoseLandmarker 支持回调构造（可能需要修改）
- [ ] PoseOverlayView 有 updatePose() 方法

### 3. 可能需要的调整

#### LivePoseLandmarker 构造函数
```kotlin
// 如果现有的 LivePoseLandmarker 不支持回调，需要修改为：
class LivePoseLandmarker(
    context: Context,
    runningMode: RunningMode,
    resultListener: ((PoseResult) -> Unit)? = null
) {
    // ...
}
```

#### PoseOverlayView 方法
```kotlin
// 确保 PoseOverlayView 有这个方法：
fun updatePose(
    landmarks: List<NormalizedLandmark>,
    imageWidth: Int,
    imageHeight: Int,
    isMirrored: Boolean
) {
    // 绘制骨骼
}
```

---

## ✅ 验收清单

### 编译检查
- [ ] 无语法错误
- [ ] 无导入错误
- [ ] 所有资源ID存在

### 运行检查
- [ ] Activity启动不崩溃
- [ ] 教练视频播放正常
- [ ] 摄像头预览正常
- [ ] 骨骼叠加显示
- [ ] 计数功能工作
- [ ] 进度条动画流畅
- [ ] 粒子特效显示
- [ ] 休息倒计时正常
- [ ] 完成8个动作后弹出对话框

---

**完成状态**: 代码已全部提供 ✅
**下一步**: 交给CODEX逐个创建文件并测试
