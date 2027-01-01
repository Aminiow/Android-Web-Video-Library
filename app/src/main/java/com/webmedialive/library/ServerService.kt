package com.webmedialive.library

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import android.util.Log
import androidx.core.app.NotificationCompat
import androidx.lifecycle.LifecycleService
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import java.net.Inet4Address
import java.net.NetworkInterface
import kotlin.concurrent.thread

/**
 * Foreground service that runs the embedded Video Library server.
 *
 * The Flask + Socket.IO backend lives in app/src/main/python/server.py (new V4 entry).
 * Chaquopy boots CPython inside the APK; we call configure(json) then start_server() on a
 * worker thread. V4 uses direct IP + port only (mDNS removed per spec section 8).
 */
class ServerService : LifecycleService() {

    private lateinit var prefs: Prefs
    private var serverThread: Thread? = null
    private var module: PyObject? = null

    override fun onCreate() {
        super.onCreate()
        prefs = Prefs(this)
        createChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        super.onStartCommand(intent, flags, startId)
        if (intent?.action == ACTION_STOP) {
            stopSelf()
            return START_NOT_STICKY
        }
        ServerRuntime.status.postValue(ServerRuntime.Status.STARTING)
        startForeground(NOTIF_ID, buildNotification(getString(R.string.notif_starting)))

        startPythonServer()
        return START_STICKY
    }

    private fun startPythonServer() {
        serverThread = thread(name = "wml-server") {
            try {
                val py = Python.getInstance()
                val mod = py.getModule("server")
                module = mod

                // SELinux blocks /proc/stat & /proc/loadavg for apps on MIUI/Android 16,
                // so the Python CPU fallbacks return None on-device. Start the Kotlin
                // /proc/self/stat sampler (idempotent — runs only once) so media can read
                // a real per-process CPU% via SystemStats.cpuPercent().
                SystemStats.start()

                // Hand all user settings to Python as a JSON string (Chaquopy maps a
                // Java Map to a Java object without .items(); a String is safest).
                // Keys below are the backend contract — do not rename. ui_mode is an
                // additive key the backend ignores unless it opts in.
                val cfgJson = org.json.JSONObject()
                    .put("video_path", prefs.videoPath)
                    .put("port", prefs.port)
                    .put("host", prefs.resolvedHost())
                    .put("bind_mode", prefs.bindMode)
                    .put("admin_user", prefs.adminUser)
                    .put("admin_pass", prefs.adminPass)
                    .put("global_textbox", prefs.globalTextBoxEnabled)
                    .put("power_saver", prefs.powerSaver)
                    .put("data_dir", filesDir.absolutePath)
                    .put("ui_mode", prefs.uiMode)
                    .put("all_ips", org.json.JSONArray(NetworkUtils.activeIPv4(this).map { it.ip }))
                    .toString()
                mod.callAttr("configure", cfgJson)

                prefs.markApplied()
                ServerRuntime.lastError = null
                ServerRuntime.status.postValue(ServerRuntime.Status.RUNNING)
                updateNotification(lanUrl())

                // start_server() blocks until stop_server() is called from onDestroy.
                mod.callAttr("start_server")
            } catch (e: Throwable) {
                Log.e(TAG, "server crashed", e)
                ServerRuntime.lastError = e.message
                ServerRuntime.status.postValue(ServerRuntime.Status.FAILED)
                updateNotification(getString(R.string.notif_error, e.message ?: ""))
            }
        }
    }

    private fun lanUrl(): String {
        val ip = siteLocalIPv4() ?: "127.0.0.1"
        return if (prefs.bindMode == Prefs.MODE_LOCAL)
            "http://127.0.0.1:${prefs.port}"
        else
            "http://$ip:${prefs.port}"
    }

    private fun siteLocalIPv4(): String? {
        try {
            for (ni in NetworkInterface.getNetworkInterfaces()) {
                if (!ni.isUp || ni.isLoopback) continue
                for (ia in ni.inetAddresses) {
                    if (!ia.isLoopbackAddress && ia is Inet4Address && ia.isSiteLocalAddress) {
                        return ia.hostAddress
                    }
                }
            }
        } catch (_: Exception) {
        }
        return null
    }

    override fun onDestroy() {
        try { module?.callAttr("stop_server") } catch (_: Exception) {}
        serverThread = null
        prefs.clearApplied()
        ServerRuntime.status.postValue(ServerRuntime.Status.STOPPED)
        super.onDestroy()
    }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel(
                CHANNEL_ID, getString(R.string.notif_channel),
                NotificationManager.IMPORTANCE_LOW
            )
            getSystemService(NotificationManager::class.java).createNotificationChannel(ch)
        }
    }

    private fun buildNotification(text: String): Notification {
        val pi = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE
        )
        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle(getString(R.string.notif_running))
            .setContentText(text)
            .setSmallIcon(R.drawable.ic_launcher)
            .setContentIntent(pi)
            .setOngoing(true)
            .build()
    }

    private fun updateNotification(text: String) {
        getSystemService(NotificationManager::class.java)
            .notify(NOTIF_ID, buildNotification(text))
    }

    companion object {
        const val ACTION_STOP = "com.webmedialive.library.STOP"
        private const val CHANNEL_ID = "wml_server"
        private const val NOTIF_ID = 1001
        private const val TAG = "ServerService"

        fun start(context: Context) {
            val i = Intent(context, ServerService::class.java)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
                context.startForegroundService(i) else context.startService(i)
        }

        fun stop(context: Context) {
            context.startService(
                Intent(context, ServerService::class.java).setAction(ACTION_STOP)
            )
        }
    }
}
