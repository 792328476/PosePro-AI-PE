# PoseOnnxDemo Status

## 当前阶段
- 启动页 `MainActivity` 提供“视频识别”“实时识别”“日志查看”三项入口。
- 视频离线识别使用 Media3 ExoPlayer + `PlayerView`（TextureView 输出）截取帧，独立推理线程按 33 ms 节流并限制队列长度为 2，支持 360/480/640 分辨率切换，并在 HUD 实时显示解码/推理 FPS 以及丢帧率。
- `PoseLandmarkerWrapper`（MediaPipe Tasks Vision 0.10.14，VIDEO 模式 + CPU delegate）输出 33 个关键点；`OnnxActionClassifier`（ONNX Runtime 1.19.2）进行动作分类与置信度计算，并结合 `AngleSetting` 对当前动作进行次数累计与得分统计。
- `LiveActivity` 基于 CameraX `ImageAnalysis` + `LivePoseLandmarker` 异步推理，优先 GPU delegate，失败时自动退回 CPU；支持前/后摄切换、镜像展示，界面显示采样与绘制 FPS。
- `PoseOverlayView` 硬件加速绘制骨架；`PerfTracer` 统计 t_in/t_inf/t_draw 的均值和 p95；`SessionLogger` + `LogViewerActivity` 保存并查看最近 500 条运行日志。

## 代码 & 资源布局
- 项目根目录：`C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo`
- 关键资源：
  - MediaPipe Tasks AAR：`app/libs/tasks-core-0.10.14.aar`、`app/libs/tasks-vision-0.10.14.aar`
  - Pose 模型：`app/src/main/assets/models/pose_landmarker_lite.task`
  - 动作包：`app/src/main/assets/mobile_package/pose_mobile_20250929_031024/`（含 `action_mapping.json`、`angle_settings.json`、`lstm_model.onnx`）
  - 示例视频：`app/src/main/assets/videos/kaihetiao.mp4`
- 核心代码：
  - `VideoActivity`：视频选择/播放、帧采集、推理调度、角度计数、性能 HUD。
  - `LiveActivity`：CameraX 预览、异步检测、摄像头切换与镜像。
  - `LivePoseLandmarker` / `PoseLandmarkerWrapper`：封装 MediaPipe LIVE_STREAM / VIDEO 两种运行模式。
  - `OnnxActionClassifier`：ONNX Runtime 会话初始化、热身与分类输出。
  - `PoseOverlayView`：根据旋转/镜像参数绘制骨架连线。
  - `MobilePackageManager` + `AppRepository`：解析最新模型包、缓存动作与角度配置。
  - `SessionLogger`、`PerfTracer`、`FpsCounter`：运行期间的指标与调试工具。
  - `HardwareVideoDecoder`：MediaCodec 硬解封装尚未接入当前流程，保留作后续探索。

## 使用说明
1. 执行 `./gradlew assembleDebug` 进行构建（2025-10-06 验证通过）。
2. 首次进入“视频识别”界面时等待 ONNX 模型热身完成（按钮解锁后再选择 视频 / URI）。播放期间可切换截帧分辨率，并观察 HUD 与骨架覆盖效果。
3. “实时识别”入口会请求 `CAMERA` 权限，允许后开启 CameraX 预览，可通过“切换”按钮更换前/后摄并实时显示 FPS 与骨架。
4. “日志查看”入口可查看/清空当前 `SessionLogger` 中的 500 条内存日志，配合 Logcat 的 `PerfTracer` 输出定位性能瓶颈。

## 后续计划
- 将 `HardwareVideoDecoder` 与推理线程衔接，验证直接使用 YUV 帧（避免 TextureView 截图）对延迟与功耗的影响，并补上统计日志中的实际数值。
- 利用 `AngleSetting.scoreItems` 等配置细化动作评分公式，并把计数/评分结果在 UI 中做更友好的呈现（图表或历史记录）。
- Live 模式补充动作分类与计数复用逻辑，形成与视频模式一致的体验，并评估 GPU delegate 在部分设备上的兼容性日志。
- 清理/拆分长达 800+ 行的 `VideoActivity`，提炼播放器、推理、计数模块，便于后续维护与单元测试。
