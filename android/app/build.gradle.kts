plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.chaquopy)
}

// One stable CI signing key for both debug and release so device updates install in place.
// Set through the SOLUS_KEYSTORE/SOLUS_STORE_PASSWORD/SOLUS_KEY_ALIAS/SOLUS_KEY_PASSWORD env vars (repo secrets in CI);
// local builds without them fall back to the default debug key.
val ciKeystore = providers.environmentVariable("SOLUS_KEYSTORE").orNull?.takeIf { it.isNotEmpty() }

android {
    namespace = "dev.solus.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "dev.solus.app"
        minSdk = 30
        targetSdk = 34
        versionCode = 2
        versionName = "0.2.0"
        ndk { abiFilters += setOf("arm64-v8a") } // phone-only build; keeps the embedded Python small
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    signingConfigs {
        if (ciKeystore != null) {
            create("ci") {
                storeFile = file(ciKeystore!!)
                storePassword = providers.environmentVariable("SOLUS_STORE_PASSWORD").orNull
                keyAlias = providers.environmentVariable("SOLUS_KEY_ALIAS").orNull
                keyPassword = providers.environmentVariable("SOLUS_KEY_PASSWORD").orNull
            }
        }
    }

    buildTypes {
        debug {
            if (ciKeystore != null) signingConfig = signingConfigs.getByName("ci")
        }
        release {
            // Sideload build: shrunk, signed with the stable CI key when present, else the local debug key.
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            signingConfig = if (ciKeystore != null) signingConfigs.getByName("ci") else signingConfigs.getByName("debug")
        }
    }

    buildFeatures { compose = true }
}

kotlin { jvmToolchain(17) }

// The agent's Python package is the repo's solus/ directory; copy it in at build time so there is one source of truth.
val copyAgent = tasks.register<Copy>("copyAgent") {
    from("../../solus") { into("solus") }
    into(layout.buildDirectory.dir("pysrc"))
}
tasks.matching { it.name.endsWith("PythonSources") || it.name.endsWith("PythonRequirements") }.configureEach { dependsOn(copyAgent) }

chaquopy {
    defaultConfig {
        version = "3.12"
        pip {
            install("httpx>=0.27")
            install("PyYAML>=6.0")
            install("fpdf2>=2.7")
            install("pypdf>=4.0")
        }
    }
    sourceSets {
        getByName("main") { srcDir(layout.buildDirectory.dir("pysrc")) }
    }
}

dependencies {
    implementation(project(":core"))
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.androidx.activity.compose)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.okhttp)
    implementation(libs.commonmark)
    implementation(libs.commonmark.ext.gfm.tables)
    implementation(libs.commonmark.ext.gfm.strikethrough)
}
