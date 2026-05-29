# 📱 课程训练功能完整开发方案

> **项目**: PoseOnnxDemo 课程训练模块
> **创建时间**: 2025-10-20
> **状态**: 文件集成已完成 ✅ | 核心功能开发中 🚧

---

## 📊 项目概览

### 目标功能
实现一个完整的**手势体感交互课程训练系统**，包括：
1. **��程菜单** - Metro UI 风格 + 手势体感交互（已完成 ✅）
2. **训练界面** - 双屏布局 + 实时计数 + 3D进度条（待开发 🚧）
3. **角度计数** - 纯角度计数，不使用LSTM（待开发 🚧）

### 课程数据
- **课程ID**: course_20251019051456_0
- **课程名称**: 实验课程
- **动作数量**: 8个
- **总时长**: 约5-6分钟

**8个动作列表**:
1. 热身小跑 (30秒) ✅ 有视频
2. 后踢腿 (20次/20秒) ✅ 有视频
3. 摇绳跳 (30次/30秒) ✅ 有视频
4. 开合跳 (20次/20秒) ✅ 有视频
5. 踢腿跳 (20次/20秒) ✅ 有视频
6. 深蹲跳 (15次/20秒) ❌ 视频缺失
7. 高抬腿 (20次/20秒) ✅ 有视频
8. 左右跳 (20次/20秒) ✅ 有视频

---

## ✅ 已完成工作

### 1. 文件集成 ✅

#### 课程包已复制
```
源目录: C:\Users\zhangqf\Desktop\course_20251019051456_0_combined\
目标: app/src/main/assets/courses/course_20251019051456_0_combined/

包含内容:
├── course_manifest.json ✅
├── course_config.json ✅ (新创建)
├── angle_settings.json ✅
├── action_mapping.json ✅ (已修正)
├── actions/*.json (8个) ✅
├── coach_videos/*.mp4 (7个) ✅
└── videos/*.mp4 (骨架视频)
```

#### 配置文件已创建/修正

**course_config.json** ✅
```json
{
  "course_id": "course_20251019051456_0",
  "course_name": "实验课程",
  "total_actions": 8,
  "requirements": [
    {
      "action_index": 0,
      "action_name": "热身小跑",
      "target_count": null,
      "duration_seconds": 30,
      "completion_mode": "time"
    },
    {
      "action_index": 1,
      "action_name": "后踢腿",
      "target_count": 20,
      "duration_seconds": 20,
      "completion_mode": "hybrid"
    }
    // ... 其他6个动作
  ]
}
```

**action_mapping.json** ✅ (已修正深蹲跳映射)
```json
{
  "action_mapping": [
    {"index": 0, "chinese_name": "热身小跑", "folder_name": "warm_up_jog"},
    {"index": 1, "chinese_name": "后踢腿", "folder_name": "back_kick"},
    {"index": 5, "chinese_name": "深蹲跳", "folder_name": "squat_jump"}
    // ... 其他动作
  ]
}
```

### 2. 手势菜单已实现 ✅

**已完成组件**:
- ✅ CourseMenuActivity - 手势体感交互菜单
- ✅ HandGestureController - 手势控制器（3秒悬停触发）
- ✅ HandCursorView - 手掌光标显示
- ✅ CourseActionButton - 带进度圈的动作按钮
- ✅ MediaPipe Hands 集成

**功能状态**: 可正常运行 ✅

### 3. 待手动下载 ⚠️

**MediaPipe Hands 模型**:
- 文件名: `hand_landmarker.task`
- 下载地址: https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
- 保存到: `app/src/main/assets/models/hand_landmarker.task`
- 文件大小: 约 9MB

---

## 🚧 待开发工作

### 核心任务优先级

| 优先级 | 任务 | 工作量 | 状态 |
|--------|------|--------|------|
| **P1** | 重写 CourseTrainingActivity | 4小时 | 🚧 |
| **P1** | 创建 CourseManager | 1小时 | 🚧 |
| **P1** | 创建 AngleBasedCounter | 2小时 | 🚧 |
| **P1** | 创建 EnergyProgressBar | 2小时 | 🚧 |
| **P2** | 音效集成 | 0.5小时 | 📋 |
| **P2** | 震动反馈优化 | 0.5小时 | 📋 |

**预计总工作量**: 1-2天

---

## 📐 训练界面设计

### 最终效果预览

```
┌──────────────────────────────────────────────┐
│ [←]  开合跳 (3/8)                     [⏸]   │  ← 顶部栏
├──────────────────┬───────────────────────────┤
│                  │  ┌─────────────────────┐  │
│                  │  │ 📷 实时摄像头        │  │
│  🎬 教练视频      │  │ + 骨骼叠加          │  │  ← 双屏布局
│                  │  └─────────────────────┘  │
│  (左侧占50%)     │   计数: 12 / 20 次       │  ← 右侧占50%
│                  │   评分: 85 分            │
│                  │   ✓ 手臂角度标准         │
│                  │   ⚠ 膝盖弯曲不足         │
├──────────────────┴───────────────────────────┤
│ ╔════════════════════════════════════════╗  │
│ ║ [████████████░░░░░░░░] 60% 🔥         ║  │  ← 3D进度条
│ ╚════════════════════════════════════════╝  │
│ 已完成: 热身✅ 后踢腿✅ 摇绳跳✅          │  ← 进度文字
│ 当前: 开合跳 🔄  剩余: 4个动作           │
└──────────────────────────────────────────────┘
```

### 核心功能流程

```mermaid
graph LR
    A[开始训练] --> B[播放教练视频]
    B --> C[启动实时摄像头]
    C --> D[MediaPipe 检测姿态]
    D --> E[角度计数器]
    E --> F{达到目标?}
    F -->|否| D
    F -->|是| G[显示休息倒计时]
    G --> H{还有下一个?}
    H -->|是| A
    H -->|否| I[显示完成报告]
```

---

## 📦 代码实现

### 任务1: 重写布局文件

**文件**: `app/src/main/res/layout/activity_course_training.xml`

**完整代码**:
```xml
<?xml version="1.0" encoding="utf-8"?>
<FrameLayout xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:background="#000000">

    <!-- 主布局：左右分屏 -->
    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:orientation="vertical">

        <!-- 顶部信息栏 -->
        <LinearLayout
            android:id="@+id/topBar"
            android:layout_width="match_parent"
            android:layout_height="56dp"
            android:background="#1E1E1E"
            android:gravity="center_vertical"
            android:paddingHorizontal="16dp">

            <ImageButton
                android:id="@+id/btnBack"
                android:layout_width="40dp"
                android:layout_height="40dp"
                android:background="?attr/selectableItemBackgroundBorderless"
                android:contentDescription="返回"
                android:src="@android:drawable/ic_menu_close_clear_cancel"
                android:tint="#FFFFFF" />

            <TextView
                android:id="@+id/tvActionTitle"
                android:layout_width="0dp"
                android:layout_height="wrap_content"
                android:layout_weight="1"
                android:gravity="center"
                android:textColor="#FFFFFF"
                android:textSize="20sp"
                android:textStyle="bold" />

            <ImageButton
                android:id="@+id/btnPause"
                android:layout_width="40dp"
                android:layout_height="40dp"
                android:background="?attr/selectableItemBackgroundBorderless"
                android:contentDescription="暂停"
                android:src="@android:drawable/ic_media_pause"
                android:tint="#FFFFFF" />
        </LinearLayout>

        <!-- 双屏布局：左教练视频 + 右实时摄像头 -->
        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="0dp"
            android:layout_weight="1"
            android:orientation="horizontal">

            <!-- 左侧：教练视频 -->
            <FrameLayout
                android:layout_width="0dp"
                android:layout_height="match_parent"
                android:layout_weight="1">

                <com.google.android.exoplayer2.ui.PlayerView
                    android:id="@+id/coachVideoPlayer"
                    android:layout_width="match_parent"
                    android:layout_height="match_parent"
                    app:resize_mode="fit"
                    app:use_controller="false" />

                <TextView
                    android:id="@+id/tvCoachLabel"
                    android:layout_width="wrap_content"
                    android:layout_height="wrap_content"
                    android:layout_gravity="top|start"
                    android:layout_margin="8dp"
                    android:background="#80000000"
                    android:padding="4dp"
                    android:text="教练示范"
                    android:textColor="#FFFFFF"
                    android:textSize="12sp" />
            </FrameLayout>

            <!-- 右侧：实时摄像头 + 骨骼叠加 -->
            <FrameLayout
                android:layout_width="0dp"
                android:layout_height="match_parent"
                android:layout_weight="1">

                <androidx.camera.view.PreviewView
                    android:id="@+id/cameraPreview"
                    android:layout_width="match_parent"
                    android:layout_height="match_parent" />

                <com.example.poseonnxdemo.pose.PoseOverlayView
                    android:id="@+id/poseOverlay"
                    android:layout_width="match_parent"
                    android:layout_height="match_parent" />

                <!-- 实时信息卡片 -->
                <LinearLayout
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:layout_gravity="bottom"
                    android:background="#CC000000"
                    android:orientation="vertical"
                    android:padding="16dp">

                    <TextView
                        android:id="@+id/tvCount"
                        android:layout_width="wrap_content"
                        android:layout_height="wrap_content"
                        android:text="计数: 0 / 20"
                        android:textColor="#FFFFFF"
                        android:textSize="24sp"
                        android:textStyle="bold" />

                    <TextView
                        android:id="@+id/tvScore"
                        android:layout_width="wrap_content"
                        android:layout_height="wrap_content"
                        android:layout_marginTop="4dp"
                        android:text="评分: -- 分"
                        android:textColor="#4CAF50"
                        android:textSize="18sp" />

                    <TextView
                        android:id="@+id/tvHint"
                        android:layout_width="wrap_content"
                        android:layout_height="wrap_content"
                        android:layout_marginTop="4dp"
                        android:text="准备开始..."
                        android:textColor="#FFC107"
                        android:textSize="14sp" />
                </LinearLayout>
            </FrameLayout>
        </LinearLayout>

        <!-- 3D进度条 -->
        <com.example.poseonnxdemo.ui.course.EnergyProgressBar
            android:id="@+id/energyProgressBar"
            android:layout_width="match_parent"
            android:layout_height="100dp"
            android:padding="16dp" />

        <!-- 底部进度文字 -->
        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:background="#1E1E1E"
            android:orientation="vertical"
            android:padding="12dp">

            <TextView
                android:id="@+id/tvCompletedActions"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="已完成: --"
                android:textColor="#4CAF50"
                android:textSize="14sp" />

            <TextView
                android:id="@+id/tvCurrentAction"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="4dp"
                android:text="当前: --"
                android:textColor="#FFFFFF"
                android:textSize="14sp" />

            <TextView
                android:id="@+id/tvRemainingActions"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="4dp"
                android:text="剩余: --"
                android:textColor="#CCCCCC"
                android:textSize="14sp" />
        </LinearLayout>
    </LinearLayout>

    <!-- 休息倒计时遮罩层 -->
    <FrameLayout
        android:id="@+id/restOverlay"
        android:layout_width="match_parent"
        android:layout_height="match_parent"
        android:background="#DD000000"
        android:visibility="gone">

        <LinearLayout
            android:layout_width="wrap_content"
            android:layout_height="wrap_content"
            android:layout_gravity="center"
            android:gravity="center"
            android:orientation="vertical">

            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="休息时间"
                android:textColor="#FFFFFF"
                android:textSize="32sp"
                android:textStyle="bold" />

            <TextView
                android:id="@+id/tvRestCountdown"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="24dp"
                android:text="10"
                android:textColor="#4CAF50"
                android:textSize="80sp"
                android:textStyle="bold" />

            <TextView
                android:id="@+id/tvNextAction"
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="24dp"
                android:text="下一个: 踢腿跳"
                android:textColor="#CCCCCC"
                android:textSize="20sp" />
        </LinearLayout>
    </FrameLayout>

</FrameLayout>
```

**要点**:
- 使用 `LinearLayout` 实现左右分屏（左教练视频 + 右实时摄像头）
- 底部 `EnergyProgressBar` 自定义进度条
- `restOverlay` 休息倒计时遮罩层（默认隐藏）

---

### 任务2: 创建 CourseManager.kt

**文件**: `app/src/main/java/com/example/poseonnxdemo/ui/course/CourseManager.kt`

**用途**: 加载和管理课程数据

**完整代码**: 见附录A

**核心方法**:
- `getCurrentAction(index: Int)` - 获取当前动作信息
- `getRequirement(index: Int)` - 获取训练要求（次数/时长）
- `getTotalActions()` - 获取总动作数

---

### 任务3: 创建 AngleBasedCounter.kt

**文件**: `app/src/main/java/com/example/poseonnxdemo/ui/course/AngleBasedCounter.kt`

**用途**: 纯角度计数逻辑（不使用LSTM）

**完整代码**: 见附录B

**核心逻辑**:
```kotlin
状态机：
IDLE → AT_MAX → AT_MIN → 计数+1 → AT_MAX ...

角度计算：
- 三点角度：calculateThreePointAngle(point1, vertex, point2)
- 两点距离：用于高抬腿等动作

评分系统：
- 角度偏差评分 (70%)
- 稳定性评分 (30%)
```

**配置来源**: `angle_settings.json`

---

### 任务4: 创建 EnergyProgressBar.kt

**文件**: `app/src/main/java/com/example/poseonnxdemo/ui/course/EnergyProgressBar.kt`

**用途**: 3D能量进度条（渐变 + 粒子特效）

**完整代码**: 见附录C

**特效**:
- ✅ 渐变色填充（橙→黄→绿）
- ✅ 脉冲光效（呼吸效果）
- ✅ 粒子特效（火花飞溅）
- ✅ 里程碑标记（8个分段点）
- ✅ 爆发动画（每5次计数）

---

### 任务5: 重写 CourseTrainingActivity.kt

**文件**: `app/src/main/java/com/example/poseonnxdemo/ui/course/CourseTrainingActivity.kt`

**用途**: 训练界面主Activity

**完整代码**: 见附录D

**核心功能**:
1. **ExoPlayer 播放教练视频**
2. **CameraX + LivePoseLandmarker 实时检测**
3. **AngleBasedCounter 角度计数**
4. **动作完成判定**（次数/时长/混合）
5. **休息倒计时**（10秒）
6. **课程进度管理**

**关键流程**:
```kotlin
onCreate()
  → initCourse()
  → initCamera()
  → initPoseDetection()
  → startTraining()

processFrame(imageProxy)
  → livePoseLandmarker.detectAsync()
  → onPoseDetected(landmarks)
  → angleCounter.processFrame()
  → checkCompletion()
  → onActionCompleted()
  → showRestCountdown()
  → startTraining() // 下一个动作
```

---

## 📋 开发任务清单（CODEX执行）

### ✅ 阶段0：准备工作（已完成）
- [x] 复制课程包到 assets/courses/
- [x] 创建 course_config.json
- [x] 修正 action_mapping.json
- [ ] 下载 hand_landmarker.task（需手动）

### 🚧 阶段1：核心组件开发

#### 步骤1：创建 EnergyProgressBar.kt
```bash
文件: app/src/main/java/com/example/poseonnxdemo/ui/course/EnergyProgressBar.kt
操作: 新建文件，复制附录C的完整代码
验证: 编译通过
```

#### 步骤2：创建数据模型
```bash
文件: app/src/main/java/com/example/poseonnxdemo/ui/course/CourseModels.kt
操作: 新建文件，复制附录A中的数据类（CourseManifest, CourseConfig等）
验证: 编译通过
```

#### 步骤3：创建 CourseManager.kt
```bash
文件: app/src/main/java/com/example/poseonnxdemo/ui/course/CourseManager.kt
操作: 新建文件，复制附录A的完整代码
验证: 能正确加载 course_manifest.json 和 course_config.json
```

#### 步骤4：创建 AngleBasedCounter.kt
```bash
文件: app/src/main/java/com/example/poseonnxdemo/ui/course/AngleBasedCounter.kt
操作: 新建文件，复制附录B的完整代码
验证: 能正确读取 angle_settings.json
```

#### 步骤5：重写布局文件
```bash
文件: app/src/main/res/layout/activity_course_training.xml
操作: 完全替换现有内容，使用任务1的完整XML
验证: 布局预览正常
```

#### 步骤6：重写 CourseTrainingActivity.kt
```bash
文件: app/src/main/java/com/example/poseonnxdemo/ui/course/CourseTrainingActivity.kt
操作: 完全替换现有内容，使用附录D的完整代码
验证:
- 编译通过
- 所有导入正确
- ExoPlayer 依赖已添加
```

### 🎯 阶段2：测试验证

#### 编译测试
```bash
./gradlew assembleDebug
```

#### 功能测试清单
- [ ] 启动 CourseMenuActivity，手势交互正常
- [ ] 点击某个动作，跳转到 CourseTrainingActivity
- [ ] 左侧教练视频播放正常
- [ ] 右侧实时摄像头显示正常
- [ ] 骨骼叠加绘制正常
- [ ] 做一个动作，计数+1
- [ ] 3D进度条动画流畅
- [ ] 粒子特效显示
- [ ] 达到目标后显示休息倒计时
- [ ] 休息结束后自动进入下一个动作
- [ ] 完成8个动作后显示完成对话框

---

## 🔧 依赖检查

### 确保 build.gradle.kts 包含

```kotlin
dependencies {
    // ExoPlayer（用于播放教练视频）
    implementation("androidx.media3:media3-exoplayer:1.2.0")
    implementation("androidx.media3:media3-ui:1.2.0")

    // MediaPipe（已有）
    implementation(files("libs/tasks-vision-0.10.14.aar"))
    implementation(files("libs/tasks-core-0.10.14.aar"))

    // CameraX（已有）
    implementation("androidx.camera:camera-core:1.3.0")
    implementation("androidx.camera:camera-camera2:1.3.0")
    implementation("androidx.camera:camera-lifecycle:1.3.0")
    implementation("androidx.camera:camera-view:1.3.0")
}
```

### 确保 AndroidManifest.xml 包含

```xml
<uses-permission android:name="android.permission.CAMERA" />
<uses-permission android:name="android.permission.VIBRATE" />

<application>
    ...
    <activity
        android:name=".ui.course.CourseMenuActivity"
        android:screenOrientation="portrait" />

    <activity
        android:name=".ui.course.CourseTrainingActivity"
        android:screenOrientation="landscape" /> <!-- 横屏训练 -->
</application>
```

---

## 📝 注意事项

### 1. 深蹲跳视频缺失处理
```kotlin
// 在 CourseTrainingActivity 中
if (action.hasCoachVideo) {
    playCoachVideo(action.coachVideoFile!!)
} else {
    // 显示占位符
    tvCoachLabel.text = "该动作暂无教练视频"
    coachVideoPlayer.visibility = View.GONE
}
```

### 2. 资源路径处理
```kotlin
// 从 assets 加载视频
val videoPath = "courses/course_20251019051456_0_combined/${action.coachVideoFile}"
val uri = Uri.parse("asset:///$videoPath")
```

### 3. 生命周期管理
```kotlin
override fun onDestroy() {
    super.onDestroy()
    exoPlayer?.release()  // 释放视频播放器
    cameraProvider?.unbindAll()  // 解绑摄像头
    cameraExecutor.shutdown()  // 关闭线程池
    livePoseLandmarker.close()  // 关闭姿态检测器
}
```

### 4. 性能优化
- 视频播放使用 `use_controller="false"` 隐藏控制栏
- 摄像头使用 `STRATEGY_KEEP_ONLY_LATEST` 避免积压
- 角度计算历史仅保留30帧

---

## 🎯 完成标准

### 功能完整性 ✅
- [x] 课程菜单手势交互
- [ ] 训练界面双屏布局
- [ ] 教练视频播放
- [ ] 实时姿态检测
- [ ] 角度计数
- [ ] 3D进度条
- [ ] 休息倒计时
- [ ] 课程进度管理

### 代码质量 ✅
- [ ] 编译通过，无错误
- [ ] 无内存泄漏
- [ ] 生命周期管理正确
- [ ] 线程安全
- [ ] 注释清晰

### 用户体验 ✅
- [ ] UI流畅（60fps）
- [ ] 计数准确
- [ ] 反馈及时（震动、音效）
- [ ] 错误提示友好

---

## 📚 完整代码

**所有完整代码请查看**: [`COURSE_CODE_APPENDIX.md`](./COURSE_CODE_APPENDIX.md)

**包含内容**:
- ✅ 附录A: CourseManager.kt + 数据模型（完整）
- ✅ 附录B: AngleBasedCounter.kt（完整）
- ✅ 附录C: EnergyProgressBar.kt（完整）
- ✅ 附录D: CourseTrainingActivity.kt（完整，分3部分）

**文件清单**:
1. `CourseManager.kt` - 课程管理器
2. `AngleBasedCounter.kt` - 角度计数器
3. `EnergyProgressBar.kt` - 3D进度条
4. `CourseTrainingActivity.kt` - 训练界面主Activity
5. `activity_course_training.xml` - 布局文件（见前文）

---

## 🚀 快速启动命令（CODEX执行）

```bash
# 1. 创建所有新文件
touch app/src/main/java/com/example/poseonnxdemo/ui/course/CourseModels.kt
touch app/src/main/java/com/example/poseonnxdemo/ui/course/CourseManager.kt
touch app/src/main/java/com/example/poseonnxdemo/ui/course/AngleBasedCounter.kt
touch app/src/main/java/com/example/poseonnxdemo/ui/course/EnergyProgressBar.kt

# 2. 复制代码到各文件（从附录）

# 3. 重写布局和Activity
# - activity_course_training.xml
# - CourseTrainingActivity.kt

# 4. 编译测试
./gradlew assembleDebug

# 5. 运行并测试
```

---

## 📞 联系与反馈

如有问题或需要调整，请反馈：
1. 编译错误 → 检查依赖和导入
2. 运行时崩溃 → 检查资源文件路径
3. 功能不符预期 → 调整参数配置

---

**文档版本**: v1.0
**最后更新**: 2025-10-20
**状态**: 文件准备完成 ✅ | 等待CODEX实施 🚧
