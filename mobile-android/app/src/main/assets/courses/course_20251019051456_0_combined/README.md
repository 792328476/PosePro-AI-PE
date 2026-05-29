# 移动端课程包使用说明（完整版）

## 📦 包内容
本包是为移动端（Android/iOS）应用准备的完整课程数据包，包含以下内容：

### 核心数据文件
1. **course_manifest.json** - 课程清单（动作列表、文件索引）
2. **angle_settings.json** - 各动作的角度阈值配置
3. **action_mapping.json** - 动作类型映射表
4. **unity_config.json** - Unity集成配置（骨骼映射）
5. **lstm_model.onnx** - LSTM识别模型（可选，如果包含）

### 动作数据
6. **actions/*.json** - 关键点JSON数据（轻量化，仅必要字段）
7. **videos/*.mp4** - 骨架渲染视频（备用）
8. **coach_videos/*.mp4** - 教练真人示范视频（推荐使用）

## 📊 课程信息
- 课程名称: 实验课程
- 动作数量: 8
- 导出时间: 2025-10-20 01:07:38
- 关键点数据: 10537.69KB
- 骨架视频: 0.00MB
- 教练视频: 144.54MB
- **总大小: 154.83MB**

## 📁 文件结构
```
course_20251019051456_0_combined/
├── course_manifest.json       # 课程清单
├── angle_settings.json         # 角度阈值配置
├── action_mapping.json         # 动作映射表
├── unity_config.json           # Unity配置
├── lstm_model.onnx            # LSTM模型（可选）
├── actions/                    # 关键点数据（轻量）
│   ├── action_xxx.json
│   └── ...
├── videos/                     # 骨架视频（备用）
│   ├── action_xxx.mp4
│   └── ...
├── coach_videos/              # 教练视频（推荐）⭐
│   ├── action_xxx_coach.mp4
│   └── ...
└── README.md
```

## 🚀 使用方案

### 推荐方案：教练视频 + 实时对比
```kotlin
// Android示例
fun playCoachAction(actionId: String) {
    val manifest = loadCourseManifest()
    val action = manifest.actions.find { it.id == actionId }

    if (action.hasCoachVideo) {
        // 1. 播放教练真人视频
        videoPlayer.setDataSource("coach_videos/${action.coachVideoFile}")
        videoPlayer.start()

        // 2. 加载关键点数据用于实时对比
        val keypoints = loadActionKeypoints("actions/${action.jsonFile}")
        startRealtimeComparison(keypoints)
    }
}
```

### angle_settings.json 使用说明
此文件包含每个动作的角度阈值配置，用于动作识别和计数：
```json
{
  "俯卧撑": {
    "max_angle": 160,        // 手臂伸直最大角度
    "min_angle": 60,         // 手臂弯曲最小角度
    "joint_points": [        // 计算角度的关节点
      "LEFT_SHOULDER",
      "LEFT_ELBOW",
      "LEFT_WRIST"
    ]
  }
}
```

### action_mapping.json 使用说明
动作类型索引映射，用于LSTM模型识别：
```json
{
  "action_mapping": [
    {"index": 0, "chinese_name": "俯卧撑", "folder_name": "fuwochen"},
    {"index": 1, "chinese_name": "深蹲", "folder_name": "shendunsquat"}
  ]
}
```

## 📱 移动端集成步骤

### 1. 复制文件到应用
```bash
# Android
cp -r course_xxx_combined/* app/src/main/assets/courses/

# iOS
# 将文件夹拖入 Xcode 项目
```

### 2. 加载课程数据
```kotlin
// 加载课程清单
val manifest = assets.open("courses/course_manifest.json")
    .bufferedReader().use { it.readText() }
val course = Json.decodeFromString<CourseManifest>(manifest)

// 加载角度配置
val angleSettings = assets.open("courses/angle_settings.json")
    .bufferedReader().use { it.readText() }
```

### 3. 播放教练视频
```kotlin
val videoUri = Uri.parse("android.resource://${packageName}/courses/coach_videos/${filename}")
videoView.setVideoURI(videoUri)
videoView.start()
```

### 4. 实时动作对比
```kotlin
// 加载标准动作关键点
val actionData = loadActionKeypoints(action.jsonFile)

// MediaPipe 实时检测
val poseDetector = PoseDetector.createFromOptions(context, options)
poseDetector.process(inputImage)
    .addOnSuccessListener { results ->
        // 与标准动作比对
        val similarity = compareKeypoints(results, actionData)
        showFeedback(similarity)
    }
```

## ⚙️ 配置文件详解

### course_manifest.json
记录所有动作的元数据：
- `has_coach_video`: 是否有教练视频
- `coach_video_file`: 教练视频路径
- `skeleton_video_file`: 骨架视频路径
- `json_file`: 关键点JSON路径
- `total_frames`: 总帧数
- `duration_seconds`: 时长

### 关键点JSON格式
```json
{
  "id": "action_xxx",
  "name": "俯卧撑",
  "fps": 30.0,
  "total_frames": 611,
  "duration_seconds": 20.37,
  "keypoints_sequence": [
    [x1, y1, z1, x2, y2, z2, ..., x33, y33, z33],  // 第1帧33个关键点
    [x1, y1, z1, x2, y2, z2, ..., x33, y33, z33],  // 第2帧
    ...
  ]
}
```

## 🎯 注意事项
1. 关键点坐标已归一化（0.0-1.0），使用时需乘以屏幕尺寸
2. Y轴坐标在Unity/OpenGL中需要反转
3. 优先使用教练视频，如`has_coach_video: false`则降级使用骨架视频
4. LSTM模型为可选项，纯角度计数模式不需要模型

## 💡 性能优化建议
- **低端设备**：使用教练视频，关闭实时渲染
- **中端设备**：教练视频 + 简单对比
- **高端设备**：教练视频 + 实时骨架叠加显示

## 🔧 技术支持
如有问题，请检查：
1. 文件路径是否正确（Android区分大小写）
2. angle_settings.json 中是否有对应动作的配置
3. 教练视频编码格式是否兼容（推荐H.264）
