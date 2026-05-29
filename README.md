# PosePro-AI-PE

PosePro: 生成式人工智能辅助课后体育动作识别与教学应用系统。

本仓库用于存放论文项目的主要源代码与说明材料，包含桌面端模型训练/课程资源制作工具，以及 Android 移动端实时动作识别与训练反馈应用。仓库内容可用于证明系统开发过程与论文中功能描述的对应关系，也便于后续复现、审阅和二次开发。

## Project Structure

```text
PosePro-AI-PE/
  desktop/          # 桌面端源码：动作数据管理、角度配置、模型训练、课程资源导出
  mobile-android/   # Android 移动端源码：实时识别、视频识别、训练反馈、日志查看
  docs/             # 论文附录、资源说明和补充材料
  models/           # 模型文件说明或后续模型发布位置
```

## Main Features

- 桌面端支持人体关键点数据处理、动作角度参数配置、LSTM/ONNX 模型训练辅助和课程资源导出。
- 移动端支持 CameraX 实时采集、MediaPipe 姿态关键点检测、ONNX Runtime 动作分类、动作计数和训练反馈。
- 系统包含视频识别、实时识别、课程训练、日志查看和运行性能记录等模块。
- 项目资源包含课程配置、动作映射、姿态模型、移动端界面和部分教学演示资源。

## Mobile Android

Android 项目位于 `mobile-android/`。

主要技术栈：

- Kotlin
- Android Gradle Plugin
- CameraX
- MediaPipe Tasks Vision
- ONNX Runtime Android
- Media3 ExoPlayer

构建方式：

```powershell
cd mobile-android
.\gradlew.bat assembleDebug
```

首次打开时建议使用 Android Studio 导入 `mobile-android` 目录，并等待 Gradle 同步完成。

## Desktop

桌面端源码位于 `desktop/`。

主要技术栈：

- Python
- PySide/PyQt 桌面界面
- MediaPipe/OpenCV 相关姿态处理逻辑
- PyTorch/ONNX 训练与模型导出辅助逻辑

原始便携版中的 Python 运行环境、构建产物和大量训练数据未随源码仓库提交，原因是体积较大且属于本地运行环境或实验数据。需要复现桌面端时，可根据 `docs/RESOURCE_NOTES.md` 中说明重新配置 Python 环境。

## Notes for Thesis Appendix

本仓库对应论文《生成式人工智能辅助课后体育动作识别系统开发与教学应用研究》的软件系统实现部分。仓库中的桌面端与移动端代码可作为论文附录中的项目源代码证明材料，体现系统从动作数据处理、模型训练、移动端识别到教学应用反馈的完整实现链路。

## Repository

GitHub: https://github.com/792328476/PosePro-AI-PE

## License

This project is released under the MIT License.
