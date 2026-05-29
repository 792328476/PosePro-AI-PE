# 📱 本地 Android 开发环境配置（无需 Android Studio）

## 系统要求
- Windows 10/11
- 至少 8GB 内存
- 20GB 可用空间

---

## 方案A: 完整本地开发环境

### 步骤1: 安装 JDK 17

**下载地址**:
```
https://adoptium.net/temurin/releases/?version=17
```

**选择**:
- Operating System: Windows
- Architecture: x64
- Package Type: JDK
- 下载 `.msi` 安装包

**安装后验证**:
```bash
java -version
```

应该看到:
```
openjdk version "17.x.x"
```

---

### 步骤2: 下载 Android 命令行工具

**下载地址**:
```
https://developer.android.com/studio#command-line-tools-only
```

**下载**: commandlinetools-win-xxx_latest.zip

**解压到**:
```
C:\Android\cmdline-tools
```

**重命名文件夹**:
```
C:\Android\cmdline-tools\latest\
```

---

### 步骤3: 设置环境变量

**按 Win+R，输入**: `sysdm.cpl`

**高级 → 环境变量**

**新建系统变量**:
```
ANDROID_HOME = C:\Android
JAVA_HOME = C:\Program Files\Eclipse Adoptium\jdk-17.x.x
```

**编辑 Path，添加**:
```
%ANDROID_HOME%\cmdline-tools\latest\bin
%ANDROID_HOME%\platform-tools
%JAVA_HOME%\bin
```

---

### 步骤4: 安装 Android SDK

**打开命令行（管理员权限）**:

```bash
# 接受许可
sdkmanager --licenses

# 安装必需组件
sdkmanager "platform-tools" "platforms;android-34" "build-tools;34.0.0"
```

---

### 步骤5: 下载项目到本地

**从云端下载 PoseOnnxDemo 文件夹到**:
```
C:\Users\你的用户名\AndroidStudioProjects\PoseOnnxDemo
```

---

### 步骤6: 本地编译 APK

**在项目目录打开命令行**:

```bash
cd C:\Users\你的用户名\AndroidStudioProjects\PoseOnnxDemo

# Windows 编译
gradlew.bat assembleDebug
```

**编译完成后，APK 位置**:
```
app\build\outputs\apk\debug\app-debug.apk
```

---

### 步骤7: 直接安装到手机

**USB 连接手机，运行**:

```bash
# 检查手机连接
adb devices

# 安装 APK
adb install app\build\outputs\apk\debug\app-debug.apk
```

---

## 方案B: 最简化方案（推荐新手）

**只需要安装 ADB 工具**

### 步骤1: 下载 Platform Tools

**下载地址**:
```
https://developer.android.com/studio/releases/platform-tools
```

**下载**: platform-tools-latest-windows.zip

**解压到**:
```
C:\platform-tools
```

---

### 步骤2: 添加到环境变量

**Path 中添加**:
```
C:\platform-tools
```

---

### 步骤3: 验证

```bash
adb version
```

---

### 步骤4: 使用流程

**每次开发**:

1. **在云端 Android Studio 编译**:
   - Build → Generate APKs

2. **只下载 APK 到本地**:
   - 下载 `app-debug.apk` 到本地

3. **本地安装到手机**:
   ```bash
   adb install app-debug.apk
   ```

**优点**:
- ✅ 本地只需要 ADB（10MB）
- ✅ 不需要安装 JDK、Android SDK
- ✅ 云端编译，本地安装

---

## 方案对比

| 方案 | 本地环境 | 编译位置 | 安装方式 | 推荐 |
|------|---------|---------|---------|-----|
| **方案A** | JDK + Android SDK | 本地 | USB直连 | ⭐⭐⭐⭐☆ |
| **方案B** | 只需 ADB | 云端 | USB直连 | ⭐⭐⭐⭐⭐ |
| 远程开发 | 无 | 云端 | 网络传输 | ⭐⭐☆☆☆ |

---

## 快速决策

**如果你想**:
- 完全本地开发，修改代码立即编译 → **方案A**
- 最简单，只想快速安装测试 → **方案B**（推荐）

---

## 方案B 详细步骤（推荐）

### 1. 下载 Platform Tools

访问: https://developer.android.com/studio/releases/platform-tools

下载 Windows 版本，解压到 `C:\platform-tools`

---

### 2. 设置环境变量

```
右键"此电脑" → 属性 → 高级系统设置 → 环境变量
→ 编辑 Path → 新建 → 添加 C:\platform-tools
```

---

### 3. 验证安装

打开新的命令行窗口:
```bash
adb version
```

---

### 4. 日常使用流程

**在云端**:
```
Android Studio → Build → Generate APKs
等待编译完成
```

**下载 APK**:
```
方法1: 远程桌面文件传输
方法2: 前面的 HTTP 服务器下载
方法3: 网盘中转
```

**本地安装**:
```bash
# 手机USB连接电脑
adb devices

# 安装APK
adb install C:\Downloads\app-debug.apk

# 或者直接安装并启动
adb install -r app-debug.apk
adb shell am start -n com.example.poseonnxdemo/.MainActivity
```

---

## 常用 ADB 命令

```bash
# 查看连接的设备
adb devices

# 安装APK
adb install app.apk

# 覆盖安装（保留数据）
adb install -r app.apk

# 卸载应用
adb uninstall com.example.poseonnxdemo

# 查看日志
adb logcat

# 启动应用
adb shell am start -n com.example.poseonnxdemo/.MainActivity

# 截屏
adb exec-out screencap -p > screen.png

# 录屏
adb shell screenrecord /sdcard/demo.mp4
```

---

## 推荐工具（可选）

### Scrcpy - 手机投屏工具

可以在电脑上操作手机，方便测试

**下载**: https://github.com/Genymobile/scrcpy/releases

**使用**:
```bash
scrcpy
```

电脑上就能看到手机屏幕并操作

---

## 总结

**最简单的方案（强烈推荐）**:

1. ✅ 本地安装 ADB（10MB，1分钟）
2. ✅ 云端 Android Studio 编译
3. ✅ 下载 APK 到本地
4. ✅ USB 连接手机，`adb install` 安装

**优点**:
- 本地环境最简单（只需 ADB）
- 不需要下载整个项目（节省空间）
- 安装速度快（USB 直连）
- 云端编译速度不受影响

---

**如果需要更多帮助，告诉我你选择哪个方案！**
