# Resource Notes

本仓库保留论文项目的核心源码、配置文件和必要资源。为避免仓库体积过大，以下内容未放入 GitHub 源码仓库：

## Not Included

- Android 构建产物：`build/`、`.gradle/`、APK/AAB 文件等。
- Android Studio 本地配置：`.idea/`、`.kotlin/`、`local.properties` 等。
- 桌面端便携 Python 运行环境：`PosePro_Portable/runtime/python/`。
- 桌面端大量训练样本与中间数据：如 `desktop/utils/video/` 中的 `.npy` 数据。
- 桌面端大型视频素材：如原始 `utils/video/` 目录下的训练或演示视频。

## Included

- `desktop/`：桌面端主要源码、模型训练辅助代码、动作管理、角度配置和课程导出相关逻辑。
- `mobile-android/`：Android 移动端完整工程源码、姿态识别逻辑、ONNX 分类逻辑、课程配置和部分移动端资源。
- `docs/`：项目说明、论文附录说明和资源整理说明。

## Reproduction Suggestion

如需复现桌面端完整运行环境，建议重新创建 Python 虚拟环境，并根据源码中使用的模块安装依赖。原便携版运行环境体积较大，不建议直接提交到 GitHub。

如需发布完整可执行版或大型模型/视频资源，建议使用 GitHub Releases、网盘或学校归档平台，而不是直接提交到 Git 仓库。
