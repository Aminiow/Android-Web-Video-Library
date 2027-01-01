package com.webmedialive.library

import java.io.File
import kotlin.concurrent.thread

/**
 * On-device CPU (and RAM) sampler for the embedded Python backend.
 *
 * MIUI / Android 16 SELinux blocks an untrusted_app from reading /proc/stat,
 * /proc/loadavg and getloadavg(), so the Python fallbacks
 * (server._proc_cpu_percent / media.psutil.cpu_percent) all return None on the
 * phone. /proc/self/stat IS readable, though: it exposes the app process's own
 * utime+stime jiffies, and SC_CLK_TCK is 100 on this device. A background
 * thread samples those counters ~once a second and caches a per-process CPU%
 * over the interval:
 *
 *     cpu% = (delta(utime+stime) / CLK_TCK) / wall_seconds * 100
 *
 * Chaquopy exposes the cached value to Python:
 *
 *     SystemStats.isReady()      -> bool   (a valid sample has been computed)
 *     SystemStats.cpuPercent()   -> double (>= 0.0, or -1.0 if unavailable)
 *     SystemStats.ramPercent()   -> double (>= 0.0, or -1.0 if unavailable)
 *
 * Every read is guarded: if /proc/self/stat ever becomes unreadable the sampler
 * keeps the last known value and never throws.
 */
object SystemStats {

    private const val CLK_TCK = 100L
    private const val SAMPLE_MS = 1000L
    private const val SELF_STAT = "/proc/self/stat"
    private const val MEMINFO = "/proc/meminfo"

    @Volatile
    private var started = false

    @Volatile
    private var ready = false

    @Volatile
    private var cpu = -1.0

    /** Begin sampling. Idempotent — only the first call launches the thread. */
    @JvmStatic
    fun start() {
        if (started) return
        started = true
        thread(name = "wml-stats", isDaemon = true) {
            var prevJiffies = -1L
            var prevNano = 0L
            while (!Thread.currentThread().isInterrupted) {
                val jiffies = readSelfCpuJiffies()
                val now = System.nanoTime()
                if (jiffies >= 0) {
                    if (prevJiffies >= 0) {
                        val dJ = jiffies - prevJiffies
                        val dSec = (now - prevNano) / 1_000_000_000.0
                        if (dSec > 0.0) {
                            val pct = (dJ.toDouble() / CLK_TCK) / dSec * 100.0
                            cpu = if (pct < 0.0) 0.0 else pct
                            ready = true
                        }
                    }
                    prevJiffies = jiffies
                    prevNano = now
                }
                try {
                    Thread.sleep(SAMPLE_MS)
                } catch (e: InterruptedException) {
                    Thread.currentThread().interrupt()
                    break
                }
            }
        }
    }

    /** Cached per-process CPU% over the last interval, or -1.0 if not ready. */
    @JvmStatic
    fun cpuPercent(): Double = cpu

    /** True once at least one valid CPU sample has been computed. */
    @JvmStatic
    fun isReady(): Boolean = ready

    /**
     * System RAM used% from /proc/meminfo (MemTotal/MemAvailable). Returns
     * -1.0 if unreadable. RAM already works via Python, so this is a bonus.
     */
    @JvmStatic
    fun ramPercent(): Double {
        return try {
            var total = -1L
            var avail = -1L
            File(MEMINFO).forEachLine { line ->
                when {
                    line.startsWith("MemTotal:") -> total = extractKb(line)
                    line.startsWith("MemAvailable:") -> avail = extractKb(line)
                }
            }
            if (total > 0 && avail >= 0) (total - avail) * 100.0 / total else -1.0
        } catch (t: Throwable) {
            -1.0
        }
    }

    /**
     * Sum of utime+stime (field 14 + field 15) from /proc/self/stat. The comm
     * field can contain spaces and ')', so we split on the LAST ')' and index
     * the remaining whitespace-separated tokens where parts[0] is state.
     * Returns -1 on any failure.
     */
    private fun readSelfCpuJiffies(): Long {
        return try {
            val line = File(SELF_STAT).readText()
            val close = line.lastIndexOf(')')
            if (close < 0 || close + 1 >= line.length) return -1L
            val parts = line.substring(close + 1).trim().split(Regex("\\s+"))
            // parts[0]=state(field 3) ... utime=field 14 -> index 11, stime -> 12.
            if (parts.size < 13) return -1L
            val utime = parts[11].toLongOrNull() ?: return -1L
            val stime = parts[12].toLongOrNull() ?: return -1L
            utime + stime
        } catch (t: Throwable) {
            -1L
        }
    }

    private fun extractKb(line: String): Long {
        val colon = line.indexOf(':')
        if (colon < 0) return -1L
        val rest = line.substring(colon + 1).trim()
        return rest.split(Regex("\\s+")).firstOrNull()?.toLongOrNull() ?: -1L
    }
}
