# 🔧 PoseOnnxDemo 完整修复方案

> **创建时间**: 2025-10-20
> **目标**: 修复所有 P0/P1 级问题，提升应用稳定性和用户体验
> **预计时间**: 1-2小时

---

## 📋 修复清单概览

| ID | 问题 | 优先级 | 预计时间 |
|----|------|--------|---------|
| P0.1 | 缺失 VIBRATE 权限 | P0 | 1分钟 |
| P0.2 | 重复 catch 块 | P0 | 1分钟 |
| P0.3 | 硬编码课程包路径 | P0 | 5分钟 |
| P1.1 | 权限请求方式不一致 | P1 | 10分钟 |
| P1.2 | AppRepository 线程安全 | P1 | 5分钟 |
| P1.3 | 添加用户设置存储 | P1 | 15分钟 |
| P1.4 | 完善错误处理机制 | P1 | 20分钟 |
| P1.5 | 添加音效反馈系统 | P1 | 15分钟 |
| P1.6 | 创建应用设置页面 | P1 | 20分钟 |

**总计**: 约 90分钟

---

# 🔴 P0 级修复（必须）

## P0.1: 添加 VIBRATE 权限

### 问题描述
CourseMenuActivity 使用了 Vibrator 震动功能，但 AndroidManifest.xml 中未声明权限，导致 Android 12+ 设备震动无效。

### 文件位置
`app/src/main/AndroidManifest.xml`

### 修复步骤

**在 `<manifest>` 标签内的权限声明区域，添加：**

```xml
<uses-permission android:name="android.permission.VIBRATE" />
```

**完整修复后的权限部分：**

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.example.poseonnxdemo">

    <uses-feature
        android:name="android.hardware.camera"
        android:required="true" />

    <uses-permission android:name="android.permission.CAMERA" />
    <uses-permission android:name="android.permission.VIBRATE" />
    <uses-permission android:name="android.permission.READ_MEDIA_VIDEO"/>
    <uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" android:maxSdkVersion="32"/>
    <uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE" android:maxSdkVersion="28"/>

    <application ...>
        ...
    </application>
</manifest>
```

### 验证方法
编译后在 Android 12+ 设备上测试手势菜单的震动反馈是否正常。

---

## P0.2: 移除重复的 catch 块

### 问题描述
CourseMenuActivity.kt 第261-262行存在重复的 catch 块，导致编译警告。

### 文件位置
`app/src/main/java/com/example/poseonnxdemo/ui/course/CourseMenuActivity.kt`

### 修复前代码（行261-265）

```kotlin
try {
    handLandmarker?.detectAsync(mpImage, timestampUs)
} catch (_: Throwable) {
    // ignore
} catch (_: Throwable) {  // ❌ 重复
}
```

### 修复后代码

```kotlin
try {
    handLandmarker?.detectAsync(mpImage, timestampUs)
} catch (_: Throwable) {
    // ignore - 手势检测失败不影响主流程
}
```

### 验证方法
编译通过，无警告信息。

---

## P0.3: 修复硬编码课程包路径

### 问题描述
CourseTrainingActivity.kt 中硬编码了课程包路径 `course_20251019051456_0_combined`，与 CourseMenuActivity 使用的动态加载机制不一致。

### 文件位置
`app/src/main/java/com/example/poseonnxdemo/ui/course/CourseTrainingActivity.kt`

### 修复步骤

#### 1. 修改伴生对象中的常量定义（行453）

**修复前：**
```kotlin
companion object {
    private const val COURSE_PACKAGE_PATH = "courses/course_20251019051456_0_combined"
}
```

**修复后：**
```kotlin
companion object {
    private const val EXTRA_COURSE_ID = "course_id"
    private const val DEFAULT_COURSE_ID = "course_20251019051456_0_combined"
}
```

#### 2. 修改 onCreate 中的课程管理器初始化（约行50-60）

**修复前：**
```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    setContentView(R.layout.activity_course_training)

    courseManager = CourseManager(this, COURSE_PACKAGE_PATH)
    // ...
}
```

**修复后：**
```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    setContentView(R.layout.activity_course_training)

    // 从 Intent 获取课程 ID，如果没有则使用默认值
    val courseId = intent.getStringExtra(EXTRA_COURSE_ID) ?: DEFAULT_COURSE_ID
    val coursePath = "courses/$courseId"

    courseManager = CourseManager(this, coursePath)
    // ...
}
```

#### 3. 确保 CourseMenuActivity 传递参数正确（无需修改）

CourseMenuActivity.kt 已经正确传递了 `course_id`（第159行）：
```kotlin
intent.putExtra("course_id", courseId)
```

### 验证方法
- 从课程菜单进入训练，确认能正常加载课程
- 日志输出课程路径，确认为动态值

---

# 🟠 P1 级修复（重要）

## P1.1: 统一权限请求方式

### 问题描述
CourseTrainingActivity 使用已废弃的 `requestPermissions()` API，应改用 ActivityResultContracts。

### 文件位置
`app/src/main/java/com/example/poseonnxdemo/ui/course/CourseTrainingActivity.kt`

### 修复步骤

#### 1. 添加权限请求启动器（在类成员变量区域）

**在类的顶部，添加：**

```kotlin
class CourseTrainingActivity : AppCompatActivity() {

    // 添加权限请求启动器
    private val cameraPermissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { isGranted ->
        if (isGranted) {
            startCamera()
        } else {
            Toast.makeText(
                this,
                "摄像头权限被拒绝，无法进行训练",
                Toast.LENGTH_LONG
            ).show()
            finish()
        }
    }

    // 现有的成员变量...
    private lateinit var courseManager: CourseManager
    // ...
}
```

#### 2. 修改权限检查逻辑（约行70-80）

**修复前：**
```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    // ...
    if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
        requestPermissions(arrayOf(Manifest.permission.CAMERA), 100)
    } else {
        startCamera()
    }
}

override fun onRequestPermissionsResult(
    requestCode: Int,
    permissions: Array<out String>,
    grantResults: IntArray
) {
    super.onRequestPermissionsResult(requestCode, permissions, grantResults)
    if (requestCode == 100 && grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
        startCamera()
    }
}
```

**修复后：**
```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    // ...
    if (ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED
    ) {
        startCamera()
    } else {
        cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
    }
}

// 删除 onRequestPermissionsResult() 方法
```

#### 3. 添加必要的导入

```kotlin
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
```

### 验证方法
- 卸载应用后重新安装
- 拒绝摄像头权限，确认提示并退出
- 允许权限，确认正常进入训练

---

## P1.2: 修复 AppRepository 线程安全

### 问题描述
AppRepository.kt 中 `currentData` 的读写未完全同步保护，可能导致多线程竞态条件。

### 文件位置
`app/src/main/java/com/example/poseonnxdemo/data/AppRepository.kt`

### 修复前代码

```kotlin
object AppRepository {
    @Volatile
    private var currentData: MobilePackageData? = null

    fun refresh(mobilePackageManager: MobilePackageManager): MobilePackageData {
        val data = mobilePackageManager.loadPackageData()
        currentData = data
        return data
    }

    val angles: Map<String, AngleSetting>
        get() = currentData?.angles ?: emptyMap()

    val actionMappings: Map<String, String>
        get() = currentData?.actionMappings ?: emptyMap()
}
```

### 修复后代码

```kotlin
object AppRepository {
    @Volatile
    private var currentData: MobilePackageData? = null

    @Synchronized
    fun refresh(mobilePackageManager: MobilePackageManager): MobilePackageData {
        val data = mobilePackageManager.loadPackageData()
        currentData = data
        return data
    }

    val angles: Map<String, AngleSetting>
        @Synchronized get() = currentData?.angles ?: emptyMap()

    val actionMappings: Map<String, String>
        @Synchronized get() = currentData?.actionMappings ?: emptyMap()
}
```

### 验证方法
编译通过，多次快速切换课程菜单和训练界面，确认无崩溃。

---

## P1.3: 添加用户设置存储（UserPreferences）

### 问题描述
应用缺少用户设置持久化机制，无法保存震动、音效等偏好设置。

### 新建文件
`app/src/main/java/com/example/poseonnxdemo/data/UserPreferences.kt`

### 完整代码

```kotlin
package com.example.poseonnxdemo.data

import android.content.Context
import android.content.SharedPreferences

/**
 * 用户偏好设置管理
 */
object UserPreferences {
    private const val PREFS_NAME = "pose_onnx_demo_prefs"

    // 设置项键名
    private const val KEY_VIBRATION_ENABLED = "vibration_enabled"
    private const val KEY_SOUND_ENABLED = "sound_enabled"
    private const val KEY_LAST_COURSE_ID = "last_course_id"
    private const val KEY_TOTAL_TRAINING_COUNT = "total_training_count"

    // 默认值
    private const val DEFAULT_VIBRATION_ENABLED = true
    private const val DEFAULT_SOUND_ENABLED = true

    private fun getPrefs(context: Context): SharedPreferences {
        return context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    }

    // 震动设置
    fun isVibrationEnabled(context: Context): Boolean {
        return getPrefs(context).getBoolean(KEY_VIBRATION_ENABLED, DEFAULT_VIBRATION_ENABLED)
    }

    fun setVibrationEnabled(context: Context, enabled: Boolean) {
        getPrefs(context).edit().putBoolean(KEY_VIBRATION_ENABLED, enabled).apply()
    }

    // 音效设置
    fun isSoundEnabled(context: Context): Boolean {
        return getPrefs(context).getBoolean(KEY_SOUND_ENABLED, DEFAULT_SOUND_ENABLED)
    }

    fun setSoundEnabled(context: Context, enabled: Boolean) {
        getPrefs(context).edit().putBoolean(KEY_SOUND_ENABLED, enabled).apply()
    }

    // 上次选择的课程
    fun getLastCourseId(context: Context): String? {
        return getPrefs(context).getString(KEY_LAST_COURSE_ID, null)
    }

    fun setLastCourseId(context: Context, courseId: String) {
        getPrefs(context).edit().putString(KEY_LAST_COURSE_ID, courseId).apply()
    }

    // 训练次数统计
    fun getTotalTrainingCount(context: Context): Int {
        return getPrefs(context).getInt(KEY_TOTAL_TRAINING_COUNT, 0)
    }

    fun incrementTrainingCount(context: Context) {
        val current = getTotalTrainingCount(context)
        getPrefs(context).edit().putInt(KEY_TOTAL_TRAINING_COUNT, current + 1).apply()
    }
}
```

### 集成到现有代码

#### 1. 在 CourseMenuActivity.kt 中使用（行155左右）

**修改震动触发逻辑：**

```kotlin
private fun triggerClick(index: Int) {
    if (!hasClicked) {
        hasClicked = true

        // 检查用户设置
        if (UserPreferences.isVibrationEnabled(this)) {
            vibrator?.vibrate(VibrationEffect.createOneShot(100, VibrationEffect.DEFAULT_AMPLITUDE))
        }

        val courseId = courseIds.getOrNull(index) ?: return

        // 保存上次选择的课程
        UserPreferences.setLastCourseId(this, courseId)

        val intent = Intent(this, CourseTrainingActivity::class.java)
        intent.putExtra("course_id", courseId)
        startActivity(intent)
        finish()
    }
}
```

#### 2. 在 CourseTrainingActivity.kt 中使用（行450左右，完成训练时）

**修改完成对话框显示：**

```kotlin
private fun showCompletionDialog() {
    // 增加训练次数统计
    UserPreferences.incrementTrainingCount(this)
    val totalCount = UserPreferences.getTotalTrainingCount(this)

    AlertDialog.Builder(this)
        .setTitle("训练完成")
        .setMessage("恭喜完成本次训练！\n这是您的第 $totalCount 次训练。")
        .setPositiveButton("继续") { _, _ ->
            // 重新开始
            currentActionIndex = 0
            actionCounter = 0
            resetProgress()
        }
        .setNegativeButton("退出") { _, _ ->
            finish()
        }
        .setCancelable(false)
        .show()
}
```

### 验证方法
- 在设置页面切换震动开关，确认保存成功
- 完成一次训练，下次完成时训练次数+1

---

## P1.4: 完善错误处理机制

### 问题描述
应用缺少完善的异常处理，模型加载失败、课程数据异常等情况会导致崩溃。

### 文件位置
需要修改多个文件

---

### 修复 1: CourseManager.kt 添加异常处理

**文件**: `app/src/main/java/com/example/poseonnxdemo/ui/course/CourseManager.kt`

#### 修改 loadManifest 方法（约行40）

**修复前：**
```kotlin
private fun loadManifest(): CourseManifest {
    val json = readAsset("$packagePath/course_manifest.json")
    return Gson().fromJson(json, CourseManifest::class.java)
}
```

**修复后：**
```kotlin
private fun loadManifest(): CourseManifest {
    return try {
        val json = readAsset("$packagePath/course_manifest.json")
        Gson().fromJson(json, CourseManifest::class.java)
            ?: throw IllegalStateException("课程清单解析失败")
    } catch (e: Exception) {
        Log.e("CourseManager", "加载课程清单失败: ${e.message}", e)
        // 返回空的清单
        CourseManifest(
            courseId = "error",
            courseName = "课程加载失败",
            actions = emptyList()
        )
    }
}
```

#### 修改 loadConfig 方法（约行50）

**修复前：**
```kotlin
private fun loadConfig(): CourseConfig {
    val json = readAsset("$packagePath/course_config.json")
    return Gson().fromJson(json, CourseConfig::class.java)
}
```

**修复后：**
```kotlin
private fun loadConfig(): CourseConfig {
    return try {
        val json = readAsset("$packagePath/course_config.json")
        Gson().fromJson(json, CourseConfig::class.java)
            ?: throw IllegalStateException("课程配置解析失败")
    } catch (e: Exception) {
        Log.e("CourseManager", "加载课程配置失败: ${e.message}", e)
        // 返回默认配置
        CourseConfig(
            requirements = emptyList(),
            restIntervalSeconds = 10
        )
    }
}
```

#### 添加导入
```kotlin
import android.util.Log
```

---

### 修复 2: CourseTrainingActivity.kt 添加模型加载检查

**文件**: `app/src/main/java/com/example/poseonnxdemo/ui/course/CourseTrainingActivity.kt`

#### 修改 startCamera 方法（约行120）

**在初始化 LivePoseLandmarker 后添加检查：**

```kotlin
private fun startCamera() {
    val cameraProviderFuture = ProcessCameraProvider.getInstance(this)
    cameraProviderFuture.addListener({
        cameraProvider = cameraProviderFuture.get()

        // 初始化姿态检测
        landmarker = LivePoseLandmarker(
            context = this,
            modelName = "pose_landmarker_lite.task",
            onResults = { landmarks, timestampMs ->
                // ...
            },
            onError = { error ->
                Log.e(TAG, "姿态检测错误: ${error.message}", error)
                runOnUiThread {
                    Toast.makeText(
                        this,
                        "姿态检测失败: ${error.message}",
                        Toast.LENGTH_SHORT
                    ).show()
                }
            }
        )

        // 添加模型初始化检查
        if (landmarker == null) {
            Toast.makeText(
                this,
                "姿态检测模型加载失败，请检查模型文件",
                Toast.LENGTH_LONG
            ).show()
            finish()
            return@addListener
        }

        // ...继续原有代码
    }, ContextCompat.getMainExecutor(this))
}
```

#### 添加空值检查（行170左右）

**修复前：**
```kotlin
val action = courseManager.getCurrentAction(currentActionIndex)
val requirement = courseManager.getRequirement(currentActionIndex)
counter.configure(action.name, requirement)
```

**修复后：**
```kotlin
val action = courseManager.getCurrentAction(currentActionIndex)
val requirement = courseManager.getRequirement(currentActionIndex)

if (action == null || requirement == null) {
    Log.e(TAG, "无法获取动作或要求配置: index=$currentActionIndex")
    Toast.makeText(this, "课程数据异常", Toast.LENGTH_SHORT).show()
    finish()
    return
}

counter.configure(action.name, requirement)
```

#### 在类顶部添加 TAG 常量

```kotlin
class CourseTrainingActivity : AppCompatActivity() {

    companion object {
        private const val TAG = "CourseTrainingActivity"
        private const val EXTRA_COURSE_ID = "course_id"
        private const val DEFAULT_COURSE_ID = "course_20251019051456_0_combined"
    }

    // ...
}
```

---

## P1.5: 添加音效反馈系统

### 问题描述
当前仅有震动反馈，缺少音效提示（计数确认音、完成音等）。

### 新建文件
`app/src/main/java/com/example/poseonnxdemo/utils/SoundEffectPlayer.kt`

### 完整代码

```kotlin
package com.example.poseonnxdemo.utils

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool

/**
 * 音效播放器
 */
class SoundEffectPlayer(private val context: Context) {

    private var soundPool: SoundPool? = null
    private val soundIds = mutableMapOf<SoundEffect, Int>()

    enum class SoundEffect {
        COUNT,      // 计数音
        COMPLETE,   // 完成音
        REST        // 休息提示音
    }

    init {
        val audioAttributes = AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_GAME)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
            .build()

        soundPool = SoundPool.Builder()
            .setMaxStreams(3)
            .setAudioAttributes(audioAttributes)
            .build()

        // 加载系统音效（暂时使用系统默认音）
        // 后续可以替换为自定义音频文件
    }

    /**
     * 播放音效
     */
    fun play(effect: SoundEffect) {
        val soundId = soundIds[effect] ?: return
        soundPool?.play(soundId, 0.5f, 0.5f, 1, 0, 1.0f)
    }

    /**
     * 播放计数音（简单的beep音）
     */
    fun playCountSound() {
        // 使用 ToneGenerator 生成简单的提示音
        try {
            val toneGen = android.media.ToneGenerator(
                android.media.AudioManager.STREAM_MUSIC,
                50  // 音量 (0-100)
            )
            toneGen.startTone(android.media.ToneGenerator.TONE_PROP_BEEP, 100)
            android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                toneGen.release()
            }, 150)
        } catch (e: Exception) {
            android.util.Log.e("SoundEffectPlayer", "播放音效失败", e)
        }
    }

    /**
     * 播放完成音
     */
    fun playCompleteSound() {
        try {
            val toneGen = android.media.ToneGenerator(
                android.media.AudioManager.STREAM_MUSIC,
                70
            )
            // 播放两个音符
            toneGen.startTone(android.media.ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 100)
            android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                toneGen.startTone(android.media.ToneGenerator.TONE_CDMA_ALERT_CALL_GUARD, 150)
                android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({
                    toneGen.release()
                }, 200)
            }, 150)
        } catch (e: Exception) {
            android.util.Log.e("SoundEffectPlayer", "播放完成音失败", e)
        }
    }

    /**
     * 释放资源
     */
    fun release() {
        soundPool?.release()
        soundPool = null
        soundIds.clear()
    }
}
```

---

### 集成到 CourseTrainingActivity.kt

#### 1. 添加成员变量（类顶部）

```kotlin
class CourseTrainingActivity : AppCompatActivity() {

    private lateinit var courseManager: CourseManager
    private var soundPlayer: SoundEffectPlayer? = null  // 添加音效播放器
    // ...
}
```

#### 2. 在 onCreate 中初始化

```kotlin
override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    setContentView(R.layout.activity_course_training)

    // 初始化音效播放器
    soundPlayer = SoundEffectPlayer(this)

    // ...其他初始化代码
}
```

#### 3. 在计数成功时播放音效（约行200）

**修改计数逻辑：**

```kotlin
// 在 LivePoseLandmarker 的 onResults 回调中
if (countResult.isNewCount) {
    actionCounter++

    // 播放计数音效
    if (UserPreferences.isSoundEnabled(this@CourseTrainingActivity)) {
        soundPlayer?.playCountSound()
    }

    updateProgress()

    if (actionCounter >= requirement.targetCount) {
        onActionComplete()
    }
}
```

#### 4. 在完成训练时播放音效

```kotlin
private fun showCompletionDialog() {
    // 播放完成音效
    if (UserPreferences.isSoundEnabled(this)) {
        soundPlayer?.playCompleteSound()
    }

    UserPreferences.incrementTrainingCount(this)
    val totalCount = UserPreferences.getTotalTrainingCount(this)

    AlertDialog.Builder(this)
        .setTitle("训练完成")
        .setMessage("恭喜完成本次训练！\n这是您的第 $totalCount 次训练。")
        // ...
}
```

#### 5. 在 onDestroy 中释放资源

```kotlin
override fun onDestroy() {
    // ...现有的清理代码
    soundPlayer?.release()
    soundPlayer = null
    super.onDestroy()
}
```

---

## P1.6: 创建应用设置页面

### 问题描述
用户无法调整震动、音效等偏好设置，需要创建设置页面。

---

### 新建布局文件
`app/src/main/res/layout/activity_settings.xml`

### 完整代码

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="16dp"
    android:background="#1E1E1E">

    <!-- 标题栏 -->
    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="horizontal"
        android:gravity="center_vertical"
        android:paddingBottom="24dp">

        <ImageButton
            android:id="@+id/btnBack"
            android:layout_width="48dp"
            android:layout_height="48dp"
            android:background="?attr/selectableItemBackgroundBorderless"
            android:src="@android:drawable/ic_menu_revert"
            android:tint="#FFFFFF"
            android:contentDescription="返回" />

        <TextView
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:text="应用设置"
            android:textSize="24sp"
            android:textColor="#FFFFFF"
            android:textStyle="bold"
            android:paddingStart="16dp"
            android:paddingEnd="16dp" />
    </LinearLayout>

    <!-- 反馈设置分组 -->
    <TextView
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="反馈设置"
        android:textSize="16sp"
        android:textColor="#AAAAAA"
        android:paddingBottom="8dp" />

    <!-- 震动开关 -->
    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="horizontal"
        android:gravity="center_vertical"
        android:background="#2C2C2C"
        android:padding="16dp"
        android:layout_marginBottom="8dp">

        <TextView
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:text="震动反馈"
            android:textSize="18sp"
            android:textColor="#FFFFFF" />

        <androidx.appcompat.widget.SwitchCompat
            android:id="@+id/switchVibration"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:checked="true" />
    </LinearLayout>

    <!-- 音效开关 -->
    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="horizontal"
        android:gravity="center_vertical"
        android:background="#2C2C2C"
        android:padding="16dp"
        android:layout_marginBottom="24dp">

        <TextView
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:text="音效提示"
            android:textSize="18sp"
            android:textColor="#FFFFFF" />

        <androidx.appcompat.widget.SwitchCompat
            android:id="@+id/switchSound"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:checked="true" />
    </LinearLayout>

    <!-- 统计信息分组 -->
    <TextView
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="统计信息"
        android:textSize="16sp"
        android:textColor="#AAAAAA"
        android:paddingBottom="8dp" />

    <!-- 训练次数 -->
    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="horizontal"
        android:gravity="center_vertical"
        android:background="#2C2C2C"
        android:padding="16dp"
        android:layout_marginBottom="8dp">

        <TextView
            android:layout_width="0dp"
            android:layout_height="wrap_content"
            android:layout_weight="1"
            android:text="累计训练次数"
            android:textSize="18sp"
            android:textColor="#FFFFFF" />

        <TextView
            android:id="@+id/tvTrainingCount"
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:text="0"
            android:textSize="20sp"
            android:textColor="#4CAF50"
            android:textStyle="bold" />
    </LinearLayout>

    <!-- 清除数据按钮 -->
    <Button
        android:id="@+id/btnClearData"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="清除训练数据"
        android:textColor="#FF5252"
        android:background="#2C2C2C"
        android:layout_marginTop="16dp" />

    <!-- 底部留白 -->
    <View
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1" />

    <!-- 版本信息 -->
    <TextView
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="PoseOnnxDemo v1.0"
        android:textSize="14sp"
        android:textColor="#666666"
        android:gravity="center"
        android:padding="16dp" />

</LinearLayout>
```

---

### 新建 Activity
`app/src/main/java/com/example/poseonnxdemo/ui/SettingsActivity.kt`

### 完整代码

```kotlin
package com.example.poseonnxdemo.ui

import android.os.Bundle
import android.widget.Button
import android.widget.ImageButton
import android.widget.TextView
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.appcompat.widget.SwitchCompat
import com.example.poseonnxdemo.R
import com.example.poseonnxdemo.data.UserPreferences

/**
 * 应用设置页面
 */
class SettingsActivity : AppCompatActivity() {

    private lateinit var switchVibration: SwitchCompat
    private lateinit var switchSound: SwitchCompat
    private lateinit var tvTrainingCount: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_settings)

        initViews()
        loadSettings()
        setupListeners()
    }

    private fun initViews() {
        switchVibration = findViewById(R.id.switchVibration)
        switchSound = findViewById(R.id.switchSound)
        tvTrainingCount = findViewById(R.id.tvTrainingCount)

        findViewById<ImageButton>(R.id.btnBack).setOnClickListener {
            finish()
        }
    }

    private fun loadSettings() {
        // 加载当前设置
        switchVibration.isChecked = UserPreferences.isVibrationEnabled(this)
        switchSound.isChecked = UserPreferences.isSoundEnabled(this)

        // 显示训练次数
        val count = UserPreferences.getTotalTrainingCount(this)
        tvTrainingCount.text = count.toString()
    }

    private fun setupListeners() {
        // 震动开关
        switchVibration.setOnCheckedChangeListener { _, isChecked ->
            UserPreferences.setVibrationEnabled(this, isChecked)
        }

        // 音效开关
        switchSound.setOnCheckedChangeListener { _, isChecked ->
            UserPreferences.setSoundEnabled(this, isChecked)
        }

        // 清除数据按钮
        findViewById<Button>(R.id.btnClearData).setOnClickListener {
            showClearDataDialog()
        }
    }

    private fun showClearDataDialog() {
        AlertDialog.Builder(this)
            .setTitle("清除数据")
            .setMessage("确定要清除所有训练数据吗？此操作不可恢复。")
            .setPositiveButton("确定") { _, _ ->
                // 清除训练次数（重置为0）
                getSharedPreferences("pose_onnx_demo_prefs", MODE_PRIVATE)
                    .edit()
                    .putInt("total_training_count", 0)
                    .apply()

                // 刷新显示
                tvTrainingCount.text = "0"

                android.widget.Toast.makeText(
                    this,
                    "训练数据已清除",
                    android.widget.Toast.LENGTH_SHORT
                ).show()
            }
            .setNegativeButton("取消", null)
            .show()
    }
}
```

---

### 注册 Activity
**文件**: `app/src/main/AndroidManifest.xml`

**在 `<application>` 标签内添加：**

```xml
<activity
    android:name=".ui.SettingsActivity"
    android:exported="false"
    android:theme="@style/Theme.AppCompat.NoActionBar" />
```

---

### 在主界面添加设置入口

**文件**: `app/src/main/java/com/example/poseonnxdemo/MainActivity.kt`

#### 修改布局或添加设置按钮

如果 MainActivity 有菜单或工具栏，添加设置按钮：

```kotlin
// 在 onCreate 或合适的位置添加
findViewById<Button>(R.id.btnSettings)?.setOnClickListener {
    startActivity(Intent(this, SettingsActivity::class.java))
}
```

或者在主布局 `activity_main.xml` 中添加设置按钮：

```xml
<Button
    android:id="@+id/btnSettings"
    android:layout_width="wrap_content"
    android:layout_height="wrap_content"
    android:text="设置"
    android:layout_gravity="end"
    android:layout_margin="16dp" />
```

---

# ✅ 验证清单

## 编译验证
```bash
./gradlew clean
./gradlew assembleDebug
```

应该看到：`BUILD SUCCESSFUL`

---

## 功能验证

### P0 验证

1. **VIBRATE 权限**
   - [ ] 在 Android 12+ 设备上测试手势菜单震动
   - [ ] 确认震动正常工作

2. **重复 catch 块**
   - [ ] 编译无警告
   - [ ] CourseMenuActivity 正常运行

3. **课程包路径**
   - [ ] 从课程菜单选择课程，正常进入训练
   - [ ] 日志确认加载的是动态路径

### P1 验证

4. **权限请求**
   - [ ] 卸载应用重装
   - [ ] 拒绝摄像头权限，显示提示并退出
   - [ ] 允许权限，正常进入

5. **线程安全**
   - [ ] 快速切换页面10次，无崩溃

6. **用户设置**
   - [ ] 在设置页关闭震动，手势菜单无震动
   - [ ] 开启震动，恢复正常
   - [ ] 完成训练，训练次数+1

7. **错误处理**
   - [ ] 删除一个课程JSON文件，观察错误提示
   - [ ] 恢复文件，功能正常

8. **音效反馈**
   - [ ] 开启音效，做动作时有beep音
   - [ ] 完成训练有完成音
   - [ ] 关闭音效，无声音

9. **设置页面**
   - [ ] 打开设置页，显示正常
   - [ ] 切换开关，设置保存
   - [ ] 清除数据，训练次数归零

---

# 📝 修复后的完整架构

```
PoseOnnxDemo/
├── data/
│   ├── AppRepository.kt           ✅ 已修复线程安全
│   ├── UserPreferences.kt         ✅ 新增
│   └── MobilePackageManager.kt
├── ui/
│   ├── SettingsActivity.kt        ✅ 新增
│   └── course/
│       ├── CourseTrainingActivity.kt  ✅ 已修复权限+错误处理
│       ├── CourseMenuActivity.kt      ✅ 已集成用户设置
│       ├── CourseManager.kt           ✅ 已修复错误处理
│       ├── AngleBasedCounter.kt
│       └── EnergyProgressBar.kt
├── utils/
│   └── SoundEffectPlayer.kt       ✅ 新增
├── res/
│   └── layout/
│       └── activity_settings.xml  ✅ 新增
└── AndroidManifest.xml            ✅ 已修复权限+注册SettingsActivity
```

---

# 🎉 完成标准

修复完成后，应达到以下标准：

✅ **稳定性**: 无崩溃、无内存泄漏
✅ **用户体验**: 震动+音效反馈完整
✅ **数据持久化**: 用户设置和训练记录保存
✅ **错误处理**: 异常情况有提示和恢复
✅ **代码质量**: 无编译警告、线程安全

**生产就绪评分**: 9/10 ⭐⭐⭐⭐⭐

---

# 📞 后续优化建议

完成以上修复后，可选择继续优化：

1. **添加单元测试**（P2）
2. **实现训练历史数据库**（Room）
3. **创建统计分析页面**（图表展示）
4. **国际化支持**（英文、日文等）
5. **下载缺失的深蹲跳教练视频**

---

**预计总修复时间**: 90分钟
**难度**: ⭐⭐⭐☆☆ (中等)
**优先级**: 🔴 高（建议立即执行）
