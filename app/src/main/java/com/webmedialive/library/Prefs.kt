package com.webmedialive.library

import android.content.Context
import android.content.SharedPreferences

/**
 * Persistent in-app configuration. Everything the user picks on the settings screen
 * is stored here and handed to the Python server when it starts.
 *
 * V4: mDNS is fully removed. A snapshot of the *applied* restart-required settings is
 * kept so the UI can show a "configuration changes pending" badge without ever
 * auto-restarting a running server.
 */
class Prefs(context: Context) {
    private val sp: SharedPreferences =
        context.getSharedPreferences("wml_prefs", Context.MODE_PRIVATE)

    companion object {
        const val MODE_LAN = "lan"          // bind 0.0.0.0  -> reachable on the Wi-Fi/LAN
        const val MODE_LOCAL = "local"      // bind 127.0.0.1 -> this device only
        const val MODE_INTERNET = "internet"// bind 0.0.0.0  -> caller must tunnel (README)

        const val UI_LEGACY = "legacy"
        const val UI_MODERN = "modern"

        const val THEME_LIGHT = 0
        const val THEME_DARK = 1
        const val THEME_SYSTEM = 2
    }

    var videoPath: String
        get() = sp.getString("video_path", "") ?: ""
        set(v) = sp.edit().putString("video_path", v).apply()

    var port: Int
        get() = sp.getInt("port", 5000)
        set(v) = sp.edit().putInt("port", v).apply()

    var bindMode: String
        get() = sp.getString("bind_mode", MODE_LAN) ?: MODE_LAN
        set(v) = sp.edit().putString("bind_mode", v).apply()

    /** Seed password for the embedded admin account. */
    var adminUser: String
        get() = sp.getString("admin_user", "admin") ?: "admin"
        set(v) = sp.edit().putString("admin_user", v).apply()

    var adminPass: String
        get() = sp.getString("admin_pass", "") ?: ""
        set(v) = sp.edit().putString("admin_pass", v).apply()

    var globalTextBoxEnabled: Boolean
        get() = sp.getBoolean("global_textbox", false)
        set(v) = sp.edit().putBoolean("global_textbox", v).apply()

    var powerSaver: Boolean
        get() = sp.getBoolean("power_saver", true)
        set(v) = sp.edit().putBoolean("power_saver", v).apply()

    // ---- Appearance / language / web UI (immediate, never restart the server) ----

    var themeMode: Int
        get() = sp.getInt("theme_mode", THEME_LIGHT)
        set(v) = sp.edit().putInt("theme_mode", v).apply()

    var languageTag: String
        get() = sp.getString("language_tag", "en") ?: "en"
        set(v) = sp.edit().putString("language_tag", v).apply()

    var uiMode: String
        get() = sp.getString("ui_mode", UI_LEGACY) ?: UI_LEGACY
        set(v) = sp.edit().putString("ui_mode", v).apply()

    // ---- Applied snapshot for pending-change detection ----

    private var appliedPort: Int
        get() = sp.getInt("applied_port", -1)
        set(v) = sp.edit().putInt("applied_port", v).apply()

    private var appliedBindMode: String
        get() = sp.getString("applied_bind_mode", "") ?: ""
        set(v) = sp.edit().putString("applied_bind_mode", v).apply()

    private var appliedVideoPath: String
        get() = sp.getString("applied_video_path", "") ?: ""
        set(v) = sp.edit().putString("applied_video_path", v).apply()

    /** Record the values currently handed to the running server. */
    fun markApplied() {
        appliedPort = port
        appliedBindMode = bindMode
        appliedVideoPath = videoPath
    }

    fun clearApplied() {
        appliedPort = -1
        appliedBindMode = ""
        appliedVideoPath = ""
    }

    /** True when a restart-required setting differs from what the server was started with. */
    fun hasPendingChanges(): Boolean {
        if (appliedPort == -1) return false
        return port != appliedPort ||
            bindMode != appliedBindMode ||
            videoPath != appliedVideoPath
    }

    fun resolvedHost(): String = when (bindMode) {
        MODE_LOCAL -> "127.0.0.1"
        else -> "0.0.0.0"
    }
}
