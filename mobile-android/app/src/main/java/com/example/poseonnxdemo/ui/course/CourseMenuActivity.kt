@file:OptIn(androidx.camera.core.ExperimentalGetImage::class)
package com.example.poseonnxdemo.ui.course

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.RectF
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.os.VibrationEffect
import android.os.Vibrator
import android.view.View
import android.view.ViewTreeObserver
import android.widget.ImageButton
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.annotation.MainThread
import androidx.appcompat.app.AppCompatActivity
import androidx.camera.core.CameraSelector
import androidx.camera.core.ExperimentalGetImage
import androidx.camera.core.ImageAnalysis
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.lifecycle.lifecycleScope
import com.example.poseonnxdemo.R
import com.example.poseonnxdemo.data.AppRepository
import com.example.poseonnxdemo.data.MobilePackageManager
import com.example.poseonnxdemo.data.UserPreferences
import com.google.mediapipe.framework.image.MPImage
import com.google.mediapipe.framework.image.MediaImageBuilder
import com.google.mediapipe.tasks.components.containers.NormalizedLandmark
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarker
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarkerResult
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.util.Locale
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.math.roundToInt

@OptIn(ExperimentalGetImage::class)
class CourseMenuActivity : AppCompatActivity() {

    // ✅ UI 组件
    private lateinit var cameraPreview: PreviewView
    private lateinit var cameraExecutor: ExecutorService
    private lateinit var handCursorView: HandCursorView
    private lateinit var recyclerView: androidx.recyclerview.widget.RecyclerView
    private lateinit var adapter: CourseActionAdapter

    // ✅ 悬停检测器（右手光标悬停3秒进入）
    private lateinit var hoverDetector: HoverDetector

    // 相机和手部检测
    private var handLandmarker: HandLandmarker? = null
    private var cameraProvider: ProcessCameraProvider? = null
    @Volatile
    private var handLandmarkerReady = false
    private val mainHandler = Handler(Looper.getMainLooper())
    private var lastProcessTimestamp = 0L
    private var isFrontCamera = true

    // ✅ 课程动作列表
    private var courseActions: List<CourseAction> = emptyList()

    // ✅ 当前悬停的卡片索引
    private var currentHoverIndex: Int = -1

    // ✅ 光标拖动滚动相关
    private var lastCursorY: Float = 0f
    private var lastScrollTime: Long = 0L
    private val scrollHandler = Handler(Looper.getMainLooper())
    private var isAutoScrolling = false

    private val mobilePackageManager by lazy { MobilePackageManager(assets, filesDir) }

    private val cameraPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) {
                startCamera()
            } else {
                Toast.makeText(
                    this,
                    "Camera permission is required for gesture control",
                    Toast.LENGTH_LONG
                ).show()
                finish()
            }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // ✅ 强制竖屏设置
        requestedOrientation = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_PORTRAIT

        WindowCompat.setDecorFitsSystemWindows(window, false)
        WindowInsetsControllerCompat(window, window.decorView).apply {
            hide(WindowInsetsCompat.Type.statusBars())
            systemBarsBehavior =
                WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        }

        setContentView(R.layout.activity_course_menu)

        // ✅ 初始化 UI 组件
        cameraExecutor = Executors.newSingleThreadExecutor()
        cameraPreview = findViewById(R.id.cameraPreview)
        handCursorView = findViewById(R.id.handCursorView)
        recyclerView = findViewById(R.id.recyclerViewCourses)

        // ✅ 初始化悬停检测器（3秒触发）
        hoverDetector = HoverDetector(hoverDurationMs = 3000L)

        // 设置 RecyclerView
        recyclerView.layoutManager = androidx.recyclerview.widget.LinearLayoutManager(this)

        // 加载课程动作列表
        lifecycleScope.launch(Dispatchers.IO) {
            if (AppRepository.get() == null) {
                AppRepository.refresh(mobilePackageManager)
            }
            mainHandler.post {
                courseActions = loadCourseActions()
                setupRecyclerView()
            }
        }

        setupBackButton()
        setupDebugModeButton()
        if (CAMERA_GESTURE_ENABLED) {
            initializeHandLandmarkerAsync()
            ensureCameraPermission()
        } else {
            disableCameraGestureControls()
        }
    }

    override fun onDestroy() {
        cameraProvider?.unbindAll()
        handLandmarker?.close()
        cameraExecutor.shutdown()
        super.onDestroy()
    }

    // ✅ 设置 RecyclerView 和 Adapter
    private fun setupRecyclerView() {
        if (courseActions.isEmpty()) return

        adapter = CourseActionAdapter(courseActions) { action ->
            openTraining(action)
        }
        recyclerView.adapter = adapter
    }

    private fun setupBackButton() {
        val backView = findViewById<ImageButton>(R.id.btnBack)
        backView.isClickable = true
        backView.setOnClickListener { finish() }
    }

    private fun setupDebugModeButton() {
        val btnDebugMode = findViewById<android.widget.Button>(R.id.btnDebugMode)

        // 更新按钮状态
        updateDebugModeButton(btnDebugMode)

        // 点击切换调试模式
        btnDebugMode.setOnClickListener {
            val currentMode = UserPreferences.isDebugMode(this)
            val newMode = !currentMode
            UserPreferences.setDebugMode(this, newMode)

            updateDebugModeButton(btnDebugMode)

            val message = if (newMode) {
                "🔧 调试模式已开启"
            } else {
                "调试模式已关闭"
            }
            Toast.makeText(this, message, Toast.LENGTH_SHORT).show()
        }
    }

    private fun disableCameraGestureControls() {
        handLandmarkerReady = false
        cameraPreview.visibility = View.GONE
        handCursorView.visibility = View.GONE
        findViewById<TextView>(R.id.tvHint).text = "点击卡片进入训练"
    }

    private fun updateDebugModeButton(button: android.widget.Button) {
        val isDebugMode = UserPreferences.isDebugMode(this)
        if (isDebugMode) {
            button.text = "调试：ON"
            button.backgroundTintList = android.content.res.ColorStateList.valueOf(0xFF00AA00.toInt())
        } else {
            button.text = "调试模式"
            button.backgroundTintList = android.content.res.ColorStateList.valueOf(0xFF555555.toInt())
        }
    }

    private fun ensureCameraPermission() {
        val granted = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

        if (granted) {
            startCamera()
        } else {
            cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    private fun initializeHandLandmarkerAsync() {
        handLandmarkerReady = false
        cameraExecutor.execute {
            try {
                val landmarker = createHandLandmarker()
                mainHandler.post {
                    handLandmarker = landmarker
                    handLandmarkerReady = true
                }
            } catch (t: Throwable) {
                mainHandler.post {
                    Toast.makeText(
                        this,
                        "Gesture detection is unavailable on this device",
                        Toast.LENGTH_LONG
                    ).show()
                }
            }
        }
    }

    private fun createHandLandmarker(): HandLandmarker {
        val baseOptions = BaseOptions.builder()
            .setModelAssetPath("models/hand_landmarker.task")
            .build()

        val options = HandLandmarker.HandLandmarkerOptions.builder()
            .setBaseOptions(baseOptions)
            .setRunningMode(RunningMode.LIVE_STREAM)
            .setNumHands(2)
            .setMinHandDetectionConfidence(0.5f)
            .setMinHandPresenceConfidence(0.5f)
            .setMinTrackingConfidence(0.5f)
            .setResultListener(::onHandResult)
            .build()

        return HandLandmarker.createFromOptions(this, options)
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
        val cameraSelector = selectAvailableCamera(provider) ?: run {
            Toast.makeText(
                this,
                "No compatible camera is available on this device",
                Toast.LENGTH_LONG
            ).show()
            return
        }

        val preview = androidx.camera.core.Preview.Builder().build().also {
            it.setSurfaceProvider(cameraPreview.surfaceProvider)
        }

        val analysis = ImageAnalysis.Builder()
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
            .build()

        analysis.setAnalyzer(cameraExecutor) { proxy ->
            processImageProxy(proxy)
        }

        provider.bindToLifecycle(
            this,
            cameraSelector,
            preview,
            analysis
        )
    }

    private fun selectAvailableCamera(provider: ProcessCameraProvider): CameraSelector? {
        val preferred = if (isFrontCamera) {
            CameraSelector.DEFAULT_FRONT_CAMERA
        } else {
            CameraSelector.DEFAULT_BACK_CAMERA
        }
        val fallback = if (isFrontCamera) {
            CameraSelector.DEFAULT_BACK_CAMERA
        } else {
            CameraSelector.DEFAULT_FRONT_CAMERA
        }
        return when {
            provider.hasCamera(preferred) -> preferred
            provider.hasCamera(fallback) -> fallback
            else -> null
        }
    }

    @OptIn(ExperimentalGetImage::class)
    private fun processImageProxy(proxy: androidx.camera.core.ImageProxy) {
        val image = proxy.image
        if (image == null) {
            proxy.close()
            return
        }

        val now = SystemClock.uptimeMillis()
        if (now - lastProcessTimestamp < PROCESS_INTERVAL_MS) {
            proxy.close()
            return
        }
        lastProcessTimestamp = now

        if (!handLandmarkerReady) {
            proxy.close()
            return
        }

        val timestampNs = proxy.imageInfo.timestamp
        val timestampUs = if (timestampNs > 0L) {
            TimeUnit.NANOSECONDS.toMicros(timestampNs)
        } else {
            TimeUnit.MILLISECONDS.toMicros(SystemClock.elapsedRealtime())
        }

        val mpImage = MediaImageBuilder(image).build()

        try {
            handLandmarker?.detectAsync(mpImage, timestampUs)
        } catch (_: Throwable) {
            // ignore - 手势检测失败不影响主流程
        }
        proxy.close()
    }

    private fun onHandResult(result: HandLandmarkerResult, @Suppress("UNUSED_PARAMETER") input: MPImage) {
        if (result.landmarks().isEmpty()) {
            mainHandler.post {
                handCursorView.hideHand()
                hoverDetector.onHandLost()
            }
            return
        }

        val handIndex = selectPreferredHand(result)
        // ✅ 如果没有检测到右手（返回-1），当作没有手处理
        if (handIndex !in result.landmarks().indices) {
            mainHandler.post {
                handCursorView.hideHand()
                hoverDetector.onHandLost()
            }
            return
        }
        val landmarks = result.landmarks()[handIndex]
        if (landmarks.isEmpty()) return

        // ✅ 计算整个右手的中心位置（使用所有关键点的平均值）
        val handCenter = calculateHandCenter(landmarks)

        mainHandler.post {
            // 简单直接的坐标转换
            val rawX = handCenter.first
            val rawY = handCenter.second

            val displayMetrics = resources.displayMetrics
            val screenWidth = displayMetrics.widthPixels.toFloat()
            val screenHeight = displayMetrics.heightPixels.toFloat()

            // 竖屏模式下的坐标映射（前置摄像头）
            // rawX (0->1 左到右) 映射到屏幕 Y，反转 (1->0 下到上)
            // rawY (0->1 上到下) 映射到屏幕 X，反转 (1->0 左到右，因为前置镜像)
            val screenX = (1f - rawY) * screenWidth
            val screenY = (1f - rawX) * screenHeight

            // 更新光标位置
            handCursorView.updateHandPosition(screenX, screenY)

            // ✅ 处理光标拖动滚动
            handleCursorScroll(screenY)

            // 检测光标悬停在哪个卡片上
            val hoveredIndex = findHoveredCardIndex(screenX, screenY)

            if (hoveredIndex >= 0) {
                // 如果悬停的卡片改变了，重置悬停检测器
                if (hoveredIndex != currentHoverIndex) {
                    currentHoverIndex = hoveredIndex
                    hoverDetector.reset()
                }

                // 获取当前悬停卡片的屏幕坐标
                val cardRect = getCardRectAt(hoveredIndex)
                if (cardRect != null) {
                    // 检测悬停
                    if (hoverDetector.updatePosition(screenX, screenY, cardRect)) {
                        // 悬停3秒完成，进入训练
                        onHoverComplete(hoveredIndex)
                    }

                    // 更新悬停进度到光标视图
                    val progress = hoverDetector.getHoverProgress()
                    handCursorView.updateHoverProgress(progress)
                }
            } else {
                // 没有悬停在任何卡片上
                if (currentHoverIndex >= 0) {
                    currentHoverIndex = -1
                    hoverDetector.reset()
                }
                // 重置进度显示
                handCursorView.updateHoverProgress(0f)
            }
        }
    }

    // ✅ 计算手部中心位置（所有关键点的平均值）
    private fun calculateHandCenter(landmarks: List<NormalizedLandmark>): Pair<Float, Float> {
        var sumX = 0f
        var sumY = 0f
        landmarks.forEach { landmark ->
            sumX += landmark.x()
            sumY += landmark.y()
        }
        val centerX = sumX / landmarks.size
        val centerY = sumY / landmarks.size
        return Pair(centerX, centerY)
    }

    // ✅ 处理光标拖动滚动
    private fun handleCursorScroll(currentY: Float) {
        val displayMetrics = resources.displayMetrics
        val screenHeight = displayMetrics.heightPixels

        // 定义滚动触发区域（屏幕顶部和底部各 25%）
        val scrollZoneHeight = screenHeight * 0.25f
        val topScrollZone = scrollZoneHeight
        val bottomScrollZone = screenHeight - scrollZoneHeight

        when {
            // 光标在底部区域 - 向下滚动列表
            currentY > bottomScrollZone -> {
                val scrollSpeed = (currentY - bottomScrollZone) / scrollZoneHeight
                // 提高滚动速度：基础速度 80，最大 120 像素
                val scrollAmount = (scrollSpeed * 80).toInt().coerceIn(10, 120)
                recyclerView.smoothScrollBy(0, scrollAmount)
                isAutoScrolling = true
            }
            // 光标在顶部区域 - 向上滚动列表
            currentY < topScrollZone -> {
                val scrollSpeed = (topScrollZone - currentY) / scrollZoneHeight
                // 提高滚动速度：基础速度 80，最大 120 像素
                val scrollAmount = (scrollSpeed * 80).toInt().coerceIn(10, 120)
                recyclerView.smoothScrollBy(0, -scrollAmount)
                isAutoScrolling = true
            }
            // 光标在中间区域 - 停止滚动
            else -> {
                isAutoScrolling = false
            }
        }

        lastCursorY = currentY
        lastScrollTime = SystemClock.uptimeMillis()
    }

    private fun selectPreferredHand(result: HandLandmarkerResult): Int {
        val handedness = result.handednesses()
        if (handedness == null || handedness.isEmpty()) return -1  // ✅ 没有手势信息，返回 -1
        val rightIndex = handedness.indexOfFirst { entries ->
            entries.any { it.categoryName().equals("Right", ignoreCase = true) }
        }
        return rightIndex  // ✅ 只返回右手索引，如果没有右手返回 -1（不使用左手）
    }

    // ✅ 查找光标悬停在哪个卡片上
    private fun findHoveredCardIndex(x: Float, y: Float): Int {
        for (i in courseActions.indices) {
            val rect = getCardRectAt(i)
            if (rect != null && rect.contains(x, y)) {
                return i
            }
        }
        return -1
    }

    // ✅ 获取指定索引卡片的屏幕坐标矩形
    private fun getCardRectAt(index: Int): RectF? {
        if (!::adapter.isInitialized) return null

        val viewHolder = recyclerView.findViewHolderForAdapterPosition(index) ?: return null
        val cardView = viewHolder.itemView.findViewById<View>(R.id.cardRoot) ?: return null

        val location = IntArray(2)
        cardView.getLocationOnScreen(location)
        return RectF(
            location[0].toFloat(),
            location[1].toFloat(),
            (location[0] + cardView.width).toFloat(),
            (location[1] + cardView.height).toFloat()
        )
    }

    // ✅ 悬停完成后进入训练
    private fun onHoverComplete(index: Int) {
        if (index in courseActions.indices) {
            vibrateStrong()
            val action = courseActions[index]
            openTraining(action)
        }
    }


    private fun openTraining(action: CourseAction) {
        val courseId = resolveCourseId()
        UserPreferences.setLastCourseId(this, courseId)
        val intent = Intent(this, CourseTrainingActivityComplete::class.java).apply {
            putExtra("EXTRA_ACTION_ID", action.id)
            putExtra("EXTRA_ACTION_INDEX", action.actionIndex)
            putExtra("EXTRA_ACTION_TITLE", action.title)
            putExtra("EXTRA_ACTION_SUBTITLE", action.subtitle)
            putExtra("EXTRA_COURSE_ID", courseId)
        }
        startActivity(intent)
    }

    private fun resolveCourseId(): String {
        // 从 UserPreferences 读取缓存的 courseId
        val cachedId = UserPreferences.getLastCourseId(this)
        if (cachedId != null) {
            // 确保缓存的 courseId 包含 courses/ 前缀
            return if (cachedId.startsWith("courses/")) {
                cachedId
            } else {
                "courses/$cachedId"
            }
        }

        // 没有缓存，从 assets 读取
        return try {
            val courseFolder = assets.list("courses")?.firstOrNull { it.isNotBlank() }
                ?: "course_20251019051456_0_combined"
            "courses/$courseFolder"
        } catch (t: Throwable) {
            "courses/course_20251019051456_0_combined"
        }
    }

    private fun loadCourseActions(): List<CourseAction> {
        val courseId = resolveCourseId()
        return runCatching {
            val manifestText = assets.open("$courseId/course_manifest.json")
                .bufferedReader()
                .use { it.readText() }
            val root = JSONObject(manifestText)
            val actionsJson = root.getJSONArray("actions")
            val actions = (0 until actionsJson.length())
                .map { actionsJson.getJSONObject(it) }
                .sortedWith(compareBy<JSONObject> { it.optInt("order", 0) }.thenBy { it.optInt("index", 0) })
            val title = root.optString("course_name").takeIf { it.isNotBlank() } ?: "课程训练"
            val subtitle = actions.joinToString(" → ") { action ->
                val name = action.optString("action_name", action.optString("name", "动作"))
                val sets = action.optInt("sets", 1).coerceAtLeast(1)
                val targetCount = action.optInt("target_count", 0)
                if (targetCount > 0) {
                    "$name${targetCount}×${sets}组"
                } else {
                    "$name${sets}组"
                }
            }
            listOf(CourseAction(0, title, subtitle, 0))
        }.getOrElse {
            listOf(CourseAction(0, "课程训练", "按桌面端导出的课程顺序开始训练", 0))
        }
    }

    private fun vibrateLight() {
        if (!UserPreferences.isVibrationEnabled(this)) return
        val vibrator = ContextCompat.getSystemService(this, Vibrator::class.java) ?: return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val amplitude = VibrationEffect.DEFAULT_AMPLITUDE / 2
            // 确保振幅值在有效范围内
            val safeAmplitude = if (amplitude > 0 && amplitude <= 255) amplitude else VibrationEffect.DEFAULT_AMPLITUDE
            vibrator.vibrate(
                VibrationEffect.createOneShot(20, safeAmplitude)
            )
        } else {
            @Suppress("DEPRECATION")
            vibrator.vibrate(20)
        }
    }

    private fun vibrateStrong() {
        if (!UserPreferences.isVibrationEnabled(this)) return
        val vibrator = ContextCompat.getSystemService(this, Vibrator::class.java) ?: return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            vibrator.vibrate(
                VibrationEffect.createOneShot(50, VibrationEffect.DEFAULT_AMPLITUDE)
            )
        } else {
            @Suppress("DEPRECATION")
            vibrator.vibrate(50)
        }
    }

    companion object {
        private const val CAMERA_GESTURE_ENABLED = false
        private const val PROCESS_INTERVAL_MS = 50L  // 20fps，提高稳定性
    }
}
