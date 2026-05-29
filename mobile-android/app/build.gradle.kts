plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
}

android {
    namespace = "com.example.poseonnxdemo"
    // Use stable API level for better tooling support
    compileSdk = 34

    defaultConfig {
        applicationId = "com.example.poseonnxdemo"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        ndk {
            abiFilters += listOf("x86_64", "arm64-v8a")
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }
    // Align with JDK 17 toolchain we configured
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
        freeCompilerArgs += "-opt-in=androidx.camera.core.ExperimentalGetImage"
    }
    lint {
        // Disable the UnsafeOptInUsageError for ExperimentalGetImage
        // since we're already using the compiler flag to opt-in
        disable.add("UnsafeOptInUsageError")
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.appcompat)
    implementation(libs.material)
    implementation(libs.androidx.activity)
    implementation(libs.androidx.constraintlayout)
    implementation(files("libs/tasks-core-0.10.14.aar"))
    implementation(files("libs/tasks-vision-0.10.14.aar"))
    implementation("com.google.guava:guava:27.0.1-android")

    implementation("com.google.flogger:flogger:0.6")
    implementation("com.google.flogger:flogger-system-backend:0.6")

    implementation("com.google.android.datatransport:transport-api:3.1.0")
    implementation("com.google.android.datatransport:transport-runtime:3.1.0")
    implementation("com.google.android.datatransport:transport-backend-cct:3.1.0")

    implementation("com.google.protobuf:protobuf-javalite:3.21.12")

    // ONNX Runtime Mobile for Android
    implementation("com.microsoft.onnxruntime:onnxruntime-android:1.19.2")
    // CameraX for camera preview
    implementation("androidx.camera:camera-camera2:1.3.4")
    implementation("androidx.camera:camera-lifecycle:1.3.4")
    implementation("androidx.camera:camera-view:1.3.4")
    implementation("androidx.camera:camera-video:1.3.4")
    // Lifecycle + coroutines helpers for camera/analysis threads
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.7.3")
    implementation(libs.media3.exoplayer)
    implementation(libs.media3.ui)

    testImplementation(libs.junit)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.espresso.core)

}








