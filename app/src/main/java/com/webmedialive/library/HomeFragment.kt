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
import com.google.android.material.dialog.MaterialAlertDialogBuilder
import com.webmedialive.library.databinding.FragmentHomeBinding
import com.webmedialive.library.databinding.ItemIpBinding
import kotlinx.coroutines.launch

class HomeFragment : Fragment() {

    private var _b: FragmentHomeBinding? = null
    private val b get() = _b!!
    private lateinit var prefs: Prefs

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
    }

    override fun onResume() {
        super.onResume()
        render(ServerRuntime.status.value ?: ServerRuntime.Status.STOPPED)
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

    override fun onDestroyView() {
        super.onDestroyView()
        _b = null
    }
}
