@file:OptIn(androidx.camera.core.ExperimentalGetImage::class)
package com.example.poseonnxdemo.ui.course

import android.Manifest
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.media.MediaMetadataRetriever
import android.media.AudioAttributes
import android.speech.tts.TextToSpeech
import android.util.Log
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.ImageButton
import android.widget.Button
import android.widget.FrameLayout
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.CameraSelector
import androidx.camera.core.ExperimentalGetImage
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.video.FileOutputOptions
import androidx.camera.video.Quality
import androidx.camera.video.QualitySelector
import androidx.camera.video.Recorder
import androidx.camera.video.Recording
import androidx.camera.video.VideoCapture
import androidx.camera.video.VideoRecordEvent
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView
import com.example.poseonnxdemo.R
import com.example.poseonnxdemo.data.AppRepository
import com.example.poseonnxdemo.data.MobilePackageManager
import com.example.poseonnxdemo.data.TrainingActionResult
import com.example.poseonnxdemo.data.TrainingSessionUploadRequest
import com.example.poseonnxdemo.data.TrainingUploadClient
import com.example.poseonnxdemo.data.UserPreferences
import com.example.poseonnxdemo.pose.LivePoseLandmarker
import com.example.poseonnxdemo.pose.PoseOverlayView
import com.example.poseonnxdemo.utils.SoundEffectPlayer
import com.example.poseonnxdemo.utils.VoicePromptPlayer
import com.example.poseonnxdemo.util.SessionLogger
import com.google.mediapipe.framework.image.MediaImageBuilder
import java.io.File
import java.io.FileOutputStream
import java.util.Locale
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalGetImage::class)
class CourseTrainingActivityComplete : AppCompatActivity() {

    companion object {
        private const val TAG = "CourseTrainingActivityComplete"
        private const val PREPARING_DURATION = 1000L  // 1秒准备
        private const val COACH_FULLSCREEN_DURATION = 10000L  // 10秒教练演示
        private const val REQUEST_CODE_CAMERA = 1001
        private const val SEGMENT_ANALYSIS_SAMPLE_MS = 100L
        private const val STUDENT_CAPTURE_TEST_DURATION_MS = 30_000L
        private const val USE_STUDENT_CAPTURE_TEST_VIDEO = false
        private const val USE_TTS_ONLY_PROMPTS = true
        private const val STUDENT_CAPTURE_TEST_ASSET = "student_captures/clip_20s_25s.mp4"
        const val EXTRA_COURSE_ID = "EXTRA_COURSE_ID"
        const val EXTRA_ACTION_INDEX = "EXTRA_ACTION_INDEX"
        const val EXTRA_STUDENT_NAME = "EXTRA_STUDENT_NAME"
        const val EXTRA_STUDENT_CLASS = "EXTRA_STUDENT_CLASS"
        const val EXTRA_CASTING_MODE = "EXTRA_CASTING_MODE"
        const val EXTRA_SKIP_CALIBRATION = "EXTRA_SKIP_CALIBRATION"
    }

    // 训练阶段枚举
    enum class TrainingPhase {
        PREPARING,           // 准备阶段
        COACH_FULLSCREEN,    // 教练全屏演示
        FLOATING,           // 教练悬浮，用户全屏
        ACTIVE              // 正式训练
    }

    // 全屏教练视频（训练前演示）
    private lateinit var coachVideoPlayer: PlayerView
    private lateinit var studentVideoPlayer: PlayerView
    // 悬浮教练视频 - 已禁用（训练中不再显示）
    // private lateinit var floatingCoachPlayer: PlayerView
    // private lateinit var floatingCoachContainer: View
    private lateinit var cameraPreview: PreviewView
    private lateinit var poseOverlay: PoseOverlayView
    private lateinit var energyProgressBar: EnergyProgressBar
    private lateinit var tvCount: TextView
    // 评分显示 - 已禁用
    // private lateinit var tvScore: TextView
    private lateinit var tvPreparing: TextView
    private lateinit var tvAnalysisStatus: TextView
    private lateinit var tvActionTitle: TextView
    private lateinit var tvCompletedActions: TextView
    private lateinit var mainContainer: View
    private lateinit var trainingInfoPanel: View
    private lateinit var btnBack: ImageButton
    private lateinit var btnPause: ImageButton
    private lateinit var btnDebugCount: android.widget.Button
    private lateinit var levelCalibrationOverlay: View
    private lateinit var bodyCalibrationOverlay: View
    private lateinit var levelIndicator: LevelIndicatorView
    private lateinit var tvLevelStatus: TextView
    private lateinit var tvLevelAngles: TextView
    private lateinit var tvBodyCalibrationStatus: TextView
    private lateinit var btnLevelNext: Button
    private lateinit var btnSkipLevelCalibration: Button
    private lateinit var btnBodyCalibrationStart: Button
    private lateinit var btnSkipBodyCalibration: Button
    private var soundPlayer: SoundEffectPlayer? = null
    private var voicePromptPlayer: VoicePromptPlayer? = null
    private var textToSpeech: TextToSpeech? = null

    private var exoPlayer: ExoPlayer? = null
    private var studentVideoExoPlayer: ExoPlayer? = null
    private var cameraProvider: ProcessCameraProvider? = null
    private lateinit var cameraExecutor: ExecutorService
    private lateinit var analysisExecutor: ExecutorService
    private var landmarker: LivePoseLandmarker? = null
    private var mobilePackageManager: MobilePackageManager? = null
    private var videoCapture: VideoCapture<Recorder>? = null
    private var activeRecording: Recording? = null
    private var recordingFile: File? = null
    private var recordingStartMs = 0L
    private var halfAnalysisFuture: Future<SegmentAnalysisResult>? = null
    private var secondAnalysisFuture: Future<SegmentAnalysisResult>? = null
    private var halfSegmentQueued = false
    private var completedSegments = mutableListOf<SegmentAnalysisResult>()
    private var activeSegmentIndex = 0
    private var activeSegmentStartMs = 0L
    private var plannedTrainingDurationMs = 0L
    private val segmentEndMs = mutableMapOf<Int, Long>()
    private val segmentStartMs = mutableMapOf<Int, Long>()
    private var lastSetFeedback: SetFeedback? = null

    private lateinit var courseManager: CourseManager
    private val angleCounter = AngleBasedCounter()
    private lateinit var audioBindingManager: AudioBindingManager
    private val trainingUploadClient = TrainingUploadClient()
    private val sessionActionResults = mutableListOf<TrainingActionResult>()

    private var currentActionIndex = 0
    private var currentCount = 0
    private var targetCount = 0
    private var targetDuration = 0
    private var startTime = 0L
    private var sessionStartedAtMillis = 0L
    private var courseIdForUpload = ""
    private var studentName = ""
    private var studentClassName = ""
    private var castingMode = false

    private var isTraining = false
    private var isPaused = false
    private var calibrationCompleted = false
    private var bodyCalibrationReady = false
    private var sensorManager: SensorManager? = null
    private var levelSensor: Sensor? = null
    private var currentPhase = TrainingPhase.PREPARING
    private var hasStartedTrainingFlow = false  // 防止重复启动训练流程
    private var poseDetectedOnce = false  // 标记是否至少检测到一次姿态

    private val mainHandler = Handler(Looper.getMainLooper())
    private var restRunnable: Runnable? = null
    private var trainingTickRunnable: Runnable? = null
    private var analysisCompletionQueued = false
    private var currentSetAnalysisDone = false
    private var pendingTtsText: String? = null
    private var ttsReady = false
    private val levelSensorListener = object : SensorEventListener {
        override fun onSensorChanged(event: SensorEvent) {
            val pitch = Math.toDegrees(kotlin.math.atan2(event.values[1].toDouble(), event.values[2].toDouble())).toFloat()
            val roll = Math.toDegrees(kotlin.math.atan2(event.values[0].toDouble(), event.values[2].toDouble())).toFloat()
            val leveled = kotlin.math.abs(pitch) <= 8f && kotlin.math.abs(roll) <= 8f
            levelIndicator.update(pitch, roll, leveled)
            tvLevelAngles.text = String.format(Locale.CHINA, "Pitch %.1f°  Roll %.1f°", pitch, roll)
            tvLevelStatus.text = if (leveled) "手机已放平，可以继续" else "请调整手机，让气泡回到中心"
            btnLevelNext.isEnabled = leveled
        }

        override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // 强制竖屏设置，保持训练界面纵向布局
        requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        SessionLogger.append("TrainingActivity", "=== onCreate START ===")

        try {
            setContentView(R.layout.activity_course_training_improved)
            calibrationCompleted = intent.getBooleanExtra(EXTRA_SKIP_CALIBRATION, false)
            sessionStartedAtMillis = System.currentTimeMillis()
            studentName = intent.getStringExtra(EXTRA_STUDENT_NAME).orEmpty()
            studentClassName = intent.getStringExtra(EXTRA_STUDENT_CLASS).orEmpty()
            castingMode = intent.getBooleanExtra(EXTRA_CASTING_MODE, false)
            initViews()

            // 【重要】必须在 initCourse() 之前初始化音频播放器
            soundPlayer = SoundEffectPlayer(this)
            voicePromptPlayer = if (USE_TTS_ONLY_PROMPTS) null else VoicePromptPlayer(this)
            analysisExecutor = Executors.newFixedThreadPool(2)
            initializeAppRepository()

            initCourse()

            // 初始化TTS
            textToSpeech = TextToSpeech(this) { status ->
                if (status == TextToSpeech.SUCCESS) {
                    val languageResult = textToSpeech?.setLanguage(Locale.CHINA)
                    ttsReady = languageResult != TextToSpeech.LANG_MISSING_DATA &&
                        languageResult != TextToSpeech.LANG_NOT_SUPPORTED
                    textToSpeech?.setSpeechRate(1.0f)
                    textToSpeech?.setPitch(1.0f)
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
                        textToSpeech?.setAudioAttributes(
                            AudioAttributes.Builder()
                                .setUsage(AudioAttributes.USAGE_ASSISTANCE_ACCESSIBILITY)
                                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                                .build()
                        )
                    }
                    SessionLogger.append("TrainingActivity", "TTS ready=$ttsReady languageResult=$languageResult")
                    pendingTtsText?.let {
                        pendingTtsText = null
                        speak(it)
                    }
                } else {
                    ttsReady = false
                    SessionLogger.append("TrainingActivity", "TTS init failed status=$status")
                }
            }

            SessionLogger.append("TrainingActivity", "Initialization completed, checking camera permission")
            checkCameraPermission()
        } catch (e: Exception) {
            Log.e(TAG, "onCreate error", e)
            SessionLogger.append("TrainingActivity", "ERROR in onCreate: ${e.message}")
            Toast.makeText(this, "训练界面初始化失败: ${e.message}", Toast.LENGTH_LONG).show()
            finish()
        }
    }

    private fun initViews() {
        try {
            // 全屏教练演示视频
            coachVideoPlayer = findViewById(R.id.coachVideoPlayer)
            studentVideoPlayer = findViewById(R.id.studentVideoPlayer)
            // 悬浮视频 - 已禁用
            // floatingCoachPlayer = findViewById(R.id.floatingCoachPlayer)
            // floatingCoachContainer = findViewById(R.id.floatingCoachContainer)
            cameraPreview = findViewById(R.id.cameraPreview)
            poseOverlay = findViewById(R.id.poseOverlay)
            energyProgressBar = findViewById(R.id.energyProgressBar)
            tvCount = findViewById(R.id.tvCount)
            // 评分显示 - 已禁用
            // tvScore = findViewById(R.id.tvScore)
            tvPreparing = findViewById(R.id.tvPreparing)
            tvAnalysisStatus = findViewById(R.id.tvAnalysisStatus)
            tvAnalysisStatus.setTextSize(TypedValue.COMPLEX_UNIT_DIP, 12f)
            tvActionTitle = findViewById(R.id.tvActionTitle)
            tvCompletedActions = findViewById(R.id.tvCompletedActions)
            mainContainer = findViewById(R.id.mainContainer)
            trainingInfoPanel = findViewById(R.id.trainingInfoPanel)
            btnBack = findViewById(R.id.btnBack)
            btnPause = findViewById(R.id.btnPause)
            btnDebugCount = findViewById(R.id.btnDebugCount)
            levelCalibrationOverlay = findViewById(R.id.levelCalibrationOverlay)
            bodyCalibrationOverlay = findViewById(R.id.bodyCalibrationOverlay)
            levelIndicator = findViewById(R.id.levelIndicator)
            tvLevelStatus = findViewById(R.id.tvLevelStatus)
            tvLevelAngles = findViewById(R.id.tvLevelAngles)
            tvBodyCalibrationStatus = findViewById(R.id.tvBodyCalibrationStatus)
            btnLevelNext = findViewById(R.id.btnLevelNext)
            btnSkipLevelCalibration = findViewById(R.id.btnSkipLevelCalibration)
            btnBodyCalibrationStart = findViewById(R.id.btnBodyCalibrationStart)
            btnSkipBodyCalibration = findViewById(R.id.btnSkipBodyCalibration)
            levelCalibrationOverlay.elevation = 1000f
            bodyCalibrationOverlay.elevation = 1000f

            // 设置按钮点击事件
            btnBack.setOnClickListener { finish() }
            btnPause.setOnClickListener { togglePause() }
            btnDebugCount.setOnClickListener { simulateCount() }
            btnSkipLevelCalibration.setOnClickListener { showBodyCalibration() }
            btnLevelNext.setOnClickListener { showBodyCalibration() }
            btnSkipBodyCalibration.setOnClickListener { completeCalibrationAndStartTraining() }
            btnBodyCalibrationStart.setOnClickListener { completeCalibrationAndStartTraining() }

            // 根据调试模式显示/隐藏调试按钮
            btnDebugCount.visibility = if (UserPreferences.isDebugMode(this)) {
                View.VISIBLE
            } else {
                View.GONE
            }

            // 初始化视频播放器（用于全屏教练演示）
            exoPlayer = ExoPlayer.Builder(this).build()
            studentVideoExoPlayer = ExoPlayer.Builder(this).build()

            // 禁用PlayerView控制器
            coachVideoPlayer.useController = false
            coachVideoPlayer.keepScreenOn = true
            studentVideoPlayer.useController = false
            studentVideoPlayer.keepScreenOn = true
            studentVideoPlayer.player = studentVideoExoPlayer

            // 设置播放器监听
            exoPlayer?.addListener(object : androidx.media3.common.Player.Listener {
                override fun onPlaybackStateChanged(playbackState: Int) {
                    when (playbackState) {
                        androidx.media3.common.Player.STATE_READY -> {
                            SessionLogger.append("TrainingActivity", "Video ready to play")
                            if (UserPreferences.isDebugMode(this@CourseTrainingActivityComplete)) {
                                mainHandler.post {
                                    Toast.makeText(this@CourseTrainingActivityComplete, "✅【视频】准备就绪", Toast.LENGTH_SHORT).show()
                                }
                            }
                        }
                        androidx.media3.common.Player.STATE_ENDED -> {
                            SessionLogger.append("TrainingActivity", "Video ended")
                            if (UserPreferences.isDebugMode(this@CourseTrainingActivityComplete)) {
                                mainHandler.post {
                                    Toast.makeText(this@CourseTrainingActivityComplete, "🏁【视频】播放完成", Toast.LENGTH_SHORT).show()
                                }
                            }
                        }
                        androidx.media3.common.Player.STATE_BUFFERING -> {
                            SessionLogger.append("TrainingActivity", "Video buffering")
                            if (UserPreferences.isDebugMode(this@CourseTrainingActivityComplete)) {
                                mainHandler.post {
                                    Toast.makeText(this@CourseTrainingActivityComplete, "⏳【视频】缓冲中...", Toast.LENGTH_SHORT).show()
                                }
                            }
                        }
                    }
                }

                override fun onPlayerError(error: androidx.media3.common.PlaybackException) {
                    SessionLogger.append("TrainingActivity", "Video playback error: ${error.message}")
                    if (UserPreferences.isDebugMode(this@CourseTrainingActivityComplete)) {
                        mainHandler.post {
                            Toast.makeText(this@CourseTrainingActivityComplete, "❌【视频】播放错误: ${error.message}", Toast.LENGTH_LONG).show()
                        }
                    }
                }
            })

            SessionLogger.append("TrainingActivity", "Views and ExoPlayer initialized")
        } catch (e: Exception) {
            Log.e(TAG, "initViews error", e)
            throw e
        }
    }

    private fun initCourse() {
        val courseId = resolveCoursePackagePath()
        courseIdForUpload = courseId

        // 从 Intent 获取要训练的动作索引
        val actionIndex = intent.getIntExtra(EXTRA_ACTION_INDEX, 0)

        SessionLogger.append("TrainingActivity", "Initializing course: $courseId")
        SessionLogger.append("TrainingActivity", "Starting from action index: $actionIndex")

        try {
            courseManager = CourseManager(this, courseId)
            audioBindingManager = AudioBindingManager(voicePromptPlayer, this)
            currentActionIndex = actionIndex  // ✅ 使用传入的动作索引
            updateCurrentAction()
            SessionLogger.append("TrainingActivity", "Course initialized successfully")
        } catch (e: Exception) {
            Log.e(TAG, "Failed to initialize course", e)
            SessionLogger.append("TrainingActivity", "ERROR: ${e.message}")
            Toast.makeText(this, "课程初始化失败: ${e.message}", Toast.LENGTH_LONG).show()
            finish()
        }
    }

    private fun updateCurrentAction() {
        val totalActions = courseManager.getTotalActions()
        if (currentActionIndex >= totalActions) {
            // 训练完成
            finishTraining()
            return
        }

        val action = courseManager.getCurrentAction(currentActionIndex)
        val requirement = courseManager.getRequirement(currentActionIndex)

        targetCount = requirement.targetCount ?: 0
        targetDuration = if (shouldUseStudentCaptureTestVideo(action.name)) {
            (STUDENT_CAPTURE_TEST_DURATION_MS / 1_000L).toInt()
        } else {
            requirement.durationSeconds ?: 0
        }
        // 重置计数，每个新动作从0开始
        currentCount = 0

        // 配置角度计数器
        angleCounter.configure(action.name, requirement)

        tvActionTitle.text = formatActionTitle(action)

        tvCount.text = currentCount.toString()
        // 评分显示 - 已禁用
        // tvScore.text = "0分"
        tvCompletedActions.text = formatProgressText(action)

        // 【修复】立即清空进度条，不等到动作开始
        val progressTarget = targetCount.coerceAtLeast(1)
        energyProgressBar.setProgress(0, progressTarget)
        resetSegmentAnalysisState()

        Log.d(TAG, "Updated to action: ${action.name}, target: $targetCount")
    }

    private fun resolveCoursePackagePath(): String {
        var courseId = intent.getStringExtra(EXTRA_COURSE_ID) ?: "courses/course_20251019051456_0_combined"

        // 确保 courseId 包含 courses/ 前缀
        if (!courseId.startsWith("courses/") && courseId != "default_course") {
            courseId = "courses/$courseId"
        }

        if (courseId == "courses/course_20251019051456_0_combined" || courseId == "default_course") {
            courseId = "courses/course_20260514043524_1_plan"
        }
        return courseId
    }

    private fun startCalibrationFlow() {
        if (calibrationCompleted) {
            startTrainingFlow()
            return
        }
        mainContainer.visibility = View.GONE
        coachVideoPlayer.visibility = View.GONE
        studentVideoPlayer.visibility = View.GONE
        tvAnalysisStatus.visibility = View.GONE
        cameraPreview.visibility = View.GONE
        poseOverlay.visibility = View.GONE
        trainingInfoPanel.visibility = View.GONE
        bodyCalibrationOverlay.visibility = View.GONE
        levelCalibrationOverlay.visibility = View.VISIBLE
        levelCalibrationOverlay.bringToFront()
        btnDebugCount.visibility = View.GONE
        setupLevelSensor()
        SessionLogger.append("TrainingActivity", "Calibration flow started")
    }

    private fun setupLevelSensor() {
        sensorManager = getSystemService(SENSOR_SERVICE) as SensorManager
        levelSensor = sensorManager?.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
        if (levelSensor == null) {
            tvLevelStatus.text = "当前设备没有可用传感器，可以跳过"
            btnLevelNext.isEnabled = true
            levelIndicator.update(0f, 0f, true)
            return
        }
        sensorManager?.registerListener(levelSensorListener, levelSensor, SensorManager.SENSOR_DELAY_UI)
    }

    private fun stopLevelSensor() {
        sensorManager?.unregisterListener(levelSensorListener)
    }

    private fun showBodyCalibration() {
        stopLevelSensor()
        levelCalibrationOverlay.visibility = View.GONE
        studentVideoPlayer.visibility = View.GONE
        cameraPreview.visibility = View.VISIBLE
        poseOverlay.visibility = View.VISIBLE
        trainingInfoPanel.visibility = View.GONE
        bodyCalibrationOverlay.visibility = View.VISIBLE
        bodyCalibrationOverlay.bringToFront()
        btnDebugCount.visibility = View.GONE
        bodyCalibrationReady = false
        btnBodyCalibrationStart.isEnabled = false
        tvBodyCalibrationStatus.text = "请站入轮廓中，双手侧平举"
        ensureCameraPreviewForCalibration()
        mainHandler.postDelayed({
            if (bodyCalibrationOverlay.visibility == View.VISIBLE) {
                bodyCalibrationReady = true
                btnBodyCalibrationStart.isEnabled = true
                tvBodyCalibrationStatus.text = "校准姿势已就绪，可以开始训练"
            }
        }, 2500L)
    }

    private fun ensureCameraPreviewForCalibration() {
        val cameraProviderFuture = ProcessCameraProvider.getInstance(this)
        cameraProviderFuture.addListener({
            try {
                cameraProvider = cameraProviderFuture.get()
                val preview = Preview.Builder().build().also {
                    it.setSurfaceProvider(cameraPreview.surfaceProvider)
                }
                cameraProvider?.unbindAll()
                val selector = if (castingMode) {
                    CameraSelector.DEFAULT_BACK_CAMERA
                } else {
                    CameraSelector.DEFAULT_FRONT_CAMERA
                }
                cameraProvider?.bindToLifecycle(this, selector, preview)
                SessionLogger.append("TrainingActivity", "Calibration camera preview started")
            } catch (e: Exception) {
                SessionLogger.append("TrainingActivity", "Calibration camera preview failed: ${e.message}")
                btnBodyCalibrationStart.isEnabled = true
                tvBodyCalibrationStatus.text = "摄像头预览不可用，可以跳过或直接开始"
            }
        }, ContextCompat.getMainExecutor(this))
    }

    private fun completeCalibrationAndStartTraining() {
        stopLevelSensor()
        calibrationCompleted = true
        levelCalibrationOverlay.visibility = View.GONE
        bodyCalibrationOverlay.visibility = View.GONE
        studentVideoPlayer.visibility = View.GONE
        cameraPreview.visibility = View.VISIBLE
        poseOverlay.visibility = View.VISIBLE
        trainingInfoPanel.visibility = View.VISIBLE
        btnDebugCount.visibility = if (UserPreferences.isDebugMode(this)) View.VISIBLE else View.GONE
        cameraProvider?.unbindAll()
        SessionLogger.append("TrainingActivity", "Calibration completed")
        startTrainingFlow()
    }

    private fun startTrainingFlow() {
        // 检查Activity是否已销毁，避免在销毁后执行任务
        if (isDestroyed || isFinishing) {
            Log.w(TAG, "Activity is destroyed or finishing, skipping training flow")
            return
        }

        // 防止重复启动（仅在PREPARING阶段检查）
        if (currentPhase == TrainingPhase.PREPARING && hasStartedTrainingFlow) {
            Log.w(TAG, "Training flow already started, skipping duplicate call")
            SessionLogger.append("TrainingActivity", "Training flow already started, skipping duplicate")
            return
        }

        if (currentPhase == TrainingPhase.PREPARING) {
            hasStartedTrainingFlow = true
        }

        SessionLogger.append("TrainingActivity", ">>> Phase: $currentPhase")

        when (currentPhase) {
            TrainingPhase.PREPARING -> {
                startPreparingPhase()
            }
            TrainingPhase.COACH_FULLSCREEN -> {
                startCoachFullscreenPhase()
            }
            TrainingPhase.FLOATING -> {
                startFloatingPhase()
            }
            TrainingPhase.ACTIVE -> {
                startActivePhase()
            }
        }
    }

    private fun startPreparingPhase() {
        Log.d(TAG, "Starting PREPARING phase")

        // 隐藏主容器
        mainContainer.visibility = View.GONE

        val action = courseManager.getCurrentAction(currentActionIndex)
        tvPreparing.text = "准备开始${formatActionTitle(action)}"
        tvPreparing.visibility = View.VISIBLE
        btnBack.visibility = View.VISIBLE

        // 准备阶段不播放语音，让用户专注于准备
        // voicePromptPlayer?.playTrainingIntroduction()

        // 延迟后进入教练全屏阶段
        mainHandler.postDelayed({
            currentPhase = TrainingPhase.COACH_FULLSCREEN
            startTrainingFlow()
        }, PREPARING_DURATION)
    }

    private fun startCoachFullscreenPhase() {
        SessionLogger.append("TrainingActivity", "Starting COACH_FULLSCREEN phase")

        try {
            clearTrainingTick()
            restRunnable?.let { mainHandler.removeCallbacks(it) }
            restRunnable = null
            voicePromptPlayer?.stop()

            // 隐藏准备提示和主容器
            tvPreparing.visibility = View.GONE
            tvAnalysisStatus.visibility = View.GONE
            btnBack.visibility = View.VISIBLE
            mainContainer.visibility = View.GONE
            trainingInfoPanel.visibility = View.GONE
            studentVideoPlayer.visibility = View.GONE
            studentVideoExoPlayer?.pause()
            setCoachVideoFullscreen()

            val action = courseManager.getCurrentAction(currentActionIndex)
            if (!courseManager.shouldPlayCoachVideo(currentActionIndex)) {
                SessionLogger.append("TrainingActivity", "Skip coach video for ${action.name} set ${action.setIndex}/${action.totalSets}")
                speak("${action.name}第${action.setIndex}组，开始训练", flush = true)
                currentPhase = TrainingPhase.ACTIVE
                startTrainingFlow()
                return
            }

            // 【调试】显示当前动作信息
            if (UserPreferences.isDebugMode(this)) {
                Toast.makeText(this, "【视频】准备播放: ${action.name}", Toast.LENGTH_SHORT).show()
            }

            // 绑定全屏教练视频播放器
            coachVideoPlayer.player = exoPlayer
            SessionLogger.append("TrainingActivity", "coachVideoPlayer bound to ExoPlayer")

            // 显示教练全屏视频
            coachVideoPlayer.visibility = View.VISIBLE
            SessionLogger.append("TrainingActivity", "Coach video player set to VISIBLE")

            // 加载并播放教练视频
            SessionLogger.append("TrainingActivity", "Loading video for: ${action.name}")
            SessionLogger.append("TrainingActivity", "Video path: ${action.coachVideoFile}")

            // 【调试】显示视频路径
            if (UserPreferences.isDebugMode(this)) {
                Toast.makeText(this, "【视频】路径: ${action.coachVideoFile}", Toast.LENGTH_LONG).show()
            }

            val videoPath = action.coachVideoFile?.let {
                if (it.startsWith("courses/")) {
                    val uri = getCachedVideoUri(it)
                    SessionLogger.append("TrainingActivity", "Video URI: $uri")

                    // 【调试】显示视频URI
                    if (UserPreferences.isDebugMode(this)) {
                        Toast.makeText(this, "【视频】URI: $uri", Toast.LENGTH_LONG).show()
                    }

                    uri
                } else {
                    SessionLogger.append("TrainingActivity", "ERROR: Unknown video path format: $it")

                    // 【调试】显示错误
                    if (UserPreferences.isDebugMode(this)) {
                        Toast.makeText(this, "❌【视频】路径格式错误: $it", Toast.LENGTH_LONG).show()
                    }

                    null
                }
            } ?: run {
                SessionLogger.append("TrainingActivity", "WARNING: No coach video, skipping to ACTIVE")

                // 【调试】显示无视频警告
                if (UserPreferences.isDebugMode(this)) {
                    Toast.makeText(this, "❌【视频】没有教练视频文件", Toast.LENGTH_LONG).show()
                }

                mainHandler.postDelayed({
                    currentPhase = TrainingPhase.ACTIVE
                    startTrainingFlow()
                }, 2000)
                return
            }

            videoPath?.let { uri ->
                val mediaItem = MediaItem.fromUri(uri)
                exoPlayer?.setMediaItem(mediaItem)
                exoPlayer?.repeatMode = Player.REPEAT_MODE_OFF
                exoPlayer?.prepare()
                exoPlayer?.playWhenReady = true
                SessionLogger.append("TrainingActivity", "ExoPlayer started, playWhenReady=true")

                // 【调试】显示播放开始
                if (UserPreferences.isDebugMode(this)) {
                    Toast.makeText(this, "▶️【视频】开始播放", Toast.LENGTH_SHORT).show()
                }
            } ?: run {
                SessionLogger.append("TrainingActivity", "ERROR: Failed to get video URI")

                // 【调试】显示URI失败
                if (UserPreferences.isDebugMode(this)) {
                    Toast.makeText(this, "❌【视频】无法获取URI，跳过视频", Toast.LENGTH_LONG).show()
                }

                mainHandler.postDelayed({
                    currentPhase = TrainingPhase.ACTIVE
                    startTrainingFlow()
                }, 2000)
                return
            }

            // 10秒后直接切换到训练模式（跳过FLOATING）
            mainHandler.postDelayed({
                if (currentPhase == TrainingPhase.COACH_FULLSCREEN) {
                    SessionLogger.append("TrainingActivity", "COACH_FULLSCREEN -> ACTIVE (10s elapsed, skipping FLOATING)")

                    speak("${action.name}，开始训练", flush = true)

                    currentPhase = TrainingPhase.ACTIVE
                    startTrainingFlow()
                }
            }, COACH_FULLSCREEN_DURATION)

        } catch (e: Exception) {
            Log.e(TAG, "Error in startCoachFullscreenPhase", e)
            SessionLogger.append("TrainingActivity", "ERROR in COACH_FULLSCREEN: ${e.message}")
        }
    }

    private fun startFloatingPhase() {
        SessionLogger.append("TrainingActivity", "Starting FLOATING phase (deprecated, should skip to ACTIVE)")

        // 悬浮视频已禁用，直接跳转到ACTIVE阶段
        // 解绑全屏播放器
        coachVideoPlayer.player = null
        // 悬浮播放器 - 已禁用
        // floatingCoachPlayer.player = exoPlayer

        // 隐藏全屏教练视频，显示摄像头
        coachVideoPlayer.visibility = View.GONE
        mainContainer.visibility = View.VISIBLE
        // 悬浮视频容器 - 已禁用
        // floatingCoachContainer.visibility = View.VISIBLE

        // 显示开始提示
        tvPreparing.text = "开始训练！"
        tvPreparing.visibility = View.VISIBLE

        // TTS提示
        speak("开始训练！")

        // 2秒后隐藏提示，开始正式训练
        mainHandler.postDelayed({
            tvPreparing.visibility = View.GONE
            currentPhase = TrainingPhase.ACTIVE
            startTrainingFlow()
        }, 2000)
    }

    private fun setCoachVideoFullscreen() {
        coachVideoPlayer.layoutParams = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.MATCH_PARENT
        )
        coachVideoPlayer.elevation = 120f
        coachVideoPlayer.visibility = View.VISIBLE
        coachVideoPlayer.bringToFront()
    }

    private fun showCoachVideoFloating() {
        val width = (resources.displayMetrics.widthPixels * 0.44f).toInt()
        val height = (width * 9f / 16f).toInt()
        coachVideoPlayer.layoutParams = FrameLayout.LayoutParams(width, height).apply {
            gravity = Gravity.TOP or Gravity.CENTER_HORIZONTAL
            topMargin = dp(18)
        }
        coachVideoPlayer.elevation = 35f
        coachVideoPlayer.visibility = if (exoPlayer?.mediaItemCount == 0) View.GONE else View.VISIBLE
        coachVideoPlayer.bringToFront()
        exoPlayer?.repeatMode = Player.REPEAT_MODE_ONE
        exoPlayer?.playWhenReady = true
    }

    private fun startStudentCapturePreview() {
        val file = cacheAssetFile(STUDENT_CAPTURE_TEST_ASSET, "student_captures") ?: return
        studentVideoPlayer.visibility = View.VISIBLE
        studentVideoPlayer.bringToFront()
        poseOverlay.bringToFront()
        trainingInfoPanel.bringToFront()
        tvAnalysisStatus.bringToFront()
        btnBack.bringToFront()
        btnPause.bringToFront()
        studentVideoExoPlayer?.apply {
            setMediaItem(MediaItem.fromUri(Uri.fromFile(file)))
            repeatMode = Player.REPEAT_MODE_ONE
            prepare()
            playWhenReady = true
        }
    }

    private fun dp(value: Int): Int {
        return (value * resources.displayMetrics.density).toInt()
    }

    private fun startActivePhase() {
        SessionLogger.append("TrainingActivity", "Starting ACTIVE phase")

        try {
            showCoachVideoFloating()
            
            // 确保主容器可见
            SessionLogger.append("TrainingActivity", "Setting mainContainer visible")
            mainContainer.visibility = View.VISIBLE
            trainingInfoPanel.visibility = View.VISIBLE
            tvPreparing.visibility = View.GONE
        tvAnalysisStatus.text = "分析中"
            tvAnalysisStatus.visibility = View.VISIBLE
            SessionLogger.append("TrainingActivity", "mainContainer visibility set to VISIBLE")

            // 开始姿态识别
            SessionLogger.append("TrainingActivity", "About to start camera recording for segmented analysis")
            if (shouldUseStudentCaptureTestVideo()) {
                cameraPreview.visibility = View.GONE
                startStudentCapturePreview()
                SessionLogger.append("TrainingActivity", "Using student capture test video instead of CameraX recording")
            } else {
                studentVideoPlayer.visibility = View.GONE
                startCameraAndPoseDetection()
            }
            SessionLogger.append("TrainingActivity", "Camera recording setup requested")

            // 开始训练计时
            startTime = System.currentTimeMillis()
            isTraining = true
            if (shouldUseStudentCaptureTestVideo()) {
                startStudentCaptureTestVideoAnalysis()
            } else {
                startSegmentedRecording()
                scheduleSegmentAnalysis()
            }

            SessionLogger.append("TrainingActivity", "Training started for action: ${courseManager.getCurrentAction(currentActionIndex).name}")
        } catch (e: Exception) {
            SessionLogger.append("TrainingActivity", "ERROR in startActivePhase: ${e.message}")
            Log.e(TAG, "Error in startActivePhase", e)
        }
    }

    private fun startCameraAndPoseDetection() {
        SessionLogger.append("TrainingActivity", "Initializing camera and pose detection")

        // 初始化相机
        val cameraProviderFuture = ProcessCameraProvider.getInstance(this)
        cameraProviderFuture.addListener({
            try {
                cameraProvider = cameraProviderFuture.get()
                SessionLogger.append("TrainingActivity", "Camera provider ready")
                startCamera()
            } catch (e: Exception) {
                Log.e(TAG, "Failed to start camera", e)
                SessionLogger.append("TrainingActivity", "ERROR: Failed to start camera: ${e.message}")
            }
        }, ContextCompat.getMainExecutor(this))

        if (landmarker == null) {
            runCatching {
                landmarker = LivePoseLandmarker(this)
            }.onSuccess {
                SessionLogger.append("TrainingActivity", "Realtime pose landmarker ready, delegate=${it.delegateLabel}")
            }.onFailure { error ->
                SessionLogger.append("TrainingActivity", "ERROR: Failed to initialize realtime pose landmarker: ${error.message}")
                Log.e(TAG, "Failed to initialize realtime pose landmarker", error)
            }
        } else {
            landmarker?.reset()
        }
    }

    private fun startCamera() {
        // 检查Activity是否已销毁
        if (isDestroyed || isFinishing) {
            SessionLogger.append("TrainingActivity", "Activity destroyed, skipping camera init")
            return
        }

        try {
            SessionLogger.append("TrainingActivity", "Starting camera initialization")

            // 检查 cameraExecutor 是否已初始化
            if (::cameraExecutor.isInitialized) {
                cameraExecutor.shutdown()
            }

            cameraExecutor = Executors.newSingleThreadExecutor()
            val cameraSelector = if (castingMode) {
                CameraSelector.DEFAULT_BACK_CAMERA
            } else {
                CameraSelector.DEFAULT_FRONT_CAMERA
            }
            cameraProvider?.unbindAll()

            val preview = Preview.Builder().build().also {
                it.setSurfaceProvider(cameraPreview.surfaceProvider)
            }

            val imageAnalyzer = ImageAnalysis.Builder()
                .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)  // ✅ 配置为 RGBA_8888 格式
                .build()
                .also {
                    it.setAnalyzer(cameraExecutor) { imageProxy ->
                        if (!isDestroyed && !isFinishing) {
                            processImage(imageProxy)
                        } else {
                            imageProxy.close()
                        }
                    }
                }

            val recorder = Recorder.Builder()
                .setQualitySelector(QualitySelector.from(Quality.LOWEST))
                .build()
            videoCapture = VideoCapture.withOutput(recorder)

            runCatching {
                cameraProvider?.bindToLifecycle(
                    this, cameraSelector, preview, videoCapture, imageAnalyzer
                )
            }.onFailure { error ->
                SessionLogger.append(
                    "TrainingActivity",
                    "Camera analysis stream unavailable, fallback to preview+recording: ${error.message}"
                )
                cameraProvider?.unbindAll()
                cameraProvider?.bindToLifecycle(this, cameraSelector, preview, videoCapture)
            }
            SessionLogger.append("TrainingActivity", "Camera bound successfully")

        } catch (e: Exception) {
            SessionLogger.append("TrainingActivity", "ERROR: Failed to start camera: ${e.message}")
            Log.e(TAG, "Failed to start camera", e)
        }
    }

    @OptIn(ExperimentalGetImage::class)
    private fun processImage(imageProxy: ImageProxy) {
        SessionLogger.append("TrainingActivity", "processImage called: isTraining=$isTraining, isPaused=$isPaused")

        if (!isTraining || isPaused) {
            SessionLogger.append("TrainingActivity", "processImage early return: not training or paused")
            imageProxy.close()
            return
        }

        val image = imageProxy.image
        if (image == null) {
            imageProxy.close()
            return
        }

        val rotationDegrees = imageProxy.imageInfo.rotationDegrees
        SessionLogger.append("TrainingActivity", "Camera rotation: $rotationDegrees degrees")
        
        // 【修复】前置摄像头坐标变换设置
        poseOverlay.setInputRotationDegrees(rotationDegrees)
        poseOverlay.setMirrorHorizontally(!castingMode)  // 投屏模式使用后置摄像头，不做镜像

        val timestampNs = imageProxy.imageInfo.timestamp
        val timestampMs = if (timestampNs > 0L) {
            TimeUnit.NANOSECONDS.toMillis(timestampNs)
        } else {
            System.currentTimeMillis()
        }

        val mpImage = MediaImageBuilder(image).build()

        try {
            if (landmarker == null) {
                SessionLogger.append("TrainingActivity", "ERROR: landmarker is null in processImage")
                imageProxy.close()
                return
            }
            
            // 【恢复】正常检测调用，保持30fps频率
            landmarker?.detectAsync(mpImage, timestampMs) {
                imageProxy.close()
            }
            SessionLogger.append("TrainingActivity", "detectAsync called, posting handlePoseResult")
            mainHandler.postDelayed({ handlePoseResult(rotationDegrees) }, 80L)
        } catch (t: Throwable) {
            Log.e(TAG, "detectAsync failed", t)
            SessionLogger.append("TrainingActivity", "ERROR in detectAsync: ${t.message}")
            imageProxy.close()
        }
    }

    private fun handlePoseResult(rotationDegrees: Int) {
        SessionLogger.append("TrainingActivity", "handlePoseResult called")

        val result = landmarker?.latestResult()
        if (result == null) {
            SessionLogger.append("TrainingActivity", "WARNING: landmarker result is null")
            return
        }

        val landmarks = result.landmarks()?.firstOrNull()
        if (landmarks == null) {
            SessionLogger.append("TrainingActivity", "WARNING: No pose detected in frame")
            return
        }

        // 第一次检测到姿态时输出日志
        if (!poseDetectedOnce) {
            poseDetectedOnce = true
            SessionLogger.append("TrainingActivity", "✓ Pose detection working! (${landmarks.size} keypoints)")
        }

        // 更新姿态叠加层
        poseOverlay.updateLandmarks(landmarks)

        SessionLogger.append("TrainingActivity", "About to call angleCounter.processFrame")
        val countResult = angleCounter.processFrame(landmarks)
        SessionLogger.append("TrainingActivity", "angleCounter.processFrame returned: isNewCount=${countResult.isNewCount}, count=${countResult.currentCount}")

        if (countResult.isNewCount) {
            currentCount++
            SessionLogger.append("TrainingActivity", "New count: $currentCount")

            // 播放计数音效
            if (UserPreferences.isSoundEnabled(this)) {
                soundPlayer?.playCountSound()
            }

            if (currentCount == targetCount - 3 && targetCount > 5) {
                speak("还剩三个，坚持住")
            }

            updateCountUI()
            val progressTarget = targetCount.coerceAtLeast(1)
            energyProgressBar.setProgress(currentCount, progressTarget)
            updateProgressUI()
        }

        // 评分显示 - 已禁用
        // tvScore.text = String.format(Locale.getDefault(), "%d分", countResult.score.toInt())

        checkCompletion()
    }

    private fun updateCountUI() {
        // 【修复】确保数量始终显示，包括动作切换时
        tvCount.text = currentCount.toString()
    }

    private fun formatActionTitle(action: CourseActionData): String {
        return if (action.totalSets > 1) {
            "${action.name} 第${action.setIndex}/${action.totalSets}组"
        } else {
            action.name
        }
    }

    private fun formatProgressText(action: CourseActionData): String {
        return if (action.totalSets > 1) {
            "当前组：${action.setIndex}/${action.totalSets}"
        } else {
            "完成动作：${currentActionIndex + 1}/${courseManager.getTotalActions().coerceAtLeast(1)}"
        }
    }

    private fun resetSegmentAnalysisState() {
        halfAnalysisFuture = null
        secondAnalysisFuture = null
        halfSegmentQueued = false
        completedSegments = mutableListOf()
        activeRecording = null
        recordingFile = null
        recordingStartMs = 0L
        activeSegmentIndex = 0
        activeSegmentStartMs = 0L
        plannedTrainingDurationMs = 0L
        analysisCompletionQueued = false
        currentSetAnalysisDone = false
        segmentEndMs.clear()
        segmentStartMs.clear()
    }

    private fun shouldUseStudentCaptureTestVideo(actionName: String = currentActionName()): Boolean {
        return USE_STUDENT_CAPTURE_TEST_VIDEO && actionName == "开合跳"
    }

    private fun startStudentCaptureTestVideoAnalysis() {
        val file = cacheAssetFile(STUDENT_CAPTURE_TEST_ASSET, "student_captures")
        if (file == null || !file.exists()) {
            SessionLogger.append("TrainingActivity", "Student capture test video missing, fallback to CameraX recording")
            startCameraAndPoseDetection()
            startSegmentedRecording()
            scheduleSegmentAnalysis()
            return
        }

        val sourceDurationMs = getVideoDurationMs(file).coerceAtLeast(1_000L)
        val durationMs = STUDENT_CAPTURE_TEST_DURATION_MS
        val halfMs = (durationMs / 2L).coerceAtLeast(1L)
        plannedTrainingDurationMs = durationMs
        halfSegmentQueued = true
        SessionLogger.append("TrainingActivity", "Student capture test video ready: ${file.name}, source=${sourceDurationMs}ms loopDuration=${durationMs}ms")

            tvAnalysisStatus.text = "分析中"
        tvAnalysisStatus.visibility = View.VISIBLE
        startThirtySecondProgress()
        enqueueSegmentAnalysis(1, file, halfMs, 0L, halfMs, sourceDurationMs)

        mainHandler.postDelayed({
            if (!isTraining) return@postDelayed
            tvAnalysisStatus.text = "分析中"
            enqueueSegmentAnalysis(2, file, durationMs - halfMs, halfMs, durationMs, sourceDurationMs)
        }, halfMs)

        mainHandler.postDelayed({
            if (!isTraining) return@postDelayed
            isTraining = false
            tvAnalysisStatus.text = "汇总中"
            queueAnalysisCompletion()
            onActionCompleted()
        }, durationMs)
    }

    private fun startThirtySecondProgress() {
        clearTrainingTick()
        val durationSeconds = (STUDENT_CAPTURE_TEST_DURATION_MS / 1_000L).toInt()
        currentCount = 0
        updateCountUI()
        energyProgressBar.setProgress(0, durationSeconds)
        updateProgressUI()

        var elapsed = 0
        trainingTickRunnable = object : Runnable {
            override fun run() {
                if (!isTraining) return
                elapsed = (elapsed + 1).coerceAtMost(durationSeconds)
                currentCount = elapsed
                updateCountUI()
                energyProgressBar.setProgress(elapsed, durationSeconds)
                tvCompletedActions.text = "${formatProgressText(courseManager.getCurrentAction(currentActionIndex))} · ${elapsed}/${durationSeconds}秒"
                if (elapsed < durationSeconds) {
                    mainHandler.postDelayed(this, 1000L)
                }
            }
        }.also { mainHandler.postDelayed(it, 1000L) }
    }

    private fun clearTrainingTick() {
        trainingTickRunnable?.let { mainHandler.removeCallbacks(it) }
        trainingTickRunnable = null
    }

    private fun startSegmentedRecording() {
        if (videoCapture == null) {
            SessionLogger.append("TrainingActivity", "VideoCapture is not ready; retry segmented recording")
            mainHandler.postDelayed({ if (isTraining) startSegmentedRecording() }, 300L)
            return
        }
        startRecordingSegment(1)
    }

    private fun startRecordingSegment(segmentIndex: Int) {
        val capture = videoCapture ?: return
        activeRecording?.stop()
        val dir = File(cacheDir, "student_segments").apply { mkdirs() }
        val action = currentActionName().replace(Regex("[^A-Za-z0-9_\\u4e00-\\u9fa5-]"), "_")
        val file = File(dir, "action_${currentActionIndex}_${action}_seg${segmentIndex}_${System.currentTimeMillis()}.mp4")
        val outputOptions = FileOutputOptions.Builder(file).build()
        activeSegmentIndex = segmentIndex
        activeSegmentStartMs = System.currentTimeMillis()
        segmentStartMs[segmentIndex] = activeSegmentStartMs
        recordingFile = file
        recordingStartMs = activeSegmentStartMs
        activeRecording = capture.output
            .prepareRecording(this, outputOptions)
            .start(ContextCompat.getMainExecutor(this)) { event ->
                when (event) {
                    is VideoRecordEvent.Start -> SessionLogger.append("TrainingActivity", "Recording segment $segmentIndex started: ${file.name}")
                    is VideoRecordEvent.Finalize -> {
                        val segmentStart = segmentStartMs.remove(segmentIndex) ?: activeSegmentStartMs
                        val durationMs = (segmentEndMs.remove(segmentIndex) ?: System.currentTimeMillis()) - segmentStart
                        SessionLogger.append("TrainingActivity", "Recording segment $segmentIndex finalized: ${file.name}, duration=${durationMs}ms")
                        if (!event.hasError()) {
                            enqueueSegmentAnalysis(segmentIndex, file, durationMs.coerceAtLeast(0L))
                            if (!isTraining && segmentIndex == 2) {
                                queueAnalysisCompletion()
                            }
                        } else {
                            SessionLogger.append("TrainingActivity", "Recording segment $segmentIndex error: ${event.error}")
                            if (!isTraining && segmentIndex == 2) {
                                queueAnalysisCompletion()
                            }
                        }
                    }
                }
            }
    }

    private fun scheduleSegmentAnalysis() {
        plannedTrainingDurationMs = estimateTrainingDurationMs()
        val halfMs = (plannedTrainingDurationMs / 2).coerceAtLeast(1_000L)
        SessionLogger.append("TrainingActivity", "Segmented mode duration=${plannedTrainingDurationMs}ms half=${halfMs}ms")
        mainHandler.postDelayed({
            if (isTraining && !halfSegmentQueued) {
                halfSegmentQueued = true
                rotateRecordingSegment()
            }
        }, halfMs)
        mainHandler.postDelayed({
            if (isTraining) {
                onPlannedTrainingTimeReached()
            }
        }, plannedTrainingDurationMs.coerceAtLeast(halfMs + 1_000L))
    }

    private fun rotateRecordingSegment() {
        segmentEndMs[activeSegmentIndex] = System.currentTimeMillis()
        activeRecording?.stop()
        activeRecording = null
        startRecordingSegment(2)
        mainHandler.post {
            tvPreparing.text = "正在后台分析前半段"
            tvPreparing.visibility = View.VISIBLE
        }
    }

    private fun onPlannedTrainingTimeReached() {
        isTraining = false
        stopActiveRecording()
        mainHandler.post {
            tvAnalysisStatus.text = "汇总中"
            tvAnalysisStatus.visibility = View.VISIBLE
            queueAnalysisCompletion()
            onActionCompleted()
        }
    }

    private fun stopActiveRecording() {
        segmentEndMs[activeSegmentIndex] = System.currentTimeMillis()
        activeRecording?.stop()
        activeRecording = null
    }

    private fun enqueueSegmentAnalysis(segmentIndex: Int, file: File, durationMs: Long) {
        enqueueSegmentAnalysis(segmentIndex, file, durationMs, 0L, durationMs, null)
    }

    private fun enqueueSegmentAnalysis(
        segmentIndex: Int,
        file: File,
        durationMs: Long,
        startMs: Long,
        endMs: Long,
        loopSourceDurationMs: Long?
    ) {
        val actionName = currentActionName()
        val requirement = courseManager.getRequirement(currentActionIndex)
        val future = analysisExecutor.submit<SegmentAnalysisResult> {
            SegmentedVideoAnalyzer(this).use { analyzer ->
                analyzer.analyze(
                    actionName = actionName,
                    requirement = requirement,
                    videoFile = file,
                    startMs = startMs,
                    endMs = endMs.coerceAtLeast(startMs),
                    sampleIntervalMs = SEGMENT_ANALYSIS_SAMPLE_MS,
                    loopSourceDurationMs = loopSourceDurationMs
                )
            }
        }
        if (segmentIndex == 1) {
            halfAnalysisFuture = future
        } else {
            secondAnalysisFuture = future
        }
    }

    private fun queueAnalysisCompletion() {
        if (analysisCompletionQueued) return
        analysisCompletionQueued = true
        waitForSegmentAnalysisThenComplete()
    }

    private fun waitForSegmentAnalysisThenComplete() {
        analysisExecutor.submit {
            val results = listOfNotNull(
                runCatching { halfAnalysisFuture?.get(30, TimeUnit.SECONDS) }.getOrNull(),
                runCatching { secondAnalysisFuture?.get(30, TimeUnit.SECONDS) }.getOrNull()
            )
            val total = results.sumOf { it.count }
            val detected = results.sumOf { it.detectedFrames }
            val frames = results.sumOf { it.processedFrames }
            val correction = results.mapNotNull { it.correction }.lastOrNull()
            val previousFeedback = lastSetFeedback
            val feedback = buildSetFeedback(total, correction, previousFeedback)
            completedSegments = results.toMutableList()
            mainHandler.post {
                currentCount = total
                lastSetFeedback = feedback
                updateCountUI()
                energyProgressBar.setProgress(currentCount, targetCount.coerceAtLeast(1))
                updateProgressUI()
                tvAnalysisStatus.text = "已完成"
                currentSetAnalysisDone = true
                recordTrainingActionResult(feedback, frames, detected)
                updateRestFeedbackIfVisible(feedback)
                SessionLogger.append("TrainingActivity", "Segment analysis completed count=$total detected=$detected/$frames")
            }
        }
    }

    private fun recordTrainingActionResult(
        feedback: SetFeedback,
        processedFrames: Int,
        detectedFrames: Int
    ) {
        val action = courseManager.getCurrentAction(currentActionIndex)
        sessionActionResults += TrainingActionResult(
            actionName = action.name,
            setIndex = action.setIndex,
            totalSets = action.totalSets,
            count = feedback.count,
            correctionPassed = feedback.correctionPassed,
            feedbackText = feedback.displayText,
            processedFrames = processedFrames,
            detectedFrames = detectedFrames
        )
    }

    private fun estimateTrainingDurationMs(): Long {
        if (targetDuration > 0) return targetDuration * 1_000L
        return (targetCount.coerceAtLeast(8) * 1_200L).coerceIn(10_000L, 60_000L)
    }

    private fun updateProgressUI() {
        val totalActions = courseManager.getTotalActions().coerceAtLeast(1)
        val action = courseManager.getCurrentAction(currentActionIndex)
        val stepProgress = if (targetCount > 0) {
            currentCount.toFloat() / targetCount.coerceAtLeast(1)
        } else {
            0f
        }
        val overallProgress = (currentActionIndex + stepProgress) / totalActions
        energyProgressBar.setOverallProgress(overallProgress)

        tvCompletedActions.text = formatProgressText(action)
    }

    private fun buildSetFeedback(
        count: Int,
        correction: SegmentCorrectionResult?,
        previousFeedback: SetFeedback?
    ): SetFeedback {
        val action = courseManager.getCurrentAction(currentActionIndex)
        val base = "${action.name}第${action.setIndex}组完成$count 个。"
        val correctionText = when {
            correction == null -> "下一组继续保持。"
            correction.passed && previousFeedback?.correctionPassed == false -> correction.recoveryPrompt
            correction.passed -> "腿打开幅度达标，继续保持。"
            else -> correction.voicePrompt
        }
        val next = if (action.setIndex < action.totalSets) {
            "下一组继续。"
        } else {
            "本动作全部组数完成。"
        }
        return SetFeedback(
            count = count,
            correctionPassed = correction?.passed,
            displayText = "$base\n$correctionText\n$next",
            ttsText = "$base$correctionText$next"
        )
    }

    private fun checkCompletion() {
        if (activeRecording != null || halfAnalysisFuture != null || secondAnalysisFuture != null) {
            return
        }
        val requirement = courseManager.getRequirement(currentActionIndex)
        val elapsedSeconds = ((System.currentTimeMillis() - startTime) / 1000).toInt()

        val finished = when (requirement.completionMode) {
            CompletionMode.COUNT -> targetCount > 0 && currentCount >= targetCount
            CompletionMode.TIME -> targetDuration > 0 && elapsedSeconds >= targetDuration
            CompletionMode.HYBRID -> {
                (targetCount > 0 && currentCount >= targetCount) ||
                    (targetDuration > 0 && elapsedSeconds >= targetDuration)
            }
        }

        if (finished) {
            onActionCompleted()
        }
    }

    private fun onActionCompleted() {
        isTraining = false
        stopActiveRecording()
        clearTrainingTick()
        if (shouldUseStudentCaptureTestVideo()) {
            studentVideoPlayer.visibility = View.VISIBLE
            studentVideoExoPlayer?.playWhenReady = true
        } else {
            studentVideoExoPlayer?.pause()
        }

        // 清理当前动作的所有状态
        voicePromptPlayer?.stop()

        val totalActions = courseManager.getTotalActions()
        if (currentActionIndex < totalActions - 1) {
            val currentAction = courseManager.getCurrentAction(currentActionIndex)
            val restSeconds = courseManager.getRequirement(currentActionIndex).restSeconds
            val nextAction = courseManager.getCurrentAction(currentActionIndex + 1)

            showRestCountdown(restSeconds, nextAction.name, lastSetFeedback) {
                // 完全重置状态，准备新动作
                currentActionIndex++
                currentCount = 0  // 确保计数重置
                updateCurrentAction()
                // 重置训练流程标志，允许新动作启动
                hasStartedTrainingFlow = false
                currentPhase = TrainingPhase.PREPARING
                startTrainingFlow()
            }
        } else {
            finishTraining()
        }
    }

    private fun showRestCountdown(seconds: Int, nextActionName: String, feedback: SetFeedback?, onComplete: () -> Unit) {
        trainingInfoPanel.visibility = View.GONE
        tvPreparing.visibility = View.GONE
        tvAnalysisStatus.text = if (feedback == null) "分析中" else "已完成"
        tvAnalysisStatus.visibility = View.VISIBLE
        showCoachVideoFloating()

        feedback?.let { speak(it.ttsText, flush = true) } ?: speak("休息一下，正在分析本组动作", flush = true)

        // 显示休息倒计时覆盖层
        val restOverlay = findViewById<View>(R.id.restOverlay)
        restOverlay?.visibility = View.VISIBLE
        restOverlay?.bringToFront()
        coachVideoPlayer.bringToFront()
        tvAnalysisStatus.bringToFront()
        btnBack.bringToFront()

        val tvRestCountdown = findViewById<TextView>(R.id.tvRestCountdown)
        val tvNextAction = findViewById<TextView>(R.id.tvNextAction)

        tvNextAction?.text = feedback?.displayText ?: "正在分析本组动作...\n下一项: $nextActionName"
        var remaining = seconds.coerceAtLeast(0)

        restRunnable?.let { mainHandler.removeCallbacks(it) }
        restRunnable = object : Runnable {
            override fun run() {
                if (remaining > 0) {
                    tvRestCountdown?.text = remaining.toString()
                    remaining--
                    mainHandler.postDelayed(this, 1000L)
                } else {
                    if (!currentSetAnalysisDone) {
                        tvRestCountdown?.text = "..."
                        tvAnalysisStatus.text = "等待结果"
                        tvNextAction?.text = "动作分析还在进行中...\n请稍等，结果出来后自动进入下一组"
                        mainHandler.postDelayed(this, 1000L)
                        return
                    }
                    restOverlay?.visibility = View.GONE
                    tvPreparing.visibility = View.GONE
                    restRunnable = null

                    // 清理所有旧的延迟任务（但不清理当前的 restRunnable）
                    voicePromptPlayer?.stop()

                    speak("准备好了吗", flush = true)

                    onComplete()
                }
            }
        }.also { runnable ->
            tvRestCountdown?.text = remaining.toString()
            mainHandler.post(runnable)
        }
    }

    private fun currentActionName(): String {
        return runCatching { courseManager.getCurrentAction(currentActionIndex).name }
            .getOrNull() ?: "unknown"
    }

    private fun updateRestFeedbackIfVisible(feedback: SetFeedback) {
        val restOverlay = findViewById<View>(R.id.restOverlay)
        if (restOverlay?.visibility == View.VISIBLE) {
            findViewById<TextView>(R.id.tvNextAction)?.text = feedback.displayText
            speak(feedback.ttsText, flush = true)
        }
    }

    private fun speak(text: String, flush: Boolean = false) {
        val tts = textToSpeech
        if (tts == null || !ttsReady) {
            pendingTtsText = text
            SessionLogger.append("TrainingActivity", "TTS pending: $text")
            return
        }
        val queueMode = if (flush) TextToSpeech.QUEUE_FLUSH else TextToSpeech.QUEUE_ADD
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
            tts.speak(text, queueMode, null, "tts_${System.currentTimeMillis()}")
        } else {
            @Suppress("DEPRECATION")
            tts.speak(text, queueMode, null)
        }
    }

    private fun togglePause() {
        isPaused = !isPaused
        if (isPaused) {
            btnPause.setImageResource(R.drawable.ic_play)
            exoPlayer?.pause()
            studentVideoExoPlayer?.pause()
            // 暂停姿态检测
        } else {
            btnPause.setImageResource(R.drawable.ic_pause)
            exoPlayer?.playWhenReady = true
            studentVideoExoPlayer?.playWhenReady = true
            // 恢复姿态检测
        }
    }

    /**
     * 调试功能：模拟完成一次动作
     */
    private fun simulateCount() {
        Log.d("AUDIO_DEBUG", "========== 按钮被点击 ==========")
        if (!isTraining || isPaused) {
            Toast.makeText(this, "请先开始训练", Toast.LENGTH_SHORT).show()
            Log.d("AUDIO_DEBUG", "按钮点击但训练未开始")
            return
        }

        // 在主线程中执行计数逻辑
        mainHandler.post {
            currentCount++
            Log.d("AUDIO_DEBUG", "计数增加: currentCount=$currentCount, actionIndex=$currentActionIndex")
            SessionLogger.append("TrainingActivity", "[DEBUG] Simulated count: $currentCount")

            // 播放计数音效
            if (UserPreferences.isSoundEnabled(this)) {
                soundPlayer?.playCountSound()
            }

            if (currentCount == targetCount - 3 && targetCount > 5) {
                speak("还剩三个，坚持住")
            }

            updateCountUI()
            val progressTarget = targetCount.coerceAtLeast(1)
            energyProgressBar.setProgress(currentCount, progressTarget)
            updateProgressUI()

            checkCompletion()

            Toast.makeText(this, "调试：+1 (当前 $currentCount/$targetCount)", Toast.LENGTH_SHORT).show()
        }
    }

    private fun finishTraining() {
        Log.d(TAG, "Training completed")
        uploadTrainingSession()

        // 【索引表逻辑】所有动作完成后播放祝贺语音
        mainHandler.postDelayed({
            speak("训练完成，非常棒", flush = true)
        }, 1000)

        Toast.makeText(this, "恭喜完成所有训练动作！", Toast.LENGTH_LONG).show()

        // 延迟关闭以允许语音播放完成
        mainHandler.postDelayed({
            finish()
        }, 5000)  // 延长到5秒，让新音频播放完
    }

    private fun uploadTrainingSession() {
        val request = TrainingSessionUploadRequest(
            studentName = studentName,
            studentClass = studentClassName,
            courseId = courseIdForUpload,
            startedAtMillis = sessionStartedAtMillis,
            finishedAtMillis = System.currentTimeMillis(),
            actionResults = sessionActionResults.toList()
        )
        analysisExecutor.submit {
            trainingUploadClient.uploadTrainingSession(request)
        }
    }

    private fun checkCameraPermission() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA)
            != PackageManager.PERMISSION_GRANTED) {
            Log.d(TAG, "Camera permission not granted, requesting...")
            requestPermissions(arrayOf(Manifest.permission.CAMERA), REQUEST_CODE_CAMERA)
        } else {
            Log.d(TAG, "Camera permission already granted")
            startCalibrationFlow()
        }
    }

    override fun onResume() {
        super.onResume()
        Log.d(TAG, "onResume - training flow is handled by checkCameraPermission in onCreate")
        // 不在这里调用 startTrainingFlow，避免重复启动
        // 训练流程由 checkCameraPermission() 在获得权限后启动
    }

    override fun onPause() {
        super.onPause()
        Log.d(TAG, "onPause")

        exoPlayer?.pause()
        studentVideoExoPlayer?.pause()
        voicePromptPlayer?.stop()
        stopLevelSensor()
        isTraining = false
    }

    override fun onDestroy() {
        super.onDestroy()
        Log.d(TAG, "onDestroy started")

        try {
            // 关闭cameraExecutor
            if (::cameraExecutor.isInitialized) {
                cameraExecutor.shutdown()
                cameraExecutor.awaitTermination(1, TimeUnit.SECONDS)
            }
            if (::analysisExecutor.isInitialized) {
                analysisExecutor.shutdownNow()
            }

            // 关闭资源
            stopLevelSensor()
            activeRecording?.stop()
            landmarker?.close()
            exoPlayer?.release()
            studentVideoExoPlayer?.release()
            textToSpeech?.shutdown()
            voicePromptPlayer?.release()

            // 清理所有延迟任务
            restRunnable?.let { mainHandler.removeCallbacks(it) }
            clearTrainingTick()
            mainHandler.removeCallbacksAndMessages(null)

            Log.d(TAG, "onDestroy completed")
        } catch (e: Exception) {
            Log.e(TAG, "Error during onDestroy", e)
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQUEST_CODE_CAMERA) {
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                Log.d(TAG, "Camera permission granted")
                startCalibrationFlow()
            } else {
                Log.d(TAG, "Camera permission denied")
                Toast.makeText(this, "相机权限被拒绝，无法使用摄像头功能", Toast.LENGTH_LONG).show()
                finish()
            }
        }
    }

    // 缓存assets视频文件到本地
    private fun cacheVideoFromAssets(videoPath: String): File? {
        return try {
            val cacheDir = File(cacheDir, "coach_videos")
            if (!cacheDir.exists()) {
                cacheDir.mkdirs()
            }

            val fileName = videoPath.substring(videoPath.lastIndexOf('/') + 1)
            val outputFile = File(cacheDir, fileName)

            // 如果文件已存在，直接返回
            if (outputFile.exists()) {
                Log.d(TAG, "Video cache hit: $fileName")

                if (UserPreferences.isDebugMode(this)) {
                    mainHandler.post {
                        Toast.makeText(this, "【视频】使用缓存: $fileName", Toast.LENGTH_SHORT).show()
                    }
                }

                return outputFile
            }

            // 从assets复制文件
            Log.d(TAG, "Caching video from assets: $videoPath")

            if (UserPreferences.isDebugMode(this)) {
                mainHandler.post {
                    Toast.makeText(this, "【视频】正在从assets复制...", Toast.LENGTH_SHORT).show()
                }
            }

            assets.open(videoPath).use { inputStream ->
                FileOutputStream(outputFile).use { outputStream ->
                    inputStream.copyTo(outputStream)
                }
            }

            Log.d(TAG, "Video cached: $fileName (${outputFile.length()} bytes)")

            if (UserPreferences.isDebugMode(this)) {
                mainHandler.post {
                    Toast.makeText(this, "✅【视频】复制完成: ${outputFile.length() / 1024 / 1024}MB", Toast.LENGTH_SHORT).show()
                }
            }

            outputFile
        } catch (e: Exception) {
            Log.e(TAG, "Failed to cache video: $videoPath", e)

            if (UserPreferences.isDebugMode(this)) {
                mainHandler.post {
                    Toast.makeText(this, "❌【视频】复制失败: ${e.message}", Toast.LENGTH_LONG).show()
                }
            }

            null
        }
    }

    // 获取缓存的视频URI
    private fun getCachedVideoUri(videoPath: String): Uri? {
        val cachedFile = cacheVideoFromAssets(videoPath)
        return cachedFile?.let { Uri.fromFile(it) }
    }

    private fun cacheAssetFile(assetPath: String, cacheSubDir: String): File? {
        return try {
            val dir = File(cacheDir, cacheSubDir).apply { mkdirs() }
            val fileName = assetPath.substringAfterLast('/')
            val outputFile = File(dir, fileName)
            assets.open(assetPath).use { input ->
                FileOutputStream(outputFile).use { output ->
                    input.copyTo(output)
                }
            }
            outputFile
        } catch (e: Exception) {
            Log.e(TAG, "Failed to cache asset file: $assetPath", e)
            SessionLogger.append("TrainingActivity", "ERROR: Failed to cache asset $assetPath: ${e.message}")
            null
        }
    }

    private fun getVideoDurationMs(file: File): Long {
        return runCatching {
            MediaMetadataRetriever().use { retriever ->
                retriever.setDataSource(file.absolutePath)
                retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
            }
        }.getOrElse {
            SessionLogger.append("TrainingActivity", "Failed to read test video duration: ${it.message}")
            0L
        }
    }

    // 【关键修复】初始化AppRepository
    private fun initializeAppRepository() {
        try {
            SessionLogger.append("TrainingActivity", "=== Initializing AppRepository ===")
            
            val coursePackagePath = resolveCoursePackagePath()
            mobilePackageManager = MobilePackageManager(assets, cacheDir, coursePackagePath)
            val packageData = AppRepository.refresh(mobilePackageManager!!)
            
            SessionLogger.append("TrainingActivity", "AppRepository initialized successfully")
            SessionLogger.append("TrainingActivity", "Config package=${packageData.packageDir}")
            SessionLogger.append("TrainingActivity", "Loaded ${packageData.actions.size} actions, ${packageData.angles.size} angle settings")
            
            // 输出开合跳的角度配置
            packageData.angles["开合跳"]?.let { angleSetting ->
                SessionLogger.append("TrainingActivity", "开合跳配置: max=${angleSetting.maxAngle}, min=${angleSetting.minAngle}, joints=${angleSetting.jointPoints}")
            } ?: run {
                SessionLogger.append("TrainingActivity", "WARNING: 开合跳角度配置未找到")
            }
            
        } catch (e: Exception) {
            Log.e(TAG, "Failed to initialize AppRepository", e)
            SessionLogger.append("TrainingActivity", "ERROR: Failed to initialize AppRepository: ${e.message}")
        }
    }

    // 视频资源映射方法 - 不再需要，因为使用assets目录中的视频
    // 保留此方法以备将来扩展使用
    private fun getVideoResourceId(fileName: String): Int {
        // 此方法已不再使用，因为视频文件现在从assets目录加载
        Log.d(TAG, "Video resource mapping deprecated for: $fileName")
        return 0
    }

    private data class SetFeedback(
        val count: Int,
        val correctionPassed: Boolean?,
        val displayText: String,
        val ttsText: String
    )
}
