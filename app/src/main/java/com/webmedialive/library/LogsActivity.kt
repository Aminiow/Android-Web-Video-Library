package com.webmedialive.library

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Bundle
import android.view.Menu
import android.view.MenuItem
import android.view.View
import android.widget.ArrayAdapter
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.widget.doAfterTextChanged
import androidx.lifecycle.lifecycleScope
import androidx.recyclerview.widget.LinearLayoutManager
import com.webmedialive.library.databinding.ActivityLogsBinding
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

class LogsActivity : AppCompatActivity() {

    private lateinit var b: ActivityLogsBinding
    private lateinit var adapter: LogAdapter
    private var raw: List<LogEntry> = emptyList()

    override fun onCreate(savedInstanceState: Bundle?) {
        prefs = Prefs(this)
        MainActivity.applyTheme(prefs.themeMode)
        MainActivity.applyLocale(prefs.languageTag)
        super.onCreate(savedInstanceState)
        b = ActivityLogsBinding.inflate(layoutInflater)
        setContentView(b.root)

        setSupportActionBar(b.toolbar)
        supportActionBar?.setDisplayHomeAsUpEnabled(true)
        b.toolbar.setNavigationOnClickListener { finish() }

        adapter = LogAdapter { entry -> copy(entry.message) }
        b.recycler.layoutManager = LinearLayoutManager(this)
        b.recycler.adapter = adapter

        b.chipLevels.setOnCheckedStateChangeListener { _, checked ->
            adapter.setLevel(
                when (checked.firstOrNull()) {
                    R.id.chipInfo -> "INFO"
                    R.id.chipWarn -> "WARN"
                    R.id.chipError -> "ERROR"
                    R.id.chipDebug -> "DEBUG"
                    else -> null
                }
            )
        }
        b.etSearch.setOnEditorActionListener { _, _, _ ->
            adapter.setQuery(b.etSearch.text?.toString().orEmpty()); true
        }
        b.etSearch.doAfterTextChanged {
            adapter.setQuery(it?.toString().orEmpty())
        }

        val catAdapter = ArrayAdapter(this, android.R.layout.simple_list_item_1, mutableListOf(getString(R.string.logs_category_all)))
        b.dropdownCategory.setAdapter(catAdapter)
        b.dropdownCategory.setOnItemClickListener { _, _, position, _ ->
            adapter.setCategory(if (position == 0) null else b.dropdownCategory.text?.toString())
        }

        if (ServerRuntime.isRunning()) loadLogs() else showEmpty(getString(R.string.logs_need_server))
    }

    private lateinit var prefs: Prefs

    override fun onCreateOptionsMenu(menu: Menu): Boolean {
        menuInflater.inflate(R.menu.menu_logs, menu)
        return true
    }

    override fun onOptionsItemSelected(item: MenuItem): Boolean = when (item.itemId) {
        R.id.action_refresh -> { loadLogs(); true }
        R.id.action_copy_visible -> {
            val text = adapter.visibleText()
            if (text.isEmpty()) Toast.makeText(this, R.string.logs_empty, Toast.LENGTH_SHORT).show()
            else copy(text)
            true
        }
        R.id.action_clear -> {
            raw = emptyList(); adapter.submit(emptyList()); refreshEmptyState(); true
        }
        android.R.id.home -> { finish(); true }
        else -> super.onOptionsItemSelected(item)
    }

    private fun loadLogs() {
        if (!ServerRuntime.isRunning()) {
            showEmpty(getString(R.string.logs_need_server)); return
        }
        b.progress.visibility = View.VISIBLE
        b.tvEmpty.visibility = View.GONE
        val url = "http://${NetworkUtils.primaryIp()}:${prefs.port}/api/logs"
        lifecycleScope.launch {
            val result = withContext(Dispatchers.IO) { fetch(url) }
            b.progress.visibility = View.GONE
            when (result) {
                is Fetch.Ok -> { raw = result.entries; adapter.submit(raw); refreshEmptyState() }
                Fetch.Empty -> { raw = emptyList(); adapter.submit(emptyList()); refreshEmptyState() }
                Fetch.Err -> {
                    raw = emptyList(); adapter.submit(emptyList())
                    Toast.makeText(this@LogsActivity, R.string.logs_load_failed, Toast.LENGTH_SHORT).show()
                    refreshEmptyState()
                }
            }
        }
    }

    private fun refreshEmptyState() {
        if (adapter.visibleCount() == 0) {
            b.tvEmpty.text = getString(R.string.logs_empty)
            b.tvEmpty.visibility = View.VISIBLE
        } else {
            b.tvEmpty.visibility = View.GONE
        }
    }

    private fun showEmpty(text: String) {
        b.tvEmpty.text = text
        b.tvEmpty.visibility = View.VISIBLE
    }

    private sealed class Fetch {
        data class Ok(val entries: List<LogEntry>) : Fetch()
        object Empty : Fetch()
        object Err : Fetch()
    }

    private fun fetch(url: String): Fetch {
        var conn: HttpURLConnection? = null
        return try {
            conn = (URL(url).openConnection() as HttpURLConnection).apply {
                connectTimeout = 4000
                readTimeout = 6000
                requestMethod = "GET"
            }
            if (conn.responseCode >= 400) return Fetch.Err
            val body = conn.inputStream.bufferedReader().use { it.readText() }
            val arr = parseArray(body)
            if (arr == null || arr.length() == 0) return Fetch.Empty
            val list = ArrayList<LogEntry>()
            val cats = LinkedHashSet<String>()
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                val level = o.optStringOrNull("level") ?: o.optStringOrNull("severity") ?: "info"
                val msg = o.optStringOrNull("message") ?: o.optStringOrNull("msg") ?: o.toString()
                val time = o.optStringOrNull("time") ?: o.optStringOrNull("timestamp")
                    ?: o.optStringOrNull("created") ?: ""
                val cat = o.optStringOrNull("category") ?: o.optStringOrNull("source") ?: ""
                if (cat.isNotEmpty()) cats.add(cat)
                list.add(LogEntry(level, msg, time, cat))
            }
            runOnUiThread { updateCategories(cats.toList()) }
            Fetch.Ok(list)
        } catch (_: Exception) {
            Fetch.Err
        } finally {
            try { conn?.disconnect() } catch (_: Exception) {}
        }
    }

    private fun parseArray(body: String): JSONArray? {
        return try {
            val trimmed = body.trim()
            if (trimmed.startsWith("[")) JSONArray(trimmed)
            else {
                val o = JSONObject(trimmed)
                when {
                    o.has("logs") -> o.getJSONArray("logs")
                    o.has("entries") -> o.getJSONArray("entries")
                    o.has("items") -> o.getJSONArray("items")
                    else -> null
                }
            }
        } catch (_: Exception) {
            null
        }
    }

    private fun updateCategories(cats: List<String>) {
        val items = mutableListOf(getString(R.string.logs_category_all))
        items.addAll(cats)
        val a = ArrayAdapter(this, android.R.layout.simple_list_item_1, items)
        b.dropdownCategory.setAdapter(a)
    }

    private fun copy(text: String) {
        val cm = getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("log", text))
        Toast.makeText(this, R.string.copied, Toast.LENGTH_SHORT).show()
    }

    private fun JSONObject.optStringOrNull(key: String): String? {
        return if (has(key) && !isNull(key)) optString(key).takeIf { it.isNotEmpty() } else null
    }
}
