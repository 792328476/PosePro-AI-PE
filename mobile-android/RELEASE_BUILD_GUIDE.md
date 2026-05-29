# 🎁 Release 版本打包指南

## 快速打包 Release APK

### 方法1: 使用调试签名（最快，1分钟）

直接编译 release 版本，使用默认调试签名：

```bash
cd C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo
./gradlew assembleRelease
```

生成位置：
```
app/build/outputs/apk/release/app-release-unsigned.apk
```

---

### 方法2: 创建正式签名（推荐，5分钟）

#### 步骤1: 生成签名密钥

```bash
# 创建密钥存储
keytool -genkey -v -keystore poseonnx.keystore -alias poseonnx -keyalg RSA -keysize 2048 -validity 10000

# 按提示输入：
# - 密码: 至少6位（例如：123456）
# - 姓名: 你的名字
# - 组织: 可以随便填
# - 其他信息: 可以回车跳过
```

#### 步骤2: 配置签名

在 `app/build.gradle.kts` 添加签名配置：

```kotlin
android {
    signingConfigs {
        create("release") {
            storeFile = file("../poseonnx.keystore")
            storePassword = "你的密码"
            keyAlias = "poseonnx"
            keyPassword = "你的密码"
        }
    }

    buildTypes {
        release {
            signingConfig = signingConfigs.getByName("release")
            // ...现有配置
        }
    }
}
```

#### 步骤3: 编译签名版本

```bash
./gradlew assembleRelease
```

---

### Release vs Debug 对比

| 特性 | Debug | Release |
|------|-------|---------|
| 文件大小 | 384 MB | ~350 MB（优化后）|
| 运行速度 | 正常 | 更快（代码优化）|
| 调试信息 | 包含 | 移除 |
| 代码混淆 | 无 | 有（ProGuard）|
| 适用场景 | 开发测试 | 正式发布 |

---

### 优化选项（可选）

#### 启用代码混淆（缩小体积）

在 `app/build.gradle.kts`:

```kotlin
buildTypes {
    release {
        isMinifyEnabled = true
        isShrinkResources = true
        proguardFiles(
            getDefaultProguardFile("proguard-android-optimize.txt"),
            "proguard-rules.pro"
        )
    }
}
```

#### 分离 ABI（大幅缩小）

```kotlin
android {
    splits {
        abi {
            isEnable = true
            reset()
            include("armeabi-v7a", "arm64-v8a")
            isUniversalApk = false
        }
    }
}
```

可生成多个 APK：
- arm64-v8a: ~250MB（64位手机）
- armeabi-v7a: ~230MB（32位手机）

---

## 快速命令

### 编译 Release 版本
```bash
cd C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo
./gradlew clean assembleRelease
```

### 查看生成的 APK
```bash
ls -lh app/build/outputs/apk/release/
```

---

## 推荐方案

**如果只是自己用**:
→ 直接用 Debug 版本（已编译好）

**如果要分享给别人**:
→ 编译 Release 版本（更专业）

**如果要上架应用商店**:
→ 创建正式签名 + Release + 混淆优化
