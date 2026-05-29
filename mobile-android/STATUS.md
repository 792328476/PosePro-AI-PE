# PoseOnnxDemo Status

## 当前阶段
- 启动页 `MainActivity` 提供“视频识别”“实时识别”“日志查看”三项入口。
- 视频离线识别使用 Media3 ExoPlayer + `PlayerView`（TextureView 输出）截取帧，独立推理线程按 33 ms 节流并限制队列长度为 2；支持 360/480/640 分辨率切换，HUD 实时显示解码/推理 FPS 与丢帧率；推理链路由 `PoseLandmarkerWrapper` + `OnnxActionClassifier` + 角度计数组成。
- 实时识别（`LiveActivity`）基于 CameraX `ImageAnalysis`，每帧在 `LivePoseLandmarker` 中优先使用 GPU delegate 检测骨架，并构建 33 帧滑动窗口；`OnnxActionClassifier` 对 hip 归一化后的关键点序列进行分类，置信度 >= 0.7 且稳定 3 帧后才计入；界面显示当前动作、置信度、累计次数与平均得分，并保持 `SessionLogger`/`PerfTracer` 统计。
- `MobilePackageManager` + `AppRepository` 启动时加载最新的移动端模型包（动作映射、角度配置、ONNX 模型），供视频与实时双模式共享。
- `PoseOverlayView` 采用硬件加速绘制骨架；`FpsCounter`、`PerfTracer`、`SessionLogger` 负责实时性能与日志监控；`LogViewerActivity` 提供 500 条内存日志的查看/清空能力。

## 代码 & 资源布局
- 项目根目录：`C:\\Users\\zhangqf\\AndroidStudioProjects\\PoseOnnxDemo`
- 关键资源：
  - MediaPipe Tasks AAR：`app/libs/tasks-core-0.10.14.aar`、`app/libs/tasks-vision-0.10.14.aar`
  - Pose 模型：`app/src/main/assets/models/pose_landmarker_lite.task`
  - 动作包：`app/src/main/assets/mobile_package/pose_mobile_20250929_031024/`（含 `action_mapping.json`、`angle_settings.json`、`lstm_model.onnx`）
  - 示例视频：`app/src/main/assets/videos/kaihetiao.mp4`
- 核心代码：
  - `VideoActivity`：视频选择/播放、TextureView 截帧、推理调度、角度计数、性能 HUD。
  - `LiveActivity`：CameraX 采集、滑动窗口特征、动作分类与计数、前/后摄切换与镜像、实时 UI 更新。
  - `LivePoseLandmarker` / `PoseLandmarkerWrapper`：封装 MediaPipe LIVE_STREAM / VIDEO 两种运行模式。
  - `OnnxActionClassifier`：ONNX Runtime 会话初始化、（可选）预热与分类输出。
  - `PoseOverlayView`：根据旋转/镜像参数绘制骨架连线。
  - `MobilePackageManager` + `AppRepository`：解析并缓存最新动作/角度配置，供两种模式复用。
  - `SessionLogger`、`PerfTracer`、`FpsCounter`：运行期间的指标与调试工具。
  - `HardwareVideoDecoder`：MediaCodec 硬解封装仍待接入实际推理流程。

## 使用说明
1. 执行 `./gradlew assembleDebug` 进行构建（2025-10-06 验证通过）。
2. “视频识别”入口：待 `OnnxActionClassifier` 热身完成后，选择本地/URI 视频；播放过程中可切换截帧分辨率，观察 HUD 与骨架覆盖，以及动作/次数统计。
3. “实时识别”入口：授予 `CAMERA` 权限后即自动加载最新模型包，CameraX 以 33 帧窗口进行分类；界面即时展示当前动作、置信度与累计次数，必要时可切换前/后摄并查看 FPS。
4. “日志查看”入口：查看或清空 `SessionLogger` 内的 500 条内存日志，配合 Logcat 的 `PerfTracer` 输出定位性能瓶颈。

## 后续计划
- 将 `HardwareVideoDecoder` 与推理线程衔接，验证直接消费 YUV 帧对延迟与功耗的影响，并补齐日志中的统计数值。
- 抽取视频/实时共用的动作分类与角度计数逻辑，沉淀为可复用组件，减少重复代码与状态分散。
- 为实时模式补充 ONNX 预热与异常提示，避免初次识别前的空窗，并校验特征归一化是否与训练流程一致。
- 拆分 800+ 行的 `VideoActivity`，按播放器、推理、计数模块解耦，便于后续维护与单元测试。
