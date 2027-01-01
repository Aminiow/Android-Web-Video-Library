package com.webmedialive.library

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.Toast
import androidx.core.content.ContextCompat
import androidx.fragment.app.Fragment
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import androidx.recyclerview.widget.RecyclerView
import com.webmedialive.library.databinding.FragmentLibraryBinding
import com.webmedialive.library.databinding.ItemVideoBinding
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLDecoder
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Native Library screen. Talks to the embedded Flask server over plain HTTP
 * (HttpURLConnection + org.json, no extra dependencies) and renders the list in a
 * RecyclerView instead of loading the website in a WebView.
 *
 * Data source (see app/src/main/python/server.py):
 *   1. GET /api/videos  - preferred JSON list (name / bytes / size / date / mtime).
 *      NOTE: this endpoint is NOT in server.py yet; it is requested as a backend
 *      change by the orchestrator. The screen keeps working without it.
 *   2. Fallback: GET / (index route, server.py:217) and extract the play links the
 *      templates emit (ui_legacy.py:77 and ui_modern.py:203 both render
 *      href="/?play=<name>"), which yields the file names without size/date.
 *
 * Playback: the player is the web page (subtitle/audio-track switching happens in
 * the browser), so a tap opens the server's own play URL
 * "http://<ip>:<port>/?play=<file>" (server.py index() reads request.args["play"])
 * in the external browser via ACTION_VIEW. A direct stream URL also exists
 * ("/video/<file>", server.py:320) but it has no subtitle/audio UI.
 */
class LibraryFragment : Fragment() {

    private var _b: FragmentLibraryBinding? = null
    private val b get() = _b!!
    private lateinit var prefs: Prefs
    private var adapter: VideoAdapter? = null
    private var items: List<VideoItem> = emptyList()
    private var state = State.OFF

    private enum class State { OFF, LOADING, READY, EMPTY, ERROR }

    override fun onCreateView(
        inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?
    ): View {
        _b = FragmentLibraryBinding.inflate(inflater, container, false)
        prefs = Prefs(requireContext())

        val ad = VideoAdapter { openPlayback(it) }
        adapter = ad
        b.recyclerVideos.adapter = ad

        b.btnRefresh.setOnClickListener { reload() }
        b.btnStateAction.setOnClickListener {
            when (state) {
                State.ERROR, State.EMPTY -> reload()
                else -> (activity as? MainActivity)?.goHome()
            }
        }
        b.etSearch.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) {
                ad.setQuery(s?.toString() ?: "")
                applyFilter()
            }
        })
        return b.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                ServerRuntime.status.observe(viewLifecycleOwner) { onServerStatus(it) }
            }
        }
    }

    override fun onResume() {
        super.onResume()
        val status = ServerRuntime.status.value ?: ServerRuntime.Status.STOPPED
        onServerStatus(status)
    }

    private fun onServerStatus(status: ServerRuntime.Status) {
        if (status != ServerRuntime.Status.RUNNING) {
            render(State.OFF)
            return
        }
        if (state == State.OFF || (state == State.ERROR && items.isEmpty())) {
            reload()
        } else if (state != State.LOADING) {
            render(state)
        }
    }

    private fun baseUrl(): String =
        "http://${NetworkUtils.primaryIp()}:${prefs.port}"

    // ------------------------------------------------------------------ fetch

    private fun reload() {
        if (!ServerRuntime.isRunning()) {
            render(State.OFF)
            return
        }
        render(State.LOADING)
        val base = baseUrl()
        viewLifecycleOwner.lifecycleScope.launch {
            val result = withContext(Dispatchers.IO) { fetchVideos(base) }
            if (_b == null) return@launch
            when (result) {
                is FetchResult.Ok -> {
                    items = result.items
                    adapter?.submit(items)
                    render(if (items.isEmpty()) State.EMPTY else State.READY)
                }
                FetchResult.Err -> render(State.ERROR)
            }
        }
    }

    private sealed class FetchResult {
        data class Ok(val items: List<VideoItem>) : FetchResult()
        object Err : FetchResult()
    }

    private fun fetchVideos(base: String): FetchResult {
        val json = httpGet("$base/api/videos")
        if (json != null && json.first in 200..299) {
            parseVideosJson(json.second)?.let { return FetchResult.Ok(it) }
        }
        val page = httpGet("$base/") ?: return FetchResult.Err
        if (page.first !in 200..299) {
            return if (json != null) FetchResult.Ok(emptyList()) else FetchResult.Err
        }
        val names = parsePlayLinks(page.second)
        return FetchResult.Ok(names.map { VideoItem(it, 0, "", "") })
    }

    private fun httpGet(url: String): Pair<Int, String>? {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(url).openConnection() as HttpURLConnection).apply {
                connectTimeout = 4000
                readTimeout = 8000
                requestMethod = "GET"
                useCaches = false
            }
            val code = conn.responseCode
            val stream = if (code >= 400) conn.errorStream ?: return Pair(code, "")
            else conn.inputStream
            val body = stream?.bufferedReader()?.use { it.readText() } ?: ""
            Pair(code, body)
        } catch (_: Exception) {
            null
        } finally {
            try { conn?.disconnect() } catch (_: Exception) {}
        }
    }

    private fun parseVideosJson(body: String): List<VideoItem>? {
        val arr = try {
            val trimmed = body.trim()
            if (trimmed.startsWith("[")) {
                JSONArray(trimmed)
            } else {
                val obj = JSONObject(trimmed)
                firstArray(obj) ?: return null
            }
        } catch (_: Exception) {
            return null
        }
        val out = ArrayList<VideoItem>()
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i)
            if (o == null) {
                val plain = arr.optString(i, "").trim()
                if (plain.isNotEmpty()) out.add(VideoItem(plain, 0, "", ""))
                continue
            }
            val name = o.strField("name") ?: o.strField("filename")
                ?: o.strField("file") ?: o.strField("title") ?: continue
            val bytes = o.longField("bytes") ?: o.longField("size_bytes")
                ?: o.longField("size") ?: 0L
            val sizeText = o.strField("size") ?: humanSize(bytes)
            val mtime = o.longField("mtime") ?: o.longField("modified") ?: 0L
            val date = o.strField("date") ?: formatMtime(mtime)
            out.add(VideoItem(name, bytes, sizeText, date))
        }
        return out
    }

    private fun firstArray(obj: JSONObject): JSONArray? {
        for (key in arrayOf("videos", "files", "items", "data", "list")) {
            val a = obj.optJSONArray(key)
            if (a != null) return a
        }
        return null
    }

    private val playPattern = Regex("[?&]play=([^\"'&#]+)")

    private fun parsePlayLinks(html: String): List<String> {
        val out = LinkedHashSet<String>()
        for (m in playPattern.findAll(html)) {
            val raw = m.groupValues.getOrNull(1) ?: continue
            val name = try {
                URLDecoder.decode(raw, "UTF-8").trim()
            } catch (_: Exception) {
                raw.trim()
            }
            if (name.isNotEmpty()) out.add(name)
        }
        return out.toList()
    }

    // ------------------------------------------------------------------- play

    private fun openPlayback(item: VideoItem) {
        val url = baseUrl() + "/?play=" + Uri.encode(item.name)
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (_: Exception) {
            Toast.makeText(requireContext(), R.string.no_browser, Toast.LENGTH_SHORT).show()
        }
    }

    // ------------------------------------------------------------------- view

    private fun applyFilter() {
        val ad = adapter ?: return
        if (state != State.READY) return
        val q = b.etSearch.text?.toString()?.trim().orEmpty()
        if (q.isNotEmpty() && ad.visibleCount() == 0) {
            showPanel(
                R.drawable.ic_search,
                getString(R.string.lib_no_match_title),
                getString(R.string.lib_no_match_desc),
                getString(R.string.lib_refresh)
            )
        } else {
            showList()
        }
    }

    private fun render(s: State) {
        state = s
        when (s) {
            State.OFF -> showPanel(
                R.drawable.ic_library,
                getString(R.string.lib_need_server),
                getString(R.string.lib_off_desc),
                getString(R.string.btn_start)
            )
            State.ERROR -> showPanel(
                R.drawable.ic_alert,
                getString(R.string.lib_error_title),
                getString(R.string.lib_error_desc),
                getString(R.string.lib_retry)
            )
            State.EMPTY -> showPanel(
                R.drawable.ic_video,
                getString(R.string.lib_empty_title),
                getString(R.string.lib_empty_desc),
                getString(R.string.lib_refresh)
            )
            State.LOADING -> {
                b.statePanel.visibility = View.GONE
                b.recyclerVideos.visibility = View.GONE
                b.tvCount.visibility = View.GONE
                b.tilSearch.visibility = View.GONE
                b.progressBar.visibility = View.VISIBLE
            }
            State.READY -> showList()
        }
    }

    private fun showList() {
        b.progressBar.visibility = View.GONE
        b.statePanel.visibility = View.GONE
        b.recyclerVideos.visibility = View.VISIBLE
        b.tilSearch.visibility = View.VISIBLE
        b.tvCount.visibility = View.VISIBLE
        b.tvCount.text = getString(R.string.lib_count, adapter?.visibleCount() ?: 0)
            .uppercase(Locale.getDefault())
    }

    private fun showPanel(icon: Int, title: String, desc: String, action: String) {
        b.progressBar.visibility = View.GONE
        b.recyclerVideos.visibility = View.GONE
        b.tvCount.visibility = View.GONE
        b.tilSearch.visibility = View.GONE
        b.statePanel.visibility = View.VISIBLE
        b.ivStateIcon.setImageResource(icon)
        b.tvStateTitle.text = title
        b.tvStateDesc.text = desc
        b.btnStateAction.text = action
    }

    override fun onDestroyView() {
        b.recyclerVideos.adapter = null
        adapter = null
        super.onDestroyView()
        _b = null
    }
}

/** One row of the native library list. */
data class VideoItem(
    val name: String,
    val bytes: Long,
    val sizeText: String,
    val date: String
) {
    fun meta(): String {
        val parts = ArrayList<String>(2)
        if (sizeText.isNotBlank()) parts.add(sizeText)
        if (date.isNotBlank()) parts.add(date)
        return parts.joinToString(" \u00B7 ")
    }
}

private class VideoAdapter(
    private val onClick: (VideoItem) -> Unit
) : RecyclerView.Adapter<VideoAdapter.VH>() {

    private var all: List<VideoItem> = emptyList()
    private var shown: List<VideoItem> = emptyList()
    private var query = ""

    fun submit(list: List<VideoItem>) {
        all = list
        apply()
    }

    fun setQuery(q: String) {
        query = q.trim().lowercase()
        apply()
    }

    fun visibleCount(): Int = shown.size

    class VH(val binding: ItemVideoBinding) : RecyclerView.ViewHolder(binding.root)

    override fun onCreateViewHolder(parent: ViewGroup, viewType: Int): VH =
        VH(ItemVideoBinding.inflate(LayoutInflater.from(parent.context), parent, false))

    override fun getItemCount(): Int = shown.size

    override fun onBindViewHolder(holder: VH, position: Int) {
        val item = shown[position]
        holder.binding.tvVideoName.text = item.name
        val meta = item.meta()
        holder.binding.tvVideoMeta.text = meta
        holder.binding.tvVideoMeta.visibility =
            if (meta.isEmpty()) View.GONE else View.VISIBLE
        holder.binding.tvVideoMeta.setTextColor(
            ContextCompat.getColor(holder.itemView.context, R.color.text_dim)
        )
        holder.binding.root.setOnClickListener { onClick(item) }
    }

    private fun apply() {
        shown = if (query.isEmpty()) all
        else all.filter { it.name.lowercase().contains(query) }
        notifyDataSetChanged()
    }
}

// ------------------------------------------------------------------ utilities

private fun JSONObject.strField(key: String): String? =
    (opt(key) as? String)?.trim()?.takeIf { it.isNotEmpty() }

private fun JSONObject.longField(key: String): Long? = when (val v = opt(key)) {
    is Long -> v
    is Int -> v.toLong()
    is Double -> v.toLong()
    is Float -> v.toLong()
    is String -> v.trim().toLongOrNull()
    else -> null
}

private fun humanSize(bytes: Long): String {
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

private fun formatMtime(seconds: Long): String {
    if (seconds <= 0) return ""
    val millis = if (seconds > 1_000_000_000_000L) seconds else seconds * 1000L
    return try {
        SimpleDateFormat("yyyy-MM-dd", Locale.US).format(Date(millis))
    } catch (_: Exception) {
        ""
    }
}
