plugins {
    id("com.android.application")
}

android {
    namespace = "org.recentexportedsubs.android"
    compileSdk = 36

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        applicationId = "org.recentexportedsubs.android"
        minSdk = 26
        targetSdk = 35
        versionCode = 4
        versionName = "0.1.3"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    testOptions {
        unitTests.isReturnDefaultValues = false
    }

    val releaseSigningReady = listOf(
        providers.environmentVariable("ANDROID_KEYSTORE_FILE").orNull,
        providers.environmentVariable("ANDROID_KEYSTORE_PASSWORD").orNull,
        providers.environmentVariable("ANDROID_KEY_ALIAS").orNull,
        providers.environmentVariable("ANDROID_KEY_PASSWORD").orNull,
    ).all { !it.isNullOrBlank() }

    signingConfigs {
        if (releaseSigningReady) {
            create("release") {
                storeFile = file(providers.environmentVariable("ANDROID_KEYSTORE_FILE").get())
                storePassword = providers.environmentVariable("ANDROID_KEYSTORE_PASSWORD").get()
                keyAlias = providers.environmentVariable("ANDROID_KEY_ALIAS").get()
                keyPassword = providers.environmentVariable("ANDROID_KEY_PASSWORD").get()
            }
        }
    }

    buildTypes {
        getByName("release") {
            if (releaseSigningReady) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
    }
}

val releaseSigningReady = listOf(
    providers.environmentVariable("ANDROID_KEYSTORE_FILE").orNull,
    providers.environmentVariable("ANDROID_KEYSTORE_PASSWORD").orNull,
    providers.environmentVariable("ANDROID_KEY_ALIAS").orNull,
    providers.environmentVariable("ANDROID_KEY_PASSWORD").orNull,
).all { !it.isNullOrBlank() }

tasks.configureEach {
    if (name == "assembleRelease" || name == "bundleRelease") {
        doFirst {
            if (!releaseSigningReady) {
                throw GradleException(
                    "Release signing secrets are missing. Configure ANDROID_KEYSTORE_FILE, " +
                        "ANDROID_KEYSTORE_PASSWORD, ANDROID_KEY_ALIAS, and ANDROID_KEY_PASSWORD.",
                )
            }
        }
    }
}

dependencies {
    testImplementation("junit:junit:4.13.2")
}
