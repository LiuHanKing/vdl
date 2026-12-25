plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

// 版本号唯一来源：../vdl/version.py。只改那一处，页面标题、APK 版本、桌面启动提示全部同步。
val vdlVersionFile = rootProject.file("../vdl/version.py")
val vdlVersion: String = run {
    val text = vdlVersionFile.readText()
    Regex("""VERSION\s*=\s*"([^"]+)"""").find(text)?.groupValues?.get(1)
        ?: error("无法从 ${vdlVersionFile.path} 读取 VERSION")
}
val vdlAppName: String = run {
    val text = vdlVersionFile.readText()
    Regex("""APP_NAME\s*=\s*"([^"]+)"""").find(text)?.groupValues?.get(1)
        ?: error("无法从 ${vdlVersionFile.path} 读取 APP_NAME")
}
// versionCode 由语义化版本自动推导：1.0.0 -> 10000，1.0.1 -> 10001，保证每次升版本都能覆盖安装。
val vdlVersionCode: Int = run {
    val parts = vdlVersion.split(".").map { it.toIntOrNull() ?: 0 }
    val major = parts.getOrElse(0) { 0 }
    val minor = parts.getOrElse(1) { 0 }
    val patch = parts.getOrElse(2) { 0 }
    major * 10000 + minor * 100 + patch
}

android {
    namespace = "com.vdl.mobile"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.vdl.mobile"
        minSdk = 24
        targetSdk = 36
        versionCode = vdlVersionCode
        versionName = vdlVersion
        resValue("string", "app_name", vdlAppName)

        ndk {
            abiFilters += listOf("arm64-v8a")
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

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }

    packaging {
        jniLibs {
            useLegacyPackaging = true
        }
    }
}

chaquopy {
    defaultConfig {
        version = "3.12"
        buildPython("/opt/homebrew/bin/python3.12")
        pip {
            install("yt-dlp")
        }
    }
    sourceSets {
        getByName("main") {
            srcDir("../../vdl")
            // 只带业务源码：本机虚拟环境、下载产物、运行时数据一律不进包，
            // 既避免把两份 yt-dlp 打进 APK，也避免把本地记录带到别人手机上。
            exclude("**/.venv/**")
            exclude("**/downloads/**")
            exclude("**/bin/**")
            exclude("**/__pycache__/**")
            exclude("**/settings.json")
            exclude("**/tasks.json")
        }
    }
}

dependencies {
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.webkit:webkit:1.12.1")
}