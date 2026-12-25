import java.util.Properties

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

// 正式签名：密钥库与密码只从 local.properties（不入库）读取，代码里绝不出现明文。
val vdlProps = Properties().apply {
    val f = rootProject.file("local.properties")
    if (f.exists()) f.inputStream().use { load(it) }
}
val vdlStoreFile: String? = vdlProps.getProperty("vdl.storeFile")?.takeIf { it.isNotBlank() }
val vdlStorePassword: String? = vdlProps.getProperty("vdl.storePassword")
val vdlKeyAlias: String? = vdlProps.getProperty("vdl.keyAlias")
val vdlKeyPassword: String? = vdlProps.getProperty("vdl.keyPassword")
val vdlHasSigning: Boolean = vdlStoreFile != null && rootProject.file(vdlStoreFile).exists()

android {
    namespace = "com.vdl.mobile"
    compileSdk = 36

    signingConfigs {
        if (vdlHasSigning) {
            create("release") {
                storeFile = rootProject.file(vdlStoreFile!!)
                storePassword = vdlStorePassword
                keyAlias = vdlKeyAlias
                keyPassword = vdlKeyPassword
            }
        }
    }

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
            // 有正式密钥库时自动签名；没有则仍产出 unsigned 包，不阻断他人本地构建。
            if (vdlHasSigning) {
                signingConfig = signingConfigs.getByName("release")
            }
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