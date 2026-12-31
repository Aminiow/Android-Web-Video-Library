package com.webmedialive.library

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.DocumentsContract
import android.text.Editable
import android.text.TextWatcher
import android.graphics.Typeface
import android.util.TypedValue
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import com.webmedialive.library.databinding.ActivityMainBinding
import java.net.Inet4Address
import java.net.NetworkInterface

class MainActivity : AppCompatActivity() {

    private lateinit var b: ActivityMainBinding
    private lateinit var prefs: Prefs

    private val pickTree =
        registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
            uri ?: return@registerForActivityResult
            try {
                contentResolver.takePersistableUriPermission(
                    uri, Intent.FLAG_GRANT_READ_URI_PERMISSION
                )
            } catch (_: SecurityException) {
            }
            val path = treeToPath(uri)
            if (path != null) b.etPath.setText(path)
            else Toast.makeText(this, "Using this tree path may need All-files access (see README)", Toast.LENGTH_LONG).show()
        }

    private val reqNotif =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        b = ActivityMainBinding.inflate(layoutInflater)
        setContentView(b.root)
        prefs = Prefs(this)
        loadIntoUi()
        askPermissions()

        b.btnBrowse.setOnClickListener { pickTree.launch(null) }
        b.btnStart.setOnClickListener { saveFromUi(); startServer() }
        b.btnStop.setOnClickListener { ServerService.stop(this); refreshRunning(false) }

        // mDNS URL: live color by switch state, tap to open, long-press to copy.
        b.swMdns.setOnCheckedChangeListener { _, _ -> updateMdnsIndicator() }
        b.tvMdnsName.setOnClickListener {
            if (prefs.mdnsEnabled) {
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(b.tvMdnsName.text.toString())))
                } catch (_: Exception) {
                    Toast.makeText(this, "No browser available", Toast.LENGTH_SHORT).show()
                }
            }
        }
        b.tvMdnsName.setOnLongClickListener {
            val cm = getSystemService(CLIPBOARD_SERVICE) as android.content.ClipboardManager
            cm.setPrimaryClip(android.content.ClipData.newPlainText("mDNS URL", b.tvMdnsName.text.toString()))
            Toast.makeText(this, "Copied", Toast.LENGTH_SHORT).show()
            true
        }
        // Editable local name: typing updates the id (sanitized); "New" regenerates random.
        b.etMdnsId.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, b2: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b2: Int, c: Int) {}
            override fun afterTextChanged(s: Editable?) {
                prefs.mdnsId = s?.toString() ?: ""
                updateMdnsIndicator()
            }
        })
        b.btnRegen.setOnClickListener {
            val id = prefs.regenerateMdnsId()
            b.etMdnsId.setText(id)
            updateMdnsIndicator()
        }
        updateMdnsIndicator()
        refreshRunning(false)
        refreshIpList()
    }

    private fun updateMdnsIndicator() {
        val on = b.swMdns.isChecked
        val port = b.etPort.text?.toString()?.toIntOrNull() ?: prefs.port
        val url = "http://${prefs.mdnsId}.video-library.local:$port"
        b.tvMdnsName.text = (if (on) "●  " else "○  ") + url
        b.tvMdnsName.setTextColor(
            Color.parseColor(if (on) "#00D4A6" else "#FF5C7A")
        )
    }

    private fun askPermissions() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED
        ) {
            reqNotif.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    private fun loadIntoUi() {
        b.etPath.setText(prefs.videoPath)
        b.etPort.setText(prefs.port.toString())
        b.etAdminUser.setText(prefs.adminUser)
        b.etAdminPass.setText(prefs.adminPass)
        b.swMdns.isChecked = prefs.mdnsEnabled
        b.swTextBox.isChecked = prefs.globalTextBoxEnabled
        b.swPowerSaver.isChecked = prefs.powerSaver
        val checked = when (prefs.bindMode) {
            Prefs.MODE_LOCAL -> b.btnLocal.id
            Prefs.MODE_INTERNET -> b.btnInternet.id
            else -> b.btnLan.id
        }
        b.tgMode.check(checked)
        b.etMdnsId.setText(prefs.mdnsId)
        updateMdnsIndicator()
    }

    private fun saveFromUi() {
        prefs.videoPath = b.etPath.text.toString().trim()
        prefs.port = b.etPort.text.toString().toIntOrNull()?.coerceIn(1, 65535) ?: 5000
        prefs.adminUser = b.etAdminUser.text.toString().trim().ifEmpty { "admin" }
        prefs.adminPass = b.etAdminPass.text.toString()
        prefs.mdnsEnabled = b.swMdns.isChecked
        prefs.globalTextBoxEnabled = b.swTextBox.isChecked
        prefs.powerSaver = b.swPowerSaver.isChecked
        prefs.bindMode = when (b.tgMode.checkedButtonId) {
            b.btnLocal.id -> Prefs.MODE_LOCAL
            b.btnInternet.id -> Prefs.MODE_INTERNET
            else -> Prefs.MODE_LAN
        }
    }

    private fun startServer() {
        if (prefs.videoPath.isEmpty()) {
            Toast.makeText(this, "Choose a video folder first", Toast.LENGTH_SHORT).show(); return
        }
        if (prefs.adminPass.length < 6) {
            Toast.makeText(this, "Set an admin password (6+ chars) to secure the server", Toast.LENGTH_LONG).show(); return
        }
        ServerService.start(this)
        refreshRunning(true)
    }

    private fun refreshRunning(running: Boolean) {
        b.btnStart.isEnabled = !running
        b.btnStop.isEnabled = running
        if (running) {
            b.tvStatusPill.text = "●  Running"
            b.tvStatusPill.setTextColor(Color.parseColor("#00D4A6"))
            val sb = StringBuilder()
            if (prefs.bindMode != Prefs.MODE_LOCAL)
                sb.append("LAN\n  http://<phone-ip>:").append(prefs.port).append("\n")
            if (prefs.mdnsEnabled)
                sb.append("mDNS\n  http://").append(prefs.mdnsId).append(".video-library.local:").append(prefs.port).append("\n")
            sb.append("Admin\n  /admin  \u00b7  user = ").append(prefs.adminUser)
            b.tvUrls.text = sb.toString()
            b.cardResult.visibility = android.view.View.VISIBLE
        } else {
            b.tvStatusPill.text = "●  Stopped"
            b.tvStatusPill.setTextColor(Color.parseColor("#9A9AB5"))
            b.cardResult.visibility = android.view.View.GONE
        }
        refreshIpList()
    }

    /** List every IP the device has on each active interface; tap to open, long-press to copy. */
    private fun refreshIpList() {
        b.llIps.removeAllViews()
        val port = b.etPort.text?.toString()?.toIntOrNull() ?: prefs.port
        val rows = ArrayList<Pair<String, String>>()   // ip, label
        try {
            for (ni in NetworkInterface.getNetworkInterfaces()) {
                if (!ni.isUp || ni.isLoopback) continue
                val label = labelFor(ni.name)
                for (ia in ni.inetAddresses) {
                    if (ia is Inet4Address && !ia.isLoopbackAddress) {
                        val ip = ia.hostAddress ?: continue
                        val tag = if (ip.startsWith("169.254.")) "$label (link-local)" else label
                        rows.add(ip to "$tag · ${ni.name}")
                    }
                }
            }
        } catch (_: Exception) {
        }

        if (rows.isEmpty()) {
            val empty = TextView(this)
            empty.text = "No active network IPs detected"
            empty.setTextColor(ContextCompat.getColor(this, R.color.text_dim))
            empty.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f)
            b.llIps.addView(empty)
            return
        }

        val ipColor = ContextCompat.getColor(this, R.color.accent)
        for ((ip, label) in rows) {
            val tv = TextView(this)
            tv.text = "$ip\n$label"
            tv.setTextColor(ipColor)
            tv.setTypeface(Typeface.MONOSPACE)
            tv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13f)
            tv.setBackgroundResource(R.drawable.bg_code)
            val pad = dp(12)
            tv.setPadding(pad, pad, pad, pad)
            val lp = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT
            )
            lp.topMargin = dp(6)
            tv.layoutParams = lp
            tv.isClickable = true
            tv.isFocusable = true
            tv.setOnClickListener {
                try {
                    startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("http://$ip:$port")))
                } catch (_: Exception) {
                    Toast.makeText(this, "No browser available", Toast.LENGTH_SHORT).show()
                }
            }
            tv.setOnLongClickListener {
                val cm = getSystemService(CLIPBOARD_SERVICE) as android.content.ClipboardManager
                cm.setPrimaryClip(android.content.ClipData.newPlainText("IP", ip))
                Toast.makeText(this, "Copied $ip", Toast.LENGTH_SHORT).show()
                true
            }
            b.llIps.addView(tv)
        }
    }

    private fun labelFor(name: String): String = when {
        name.startsWith("wlan") -> "Wi-Fi"
        name.startsWith("rmnet") || name.startsWith("ccmni") || name.startsWith("mobile") || name.startsWith("vcc") -> "Mobile"
        name.startsWith("tun") || name.startsWith("ppp") || name.startsWith("tap") -> "VPN"
        name.startsWith("eth") || name.startsWith("bond") || name.startsWith("dummy") -> "Ethernet"
        name.startsWith("br") || name.startsWith("docker") -> "Bridge"
        else -> name
    }

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density).toInt()

    /** Best-effort tree URI -> absolute path for the common /storage/emulated/0 case. */
    private fun treeToPath(uri: Uri): String? {
        return try {
            val doc = DocumentsContract.getTreeDocumentId(uri)
            when {
                doc.startsWith("primary:") ->
                    "/storage/emulated/0/" + doc.removePrefix("primary:").replace(":", "/")
                else -> null
            }
        } catch (_: Exception) {
            null
        }
    }
}
