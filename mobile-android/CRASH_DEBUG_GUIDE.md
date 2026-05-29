# 🐛 课程训练界面闪退问题 - 排查和修复方案

> **问题**: 进入课程训练界面后2秒内应用闪退
> **目标**: 添加详细日志，定位崩溃原因，并修复

---

## 📋 排查步骤

### 第一步：添加详细日志（让 CODEX 执行）

在 CourseTrainingActivity.kt 的关键位置添加 Log 输出，定位崩溃点。

---

## 🔧 需要修改的文件

### 文件：CourseTrainingActivity.kt

**修改位置和内容**：

#### 1. 在 onCreate 开始添加日志

**位置**：onCreate 方法的第一行（约第76行）

**添加**：
```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    Log.d(TAG, "=== onCreate START ===")
    try {
        super.onCreate(savedInstanceState)
        Log.d(TAG, "super.onCreate() 完成")

        setContentView(R.layout.activity_course_training)
        Log.d(TAG, "setContentView 完成")
```

---

#### 2. 在 initViews 添加日志

**位置**：initViews 方法（约第86行）

**修改为**：
```kotlin
private fun initViews() {
    Log.d(TAG, "=== initViews START ===")
    try {
        coachVideoPlayer = findViewById(R.id.coachVideoPlayer)
        Log.d(TAG, "coachVideoPlayer 初始化完成")

        cameraPreview = findViewById(R.id.cameraPreview)
        Log.d(TAG, "cameraPreview 初始化完成")

        poseOverlay = findViewById(R.id.poseOverlay)
        Log.d(TAG, "poseOverlay 初始化完成")

        energyProgressBar = findViewById(R.id.energyProgressBar)
        Log.d(TAG, "energyProgressBar 初始化完成")

        tvCount = findViewById(R.id.tvCount)
        tvScore = findViewById(R.id.tvScore)
        tvHint = findViewById(R.id.tvHint)
        tvActionTitle = findViewById(R.id.tvActionTitle)
        Log.d(TAG, "文本控件初始化完成")

        tvCompletedActions = findViewById(R.id.tvCompletedActions)
        tvCurrentAction = findViewById(R.id.tvCurrentAction)
        tvRemainingActions = findViewById(R.id.tvRemainingActions)
        restOverlay = findViewById(R.id.restOverlay)
        tvRestCountdown = findViewById(R.id.tvRestCountdown)
        tvNextAction = findViewById(R.id.tvNextAction)
        btnPause = findViewById(R.id.btnPause)
        Log.d(TAG, "其他控件初始化完成")

        btnPause.setOnClickListener { togglePause() }

        poseOverlay.setMirrorHorizontally(true)
        cameraExecutor = Executors.newSingleThreadExecutor()
        Log.d(TAG, "=== initViews 完成 ===")
    } catch (e: Exception) {
        Log.e(TAG, "initViews 错误", e)
        throw e
    }
}
```

---

#### 3. 在 initCourse 添加日志

**位置**：initCourse 方法（约第113行）

**修改为**：
```kotlin
private fun initCourse() {
    Log.d(TAG, "=== initCourse START ===")
    try {
        val requestedIndex = intent.getIntExtra(EXTRA_ACTION_INDEX, 0)
        Log.d(TAG, "requestedIndex = $requestedIndex")

        val courseId = intent.getStringExtra(EXTRA_COURSE_ID)
            ?: UserPreferences.getLastCourseId(this)
            ?: DEFAULT_COURSE_ID
        Log.d(TAG, "courseId = $courseId")

        val coursePath = "courses/$courseId"
        Log.d(TAG, "coursePath = $coursePath")

        courseManager = CourseManager(this, coursePath)
        Log.d(TAG, "CourseManager 创建完成")

        val totalActions = courseManager.getTotalActions()
        Log.d(TAG, "totalActions = $totalActions")

        if (totalActions <= 0) {
            Log.e(TAG, "课程数据缺失: totalActions = $totalActions")
            Toast.makeText(this, "课程数据缺失", Toast.LENGTH_SHORT).show()
            finish()
            return
        }

        currentActionIndex = requestedIndex.coerceIn(0, totalActions - 1)
        Log.d(TAG, "currentActionIndex = $currentActionIndex")
        Log.d(TAG, "=== initCourse 完成 ===")
    } catch (e: Exception) {
        Log.e(TAG, "initCourse 错误", e)
        Toast.makeText(this, "课程初始化失败: ${e.message}", Toast.LENGTH_LONG).show()
        finish()
    }
}
```

---

#### 4. 在 onCreate 结束添加日志

**位置**：onCreate 方法的最后（约第84行）

**添加**：
```kotlin
    soundPlayer = SoundEffectPlayer(this)
    Log.d(TAG, "soundPlayer 初始化完成")

    checkCameraPermission()
    Log.d(TAG, "=== onCreate 完成 ===")
} catch (e: Exception) {
    Log.e(TAG, "onCreate 发生致命错误", e)
    Toast.makeText(this, "应用初始化失败: ${e.message}", Toast.LENGTH_LONG).show()
    finish()
}
```

---

#### 5. 在 checkCameraPermission 添加日志

**位置**：checkCameraPermission 方法（约第128行）

**修改为**：
```kotlin
private fun checkCameraPermission() {
    Log.d(TAG, "=== checkCameraPermission START ===")
    if (ContextCompat.checkSelfPermission(this, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
        Log.d(TAG, "摄像头权限已授予")
        startSession()
    } else {
        Log.d(TAG, "请求摄像头权限")
        requestPermissions(arrayOf(Manifest.permission.CAMERA), CAMERA_PERMISSION_REQUEST)
    }
}
```

---

#### 6. 在 startSession 添加日志

**位置**：startSession 方法（约第146行）

**修改为**：
```kotlin
private fun startSession() {
    Log.d(TAG, "=== startSession START ===")
    try {
        initPoseDetection()
        Log.d(TAG, "initPoseDetection 完成")

        startCamera()
        Log.d(TAG, "startCamera 完成")

        startTraining()
        Log.d(TAG, "startTraining 完成")

        Log.d(TAG, "=== startSession 完成 ===")
    } catch (e: Exception) {
        Log.e(TAG, "startSession 错误", e)
        Toast.makeText(this, "启动训练失败: ${e.message}", Toast.LENGTH_LONG).show()
        finish()
    }
}
```

---

#### 7. 在 initPoseDetection 添加日志

**位置**：找到 initPoseDetection 方法

**添加日志**：
```kotlin
private fun initPoseDetection() {
    Log.d(TAG, "=== initPoseDetection START ===")
    try {
        landmarker = LivePoseLandmarker(
            context = this,
            modelName = "pose_landmarker_lite.task",
            onResults = { landmarks, timestampMs ->
                // ...
            },
            onError = { error ->
                Log.e(TAG, "姿态检测错误", error)
            }
        )
        Log.d(TAG, "LivePoseLandmarker 创建成功")

        if (landmarker == null) {
            throw Exception("姿态检测模型加载失败")
        }
        Log.d(TAG, "=== initPoseDetection 完成 ===")
    } catch (e: Exception) {
        Log.e(TAG, "initPoseDetection 错误", e)
        throw e
    }
}
```

---

#### 8. 在 startCamera 添加日志

**位置**：startCamera 方法（约第350行）

**开头添加**：
```kotlin
private fun startCamera() {
    Log.d(TAG, "=== startCamera START ===")
    try {
        val future = ProcessCameraProvider.getInstance(this)
        Log.d(TAG, "获取 CameraProvider future")

        future.addListener({
            Log.d(TAG, "CameraProvider listener 触发")
            try {
                cameraProvider = future.get()
                Log.d(TAG, "CameraProvider 获取成功")

                // ... 原有代码
```

---

#### 9. 在 startTraining 添加日志

**位置**：startTraining 方法

**添加日志**：
```kotlin
private fun startTraining() {
    Log.d(TAG, "=== startTraining START ===")
    try {
        isTraining = true
        isPaused = false
        restOverlay.visibility = View.GONE

        val action = courseManager.getCurrentAction(currentActionIndex)
        Log.d(TAG, "当前动作: ${action.name}")

        val requirement = courseManager.getRequirement(currentActionIndex)
        Log.d(TAG, "动作要求: targetCount=${requirement.targetCount}, mode=${requirement.completionMode}")

        // ... 原有代码

        Log.d(TAG, "=== startTraining 完成 ===")
    } catch (e: Exception) {
        Log.e(TAG, "startTraining 错误", e)
        throw e
    }
}
```

---

## 🎯 预期的崩溃点

根据常见问题，崩溃最可能发生在：

1. **CourseManager 初始化**
   - 课程路径错误
   - 课程数据文件缺失或损坏

2. **LivePoseLandmarker 初始化**
   - 模型文件路径错误
   - 模型文件损坏

3. **ExoPlayer 初始化**
   - 视频文件路径错误
   - Media3 依赖问题

4. **findViewById 失败**
   - 布局文件中控件 ID 不匹配

---

## 📱 如何查看日志

### 在 Android Studio 中：

1. **打开 Logcat 窗口**：
   - 底部工具栏 → Logcat
   - 或 View → Tool Windows → Logcat

2. **设置过滤**：
   ```
   Tag: CourseTrainingActivity
   或
   Package: com.example.poseonnxdemo
   ```

3. **运行应用并重现崩溃**

4. **查看日志输出**：
   - 绿色 D = Debug 日志
   - 红色 E = Error 日志（崩溃点）

5. **找到最后一条日志**，就是崩溃发生的位置

---

## 🔍 日志分析示例

### 如果日志显示：

```
D/CourseTrainingActivity: === onCreate START ===
D/CourseTrainingActivity: super.onCreate() 完成
D/CourseTrainingActivity: setContentView 完成
D/CourseTrainingActivity: === initViews START ===
D/CourseTrainingActivity: coachVideoPlayer 初始化完成
E/CourseTrainingActivity: initViews 错误
    java.lang.NullPointerException: ...
```

**说明**：在 initViews 中，coachVideoPlayer 之后的控件初始化失败。

---

### 如果日志显示：

```
D/CourseTrainingActivity: === initCourse START ===
D/CourseTrainingActivity: courseId = course_20251019051456_0_combined
D/CourseTrainingActivity: coursePath = courses/course_20251019051456_0_combined
E/CourseTrainingActivity: initCourse 错误
    java.io.FileNotFoundException: ...
```

**说明**：课程数据文件未找到。

---

## 🚀 执行步骤

1. **让 CODEX 修改代码**（添加上面所有日志）
2. **重新编译安装**
3. **打开 Android Studio Logcat**
4. **运行应用，进入课程训练**
5. **闪退后，查看 Logcat 最后的日志**
6. **根据日志定位具体问题**

---

## 💡 已知问题的快速修复

### 问题1: coursePath 错误

如果日志显示课程路径问题：

**修复**：确保 initCourse 中：
```kotlin
val coursePath = "courses/$courseId"  // 必须包含 $courseId
```

---

### 问题2: 模型文件未找到

如果日志显示模型加载失败：

**检查文件**：
```
app/src/main/assets/models/pose_landmarker_lite.task
app/src/main/assets/models/hand_landmarker.task
```

---

### 问题3: 控件 ID 不匹配

如果日志显示 findViewById 失败：

**检查布局文件**：
```
app/src/main/res/layout/activity_course_training.xml
```

确保所有 ID 都存在。

---

## 📋 完成标志

**修改完成后**：
- ✅ 代码添加了详细日志
- ✅ 编译通过
- ✅ 运行后能在 Logcat 看到日志
- ✅ 崩溃点被准确定位
- ✅ 根据日志修复问题

---

**预计时间**：添加日志 10分钟，定位问题 5分钟，修复 10分钟
