plugins {
    id("com.android.application")
}

android {
    namespace = "ai.sortai.prototype"
    compileSdk = 36

    defaultConfig {
        applicationId = "ai.sortai.prototype"
        minSdk = 24
        targetSdk = 36
        versionCode = 1
        versionName = "0.1.0"
    }

    buildTypes {
        debug {
            versionNameSuffix = "-debug"
        }
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
