package com.webmedialive.library

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.Toast
import androidx.core.content.ContextCompat
import androidx.fragment.app.Fragment
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.webmedialive.library.databinding.FragmentHomeBinding
import com.webmedialive.library.databinding.ItemIpBinding
import com.webmedialive.library.databinding.ItemPendingAdminBinding
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class HomeFragment : Fragment() {

    private var _b: FragmentHomeBinding? = null
    private val b get() = _b!!
    private lateinit var prefs: Prefs

    private data class PendingAdmin(
        val username: String,
        val role: String,
        val byIp: String,
        val secondsLeft: Int
    )

    private class RowState(
        val username: String,
        var role: String,
        var byIp: String,
        var remainingSeconds: Int,
        val binding: ItemPendingAdminBinding,
        var expiredAtMs: Long = 0L
    )

    private val rows = LinkedHashMap<String, RowState>()
    private val notifiedUsers = mutableSetOf<String>()
    private var tickerJob: Job? = null

    override fun onCreateView(
        inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?
    ): View {
        _b = FragmentHomeBinding.inflate(inflater, container, false)
        return b.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        prefs = Prefs(requireContext())

        b.btnStart.setOnClickListener { startServer() }
        b.btnStop.setOnClickListener {
            ServerService.stop(requireContext())
            render(ServerRuntime.Status.STOPPED)
        }
        b.btnRestartNow.setOnClickListener { restartNow() }
        b.btnRestartLater.setOnClickListener {
            b.cardPending.visibility = View.GONE
            (activity as? MainActivity)?.setPendingBadge(false)
        }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                ServerRuntime.status.observe(viewLifecycleOwner) { render(it) }
            }
        }

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                while (isActive) {
                    if (ServerRuntime.status.value == ServerRuntime.Status.RUNNING) {
                        val list = withContext(Dispatchers.IO) { fetchPendingAdmins() }
                        if (list != null) reconcilePending(list)
                    } else {
                        _b?.cardPendingAdmins?.visibility = View.GONE
                        rows.clear()
                    }
                    delay(3000)
                }
            }
        }

        startTicker()
    }

    override fun onResume() {
        super.onResume()
        render(ServerRuntime.status.value ?: ServerRuntime.Status.STOPPED)
        startTicker()
    }

    override fun onPause() {
        super.onPause()
        stopTicker()
    }

    private fun startTicker() {
        if (tickerJob != null) return
        tickerJob = viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                while (isActive) {
                    tickCountdown()
                    delay(1000)
                }
            }
        }
    }

    private fun stopTicker() {
        tickerJob?.cancel()
        tickerJob = null
    }

    private fun tickCountdown() {
        val binding = _b ?: return
        if (rows.isEmpty()) return
        val now = System.currentTimeMillis()
        val toRemove = mutableListOf<String>()

        for ((username, row) in rows) {
            if (row.remainingSeconds > 0) {
                row.remainingSeconds--
            }
            if (row.remainingSeconds <= 0 && row.expiredAtMs == 0L) {
                row.expiredAtMs = now
                row.binding.tvPaMeta.text = getString(R.string.pa_expired)
                row.binding.btnPaApprove.isEnabled = false
                row.binding.btnPaDeny.isEnabled = false
            }
            if (row.expiredAtMs > 0L) {
                if (now - row.expiredAtMs >= 5000L) {
                    toRemove.add(username)
                }
            } else {
                val sb = StringBuilder()
                sb.append(getString(R.string.pa_role, row.role))
                sb.append("  ·  ")
                sb.append(getString(R.string.pa_expires, row.remainingSeconds))
                if (row.byIp.isNotEmpty()) {
                    sb.append("\n")
                    sb.append(getString(R.string.pa_from, row.byIp))
                }
                row.binding.tvPaMeta.text = sb.toString()
            }
        }

        for (username in toRemove) {
            val row = rows.remove(username) ?: continue
            binding.llPendingAdmins.removeView(row.binding.root)
            notifiedUsers.remove(username)
        }

        if (rows.isEmpty()) {
            binding.cardPendingAdmins.visibility = View.GONE
        }
    }

    private fun reconcilePending(serverList: List<PendingAdmin>) {
        val binding = _b ?: return
        val serverMap = serverList.associateBy { it.username }

        // Rows no longer reported by the server that we did NOT just approve/deny
        // (those are removed synchronously by removeRowLocally) are treated as
        // EXPIRED: enter the 5s "expired" grace; the per-second ticker removes them.
        for (u in rows.keys.toList()) {
            if (u !in serverMap) {
                val row = rows[u] ?: continue
                if (row.expiredAtMs == 0L) {
                    row.expiredAtMs = System.currentTimeMillis()
                    row.binding.tvPaMeta.text = getString(R.string.pa_expired)
                    row.binding.btnPaApprove.isEnabled = false
                    row.binding.btnPaDeny.isEnabled = false
                }
            }
        }

        for (pa in serverList) {
            if (pa.username !in notifiedUsers) {
                notifiedUsers.add(pa.username)
                PendingNotify.notifyNew(requireContext().applicationContext, pa.username)
            }

            val existing = rows[pa.username]
            if (existing != null) {
                if (existing.expiredAtMs == 0L) {
                    existing.remainingSeconds = pa.secondsLeft
                    existing.role = pa.role
                    existing.byIp = pa.byIp
                }
            } else {
                if (pa.secondsLeft <= 0) continue
                val rowBinding = ItemPendingAdminBinding.inflate(
                    layoutInflater, binding.llPendingAdmins, false
                )
                rowBinding.tvPaUser.text = pa.username
                val sb = StringBuilder()
                sb.append(getString(R.string.pa_role, pa.role))
                sb.append("  ·  ")
                sb.append(getString(R.string.pa_expires, pa.secondsLeft))
                if (pa.byIp.isNotEmpty()) {
                    sb.append("\n")
                    sb.append(getString(R.string.pa_from, pa.byIp))
                }
                rowBinding.tvPaMeta.text = sb.toString()
                rowBinding.btnPaApprove.setOnClickListener { approveAdmin(pa.username) }
                rowBinding.btnPaDeny.setOnClickListener { denyAdmin(pa.username) }
                binding.llPendingAdmins.addView(rowBinding.root)
                rows[pa.username] = RowState(
                    username = pa.username,
                    role = pa.role,
                    byIp = pa.byIp,
                    remainingSeconds = pa.secondsLeft,
                    binding = rowBinding
                )
            }
        }

        if (rows.isEmpty()) {
            binding.cardPendingAdmins.visibility = View.GONE
        } else {
            binding.cardPendingAdmins.visibility = View.VISIBLE
        }
    }

    private fun startServer() {
        if (prefs.videoPath.isEmpty()) {
            toast(R.string.err_no_folder); return
        }
        if (prefs.adminPass.length < 6) {
            toast(R.string.err_weak_password); return
        }
        if (!NetworkUtils.isPortFree(prefs.port)) {
            showPortBusyDialog(); return
        }
        ServerService.start(requireContext())
        render(ServerRuntime.Status.STARTING)
    }

    private fun restartNow() {
        ServerService.stop(requireContext())
        if (prefs.videoPath.isEmpty()) { toast(R.string.err_no_folder); return }
        if (prefs.adminPass.length < 6) { toast(R.string.err_weak_password); return }
        if (!NetworkUtils.isPortFree(prefs.port)) { showPortBusyDialog(); return }
        ServerService.start(requireContext())
        render(ServerRuntime.Status.STARTING)
    }

    private fun showPortBusyDialog() {
        MaterialAlertDialogBuilder(requireContext())
            .setTitle(R.string.port_busy_title)
            .setMessage(getString(R.string.port_busy_msg, prefs.port))
            .setPositiveButton(R.string.port_use_random) { _, _ ->
                val p = NetworkUtils.findRandomAvailablePort()
                if (p != null) {
                    prefs.port = p
                    ServerService.start(requireContext())
                    render(ServerRuntime.Status.STARTING)
                } else {
                    toast(R.string.port_none_free)
                }
            }
            .setNegativeButton(R.string.cancel) { d, _ -> d.dismiss() }
            .show()
    }

    private fun render(status: ServerRuntime.Status) {
        val ctx = context ?: return
        val running = status == ServerRuntime.Status.RUNNING

        b.tvStatusPill.text = when (status) {
            ServerRuntime.Status.STOPPED -> getString(R.string.status_stopped)
            ServerRuntime.Status.STARTING -> getString(R.string.status_starting)
            ServerRuntime.Status.RUNNING -> getString(R.string.status_running)
            ServerRuntime.Status.FAILED -> getString(R.string.status_failed)
        }
        b.tvStatusPill.setTextColor(
            ContextCompat.getColor(ctx, when (status) {
                ServerRuntime.Status.RUNNING -> R.color.status_running
                ServerRuntime.Status.STARTING -> R.color.status_starting
                ServerRuntime.Status.FAILED -> R.color.danger
                else -> R.color.text_dim
            })
        )
        b.tvStatusDesc.text = when (status) {
            ServerRuntime.Status.STOPPED -> getString(R.string.status_stopped_desc)
            ServerRuntime.Status.STARTING -> getString(R.string.status_starting_desc)
            ServerRuntime.Status.RUNNING -> getString(R.string.status_running_desc)
            ServerRuntime.Status.FAILED ->
                getString(R.string.status_failed_desc, ServerRuntime.lastError ?: "")
        }

        b.tvPort.text = if (running)
            getString(R.string.port_listening, prefs.port)
        else
            getString(R.string.port_value, prefs.port)

        b.btnStart.isEnabled = status != ServerRuntime.Status.RUNNING &&
            status != ServerRuntime.Status.STARTING
        b.btnStop.isEnabled = status == ServerRuntime.Status.RUNNING

        val pending = running && prefs.hasPendingChanges()
        b.cardPending.visibility = if (pending) View.VISIBLE else View.GONE
        (activity as? MainActivity)?.setPendingBadge(pending)

        buildIpList(running)
    }

    private fun buildIpList(running: Boolean) {
        b.llIps.removeAllViews()
        val ctx = context ?: return
        val port = prefs.port
        val addrs = NetworkUtils.activeIPv4(ctx)

        if (addrs.isEmpty()) {
            b.tvNoNetwork.visibility = View.VISIBLE
            b.tvNoNetwork.text = getString(R.string.no_network)
            return
        }
        b.tvNoNetwork.visibility = View.GONE

        for (a in addrs) {
            val row = ItemIpBinding.inflate(layoutInflater, b.llIps, false)
            row.tvIp.text = a.ip
            row.tvLabel.text = a.label
            val url = "http://${a.ip}:$port"
            row.btnOpen.setOnClickListener { openUrl(url) }
            row.btnCopy.setOnClickListener { copy(a.ip) }
            row.root.setOnLongClickListener { copy(a.ip); true }
            b.llIps.addView(row.root)
        }
        if (!running) {
            b.tvAccessHint.text = getString(R.string.access_hint_stopped)
        } else {
            b.tvAccessHint.text = getString(R.string.access_hint)
        }
    }

    private fun openUrl(url: String) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (_: Exception) {
            toast(R.string.no_browser)
        }
    }

    private fun copy(text: String) {
        val cm = requireContext().getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        cm.setPrimaryClip(ClipData.newPlainText("address", text))
        toast(R.string.copied)
    }

    private fun toast(resId: Int) {
        Toast.makeText(requireContext(), resId, Toast.LENGTH_SHORT).show()
    }

    private fun toast(text: String) {
        val ctx = context ?: return
        Toast.makeText(ctx, text, Toast.LENGTH_SHORT).show()
    }

    private fun serverModule(): PyObject? =
        try {
            Python.getInstance().getModule("server")
        } catch (_: Throwable) {
            null
        }

    private fun fetchPendingAdmins(): List<PendingAdmin>? {
        val mod = serverModule() ?: return null
        return try {
            val js = mod.callAttr("list_pending_admins_json")?.toString() ?: return null
            val arr = org.json.JSONArray(js)
            val out = ArrayList<PendingAdmin>()
            for (i in 0 until arr.length()) {
                val o = arr.optJSONObject(i) ?: continue
                val username = o.optString("username")
                if (username.isEmpty()) continue
                out.add(
                    PendingAdmin(
                        username = username,
                        role = o.optString("role"),
                        byIp = o.optString("by_ip"),
                        secondsLeft = o.optInt("seconds_left", 0)
                    )
                )
            }
            out
        } catch (_: Throwable) {
            null
        }
    }

    private fun approveAdmin(username: String) {
        viewLifecycleOwner.lifecycleScope.launch {
            val result = withContext(Dispatchers.IO) {
                try {
                    val js = serverModule()?.callAttr("approve_pending_admin_json", username)?.toString()
                        ?: return@withContext false to ""
                    val o = org.json.JSONObject(js)
                    o.optBoolean("ok", false) to o.optString("msg", "")
                } catch (_: Throwable) {
                    false to ""
                }
            }
            val (ok, msg) = result
            toast(msg.ifEmpty { getString(if (ok) R.string.pa_approved else R.string.pa_denied) })
            removeRowLocally(username)
            refreshPendingNow()
        }
    }

    private fun denyAdmin(username: String) {
        viewLifecycleOwner.lifecycleScope.launch {
            withContext(Dispatchers.IO) {
                try {
                    serverModule()?.callAttr("deny_pending_admin", username)
                } catch (_: Throwable) {
                }
            }
            toast(R.string.pa_denied)
            removeRowLocally(username)
            refreshPendingNow()
        }
    }

    private fun removeRowLocally(username: String) {
        val binding = _b ?: return
        val row = rows.remove(username) ?: return
        binding.llPendingAdmins.removeView(row.binding.root)
        notifiedUsers.remove(username)
        if (rows.isEmpty()) {
            binding.cardPendingAdmins.visibility = View.GONE
        }
    }

    private fun refreshPendingNow() {
        viewLifecycleOwner.lifecycleScope.launch {
            val list = withContext(Dispatchers.IO) { fetchPendingAdmins() }
            if (list != null) reconcilePending(list)
        }
    }

    override fun onDestroyView() {
        stopTicker()
        rows.clear()
        notifiedUsers.clear()
        super.onDestroyView()
        _b = null
    }
}
