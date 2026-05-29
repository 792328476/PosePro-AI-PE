# 🛠️ VS Code Android 开发环境完整配置

## 一、安装 VS Code

**下载**: https://code.visualstudio.com/
**安装**: 默认选项即可

---

## 二、安装 JDK 17

### 下载
访问: https://adoptium.net/temurin/releases/?version=17

**选择**:
- Operating System: Windows
- Architecture: x64
- Package Type: JDK
- Version: 17 (LTS)

**下载**: `OpenJDK17U-jdk_x64_windows_hotspot_xxx.msi`

### 安装
双击 `.msi` 文件安装，默认路径:
```
C:\Program Files\Eclipse Adoptium\jdk-17.x.x
```

### 验证
打开命令行:
```bash
java -version
```

应该看到:
```
openjdk version "17.0.x"
```

---

## 三、安装 Android SDK 命令行工具

### 3.1 下载

访问: https://developer.android.com/studio#command-line-tools-only

**点击**: Command line tools only → Windows

**下载**: `commandlinetools-win-xxx_latest.zip`

---

### 3.2 解压

**创建目录结构**:
```
C:\Android\
  └─ cmdline-tools\
      └─ latest\
```

**解压步骤**:
1. 解压 zip 文件
2. 会得到 `cmdline-tools` 文件夹
3. 把文件夹内容移动到 `C:\Android\cmdline-tools\latest\`

**最终结构**:
```
C:\Android\
  └─ cmdline-tools\
      └─ latest\
          ├─ bin\
          ├─ lib\
          └─ ...
```

---

### 3.3 设置环境变量

**按 Win+R，输入**: `sysdm.cpl`

**点击**: 高级 → 环境变量

**新建系统变量**:

| 变量名 | 变量值 |
|--------|--------|
| `ANDROID_HOME` | `C:\Android` |
| `JAVA_HOME` | `C:\Program Files\Eclipse Adoptium\jdk-17.x.x` |

**编辑系统变量 Path，添加**:
```
%ANDROID_HOME%\cmdline-tools\latest\bin
%ANDROID_HOME%\platform-tools
%JAVA_HOME%\bin
```

**保存后重启命令行**

---

### 3.4 安装 Android SDK 组件

**打开新的命令行（管理员权限）**:

```bash
# 1. 接受许可协议
sdkmanager --licenses
# 全部输入 y 回车

# 2. 安装必需组件
sdkmanager "platform-tools" "platforms;android-34" "build-tools;34.0.0" "ndk;25.1.8937393"

# 3. 验证安装
sdkmanager --list
```

**等待安装完成（约5分钟）**

---

## 四、VS Code 配置

### 4.1 安装插件

在 VS Code 中按 `Ctrl+Shift+X`，搜索并安装:

1. **Kotlin** (by mathiasfrohlich)
   - Kotlin 语言支持

2. **Gradle for Java** (by Microsoft)
   - Gradle 构建支持

3. **Android iOS Emulator** (by DiemasMichiels) - 可选
   - 模拟器支持

4. **XML Tools** (by Josh Johnson)
   - XML 格式化

5. **Better Comments** (by Aaron Bond) - 可选
   - 代码注释高亮

---

### 4.2 打开项目

```
文件 → 打开文件夹 → 选择 PoseOnnxDemo
```

---

### 4.3 配置 VS Code 设置

**创建 `.vscode/settings.json`**:

```json
{
    "java.home": "C:\\Program Files\\Eclipse Adoptium\\jdk-17.x.x",
    "gradle.nestedProjects": true,
    "files.exclude": {
        "**/.gradle": true,
        "**/build": true,
        "**/.idea": true
    },
    "kotlin.languageServer.enabled": true,
    "files.associations": {
        "*.gradle.kts": "kotlin"
    }
}
```

---

### 4.4 配置构建任务

**`.vscode/tasks.json` 已创建**，包含:
- 编译 Debug APK
- 安装到手机
- 编译并安装
- 清理项目

**使用**: 按 `Ctrl+Shift+B` 选择任务

---

## 五、完整工作流程

### 5.1 编辑代码

在 VS Code 中打开项目，编辑 Kotlin/XML 文件

---

### 5.2 编译 APK

**方法A: 使用 VS Code 任务**
```
Ctrl+Shift+B → 选择 "编译 Debug APK"
```

**方法B: 使用集成终端**
```bash
# 按 Ctrl+`
./gradlew assembleDebug
```

**编译完成后 APK 位置**:
```
app/build/outputs/apk/debug/app-debug.apk
```

---

### 5.3 安装到手机

**USB 连接手机，确保开启 USB 调试**

**方法A: 使用 VS Code 任务**
```
Ctrl+Shift+B → 选择 "安装到手机"
```

**方法B: 使用命令**
```bash
# 检查设备
adb devices

# 安装
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

---

## 六、常用快捷键

| 功能 | 快捷键 |
|------|--------|
| 打开终端 | Ctrl+` |
| 构建任务 | Ctrl+Shift+B |
| 命令面板 | Ctrl+Shift+P |
| 快速打开 | Ctrl+P |
| 全局搜索 | Ctrl+Shift+F |
| 转到定义 | F12 |
| 查找引用 | Shift+F12 |

---

## 七、项目结构说明

```
PoseOnnxDemo/
├── app/                          # 主应用模块
│   ├── src/main/
│   │   ├── java/                # Kotlin 源码
│   │   ├── res/                 # 资源文件
│   │   └── assets/              # 资产文件（模型、课程）
│   ├── build.gradle.kts         # 构建配置
│   └── build/                   # 编译输出（临时文件）
├── gradle/                      # Gradle 配置
├── .vscode/                     # VS Code 配置
│   ├── tasks.json              # 构建任务
│   └── settings.json           # 编辑器设置
├── build.gradle.kts            # 项目级配置
├── settings.gradle.kts         # 项目设置
└── gradlew.bat                 # Gradle 包装器
```

---

## 八、验证环境

### 检查清单

```bash
# 1. Java 版本
java -version
# 应该显示 openjdk version "17.x.x"

# 2. Gradle 版本
./gradlew --version
# 应该显示 Gradle 8.x

# 3. Android SDK
sdkmanager --list | grep "platforms"
# 应该看到 android-34

# 4. ADB 工具
adb version
# 应该显示 Android Debug Bridge version

# 5. 环境变量
echo %ANDROID_HOME%
echo %JAVA_HOME%
# 应该显示正确路径
```

---

## 九、故障排查

### 问题1: gradlew 找不到 Java

**错误**: `ERROR: JAVA_HOME is not set`

**解决**:
```bash
# 手动设置
set JAVA_HOME=C:\Program Files\Eclipse Adoptium\jdk-17.x.x
set PATH=%JAVA_HOME%\bin;%PATH%
```

---

### 问题2: SDK Manager 无法运行

**错误**: `sdkmanager: command not found`

**解决**:
1. 检查环境变量 `ANDROID_HOME`
2. 检查 Path 是否包含 `%ANDROID_HOME%\cmdline-tools\latest\bin`
3. 重启命令行

---

### 问题3: 编译失败 SDK 版本不匹配

**错误**: `Android SDK 34 not found`

**解决**:
```bash
sdkmanager "platforms;android-34" "build-tools;34.0.0"
```

---

### 问题4: ADB 找不到设备

**错误**: `adb devices` 显示空

**解决**:
1. 手机开启 USB 调试
2. USB 连接模式选择"文件传输"
3. 允许 USB 调试授权
4. 运行 `adb kill-server && adb start-server`

---

## 十、完成！

**现在你可以**:
- ✅ 在 VS Code 中编辑代码
- ✅ 本地编译 APK
- ✅ USB 直连手机安装
- ✅ 不需要依赖云端
- ✅ 不需要反复下载

**预计配置时间**: 30分钟

---

## 📱 快速测试

**完成配置后，测试一下**:

```bash
# 1. 进入项目目录
cd C:\path\to\PoseOnnxDemo

# 2. 清理并编译
./gradlew clean assembleDebug

# 3. 查看 APK
dir app\build\outputs\apk\debug

# 4. 安装到手机
adb install -r app\build\outputs\apk\debug\app-debug.apk
```

**成功！** 🎉
