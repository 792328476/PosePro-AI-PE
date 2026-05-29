@file:OptIn(androidx.camera.core.ExperimentalGetImage::class)

package com.example.poseonnxdemo.ui.course

import android.Manifest
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.View
import android.widget.Button
import android.widget.ImageView
import android.widget.TextView
import android.widget.Toast
import androidx.camera.core.CameraSelector
import androidx.camera.core.ExperimentalGetImage
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.example.poseonnxdemo.R
import com.example.poseonnxdemo.pose.LivePoseLandmarker
import com.example.poseonnxdemo.pose.PoseLandmarkerWrapper
import com.example.poseonnxdemo.pose.PoseOverlayView
import com.google.mediapipe.framework.image.BitmapImageBuilder
import com.google.mediapipe.framework.image.MediaImageBuilder
import com.google.mediapipe.tasks.components.containers.NormalizedLandmark
import java.util.Locale
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.sqrt

class CourseCalibrationActivity : AppCompatActivity() {

    private lateinit var levelStep: View
    private lateinit var bodyStep: View
    private lateinit var levelIndicator: LevelIndicatorView
    private lateinit var bodyCameraPreview: PreviewView
    private lateinit var bodyCalibrationTestImage: ImageView
    private lateinit var bodyPoseOverlay: PoseOverlayView
    private lateinit var tvLevelStatus: TextView
    private lateinit var tvLevelAngles: TextView
    private lateinit var tvBodyCalibrationStatus: TextView
    private lateinit var btnLevelNext: Button
    private lateinit var btnBodyCalibrationStart: Button

    private var sensorManager: SensorManager? = null
    private var levelSensor: Sensor? = null
    private var cameraProvider: ProcessCameraProvider? = null
    private var cameraExecutor: ExecutorService? = null
    private var landmarker: LivePoseLandmarker? = null
    private var imageLandmarker: PoseLandmarkerWrapper? = null
    private var bodyCalibrationStarted = false
    private var bodyCountdownStarted = false
    private var bodyCountdownTargetMs = 0L
    private var lastBodyFrameMs = 0L
    private var castingMode = false
    private val mainHandler = Handler(Looper.getMainLooper())
    private val bodyCountdownRunnable = object : Runnable {
        override fun run() {
            if (!bodyCalibrationStarted || !bodyCountdownStarted) return
            val remainingMs = bodyCountdownTargetMs - System.currentTimeMillis()
            if (remainingMs <= 0L) {
                launchTraining()
                return
            }

            val remainingSeconds = ((remainingMs + 999L) / 1_000L).coerceAtLeast(1L)
            tvBodyCalibrationStatus.text = "站位正确，${remainingSeconds}秒后自动开始训练"
            mainHandler.postDelayed(this, BODY_COUNTDOWN_TICK_MS)
        }
    }

    private val levelSensorListener = object : SensorEventListener {
        override fun onSensorChanged(event: SensorEvent) {
            val pitch = Math.toDegrees(atan2(event.values[1].toDouble(), event.values[2].toDouble())).toFloat()
            val roll = Math.toDegrees(atan2(event.values[0].toDouble(), event.values[2].toDouble())).toFloat()
            val leveled = abs(pitch) <= LEVEL_THRESHOLD_DEGREES && abs(roll) <= LEVEL_THRESHOLD_DEGREES

            levelIndicator.update(pitch, roll, leveled)
            tvLevelAngles.text = String.format(Locale.CHINA, "Pitch %.1f°  Roll %.1f°", pitch, roll)
            tvLevelStatus.text = if (leveled) {
                "手机已放平，可以继续"
            } else {
                "请调整手机，让气泡回到中心"
            }
            btnLevelNext.isEnabled = leveled
        }

        override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
        setContentView(R.layout.activity_course_calibration)
        castingMode = intent.getBooleanExtra(CourseTrainingActivityComplete.EXTRA_CASTING_MODE, false)

        levelStep = findViewById(R.id.levelStep)
        bodyStep = findViewById(R.id.bodyStep)
        levelIndicator = findViewById(R.id.levelIndicator)
        bodyCameraPreview = findViewById(R.id.bodyCameraPreview)
        bodyCalibrationTestImage = findViewById(R.id.bodyCalibrationTestImage)
        bodyPoseOverlay = findViewById(R.id.bodyPoseOverlay)
        tvLevelStatus = findViewById(R.id.tvLevelStatus)
        tvLevelAngles = findViewById(R.id.tvLevelAngles)
        tvBodyCalibrationStatus = findViewById(R.id.tvBodyCalibrationStatus)
        btnLevelNext = findViewById(R.id.btnLevelNext)
        btnBodyCalibrationStart = findViewById(R.id.btnBodyCalibrationStart)

        findViewById<Button>(R.id.btnSkipLevelCalibration).setOnClickListener { showBodyCalibration() }
        btnLevelNext.setOnClickListener { showBodyCalibration() }
        findViewById<Button>(R.id.btnSkipBodyCalibration).setOnClickListener { launchTraining() }
        btnBodyCalibrationStart.setOnClickListener { launchTraining() }

        setupLevelSensor()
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

    private fun showBodyCalibration() {
        sensorManager?.unregisterListener(levelSensorListener)
        levelStep.visibility = View.GONE
        bodyStep.visibility = View.VISIBLE
        btnBodyCalibrationStart.isEnabled = false
        btnBodyCalibrationStart.text = "自动开始"
        tvBodyCalibrationStatus.text = if (USE_BODY_CALIBRATION_TEST_IMAGE) {
            "正在读取测试图片，准备识别人体关键点"
        } else {
            "正在打开摄像头，请双手侧平举"
        }
        checkCameraPermissionThenStartBodyCalibration()
    }

    private fun checkCameraPermissionThenStartBodyCalibration() {
        if (USE_BODY_CALIBRATION_TEST_IMAGE) {
            startBodyCalibration()
            return
        }
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            startBodyCalibration()
        } else {
            requestPermissions(arrayOf(Manifest.permission.CAMERA), REQUEST_CAMERA_PERMISSION)
        }
    }

    private fun startBodyCalibration() {
        if (bodyCalibrationStarted) return
        bodyCalibrationStarted = true
        cameraExecutor = Executors.newSingleThreadExecutor()

        if (USE_BODY_CALIBRATION_TEST_IMAGE) {
            startBodyCalibrationFromTestImage()
            return
        }

        runCatching {
            landmarker = LivePoseLandmarker(this)
        }.onFailure {
            tvBodyCalibrationStatus.text = "姿态识别初始化失败，可先跳过"
            btnBodyCalibrationStart.isEnabled = false
        }

        val cameraProviderFuture = ProcessCameraProvider.getInstance(this)
        cameraProviderFuture.addListener({
            try {
                cameraProvider = cameraProviderFuture.get()
                bindBodyCalibrationCamera()
            } catch (e: Exception) {
                tvBodyCalibrationStatus.text = "摄像头打开失败，可先跳过"
            }
        }, ContextCompat.getMainExecutor(this))
    }

    private fun bindBodyCalibrationCamera() {
        val provider = cameraProvider ?: return
        val preferredSelector = if (castingMode) {
            CameraSelector.DEFAULT_BACK_CAMERA
        } else {
            CameraSelector.DEFAULT_FRONT_CAMERA
        }
        val fallbackSelector = if (castingMode) {
            CameraSelector.DEFAULT_FRONT_CAMERA
        } else {
            CameraSelector.DEFAULT_BACK_CAMERA
        }
        val selector = if (provider.hasCamera(preferredSelector)) preferredSelector else fallbackSelector
        provider.unbindAll()

        val preview = Preview.Builder().build().also {
            it.setSurfaceProvider(bodyCameraPreview.surfaceProvider)
        }
        val analysis = ImageAnalysis.Builder()
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
            .build()
            .also { analyzer ->
                analyzer.setAnalyzer(cameraExecutor ?: return, ::processBodyCalibrationFrame)
            }

        provider.bindToLifecycle(this, selector, preview, analysis)
        tvBodyCalibrationStatus.text = "请站入轮廓中，双手侧平举"
    }

    private fun startBodyCalibrationFromTestImage() {
        bodyCameraPreview.visibility = View.GONE
        bodyCalibrationTestImage.visibility = View.VISIBLE

        cameraExecutor?.execute {
            runCatching {
                val bitmap = assets.open(TEST_BODY_CALIBRATION_ASSET).use { input ->
                    BitmapFactory.decodeStream(input)
                } ?: error("测试图片解码失败")
                val poseLandmarker = PoseLandmarkerWrapper(this)
                imageLandmarker = poseLandmarker
                val result = poseLandmarker.detect(BitmapImageBuilder(bitmap).build(), 0L)
                val landmarks = result.landmarks().firstOrNull()

                mainHandler.post {
                    if (!bodyCalibrationStarted) return@post
                    showBodyCalibrationTestImage(bitmap)
                    handleBodyCalibrationLandmarks(
                        landmarks = landmarks,
                        rotationDegrees = 0,
                        mirror = false,
                        flipVertical = false,
                        emptyMessage = "测试图片未检测到人体关键点"
                    )
                }
            }.onFailure { t ->
                Log.e(TAG, "Body calibration test image detection failed", t)
                mainHandler.post {
                    tvBodyCalibrationStatus.text = "测试图片识别失败：${t.message ?: "请检查图片"}"
                    btnBodyCalibrationStart.isEnabled = false
                }
            }
        }
    }

    private fun showBodyCalibrationTestImage(bitmap: Bitmap) {
        bodyCalibrationTestImage.setImageBitmap(bitmap)
        bodyCalibrationTestImage.post {
            fitOverlayToImage(bitmap.width, bitmap.height)
        }
    }

    private fun fitOverlayToImage(imageWidth: Int, imageHeight: Int) {
        val viewWidth = bodyCalibrationTestImage.width
        val viewHeight = bodyCalibrationTestImage.height
        if (viewWidth <= 0 || viewHeight <= 0 || imageWidth <= 0 || imageHeight <= 0) {
            bodyPoseOverlay.setContentBounds(0f, 0f, bodyPoseOverlay.width.toFloat(), bodyPoseOverlay.height.toFloat())
            return
        }

        val scale = minOf(viewWidth / imageWidth.toFloat(), viewHeight / imageHeight.toFloat())
        val contentWidth = imageWidth * scale
        val contentHeight = imageHeight * scale
        val left = (viewWidth - contentWidth) / 2f
        val top = (viewHeight - contentHeight) / 2f
        bodyPoseOverlay.setContentBounds(left, top, left + contentWidth, top + contentHeight)
    }

    @OptIn(ExperimentalGetImage::class)
    private fun processBodyCalibrationFrame(imageProxy: ImageProxy) {
        val now = System.currentTimeMillis()
        if (now - lastBodyFrameMs < BODY_PROCESS_INTERVAL_MS) {
            imageProxy.close()
            return
        }
        lastBodyFrameMs = now

        val image = imageProxy.image
        val poseLandmarker = landmarker
        if (image == null || poseLandmarker == null || !bodyCalibrationStarted) {
            imageProxy.close()
            return
        }

        val rotationDegrees = imageProxy.imageInfo.rotationDegrees
        val timestampMs = TimeUnit.NANOSECONDS.toMillis(imageProxy.imageInfo.timestamp.coerceAtLeast(0L))
        val mpImage = MediaImageBuilder(image).build()

        try {
            poseLandmarker.detectAsync(mpImage, timestampMs) {
                imageProxy.close()
            }
            mainHandler.postDelayed({
                val landmarks = poseLandmarker.latestResult()?.landmarks()?.firstOrNull()
                handleBodyCalibrationLandmarks(
                    landmarks = landmarks,
                    rotationDegrees = rotationDegrees,
                    mirror = !castingMode
                )
            }, 80L)
        } catch (t: Throwable) {
            Log.e(TAG, "Body calibration pose detection failed", t)
            imageProxy.close()
            mainHandler.post {
                tvBodyCalibrationStatus.text = "识别暂不可用：${t.message ?: "请稍后重试"}"
                btnBodyCalibrationStart.isEnabled = false
            }
        }
    }

    private fun handleBodyCalibrationLandmarks(
        landmarks: List<NormalizedLandmark>?,
        rotationDegrees: Int,
        mirror: Boolean = true,
        flipVertical: Boolean = true,
        emptyMessage: String = "未检测到人体，请站入画面中"
    ) {
        if (bodyStep.visibility != View.VISIBLE || landmarks.isNullOrEmpty()) {
            bodyPoseOverlay.clear()
            cancelBodyCalibrationCountdown()
            tvBodyCalibrationStatus.text = emptyMessage
            btnBodyCalibrationStart.isEnabled = false
            return
        }

        bodyPoseOverlay.setInputRotationDegrees(rotationDegrees)
        bodyPoseOverlay.setMirrorHorizontally(mirror)
        bodyPoseOverlay.setFlipVertically(flipVertical)
        bodyPoseOverlay.updateLandmarks(landmarks)

        val result = evaluateBodyCalibration(landmarks)
        if (result.ready) {
            startBodyCalibrationCountdown()
        } else {
            cancelBodyCalibrationCountdown()
            tvBodyCalibrationStatus.text = result.message
        }
        btnBodyCalibrationStart.isEnabled = false
    }

    private fun startBodyCalibrationCountdown() {
        if (bodyCountdownStarted) return
        bodyCountdownStarted = true
        bodyCountdownTargetMs = System.currentTimeMillis() + BODY_AUTO_START_DELAY_MS
        btnBodyCalibrationStart.text = "即将开始"
        tvBodyCalibrationStatus.text = "站位正确，2秒后自动开始训练"
        mainHandler.removeCallbacks(bodyCountdownRunnable)
        mainHandler.postDelayed(bodyCountdownRunnable, BODY_COUNTDOWN_TICK_MS)
    }

    private fun cancelBodyCalibrationCountdown() {
        if (!bodyCountdownStarted) return
        bodyCountdownStarted = false
        bodyCountdownTargetMs = 0L
        btnBodyCalibrationStart.text = "自动开始"
        mainHandler.removeCallbacks(bodyCountdownRunnable)
    }

    private fun evaluateBodyCalibration(landmarks: List<NormalizedLandmark>): BodyCalibrationResult {
        val required = listOf(11, 12, 13, 14, 15, 16, 23, 24, 27, 28)
        if (required.any { it >= landmarks.size }) {
            return BodyCalibrationResult(false, "请保持全身入镜")
        }

        val leftShoulder = landmarks[11]
        val rightShoulder = landmarks[12]
        val leftElbow = landmarks[13]
        val rightElbow = landmarks[14]
        val leftWrist = landmarks[15]
        val rightWrist = landmarks[16]
        val leftHip = landmarks[23]
        val rightHip = landmarks[24]
        val leftAnkle = landmarks[27]
        val rightAnkle = landmarks[28]

        val bodyCenterX = listOf(leftShoulder.x(), rightShoulder.x(), leftHip.x(), rightHip.x()).average().toFloat()
        if (abs(bodyCenterX - 0.5f) > 0.18f) {
            return BodyCalibrationResult(false, "请移动身体到屏幕中央")
        }

        val topY = minOf(leftShoulder.y(), rightShoulder.y())
        val bottomY = maxOf(leftAnkle.y(), rightAnkle.y())
        val bodyHeight = bottomY - topY
        if (bodyHeight < BODY_MIN_HEIGHT_RATIO) {
            return BodyCalibrationResult(false, "请靠近一点，保证全身清晰")
        }
        if (bodyHeight > 0.86f) {
            return BodyCalibrationResult(false, "请后退一点，保证全身入镜")
        }

        val leftArmAngle = angle(leftWrist, leftShoulder, rightShoulder)
        val rightArmAngle = angle(rightWrist, rightShoulder, leftShoulder)
        val leftElbowAngle = angle(leftShoulder, leftElbow, leftWrist)
        val rightElbowAngle = angle(rightShoulder, rightElbow, rightWrist)
        val armsLevel = abs(leftWrist.y() - leftShoulder.y()) <= 0.12f &&
            abs(rightWrist.y() - rightShoulder.y()) <= 0.12f
        val armsWide = leftArmAngle in ARM_MIN_DEGREES..ARM_MAX_DEGREES &&
            rightArmAngle in ARM_MIN_DEGREES..ARM_MAX_DEGREES
        val elbowsOpen = leftElbowAngle >= 135f && rightElbowAngle >= 135f

        if (!armsLevel || !armsWide || !elbowsOpen) {
            return BodyCalibrationResult(
                false,
                String.format(Locale.CHINA, "请双手侧平举：左 %.0f°  右 %.0f°", leftArmAngle, rightArmAngle)
            )
        }

        return BodyCalibrationResult(true, "通过校准，可以开始训练")
    }

    private fun angle(a: NormalizedLandmark, b: NormalizedLandmark, c: NormalizedLandmark): Float {
        val abX = a.x() - b.x()
        val abY = a.y() - b.y()
        val cbX = c.x() - b.x()
        val cbY = c.y() - b.y()
        val dot = abX * cbX + abY * cbY
        val abLen = sqrt(abX * abX + abY * abY)
        val cbLen = sqrt(cbX * cbX + cbY * cbY)
        if (abLen == 0f || cbLen == 0f) return 0f
        val cos = (dot / (abLen * cbLen)).coerceIn(-1f, 1f)
        return Math.toDegrees(kotlin.math.acos(cos).toDouble()).toFloat()
    }

    private fun launchTraining() {
        sensorManager?.unregisterListener(levelSensorListener)
        cancelBodyCalibrationCountdown()
        releaseBodyCalibration()
        val trainingIntent = Intent(this, CourseTrainingActivityComplete::class.java).apply {
            putExtras(intent)
            putExtra(CourseTrainingActivityComplete.EXTRA_SKIP_CALIBRATION, true)
        }
        startActivity(trainingIntent)
        finish()
    }

    private fun releaseBodyCalibration() {
        cancelBodyCalibrationCountdown()
        bodyCalibrationStarted = false
        cameraProvider?.unbindAll()
        cameraExecutor?.shutdownNow()
        cameraExecutor = null
        landmarker?.close()
        landmarker = null
        imageLandmarker?.close()
        imageLandmarker = null
        bodyPoseOverlay.clear()
    }

    override fun onPause() {
        super.onPause()
        sensorManager?.unregisterListener(levelSensorListener)
        if (bodyStep.visibility == View.VISIBLE) {
            releaseBodyCalibration()
        }
    }

    override fun onResume() {
        super.onResume()
        if (levelStep.visibility == View.VISIBLE && levelSensor != null) {
            sensorManager?.registerListener(levelSensorListener, levelSensor, SensorManager.SENSOR_DELAY_UI)
        } else if (bodyStep.visibility == View.VISIBLE && !bodyCalibrationStarted) {
            checkCameraPermissionThenStartBodyCalibration()
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        mainHandler.removeCallbacksAndMessages(null)
        sensorManager?.unregisterListener(levelSensorListener)
        releaseBodyCalibration()
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<String>,
        grantResults: IntArray
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQUEST_CAMERA_PERMISSION) {
            if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) {
                startBodyCalibration()
            } else {
                Toast.makeText(this, "需要相机权限才能进行人体关键点校准", Toast.LENGTH_LONG).show()
                tvBodyCalibrationStatus.text = "未获得相机权限，可以跳过"
            }
        }
    }

    private data class BodyCalibrationResult(
        val ready: Boolean,
        val message: String
    )

    companion object {
        private const val TAG = "CourseCalibrationActivity"
        private const val REQUEST_CAMERA_PERMISSION = 3001
        private const val LEVEL_THRESHOLD_DEGREES = 8f
        private const val BODY_PROCESS_INTERVAL_MS = 240L
        private const val BODY_AUTO_START_DELAY_MS = 2_000L
        private const val BODY_COUNTDOWN_TICK_MS = 200L
        private const val BODY_MIN_HEIGHT_RATIO = 0.28f
        private const val ARM_MIN_DEGREES = 160f
        private const val ARM_MAX_DEGREES = 190f
        private const val USE_BODY_CALIBRATION_TEST_IMAGE = false
        private const val TEST_BODY_CALIBRATION_ASSET = "calibration/frame_17s.png"
    }
}
