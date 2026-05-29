# 📱 云端 Android Studio → 本地手机安装方案

## 你的场景

```
┌─────────────┐         远程桌面         ┌──────────────┐
│  云端电脑    │ <──────────────────> │  你的电脑     │
│Android Studio│                       │              │
└─────────────┘                       └──────────────┘
                                              │
                                           USB线
                                              │
                                         ┌────▼────┐
                                         │  手机   │
                                         └─────────┘
```

**问题**: 云端 Android Studio 无法直接连接本地手机

---

## 🚀 解决方案汇总

| 方案 | 难度 | 速度 | 推荐度 |
|------|------|------|--------|
| 1. AS编译+远程下载+本地安装 | ⭐⭐☆☆☆ | 中 | ⭐⭐⭐⭐☆ |
| 2. AS编译+云端Web服务器 | ⭐⭐⭐☆☆ | 快 | ⭐⭐⭐⭐⭐ |
| 3. AS编译+网盘中转 | ⭐⭐☆☆☆ | 慢 | ⭐⭐⭐☆☆ |
| 4. 本地安装Android Studio | ⭐⭐⭐⭐☆ | - | ⭐☆☆☆☆ |

---

## 方案1: Android Studio 编译 + 远程下载

### 步骤1: 在云端 Android Studio 编译 APK

**使用菜单栏**:
```
Build → Build Bundle(s) / APK(s) → Build APK(s)
```

**或使用 Gradle 面板**:
```
右侧工具栏 → Gradle → PoseOnnxDemo → Tasks → build → assembleDebug
（双击运行）
```

**编译完成后**:
```
✓ BUILD SUCCESSFUL in 15s
APK 位置: app/build/outputs/apk/debug/app-debug.apk
```

---

### 步骤2: 下载 APK 到本地

#### 选项A: 远程桌面软件直接传输

**TeamViewer / 向日葵 / ToDesk**:
1. 在云端资源管理器打开 APK 目录:
   ```
   C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo\app\build\outputs\apk\debug
   ```
2. 找到 `app-debug.apk`
3. 使用远程软件的文件传输功能下载到本地

---

#### 选项B: 云服务器用 SFTP/SCP

**使用 WinSCP 或 FileZilla**:
```
服务器: 你的云端IP
用户名: zhangqf
密码: ***
路径: /c/Users/zhangqf/AndroidStudioProjects/PoseOnnxDemo/app/build/outputs/apk/debug/app-debug.apk
```

下载到本地

---

#### 选项C: 命令行下载（如果支持）

在你的本地电脑运行:
```bash
# 如果云端支持 SSH
scp zhangqf@云端IP:/c/Users/zhangqf/AndroidStudioProjects/PoseOnnxDemo/app/build/outputs/apk/debug/app-debug.apk ./
```

---

### 步骤3: 本地安装到手机

#### 方法A: USB 传输安装

1. USB 连接手机到本地电脑
2. 复制 `app-debug.apk` 到手机存储
3. 手机文件管理器找到 APK
4. 点击安装

---

#### 方法B: 本地 ADB 安装

如果本地电脑有 ADB:
```bash
# 手机USB连接本地电脑
adb devices

# 安装 APK
adb install app-debug.apk
```

---

## 方案2: 云端建立 Web 服务器（推荐，最快）

### 原理
```
云端电脑启动Web服务器 → 手机浏览器访问 → 直接下载APK
```

### 步骤1: 在云端 Android Studio 编译 APK

（同方案1步骤1）

---

### 步骤2: 在云端启动 HTTP 服务器

**在 Android Studio 底部 Terminal 运行**:

```bash
# 进入 APK 目录
cd C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo\app\build\outputs\apk\debug

# 启动 Python HTTP 服务器
python -m http.server 8080
```

**会看到**:
```
Serving HTTP on :: port 8080 (http://[::]:8080/) ...
```

---

### 步骤3: 获取云端电脑的公网 IP

**在云端 Terminal 运行**:
```bash
# 查看公网 IP
curl ifconfig.me
```

**或者**:
- 访问 https://www.ip.cn
- 记下 IP 地址（例如：123.45.67.89）

---

### 步骤4: 手机浏览器下载

**在手机浏览器打开**:
```
http://云端公网IP:8080
```

**例如**:
```
http://123.45.67.89:8080
```

**会看到文件列表**:
```
app-debug.apk
output-metadata.json
```

**点击 `app-debug.apk` 下载并安装**

---

### 注意事项

⚠️ **安全警告**:
- HTTP 服务器会暴露在公网
- 建议下载完立即关闭服务器（Ctrl+C）
- 不要运行太久

⚠️ **防火墙**:
- 云服务器可能需要开放 8080 端口
- 检查云服务商的安全组设置

---

## 方案3: 网盘中转

### 步骤

1. **云端编译 APK**（同上）

2. **云端上传到网盘**:
   - 百度网盘/阿里云盘/OneDrive
   - 上传 `app-debug.apk`

3. **手机下载安装**:
   - 手机打开网盘 APP
   - 下载 APK
   - 安装

**优点**: 安全、稳定
**缺点**: 上传下载慢（384MB）

---

## 方案4: 使用 Android Studio 内置功能（需插件）

### App Links Assistant（不推荐，复杂）

Android Studio 有一些插件可以生成二维码或远程安装，但配置复杂，不如上面的方案简单。

---

## 🎯 我的推荐

### 快速测试（立即可用）:
→ **方案2: 云端 HTTP 服务器**
```bash
# 云端 Terminal
cd app/build/outputs/apk/debug
python -m http.server 8080

# 手机浏览器
http://云端公网IP:8080
```

### 安全稳定（推荐长期使用）:
→ **方案1: 远程桌面下载 + USB 安装**
```
云端编译 → 远程软件下载 → USB 传手机 → 安装
```

---

## ⚡ 快速命令（云端执行）

### 编译 APK
```bash
# 在 Android Studio Terminal
cd C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo
./gradlew assembleDebug
```

### 启动下载服务器
```bash
cd app/build/outputs/apk/debug
python -m http.server 8080
```

### 查看公网 IP
```bash
curl ifconfig.me
```

---

## 🐛 常见问题

### Q1: 云端没有 Python？

**解决**:
使用 Node.js（如果有）:
```bash
npx http-server -p 8080
```

或者用 PHP:
```bash
php -S 0.0.0.0:8080
```

---

### Q2: 手机访问不了云端 IP？

**检查**:
1. 云服务器安全组是否开放 8080 端口
2. 云端防火墙是否允许
3. 使用云端内网 IP（如果手机和云端在同一网络）

---

### Q3: 手机下载后提示"文件损坏"？

**原因**: 下载不完整（384MB 文件较大）

**解决**:
- 使用 WiFi 下载
- 或使用网盘中转

---

## 📊 方案对比

| 方案 | 传输速度 | 操作难度 | 安全性 | 适用场景 |
|------|---------|---------|-------|---------|
| HTTP服务器 | ⚡⚡⚡ | ⭐⭐ | ⚠️ | 快速测试 |
| 远程下载+USB | ⚡⚡ | ⭐⭐⭐ | ✅ | 日常开发 |
| 网盘中转 | ⚡ | ⭐ | ✅ | 大文件分享 |

---

**推荐流程（最快）**:

1. 云端 AS: Build → Build APK(s)
2. 云端 Terminal: `python -m http.server 8080`
3. 云端: `curl ifconfig.me` 获取 IP
4. 手机浏览器: `http://云端IP:8080`
5. 下载 app-debug.apk
6. 安装

**预计时间**: 5 分钟
