package com.webmedialive.library

import com.arthenica.ffmpegkit.FFmpegKit
import com.arthenica.ffmpegkit.FFprobeKit
import com.arthenica.ffmpegkit.Level
import com.arthenica.ffmpegkit.MediaInformationSession
import org.json.JSONArray
import org.json.JSONObject

/**
 * Bridges the ffmpeg-kit NATIVE library to the embedded Python backend.
 *
 * Android 10+ forbids executing a bundled binary (W^X), so media.py cannot
 * subprocess ffmpeg/ffprobe on-device. ffmpeg-kit loads libffmpeg/libffprobe as
 * a shared library instead (dlopen is allowed), and we expose two entry points
 * through Chaquopy:
 *
 *   FFmpegBridge.isAvailable()            -> bool
 *   FFmpegBridge.runFFmpeg([args...])     -> int exit code (0 = success)
 *   FFmpegBridge.probeJson(path)          -> ffprobe-shaped JSON string
 *
 * probeJson returns {"streams":[{index,codec_type,codec_name,channels,tags}, ...]}
 * so media.py's existing parser works unchanged on both desktop (real ffprobe)
 * and Android (this bridge).
 */
object FFmpegBridge {

    private var checked = false
    private var ok = false

    /** True if the ffmpeg-kit native library loaded successfully. */
    @JvmStatic
    fun isAvailable(): Boolean {
        if (checked) return ok
        try {
            // Triggers the native load; throws if libs are missing/incompatible.
            FFmpegKit.cancel(0L)
            ok = true
        } catch (t: Throwable) {
            ok = false
        }
        checked = true
        return ok
    }

    /**
     * Run an ffmpeg command from an argument array (WITHOUT the leading
     * "ffmpeg" binary name). Returns the process exit code (0 = success).
     */
    @JvmStatic
    fun runFFmpeg(args: Array<String>): Int {
        return try {
            val session = FFmpegKit.executeWithArguments(args)
            session.returnCode?.value ?: 1
        } catch (t: Throwable) {
            1
        }
    }

    /**
     * Probe a media file and return an ffprobe-compatible JSON string.
     * Returns "{}" on any failure so the caller degrades to plain streaming.
     */
    @JvmStatic
    fun probeJson(path: String): String {
        return try {
            val session: MediaInformationSession = FFprobeKit.getMediaInformation(path)
            val info = session.mediaInformation ?: return "{}"
            val streams = JSONArray()
            info.streams?.forEach { s ->
                val o = JSONObject()
                o.put("index", s.index)
                o.put("codec_type", s.type)
                o.put("codec_name", s.codec ?: "unknown")
                if ("audio" == s.type) {
                    o.put("channels", channelCount(s.channelLayout))
                }
                val tags = JSONObject()
                s.tags?.let { t ->
                    if (t.has("language")) tags.put("language", t.getString("language"))
                    if (t.has("title")) tags.put("title", t.getString("title"))
                }
                o.put("tags", tags)
                streams.put(o)
            }
            JSONObject().put("streams", streams).toString()
        } catch (t: Throwable) {
            "{}"
        }
    }

    /** Best-effort channel count from an ffmpeg channel_layout string (e.g. "stereo"). */
    private fun channelCount(layout: String?): Int? {
        return when (layout?.lowercase()) {
            null -> null
            "mono" -> 1
            "stereo", "2.0" -> 2
            "2.1" -> 3
            "5.0" -> 5
            "5.1", "5.1(back)", "5.1(side)" -> 6
            "7.1", "7.1(wide)" -> 8
            else -> layout.split(' ').count { it.isNotBlank() }.takeIf { it > 0 }
        }
    }
}
