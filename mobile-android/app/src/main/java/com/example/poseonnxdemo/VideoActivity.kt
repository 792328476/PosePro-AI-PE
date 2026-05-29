package com.example.poseonnxdemo

import android.Manifest
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.SurfaceTexture
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.os.SystemClock
import android.util.Log
import android.widget.Button
import android.widget.ImageButton
import android.widget.TextView
import android.widget.Toast
import android.view.TextureView
import android.view.View
import android.content.pm.PackageManager
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.Spinner
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.VideoSize
import androidx.media3.common.C
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.analytics.AnalyticsListener
import androidx.media3.ui.PlayerView
import com.google.mediapipe.framework.image.BitmapImageBuilder
import com.google.mediapipe.framework.image.MPImage
import kotlin.jvm.Volatile
import kotlin.collections.ArrayDeque
import com.example.poseonnxdemo.data.AngleSetting
import com.example.poseonnxdemo.data.AppRepository
import com.example.poseonnxdemo.data.MobilePackageData
import com.example.poseonnxdemo.data.MobilePackageManager
import com.example.poseonnxdemo.pose.ClassificationResult
import com.example.poseonnxdemo.pose.LivePrediction
import com.example.poseonnxdemo.pose.LowPolyAvatarView
import com.example.poseonnxdemo.pose.LowPolyMesh
import com.example.poseonnxdemo.pose.LowPolyMeshLoader
import com.example.poseonnxdemo.pose.AdaptiveAngleAdjuster
import com.example.poseonnxdemo.pose.PoseLandmarkerWrapper
import com.example.poseonnxdemo.pose.PoseOverlayView
import com.example.poseonnxdemo.util.FpsCounter
import com.example.poseonnxdemo.util.PerfTracer
import com.example.poseonnxdemo.util.SessionLogger
import com.google.mediapipe.tasks.components.containers.NormalizedLandmark
import com.google.android.material.switchmaterial.SwitchMaterial
import java.io.File
import java.util.Locale
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

@UnstableApi
class VideoActivity : AppCompatActivity() {

    private fun logEvent(message: String) {
        SessionLogger.append("VideoActivity", message)
    }

    private val mobilePackageManager by lazy { MobilePackageManager(assets, filesDir) }

    private lateinit var packageView: TextView
    private lateinit var actionView: TextView
    private lateinit var angleView: TextView
    private lateinit var onnxView: TextView
    private lateinit var tvPredictedAction: TextView
    private lateinit var tvConfidence: TextView
    private lateinit var tvRepetitionSummary: TextView
    private lateinit var btnSelectVideo: Button
    private lateinit var btnToggleResolution: Button
    private lateinit var playerView: PlayerView
    private lateinit var overlayView: PoseOverlayView
    private lateinit var lowPolyView: LowPolyAvatarView
    private lateinit var btnSettings: ImageButton
    private lateinit var debugPanel: View
    private lateinit var switchSkeleton: SwitchMaterial
    private lateinit var tvDebugInfo: TextView

    // 手动动作选择相关
    private lateinit var actionSelector: Spinner
    private lateinit var actionNames: Array<String>
    private var manualAction: String? = null

    // 自适应角度调整器
    private val adaptiveAngleAdjuster = AdaptiveAngleAdjuster()

    private var debugPanelVisible = false

    private var player: ExoPlayer? = null
    private var videoRotationDeg = 0
    private var textureView: TextureView? = null
    private var textureListener: TextureView.SurfaceTextureListener? = null
    private val resolutionSteps = intArrayOf(256, 320, 360, 480)
    private var resolutionIndex = 0
    @Volatile private var maxFrameEdge = resolutionSteps[resolutionIndex]
    private val decodeFpsCounter = FpsCounter()
    private val inferenceFpsCounter = FpsCounter()
    private var totalFrameCount = 0
    private var lastInferenceMs = 0.0
    private var lastHudUpdateMs = 0L
    private var videoWidth = 0
    private var videoHeight = 0
        private lateinit var poseLandmarker: PoseLandmarkerWrapper

    private var frameProcessingActive = false
    private var lastFrameSubmitNs = 0L
    private var skippedFrameCount = 0

    private val inferenceThread = HandlerThread("PoseInferenceThread").apply { start() }
    private val inferenceHandler = Handler(inferenceThread.looper)
    private val frameQueue = ArrayDeque<FrameData>()
    private var inferenceScheduled = false

    private var actionCounts = mutableMapOf<String, Int>()
    private var actionScores = mutableMapOf<String, MutableList<Float>>()
    private var movementStage = MovementStage.IDLE
    private val maxAngleSamples = mutableListOf<Double>()
    private val minAngleSamples = mutableListOf<Double>()
    private var lastFrameTimestampMs = -1L
    @Volatile private var playbackPositionMs = 0L
    @Volatile private var videoDurationMs = Long.MAX_VALUE
    private val mainHandler = Handler(Looper.getMainLooper())

    private val storagePermissionLauncher = registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) {
            launchVideoPicker()
        } else {
            Toast.makeText(this, "缺少读存储权限，无法选择视频", Toast.LENGTH_SHORT).show()
        }
    }

    private val pickVideoLauncher = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        uri?.let {
            try {
                contentResolver.takePersistableUriPermission(it, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            } catch (_: Exception) {
                // 某些 ROM 会报异常但仍然能访问数据，稍后再访问
            }
            startVideoSession(it)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        logEvent("onCreate")
        enableEdgeToEdge()
        setContentView(R.layout.activity_video)
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.main)) { v, insets ->
            val systemBars = insets.getInsets(WindowInsetsCompat.Type.systemBars())
            v.setPadding(systemBars.left, systemBars.top, systemBars.right, systemBars.bottom)
            insets
        }

        bindViews()
        val packData = AppRepository.refresh(mobilePackageManager)
        showPackageInfo(packData)
        poseLandmarker = PoseLandmarkerWrapper(this)
        initializePlayer()
        // 初始化动作名称列表
        actionNames = resources.getStringArray(R.array.action_names)

        // 设置动作选择器
        setupActionSelector()

        // 移除LSTM分类器预热，使用手动动作选择
        onnxView.text = "推理后端：${poseLandmarker.delegateLabel} | 模型状态：就绪（手动选择模式）"
        btnSelectVideo.isEnabled = true
    }

    private fun bindViews() {
        packageView = findViewById(R.id.tvPackageName)
        actionView = findViewById(R.id.tvActions)
        angleView = findViewById(R.id.tvAngles)
        onnxView = findViewById(R.id.tvOnnxStatus)
        tvPredictedAction = findViewById(R.id.tvPredictedAction)
        tvConfidence = findViewById(R.id.tvConfidence)
        tvRepetitionSummary = findViewById(R.id.tvRepetitionSummary)
        tvDebugInfo = findViewById(R.id.tvDebugInfo)
        btnSelectVideo = findViewById(R.id.btnSelectVideo)
        btnToggleResolution = findViewById(R.id.btnToggleResolution)
        playerView = findViewById(R.id.playerView)
        lowPolyView = findViewById(R.id.lowPolyView)
        configureLowPolyMesh()
        overlayView = findViewById(R.id.poseOverlay)
        btnSettings = findViewById(R.id.btnToggleSettings)
        debugPanel = findViewById(R.id.debugPanel)
        switchSkeleton = findViewById(R.id.switchSkeleton)
        actionSelector = findViewById(R.id.actionSelector)

        tvPredictedAction.text = "当前动作：--"
        tvConfidence.text = "置信度：--"
        tvRepetitionSummary.text = "动作统计：--"
        overlayView.visibility = View.GONE
        debugPanel.visibility = View.GONE
        switchSkeleton.isChecked = false
        btnSelectVideo.isEnabled = true
        btnSelectVideo.setOnClickListener { handleSelectVideoClick() }
        btnToggleResolution.setOnClickListener { cycleResolution() }
        updateResolutionLabel()

        btnSettings.setOnClickListener { toggleDebugPanel() }
        switchSkeleton.setOnCheckedChangeListener { _, isChecked ->
            overlayView.visibility = if (isChecked) View.VISIBLE else View.GONE
        }
    }

    private fun configureLowPolyMesh() {
        val baseDir = File(filesDir, "lowpoly")
        val mesh = LowPolyMeshLoader.loadFromDirectory(baseDir)
            ?: LowPolyMeshLoader.loadFromAssets(assets)
            ?: LowPolyMesh.DEFAULT
        lowPolyView.setMesh(mesh)
        lowPolyView.setRenderMode(LowPolyAvatarView.RenderMode.SKELETON)
    }

    private fun handleSelectVideoClick() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.M) {
            launchVideoPicker()
            return
        }
        val permission = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            Manifest.permission.READ_MEDIA_VIDEO
        } else {
            Manifest.permission.READ_EXTERNAL_STORAGE
        }
        if (ContextCompat.checkSelfPermission(this, permission) == PackageManager.PERMISSION_GRANTED) {
            launchVideoPicker()
        } else {
            storagePermissionLauncher.launch(permission)
        }
    }

    private fun toggleDebugPanel() {
        debugPanelVisible = !debugPanelVisible
        debugPanel.visibility = if (debugPanelVisible) View.VISIBLE else View.GONE
        btnSettings.rotation = if (debugPanelVisible) 180f else 0f
    }

    private fun initializePlayer() {
        player = ExoPlayer.Builder(this).build().also { exoPlayer ->
            playerView.player = exoPlayer
            exoPlayer.addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(playbackState: Int) {
                    when (playbackState) {
                        Player.STATE_READY -> {
                            updateVideoDuration(exoPlayer)
                            if (!frameProcessingActive && videoWidth > 0 && videoHeight > 0) {
                                startFrameProcessing()
                            }
                        }
                        Player.STATE_ENDED -> {
                            tvPredictedAction.append(" (video complete)")
                            overlayView.clear()
                            stopFrameProcessing()
                        }
                    }
                }

                override fun onEvents(player: Player, events: Player.Events) {
                    if (events.contains(Player.EVENT_TIMELINE_CHANGED) ||
                        events.contains(Player.EVENT_MEDIA_ITEM_TRANSITION)) {
                        updateVideoDuration(player)
                    }
                }

                override fun onVideoSizeChanged(videoSize: VideoSize) {
                    var width = videoSize.width
                    var height = videoSize.height
                    videoRotationDeg = (videoSize.unappliedRotationDegrees % 360 + 360) % 360
                    overlayView.setInputRotationDegrees(videoRotationDeg)
                    lowPolyView.setInputRotationDegrees(videoRotationDeg)
                    if (videoRotationDeg % 180 != 0) {
                        val tmp = width
                        width = height
                        height = tmp
                    }
                    if (videoSize.pixelWidthHeightRatio != 1f) {
                        val ratio = videoSize.pixelWidthHeightRatio
                        if (ratio > 1f) {
                            width = (width * ratio).roundToInt()
                        } else if (ratio > 0f) {
                            height = (height / ratio).roundToInt()
                        }
                    }
                    videoWidth = width.coerceAtLeast(1)
                    videoHeight = height.coerceAtLeast(1)
                    updateOverlayContentBounds()
                    if (!frameProcessingActive && (player?.playbackState == Player.STATE_READY)) {
                        startFrameProcessing()
                    }
                }
            })

            // Ensure we start processing only after the first frame is rendered to the TextureView
            exoPlayer.addAnalyticsListener(object : AnalyticsListener {
                override fun onRenderedFirstFrame(
                    eventTime: AnalyticsListener.EventTime,
                    output: Any,
                    renderTimeMs: Long
                ) {
                    if (!frameProcessingActive) {
                        // Post to main to align with UI updates
                        mainHandler.post {
                            if (!frameProcessingActive) {
                                startFrameProcessing()
                            }
                        }
                    }
                }
            })
        }

        playerView.addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ ->
            updateOverlayContentBounds()
        }
    }

    private fun launchVideoPicker() {
        pickVideoLauncher.launch(arrayOf("video/*"))
    }

    private fun showPackageInfo(data: MobilePackageData) {
        packageView.text = "Package: ${data.packageDir}"
        actionView.text = data.actions.joinToString(separator = System.lineSeparator()) {
            "${it.index} ${it.chineseName} (${it.folderName})"
        }
        angleView.text = "Angles: ${AppRepository.angles.size} items"
    }

    /**
     * 设置动作选择器
     */
    private fun setupActionSelector() {
        val adapter = ArrayAdapter.createFromResource(
            this,
            R.array.action_names,
            android.R.layout.simple_spinner_item
        )
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        actionSelector.adapter = adapter

        actionSelector.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                val selectedAction = actionNames[position]
                if (selectedAction != manualAction) {
                    manualAction = selectedAction
                    tvPredictedAction.text = "当前动作：$selectedAction"
                    tvConfidence.text = "手动选择模式"
                    SessionLogger.append("VideoActivity", "手动选择动作: $selectedAction")
                    resetAngleState()
                }
            }

            override fun onNothingSelected(parent: AdapterView<*>?) {
                manualAction = null
                tvPredictedAction.text = "当前动作：--"
                tvConfidence.text = "请选择动作"
            }
        }
    }


    private fun startVideoSession(uri: Uri) {
        resetSession()
        stopFrameProcessing()
        poseLandmarker.reset()
        lastFrameTimestampMs = -1L
        videoWidth = 0
        videoHeight = 0

        videoDurationMs = Long.MAX_VALUE
        player?.apply {
            stop()
            clearMediaItems()
            setMediaItem(MediaItem.fromUri(uri))
            prepare()
            play()
        }

        playbackPositionMs = 0L
        startPlaybackPositionUpdates()
        updateOverlayContentBounds()
        playerView.post { attachTextureListener() }
    }

    private fun startFrameProcessing() {
        if (frameProcessingActive) return
        Log.d(TAG, "startFrameProcessing: videoWidth=" + videoWidth + ", videoHeight=" + videoHeight)
        frameProcessingActive = true
        lastFrameSubmitNs = 0L
        skippedFrameCount = 0
        decodeFpsCounter.reset()
        attachTextureListener()
    }

    private fun cycleResolution() {
        resolutionIndex = (resolutionIndex + 1) % resolutionSteps.size
        maxFrameEdge = resolutionSteps[resolutionIndex]
        updateResolutionLabel()
        updatePerformanceHud()
    }

    private fun updateResolutionLabel() {
        if (::btnToggleResolution.isInitialized) {
            btnToggleResolution.text = getString(R.string.res_label, maxFrameEdge)
        }
    }

    private fun updatePerformanceHud() {
        val now = SystemClock.elapsedRealtime()
        if (now - lastHudUpdateMs < 250 && totalFrameCount != 0) {
            return
        }
        lastHudUpdateMs = now
        val decodeFps = decodeFpsCounter.getFps()
        val inferenceFps = inferenceFpsCounter.getFps()
        val total = totalFrameCount
        val skipped = skippedFrameCount
        val fallbackRate = if (total > 0) (skipped * 100f / total) else 0f
        if (::tvDebugInfo.isInitialized) {
            runOnUiThread {
                tvDebugInfo.text = getString(
                    R.string.performance_template,
                    decodeFps,
                    inferenceFps,
                    fallbackRate,
                    skipped,
                    total
                )
            }
        }
    }

    private fun updateOverlayContentBounds() {
        val viewWidth = playerView.width
        val viewHeight = playerView.height
        if (viewWidth <= 0 || viewHeight <= 0) {
            overlayView.setContentBounds(0f, 0f, viewWidth.toFloat(), viewHeight.toFloat())
            lowPolyView.setContentBounds(0f, 0f, viewWidth.toFloat(), viewHeight.toFloat())
            return
        }
        val contentVideoWidth = if (videoWidth > 0) videoWidth else viewWidth
        val contentVideoHeight = if (videoHeight > 0) videoHeight else viewHeight
        if (contentVideoHeight == 0) {
            overlayView.setContentBounds(0f, 0f, viewWidth.toFloat(), viewHeight.toFloat())
            lowPolyView.setContentBounds(0f, 0f, viewWidth.toFloat(), viewHeight.toFloat())
            return
        }
        val viewAspect = viewWidth.toFloat() / viewHeight
        val videoAspect = contentVideoWidth.toFloat() / contentVideoHeight
        val contentWidth: Float
        val contentHeight: Float
        val contentLeft: Float
        val contentTop: Float
        if (videoAspect > viewAspect) {
            contentWidth = viewWidth.toFloat()
            contentHeight = viewWidth / videoAspect
            contentLeft = 0f
            contentTop = (viewHeight - contentHeight) / 2f
        } else {
            contentHeight = viewHeight.toFloat()
            contentWidth = viewHeight * videoAspect
            contentTop = 0f
            contentLeft = (viewWidth - contentWidth) / 2f
        }
        val right = contentLeft + contentWidth
        val bottom = contentTop + contentHeight
        overlayView.setContentBounds(contentLeft, contentTop, right, bottom)
        lowPolyView.setContentBounds(contentLeft, contentTop, right, bottom)
    }

    private fun attachTextureListener() {
        val current = playerView.videoSurfaceView as? TextureView
        if (current == null) {
            Log.w(TAG, "PlayerView surface is not TextureView; frame capture unavailable")
            textureListener?.let { textureView?.surfaceTextureListener = null }
            textureView = null
            textureListener = null
            return
        }
        if (textureView === current) return
        textureListener?.let { textureView?.surfaceTextureListener = null }
        val listener = object : TextureView.SurfaceTextureListener {
            override fun onSurfaceTextureAvailable(surface: SurfaceTexture, width: Int, height: Int) {}
            override fun onSurfaceTextureSizeChanged(surface: SurfaceTexture, width: Int, height: Int) {}
            override fun onSurfaceTextureDestroyed(surface: SurfaceTexture): Boolean {
                if (textureView === current) {
                    textureView = null
                    textureListener = null
                }
                return false
            }
            override fun onSurfaceTextureUpdated(surface: SurfaceTexture) {
                onTextureFrameUpdated(current)
            }
        }
        textureView = current
        textureListener = listener
        current.surfaceTextureListener = listener
    }

    private fun onTextureFrameUpdated(view: TextureView) {
        if (!frameProcessingActive) return
        val nowNs = System.nanoTime()
        if (nowNs - lastFrameSubmitNs < FRAME_THROTTLE_NS) {
            skippedFrameCount++
            return
        }
        if (isInferenceBusy()) {
            skippedFrameCount++
            updatePerformanceHud()
            return
        }
        val positionMs = player?.currentPosition ?: return
        val captureStart = System.nanoTime()
        val bitmap = view.bitmap ?: return
        val scaled = scaleBitmapIfNeeded(bitmap)
        val timestampUs = max(0L, positionMs * 1_000L)
        val mpImage = BitmapImageBuilder(scaled).build()
        val releaseAction = {
            if (!scaled.isRecycled) scaled.recycle()
            if (scaled !== bitmap && !bitmap.isRecycled) bitmap.recycle()
        }
        submitFrame(
            FrameData(
                mpImage = mpImage,
                timestampUs = timestampUs,
                release = releaseAction,
            )
        )
        decodeFpsCounter.onFrame()
        totalFrameCount++
        lastFrameTimestampMs = timestampUs / 1_000L
        lastFrameSubmitNs = nowNs
        PerfTracer.tick("t_in", (System.nanoTime() - captureStart) / 1_000_000.0)
        updatePerformanceHud()
    }

    private fun isInferenceBusy(): Boolean = synchronized(frameQueue) {
        inferenceScheduled || frameQueue.isNotEmpty()
    }

    private fun scaleBitmapIfNeeded(bitmap: Bitmap): Bitmap {
        val maxEdge = maxFrameEdge
        if (maxEdge <= 0) return bitmap
        val width = bitmap.width
        val height = bitmap.height
        val maxDim = max(width, height)
        if (maxDim <= maxEdge) return bitmap
        val scale = maxEdge.toFloat() / maxDim
        val newWidth = max(1, (width * scale).roundToInt())
        val newHeight = max(1, (height * scale).roundToInt())
        return Bitmap.createScaledBitmap(bitmap, newWidth, newHeight, true)
    }

    private fun stopFrameProcessing() {
        if (!frameProcessingActive) return
        frameProcessingActive = false
        stopPlaybackPositionUpdates()
        clearFrameQueue()
        lastFrameSubmitNs = 0L
        runOnUiThread {
            overlayView.clear()
            lowPolyView.clear()
        }
    }

    private fun submitFrame(frameData: FrameData) {
        var shouldSchedule = false
        synchronized(frameQueue) {
            if (frameQueue.size >= FRAME_QUEUE_CAPACITY) {
                val dropped = frameQueue.removeFirst()
                dropped.release()
            }
            frameQueue.addLast(frameData)
            if (!inferenceScheduled) {
                inferenceScheduled = true
                shouldSchedule = true
            }
        }
        if (shouldSchedule) {
            inferenceHandler.post(processNextFrameRunnable)
        }
    }

    private val processNextFrameRunnable = object : Runnable {
        override fun run() {
            val frameData: FrameData? = synchronized(frameQueue) {
                if (frameQueue.isEmpty()) {
                    inferenceScheduled = false
                    null
                } else {
                    while (frameQueue.size > 1) {
                        val dropped = frameQueue.removeFirst()
                        dropped.release()
                    }
                    frameQueue.removeFirst()
                }
            }

            if (frameData == null) return

            processFrame(frameData)

            val hasMore = synchronized(frameQueue) { frameQueue.isNotEmpty() }
            if (hasMore) {
                inferenceHandler.post(this)
            } else {
                synchronized(frameQueue) { inferenceScheduled = false }
            }
        }
    }

    private fun processFrame(frameData: FrameData) {
        val timestampMs = frameData.timestampUs / 1_000L

        // 更新自适应角度调整器的帧率统计
        adaptiveAngleAdjuster.updateFrameRate(timestampMs)

        try {
            if (DEBUG_FRAME_LOGS) {
                Log.d(TAG, "Processing frame: timestampMs=" + timestampMs + ", playbackPos=" + playbackPositionMs + ", diff=" + (timestampMs - playbackPositionMs) + "ms")
            }
            val inferStart = System.nanoTime()
            val result = poseLandmarker.detect(frameData.mpImage, frameData.timestampUs)
            val inferDurationMs = (System.nanoTime() - inferStart) / 1_000_000.0
            lastInferenceMs = inferDurationMs
            inferenceFpsCounter.onFrame()
            PerfTracer.tick("t_inf", inferDurationMs)

            val normalized = result.landmarks().firstOrNull()
            updateOverlay(normalized)
            if (normalized == null || normalized.isEmpty()) {
                Log.w(TAG, "No pose landmarks detected at $timestampMs ms (delegate=${poseLandmarker.delegateLabel})")
                if (DEBUG_FRAME_LOGS) {
                    SessionLogger.append("VideoActivity", "No pose landmarks detected at $timestampMs ms (delegate=${poseLandmarker.delegateLabel})")
                }
            }
            // 处理姿态检测和角度计算（仅当选择了手动动作时）
            if (normalized != null && normalized.size >= POSE_LANDMARK_COUNT && manualAction != null) {
                processLandmarksForAngleCounting(normalized)
            }
        } catch (t: Throwable) {
            Log.e(TAG, "Frame processing failed", t)
        } finally {
            frameData.release()
            updatePerformanceHud()
        }
    }

    private fun clearFrameQueue() {
        synchronized(frameQueue) {
            frameQueue.forEach { data ->
                data.release()
            }
            frameQueue.clear()
            inferenceScheduled = false
        }
        inferenceHandler.removeCallbacksAndMessages(null)
    }

    private fun resetSession() {
        actionCounts = mutableMapOf()
        actionScores = mutableMapOf()
        movementStage = MovementStage.IDLE
        maxAngleSamples.clear()
        minAngleSamples.clear()
        clearFrameQueue()
        totalFrameCount = 0
        skippedFrameCount = 0
        decodeFpsCounter.reset()
        inferenceFpsCounter.reset()
        lastHudUpdateMs = 0L
        updatePerformanceHud()
        runOnUiThread {
            tvPredictedAction.text = "当前动作：--"
            tvConfidence.text = "置信度：--"
            tvRepetitionSummary.text = "动作统计：--"
            overlayView.clear()
            lowPolyView.clear()
        }
    }

    private fun updateOverlay(landmarks: List<NormalizedLandmark>?) {
        runOnUiThread {
            lowPolyView.updateLandmarks(landmarks)
            overlayView.updateLandmarks(landmarks)
        }
    }

    
    
    private fun processLandmarksForAngleCounting(landmarks: List<NormalizedLandmark>) {
        val actionName = manualAction ?: return

        val originalAngleSetting = AppRepository.angles[actionName]
        if (originalAngleSetting == null) {
            SessionLogger.append("VideoActivity", "未找到角度设置: $actionName")
            return
        }

        // 禁用自适应角度调整，直接使用原始阈值
        // val adjustedAngleSetting = adaptiveAngleAdjuster.adjustAngleSetting(originalAngleSetting)
        processAngleCounting(actionName, originalAngleSetting, landmarks, originalAngleSetting)
    }

    private fun processAngleCounting(actionName: String, angleSetting: AngleSetting, landmarks: List<NormalizedLandmark>, originalAngleSetting: AngleSetting) {
        val jointNames = angleSetting.jointPoints
        if (jointNames.isEmpty()) return

        val indices = jointNames.mapNotNull { LANDMARK_INDEX[it] }
        if (indices.size != jointNames.size) return

        // 记录识别模式
        if (DEBUG_FRAME_LOGS) {
            Log.d(TAG, "动作: $actionName, 关节点数: ${jointNames.size}, 模式: ${when(jointNames.size) {
                1 -> "1点-高度"
                2 -> "2点-高度差"
                3 -> "3点-角度"
                4 -> "4点-夹角"
                else -> "未知"
            }}, 关节点: $jointNames")
        }

        // 支持1点、2点、3点、4点模式
        val angle = when (jointNames.size) {
            1 -> {
                val point = landmarks.getOrNull(indices[0]) ?: return
                calculateSinglePointHeight(point)
            }
            2 -> {
                val point1 = landmarks.getOrNull(indices[0]) ?: return
                val point2 = landmarks.getOrNull(indices[1]) ?: return
                calculateTwoPointHeightDiff(point1, point2)
            }
            3 -> {
                val start = landmarks.getOrNull(indices[0]) ?: return
                val middle = landmarks.getOrNull(indices[1]) ?: return
                val end = landmarks.getOrNull(indices[2]) ?: return
                calculateThreePointAngle(start, middle, end)
            }
            4 -> {
                val p1 = landmarks.getOrNull(indices[0]) ?: return
                val p2 = landmarks.getOrNull(indices[1]) ?: return
                val p3 = landmarks.getOrNull(indices[2]) ?: return
                val p4 = landmarks.getOrNull(indices[3]) ?: return
                calculateFourPointAngle(p1, p2, p3, p4)
            }
            else -> return
        }

        if (angle.isNaN()) return

        // 添加详细日志记录到SessionLogger用于日志查看器显示
        val angleInfo = if (angleSetting.minAngle != originalAngleSetting.minAngle || angleSetting.maxAngle != originalAngleSetting.maxAngle) {
            "原始角度: ${"%.2f".format(angle)}, 原始阈值: ${originalAngleSetting.minAngle}-${originalAngleSetting.maxAngle}, 调整后阈值: ${angleSetting.minAngle}-${angleSetting.maxAngle}, 动作: $actionName"
        } else {
            "原始角度: ${"%.2f".format(angle)}, 阈值范围: ${angleSetting.minAngle}-${angleSetting.maxAngle}, 动作: $actionName"
        }
        if (DEBUG_FRAME_LOGS) {
            SessionLogger.append("VideoActivity", angleInfo)
        }

        // 添加阈值比较日志
        if (DEBUG_FRAME_LOGS) {
            Log.d(TAG, "计算值=${"%.2f".format(angle)}, max阈值=${angleSetting.maxAngle}, min阈值=${angleSetting.minAngle}, 当前状态=$movementStage")
        }

        if (angle >= angleSetting.maxAngle) {
            if (movementStage != MovementStage.UP) {
                movementStage = MovementStage.UP
                maxAngleSamples.clear()
                SessionLogger.append("VideoActivity", "检测到上升阶段，角度: ${"%.2f".format(angle)}, 动作: $actionName")
            }
            maxAngleSamples.add(angle)
        } else if (angle <= angleSetting.minAngle && movementStage == MovementStage.UP) {
            movementStage = MovementStage.DOWN
            minAngleSamples.add(angle)

            val currentMax = maxAngleSamples.maxOrNull() ?: angle
            val currentMin = minAngleSamples.minOrNull() ?: angle
            val scoreRaw = 100.0 - (angleSetting.minAngle - currentMin) - (currentMax - angleSetting.maxAngle)
            val score = scoreRaw.coerceIn(0.0, 100.0)

            val count = actionCounts.getOrDefault(actionName, 0) + 1
            actionCounts[actionName] = count
            actionScores.getOrPut(actionName) { mutableListOf() }.add(score.toFloat())

            updateRepetitionSummary()

            SessionLogger.append("VideoActivity", "完成一次 $actionName 计数，角度: ${"%.2f".format(angle)}, 最大角度: ${"%.2f".format(currentMax)}, 得分: ${"%.1f".format(score)}")

            maxAngleSamples.clear()
            minAngleSamples.clear()
        }
    }

    private fun resetAngleState() {
        movementStage = MovementStage.IDLE
        maxAngleSamples.clear()
        minAngleSamples.clear()
    }

    /**
     * 1点模式：单点高度测量
     */
    private fun calculateSinglePointHeight(point: NormalizedLandmark): Double {
        // Y坐标转换为高度百分比（Y轴从上到下，所以用1减去）
        return (1.0 - point.y()) * 100.0
    }

    /**
     * 2点模式：高度差测量（仅计算Y轴差值）
     */
    private fun calculateTwoPointHeightDiff(point1: NormalizedLandmark, point2: NormalizedLandmark): Double {
        // 只计算Y轴高度差，转换为百分比
        val heightDiff = abs(point1.y() - point2.y()).toDouble() * 100.0
        if (DEBUG_FRAME_LOGS) {
            Log.d(TAG, "2点模式计算: point1.y=${point1.y()}, point2.y=${point2.y()}, heightDiff=$heightDiff")
        }
        return heightDiff
    }

    /**
     * 3点模式：三点角度测量
     */
    private fun calculateThreePointAngle(a: NormalizedLandmark, b: NormalizedLandmark, c: NormalizedLandmark): Double {
        val ab = atan2((a.y() - b.y()).toDouble(), (a.x() - b.x()).toDouble())
        val cb = atan2((c.y() - b.y()).toDouble(), (c.x() - b.x()).toDouble())
        var angle = abs((cb - ab) * 180.0 / PI)
        if (angle > 180.0) {
            angle = 360.0 - angle
        }
        return angle
    }

    /**
     * 4点模式：双线段夹角测量
     * 线段1: p1 -> p2
     * 线段2: p3 -> p4
     */
    private fun calculateFourPointAngle(
        p1: NormalizedLandmark,
        p2: NormalizedLandmark,
        p3: NormalizedLandmark,
        p4: NormalizedLandmark
    ): Double {
        // 计算两条向量
        val vec1x = p2.x() - p1.x()
        val vec1y = p2.y() - p1.y()
        val vec2x = p4.x() - p3.x()
        val vec2y = p4.y() - p3.y()

        // 计算向量的模长
        val norm1 = kotlin.math.sqrt((vec1x * vec1x + vec1y * vec1y).toDouble())
        val norm2 = kotlin.math.sqrt((vec2x * vec2x + vec2y * vec2y).toDouble())

        // 避免除零错误
        if (norm1 < 0.001 || norm2 < 0.001) {
            return 0.0
        }

        // 计算点积
        val dotProduct = (vec1x * vec2x + vec1y * vec2y).toDouble()

        // 计算余弦值并限制在[-1, 1]范围内
        val cosAngle = (dotProduct / (norm1 * norm2)).coerceIn(-1.0, 1.0)

        // 计算角度（弧度转角度）
        return kotlin.math.acos(cosAngle) * 180.0 / PI
    }

    private fun updateRepetitionSummary() {
        val summary = if (actionCounts.isEmpty()) {
            "动作统计：--"
        } else {
            actionCounts.entries.sortedBy { it.key }.joinToString(separator = System.lineSeparator()) { entry ->
                val actionName = entry.key
                val count = entry.value
                val scores = actionScores[actionName] ?: emptyList()
                val avgScore = if (scores.isNotEmpty()) scores.average() else 0.0
                String.format(Locale.CHINA, "%s：%d 次 (平均得分 %.1f)", actionName, count, avgScore)
            }
        }
        runOnUiThread { tvRepetitionSummary.text = summary }
    }

    override fun onDestroy() {
        super.onDestroy()
        stopFrameProcessing()
        player?.release()
        player = null
        inferenceThread.quitSafely()
        textureListener?.let { textureView?.surfaceTextureListener = null }
        textureListener = null
        textureView = null
        if (::poseLandmarker.isInitialized) poseLandmarker.close()
    }

    private fun updateVideoDuration(player: Player) {
        val duration = player.duration
        if (duration != C.TIME_UNSET && duration >= 0) {
            videoDurationMs = duration
        }
    }

    private fun startPlaybackPositionUpdates() {
        mainHandler.removeCallbacks(playbackPositionRunnable)
        mainHandler.post(playbackPositionRunnable)
    }

    private fun stopPlaybackPositionUpdates() {
        mainHandler.removeCallbacks(playbackPositionRunnable)
    }

    private val playbackPositionRunnable = object : Runnable {
        override fun run() {
            playbackPositionMs = player?.currentPosition ?: playbackPositionMs
            // update ~60fps to reduce lag between playback and overlay
            mainHandler.postDelayed(this, 16L)
        }
    }

    private data class FrameData(
        val mpImage: MPImage,
        val timestampUs: Long,
        val release: () -> Unit,
    )

    private enum class MovementStage { IDLE, UP, DOWN }

    companion object {
        private val LANDMARK_INDEX = mapOf(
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
        private const val TAG = "VideoActivity"
        private const val POSE_LANDMARK_COUNT = 33
        private const val FRAME_THROTTLE_NS = 33_000_000L
        private const val FRAME_QUEUE_CAPACITY = 2
        private const val DEBUG_FRAME_LOGS = false
        private const val CONFIDENCE_THRESHOLD = 0.7f
        private const val STABLE_FRAME_THRESHOLD = 3
        private val FLOAT_ZERO_FEATURE = floatArrayOf(0f, 0f, 0f)
    }
}
