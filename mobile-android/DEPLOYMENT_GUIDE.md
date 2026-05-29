# 📱 远程部署到手机指南

> **场景**: 远程电脑运行，需要部署 APK 到手机
> **目标**: 将编译好的 APK 安装到手机测试

---

## 🎯 方案选择

| 方案 | 难度 | 速度 | 推荐度 |
|------|------|------|--------|
| 方案1: 直接下载 APK | ⭐☆☆☆☆ | 最快 | ⭐⭐⭐⭐⭐ 推荐 |
| 方案2: ADB 无线连接 | ⭐⭐⭐☆☆ | 快 | ⭐⭐⭐☆☆ 需同网络 |
| 方案3: 云盘传输 | ⭐⭐☆☆☆ | 中等 | ⭐⭐⭐⭐☆ 通用 |
| 方案4: 二维码分享 | ⭐⭐⭐☆☆ | 快 | ⭐⭐⭐☆☆ 需工具 |

---

# 方案1: 直接下载 APK（最简单，推荐）

## 步骤1: 找到 APK 文件位置

APK 文件已编译完成，位置：
```
C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo\app\build\outputs\apk\debug\app-debug.apk
```

**文件大小**: 约 25-35 MB

---

## 步骤2: 传输 APK 到手机

### 选项A: 通过微信/QQ（最快）

1. **在远程电脑上**:
   - 打开微信/QQ 文件传输助手
   - 发送 `app-debug.apk` 文件

2. **在手机上**:
   - 打开微信/QQ
   - 下载接收到的 APK 文件
   - 点击文件安装

---

### 选项B: 通过网盘（推荐）

1. **上传到网盘**:
   - 打开百度网盘/阿里云盘/OneDrive
   - 上传 `C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo\app\build\outputs\apk\debug\app-debug.apk`

2. **手机下载**:
   - 打开网盘 APP
   - 下载 APK
   - 安装

---

### 选项C: 通过邮件

1. **发送邮件**:
   ```
   收件人: 你的邮箱
   附件: app-debug.apk
   ```

2. **手机接收**:
   - 打开邮件
   - 下载附件
   - 安装

---

## 步骤3: 安装 APK

1. **允许安装未知来源**:
   - 设置 → 安全 → 允许安装未知来源的应用
   - 或在安装时点击"允许"

2. **点击 APK 文件安装**

3. **权限授予**:
   - 安装后首次打开，允许摄像头权限
   - 允许震动权限

---

# 方案2: ADB 无线连接（需同一网络）

## 前提条件
- 手机和电脑在同一 WiFi 网络
- 手机已开启 USB 调试
- 初次需要 USB 连接授权

---

## 步骤1: 手机开启 USB 调试

1. 进入开发者选项:
   - 设置 → 关于手机 → 连续点击"版本号" 7次

2. 开启 USB 调试:
   - 设置 → 开发者选项 → USB 调试（开启）
   - 设置 → 开发者选项 → 无线调试（开启，Android 11+）

---

## 步骤2: 获取手机 IP

1. 手机打开 WiFi 设置
2. 点击已连接的 WiFi 名称
3. 查看 IP 地址（例如：192.168.1.100）

---

## 步骤3: 连接手机（两种方式）

### 方式A: Android 11+ 无线调试（推荐）

在手机上:
1. 设置 → 开发者选项 → 无线调试
2. 点击"使用配对码配对设备"
3. 记下配对码和端口（例如：123456, 端口 37831）

在电脑远程终端运行:
```bash
# 配对（只需一次）
adb pair <手机IP>:<配对端口>
# 输入配对码

# 连接
adb connect <手机IP>:5555

# 验证连接
adb devices
```

---

### 方式B: 传统 ADB TCP/IP 模式

**注意**: 需要初次 USB 连接授权

在电脑远程终端运行:
```bash
# 连接手机
adb connect <手机IP>:5555

# 验证连接
adb devices
```

---

## 步骤4: 安装 APK

连接成功后，在远程电脑运行:

```bash
cd C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo
./gradlew installDebug
```

或直接安装 APK:
```bash
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

---

# 方案3: 云盘传输（通用方案）

## 百度网盘

1. 上传 APK:
   ```
   访问: https://pan.baidu.com
   上传: app-debug.apk
   ```

2. 手机下载:
   - 打开百度网盘 APP
   - 下载并安装

---

## 阿里云盘

1. 上传 APK:
   ```
   访问: https://www.alipan.com
   上传: app-debug.apk
   ```

2. 手机下载:
   - 打开阿里云盘 APP
   - 下载并安装

---

## OneDrive / Google Drive

1. 上传 APK 到云端
2. 手机 APP 下载
3. 安装

---

# 方案4: 本地 HTTP 服务器（同网络）

## 步骤1: 在远程电脑启动 HTTP 服务器

```bash
cd C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo\app\build\outputs\apk\debug

# 使用 Python 启动服务器
python -m http.server 8080
```

---

## 步骤2: 获取电脑 IP

Windows 命令行:
```bash
ipconfig
```
查找 IPv4 地址（例如：192.168.1.50）

---

## 步骤3: 手机浏览器下载

1. 手机浏览器打开:
   ```
   http://192.168.1.50:8080
   ```

2. 点击 `app-debug.apk` 下载

3. 安装

---

# 🛠️ 快速命令

## 查找 APK 文件
```bash
# Windows 文件管理器
explorer C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo\app\build\outputs\apk\debug
```

## 重新编译 APK
```bash
cd C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo
./gradlew clean assembleDebug
```

## 查看 APK 信息
```bash
# APK 大小
ls -lh app/build/outputs/apk/debug/app-debug.apk

# APK 详细信息
aapt dump badging app/build/outputs/apk/debug/app-debug.apk
```

---

# 📱 手机安装注意事项

## 1. 允许未知来源安装

不同品牌手机设置略有差异：

**小米 MIUI**:
- 设置 → 隐私保护 → 特殊权限 → 安装未知应用 → 选择浏览器/文件管理器 → 允许

**华为 EMUI**:
- 设置 → 安全 → 更多安全设置 → 安装外部来源应用 → 选择浏览器 → 允许

**OPPO ColorOS**:
- 设置 → 其他设置 → 设备与隐私 → 安装外部来源应用 → 选择应用 → 允许

**Vivo**:
- 设置 → 更多设置 → 权限管理 → 安装未知应用 → 选择应用 → 允许

**原生 Android**:
- 设置 → 安全 → 允许安装未知来源

---

## 2. 首次运行授权

安装后首次打开应用，需要授予权限：

1. **摄像头权限** ✅ 必须
   - 用于实时姿态检测
   - 用于手势控制菜单

2. **震动权限** ✅ 已声明
   - 用于手势反馈
   - 可在设置中关闭

3. **存储权限** ⚠️ 可选
   - 用于读取教练视频
   - 部分设备可能需要

---

## 3. 常见问题

### 问题1: "解析包时出现问题"
**原因**: APK 损坏或不兼容
**解决**:
- 重新下载 APK
- 确认手机系统版本 ≥ Android 7.0 (API 24)

---

### 问题2: "应用未安装"
**原因**: 签名冲突或空间不足
**解决**:
- 卸载旧版本
- 清理手机存储空间（至少 100MB）

---

### 问题3: 安装后无法打开
**原因**: 权限未授予
**解决**:
- 设置 → 应用管理 → PoseOnnxDemo → 权限
- 手动开启摄像头权限

---

# 🎯 推荐方案流程图

```
远程电脑编译 APK
    ↓
方案选择：
    ├─ 微信/QQ传输 → 手机下载 → 安装 ✅ 最快
    ├─ 网盘上传 → 手机下载 → 安装 ✅ 推荐
    ├─ ADB 无线 → 直接安装 ⚠️ 需同网络
    └─ 邮件发送 → 手机下载 → 安装 ✅ 通用
```

---

# ✅ 验证安装成功

安装后，检查：

1. **应用图标**: 在桌面或应用列表看到 "PoseOnnxDemo"
2. **版本信息**: 打开应用 → 设置 → 版本 v1.0
3. **权限状态**: 设置 → 应用管理 → PoseOnnxDemo → 权限 → 摄像头已允许

---

# 📊 方案对比总结

| 方案 | 优点 | 缺点 | 适用场景 |
|------|------|------|---------|
| 微信/QQ | 最快速 | 需登录 | 日常使用 |
| 网盘 | 稳定可靠 | 需上传下载 | 文件较大 |
| ADB | 开发效率高 | 需同网络 | 开发调试 |
| 邮件 | 通用 | 较慢 | 临时分享 |

---

**推荐**: 微信/QQ 文件传输助手（最简单快速）

**备选**: 百度网盘/阿里云盘（稳定可靠）
