# BoxMyPitch Caretaker R8/ProGuard Rules

# Keep Flutter embedding & engine bridge
-keep class io.flutter.app.** { *; }
-keep class io.flutter.plugin.** { *; }
-keep class io.flutter.util.** { *; }
-keep class io.flutter.view.** { *; }
-keep class io.flutter.** { *; }
-keep class io.flutter.plugins.** { *; }

# Keep AndroidX Security Crypto / Tink used by flutter_secure_storage
-keep class com.google.crypto.tink.** { *; }
-keep class androidx.security.crypto.** { *; }
-dontwarn com.google.crypto.tink.**
-dontwarn javax.annotation.**
-dontwarn com.google.errorprone.annotations.**

# Keep SQLite native bindings used by Drift
-keep class eu.simonbinder.sqlite3.** { *; }
-keep class org.sqlite.** { *; }
-dontwarn org.sqlite.**

# Keep application entrypoints
-keep class in.boxmypitch.caretaker.** { *; }

# Flutter Play Store deferred components (not used)
-dontwarn com.google.android.play.core.**
