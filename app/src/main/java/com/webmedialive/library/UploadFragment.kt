package com.webmedialive.library

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.fragment.app.Fragment
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.webmedialive.library.databinding.FragmentUploadBinding
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.DataOutputStream
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.util.Locale
import java.util.UUID

/**
 * Native Upload screen. Streams the picked video straight to the server's
 * /upload route (server.py:458) with a chunked multipart POST built on
 * HttpURLConnection - no new dependencies and the file is never held in memory.
 *
 * Server contract read from app/src/main/python:
 *   POST /upload, multipart field name "files" (ui_legacy.py:148, ui_modern.py:256),
 *   optional "token" form/query field (server.py:462) validated by UploadTokenManager.
 *   Without a token the route requires session["admin_user"], i.e. an /admin login
 *   (server.py:549-568, form fields username/password/login - ui_legacy.py:184-186).
 *   So the app first signs in with the admin credentials from Settings, keeps the
 *   session cookie, and posts with it. A paste-able upload token is offered as the
 *   alternative, and the browser upload page stays as a fallback.
 *   Success is detected from the rendered answer: both templates print "Uploaded:"
 *   (ui_legacy.py:144, ui_modern.py:250); refusals come back as the message strings
 *   in server.py:472-480.
 */
class UploadFragment : Fragment() {

    private var _b: FragmentUploadBinding? = null
    private val b get() = _b!!
    private lateinit var prefs: Prefs

    private var picked: Uri? = null
    private var pickedName = ""
    private var pickedSize = 0L
    private var uploading = false

    private val pickFile =
        registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
            if (uri == null) return@registerForActivityResult
            picked = uri
            readFileInfo(uri)
            renderSelection()
        }

    override fun onCreateView(
        inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?
    ): View {
        _b = FragmentUploadBinding.inflate(inflater, container, false)
        prefs = Prefs(requireContext())

        b.btnPick.setOnClickListener {
            try {
                pickFile.launch(arrayOf("video/*", "application/octet-stream"))
            } catch (_: Exception) {
                toast(R.string.upload_no_picker)
            }
        }
        b.btnUpload.setOnClickListener { startUpload() }
        b.btnGoHome.setOnClickListener { (activity as? MainActivity)?.goHome() }
        b.btnOpenBrowser.setOnClickListener { openUploadPage() }
        renderSelection()
        setBusy(false)
        return b.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                ServerRuntime.status.observe(viewLifecycleOwner) { sync(it) }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        sync(ServerRuntime.status.value ?: ServerRuntime.Status.STOPPED)
    }

    private fun sync(status: ServerRuntime.Status) {
        val running = status == ServerRuntime.Status.RUNNING
        b.uploadContent.visibility = if (running) View.VISIBLE else View.GONE
        b.emptyState.visibility = if (running) View.GONE else View.VISIBLE
    }

    private fun baseUrl(): String = "http://${NetworkUtils.primaryIp()}:${prefs.port}"

    // ------------------------------------------------------------- file picker

    private fun readFileInfo(uri: Uri) {
        var name = ""
        var size = 0L
        try {
            requireContext().contentResolver.query(uri, null, null, null, null)?.use { c ->
                val nameIdx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                val sizeIdx = c.getColumnIndex(OpenableColumns.SIZE)
                if (c.moveToFirst()) {
                    if (nameIdx >= 0 && !c.isNull(nameIdx)) name = c.getString(nameIdx)
                    if (sizeIdx >= 0 && !c.isNull(sizeIdx)) size = c.getLong(sizeIdx)
                }
            }
        } catch (_: Exception) {
        }
        if (name.isEmpty()) {
            name = uri.lastPathSegment?.substringAfterLast('/') ?: "video.mp4"
        }
        if (size <= 0L) size = estimateSize(uri)
        pickedName = name
        pickedSize = size
        try {
            requireContext().contentResolver
                .takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
        } catch (_: Exception) {
        }
    }

    private fun estimateSize(uri: Uri): Long = try {
        requireContext().contentResolver.openInputStream(uri)?.use { input ->
            val buffer = ByteArray(64 * 1024)
            var total = 0L
            while (true) {
                val read = input.read(buffer)
                if (read <= 0) break
                total += read
            }
            total
        } ?: 0L
    } catch (_: Exception) {
        0L
    }

    private fun renderSelection() {
        if (picked == null) {
            b.tvFileName.setText(R.string.upload_no_file)
            b.tvFileMeta.text = getString(R.string.upload_no_file_desc)
        } else {
            b.tvFileName.text = pickedName
            b.tvFileMeta.text = if (pickedSize > 0) {
                getString(R.string.upload_file_size, formatBytes(pickedSize))
            } else {
                getString(R.string.upload_file_size_unknown)
            }
        }
    }

    // ----------------------------------------------------------------- upload

    private fun startUpload() {
        val uri = picked
        if (uri == null) {
            toast(R.string.upload_pick_first)
            return
        }
        if (!ServerRuntime.isRunning()) {
            sync(ServerRuntime.status.value ?: ServerRuntime.Status.STOPPED)
            toast(R.string.upload_need_server)
            return
        }
        if (uploading) return
        setBusy(true)
        setProgress(0)
        val token = b.etToken.text?.toString()?.trim().orEmpty()
        val base = baseUrl()
        val name = pickedName
        val expected = pickedSize

        viewLifecycleOwner.lifecycleScope.launch {
            val outcome = withContext(Dispatchers.IO) {
                performUpload(base, uri, name, token, expected)
            }
            if (_b == null) return@launch
            setBusy(false)
            when (outcome) {
                Outcome.Success -> {
                    setProgress(100)
                    b.tvProgress.setText(R.string.upload_success)
                    toast(R.string.upload_success)
                }
                Outcome.Auth -> {
                    b.tvProgress.setText(R.string.upload_auth_required)
                    toast(R.string.upload_auth_required)
                }
                Outcome.Disabled -> {
                    b.tvProgress.setText(R.string.upload_disabled)
                    toast(R.string.upload_disabled)
                }
                Outcome.Rejected -> {
                    b.tvProgress.setText(R.string.upload_rejected)
                    toast(R.string.upload_rejected)
                }
                Outcome.TooLarge -> {
                    b.tvProgress.setText(R.string.upload_too_large)
                    toast(R.string.upload_too_large)
                }
                Outcome.NetError -> {
                    b.tvProgress.setText(R.string.upload_failed)
                    toast(R.string.upload_failed)
                }
                Outcome.Unknown -> {
                    b.tvProgress.setText(R.string.upload_unknown)
                    toast(R.string.upload_unknown)
                }
            }
        }
    }

    private fun performUpload(
        base: String,
        uri: Uri,
        fileName: String,
        token: String,
        expected: Long
    ): Outcome {
        var cookie: String? = null
        if (token.isEmpty()) {
            cookie = adminLogin(base)
        }
        var conn: HttpURLConnection? = null
        return try {
            val boundary = "----wml" + UUID.randomUUID().toString().replace("-", "")
            val crlf = "\r\n"
            val sb = StringBuilder()
            if (token.isNotEmpty()) {
                sb.append("--").append(boundary).append(crlf)
                    .append("Content-Disposition: form-data; name=\"token\"").append(crlf)
                    .append(crlf).append(token).append(crlf)
            }
            sb.append("--").append(boundary).append(crlf)
                .append("Content-Disposition: form-data; name=\"files\"; filename=\"")
                .append(fileName.replace("\"", "")).append("\"").append(crlf)
                .append("Content-Type: application/octet-stream").append(crlf).append(crlf)
            val preamble = sb.toString().toByteArray(Charsets.UTF_8)
            val epilogue = (crlf + "--" + boundary + "--" + crlf).toByteArray(Charsets.UTF_8)

            conn = (URL("$base/upload").openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                doOutput = true
                connectTimeout = 8000
                readTimeout = 60000
                useCaches = false
                setRequestProperty(
                    "Content-Type", "multipart/form-data; boundary=$boundary"
                )
                if (cookie != null) setRequestProperty("Cookie", cookie)
                setRequestProperty("Accept", "text/html")
            }

            var total = preamble.size.toLong() + epilogue.size
            if (expected > 0) total += expected
            if (total > 0) conn.setFixedLengthStreamingMode(total) else conn.setChunkedStreamingMode(0)

            val out = DataOutputStream(conn.outputStream)
            out.write(preamble)
            var written = 0L
            requireContext().contentResolver.openInputStream(uri)?.use { input: InputStream ->
                val buffer = ByteArray(64 * 1024)
                while (true) {
                    val read = input.read(buffer)
                    if (read <= 0) break
                    out.write(buffer, 0, read)
                    written += read
                    publishProgress(written, expected)
                }
                out.flush()
            } ?: return Outcome.NetError
            out.write(epilogue)
            out.flush()
            out.close()

            val code = conn.responseCode
            val body = (if (code >= 400) conn.errorStream else conn.inputStream)
                ?.bufferedReader()?.use { it.readText() } ?: ""
            classify(code, body)
        } catch (_: Exception) {
            Outcome.NetError
        } finally {
            try { conn?.disconnect() } catch (_: Exception) {}
        }
    }

    private fun classify(code: Int, body: String): Outcome = when {
        code == 413 -> Outcome.TooLarge
        code in 200..299 && body.contains("Uploaded:") -> Outcome.Success
        body.contains("Uploads are disabled") -> Outcome.Disabled
        body.contains("Administrator login") -> Outcome.Auth
        body.contains("Rejected:") -> Outcome.Rejected
        body.contains("Server busy") -> Outcome.Rejected
        code in 200..299 -> Outcome.Unknown
        else -> Outcome.NetError
    }

    /**
     * Signs in as the admin configured in Settings so /upload accepts the POST.
     * Returns the session cookie header value, or null when sign-in is not possible
     * (no admin yet, wrong password, ...) - the upload then continues unauthenticated
     * and the server's refusal is surfaced to the user.
     */
    private fun adminLogin(base: String): String? {
        val user = prefs.adminUser
        val pass = prefs.adminPass
        if (user.isEmpty() || pass.isEmpty()) return null
        var conn: HttpURLConnection? = null
        return try {
            val form = "login=1&username=" + URLEncoder.encode(user, "UTF-8") +
                "&password=" + URLEncoder.encode(pass, "UTF-8")
            conn = (URL("$base/admin").openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                doOutput = true
                instanceFollowRedirects = true
                connectTimeout = 6000
                readTimeout = 8000
                useCaches = false
                setRequestProperty("Content-Type", "application/x-www-form-urlencoded")
            }
            conn.outputStream.use { it.write(form.toByteArray(Charsets.UTF_8)) }
            val code = conn.responseCode
            val body = (if (code >= 400) conn.errorStream else conn.inputStream)
                ?.bufferedReader()?.use { it.readText() } ?: ""
            // The dashboard (and only the dashboard) carries the logout button.
            if (!body.contains("logout")) return null
            val pairs = LinkedHashSet<String>()
            for (i in 0..16) {
                val header = conn.getHeaderField(i) ?: continue
                if (!header.contains('=')) continue
                val pair = header.substringBefore(';').trim()
                if (pair.isNotEmpty()) pairs.add(pair)
            }
            if (pairs.isEmpty()) null else pairs.joinToString("; ")
        } catch (_: Exception) {
            null
        } finally {
            try { conn?.disconnect() } catch (_: Exception) {}
        }
    }

    private fun publishProgress(written: Long, total: Long) {
        val percent = if (total > 0) {
            ((written * 100) / total).coerceIn(0, 100).toInt()
        } else {
            -1
        }
        activity?.runOnUiThread {
            if (_b == null) return@runOnUiThread
            if (percent < 0) {
                b.tvProgress.text = getString(R.string.upload_progress_unknown, formatBytes(written))
            } else {
                b.progressBarUpload.progress = percent
                b.tvProgress.text = getString(R.string.upload_progress, percent)
            }
        }
    }

    private fun setBusy(busy: Boolean) {
        uploading = busy
        b.btnUpload.isEnabled = !busy
        b.btnPick.isEnabled = !busy
        b.etToken.isEnabled = !busy
        b.progressBarUpload.visibility = if (busy) View.VISIBLE else View.GONE
        b.tvProgress.visibility = if (busy) View.VISIBLE else View.GONE
    }

    private fun setProgress(percent: Int) {
        b.progressBarUpload.visibility = View.VISIBLE
        b.tvProgress.visibility = View.VISIBLE
        b.progressBarUpload.progress = percent.coerceIn(0, 100)
        b.tvProgress.text = getString(R.string.upload_progress, percent)
    }

    private fun openUploadPage() {
        try {
            startActivity(
                Intent(Intent.ACTION_VIEW, Uri.parse("${baseUrl()}/upload"))
            )
        } catch (_: Exception) {
            toast(R.string.no_browser)
        }
    }

    private fun toast(resId: Int) {
        Toast.makeText(requireContext(), resId, Toast.LENGTH_LONG).show()
    }

    private enum class Outcome {
        Success, Auth, Disabled, Rejected, TooLarge, Unknown, NetError
    }

    override fun onDestroyView() {
        super.onDestroyView()
        _b = null
    }
}

private fun formatBytes(bytes: Long): String {
    if (bytes <= 0) return ""
    var value = bytes.toDouble()
    val units = arrayOf("B", "KB", "MB", "GB", "TB")
    var idx = 0
    while (value >= 1024.0 && idx < units.size - 1) {
        value /= 1024.0
        idx++
    }
    return if (idx == 0) {
        String.format(Locale.US, "%d %s", bytes, units[0])
    } else {
        String.format(Locale.US, "%.1f %s", value, units[idx])
    }
}
