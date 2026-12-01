plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}

val apiBaseUrl: String = (project.findProperty("cpajobsApiBaseUrl") as String?)
    ?: "https://dldnjseh.github.io/KICPA-Jobs/"

android {
    namespace = "kr.cpajobs.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "kr.cpajobs.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 2
        versionName = "1.1.0"
        buildConfigField("String", "API_BASE_URL", "\"$apiBaseUrl\"")
    }

    // 고정 서명키: GitHub Actions 가 Secret(ANDROID_KEYSTORE_B64)에서 꺼내 환경변수로 넘겨 줌.
    // 없으면(로컬 빌드 등) debug 키로 서명.
    val ksFile = System.getenv("CPAJOBS_KEYSTORE")?.let { file(it) }?.takeIf { it.exists() }
    val ksPass = System.getenv("CPAJOBS_KEYSTORE_PASSWORD")
    signingConfigs {
        if (ksFile != null && ksPass != null) {
            create("release") {
                storeFile = ksFile
                storePassword = ksPass
                keyAlias = "cpajobs"
                keyPassword = ksPass
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release") ?: signingConfigs.getByName("debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(composeBom)
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-tooling-preview")
    debugImplementation("androidx.compose.ui:ui-tooling")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
}
