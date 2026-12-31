package com.webmedialive.library

import android.content.Context
import android.content.SharedPreferences
import java.util.Locale
import kotlin.random.Random

/**
 * Persistent in-app configuration. Everything the user picks on the settings screen
 * is stored here and handed to the Python server when it starts.
 */
class Prefs(context: Context) {
    private val sp: SharedPreferences =
        context.getSharedPreferences("wml_prefs", Context.MODE_PRIVATE)

    companion object {
        const val MODE_LAN = "lan"          // bind 0.0.0.0  -> reachable on the Wi-Fi/LAN
        const val MODE_LOCAL = "local"      // bind 127.0.0.1 -> this device only
        const val MODE_INTERNET = "internet"// bind 0.0.0.0  -> caller must tunnel (README)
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

    /** Seed password for the embedded admin account (from the __8/__9 AdminManager). */
    var adminUser: String
        get() = sp.getString("admin_user", "admin") ?: "admin"
        set(v) = sp.edit().putString("admin_user", v).apply()

    var adminPass: String
        get() = sp.getString("admin_pass", "") ?: ""
        set(v) = sp.edit().putString("admin_pass", v).apply()

    var mdnsEnabled: Boolean
        get() = sp.getBoolean("mdns_enabled", true)
        set(v) = sp.edit().putBoolean("mdns_enabled", v).apply()

    /** Stable random id used for {id}.video-library.local. Generated once. */
    var mdnsId: String
        get() {
            var id = sp.getString("mdns_id", null)
            if (id == null) {
                id = randomId()
                sp.edit().putString("mdns_id", id).apply()
            }
            return id
        }
        set(v) = sp.edit().putString("mdns_id", sanitizeId(v)).apply()

    /** Force a fresh random id and return it. */
    fun regenerateMdnsId(): String {
        val id = randomId()
        sp.edit().putString("mdns_id", id).apply()
        return id
    }

    /** Keep only mDNS-safe characters (lowercase letters, digits, hyphen); max 30. */
    fun sanitizeId(raw: String): String {
        val cleaned = raw.lowercase().replace(Regex("[^a-z0-9-]"), "").trim('-')
        return if (cleaned.isEmpty()) randomId() else cleaned.take(30)
    }

    var globalTextBoxEnabled: Boolean
        get() = sp.getBoolean("global_textbox", false)
        set(v) = sp.edit().putBoolean("global_textbox", v).apply()

    var powerSaver: Boolean
        get() = sp.getBoolean("power_saver", true)
        set(v) = sp.edit().putBoolean("power_saver", v).apply()

    fun resolvedHost(): String = when (bindMode) {
        MODE_LOCAL -> "127.0.0.1"
        else -> "0.0.0.0"
    }

    private fun randomId(): String {
        val chars = "abcdefghijklmnopqrstuvwxyz0123456789"
        return (1..8).map { chars[Random.nextInt(chars.length)] }.joinToString("")
    }
}
