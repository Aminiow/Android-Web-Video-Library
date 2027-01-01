package com.webmedialive.library

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.DocumentsContract
import android.provider.Settings
import android.text.Editable
import android.text.TextWatcher
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.widget.doAfterTextChanged
import androidx.fragment.app.Fragment
import com.google.android.material.snackbar.Snackbar
import com.webmedialive.library.databinding.FragmentSettingsBinding

class SettingsFragment : Fragment() {

    private var _b: FragmentSettingsBinding? = null
    private val b get() = _b!!
    private lateinit var prefs: Prefs

    // Suppress listeners while programmatically populating controls.
    private var loaded = false
    private var restartBar: Snackbar? = null

    private val pickTree =
        registerForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
            uri ?: return@registerForActivityResult
            try {
                requireContext().contentResolver.takePersistableUriPermission(
                    uri, Intent.FLAG_GRANT_READ_URI_PERMISSION
                )
            } catch (_: SecurityException) {
            }
            val path = treeToPath(uri)
            if (path != null) b.etPath.setText(path)
            else Toast.makeText(requireContext(), R.string.err_tree_path, Toast.LENGTH_LONG).show()
        }

    override fun onCreateView(
        inflater: LayoutInflater, container: ViewGroup?, savedInstanceState: Bundle?
    ): View {
        _b = FragmentSettingsBinding.inflate(inflater, container, false)
        return b.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        prefs = Prefs(requireContext())
        populate()
        wire()
        loaded = true
    }

    private fun populate() {
        checkedTheme(prefs.themeMode)
        if (prefs.languageTag == "fa") b.tgLang.check(b.btnLangFa.id) else b.tgLang.check(b.btnLangEn.id)
        if (prefs.uiMode == Prefs.UI_MODERN) b.tgUi.check(b.btnUiModern.id) else b.tgUi.check(b.btnUiLegacy.id)
        b.etPort.setText(prefs.port.toString())
        b.etPath.setText(prefs.videoPath)
        when (prefs.bindMode) {
            Prefs.MODE_LOCAL -> b.tgMode.check(b.btnLocal.id)
            Prefs.MODE_INTERNET -> b.tgMode.check(b.btnInternet.id)
            else -> b.tgMode.check(b.btnLan.id)
        }
        b.swPowerSaver.isChecked = prefs.powerSaver
        b.swTextBox.isChecked = prefs.globalTextBoxEnabled
        b.etAdminUser.setText(prefs.adminUser)
        b.etAdminPass.setText(prefs.adminPass)
        b.tvVersion.text = getString(R.string.about_version, versionName())
    }

    private fun checkedTheme(mode: Int) {
        when (mode) {
            Prefs.THEME_DARK -> b.tgTheme.check(b.btnThemeDark.id)
            Prefs.THEME_SYSTEM -> b.tgTheme.check(b.btnThemeSystem.id)
            else -> b.tgTheme.check(b.btnThemeLight.id)
        }
    }

    private fun wire() {
        b.tgTheme.addOnButtonCheckedListener { _, checkedId, isChecked ->
            if (!loaded || !isChecked) return@addOnButtonCheckedListener
            val mode = when (checkedId) {
                b.btnThemeDark.id -> Prefs.THEME_DARK
                b.btnThemeSystem.id -> Prefs.THEME_SYSTEM
                else -> Prefs.THEME_LIGHT
            }
            if (mode != prefs.themeMode) {
                prefs.themeMode = mode
                MainActivity.applyTheme(mode)
            }
        }
        b.tgLang.addOnButtonCheckedListener { _, checkedId, isChecked ->
            if (!loaded || !isChecked) return@addOnButtonCheckedListener
            val tag = if (checkedId == b.btnLangFa.id) "fa" else "en"
            if (tag != prefs.languageTag) {
                prefs.languageTag = tag
                MainActivity.applyLocale(tag)
            }
        }
        b.tgUi.addOnButtonCheckedListener { _, checkedId, isChecked ->
            if (!loaded || !isChecked) return@addOnButtonCheckedListener
            prefs.uiMode = if (checkedId == b.btnUiModern.id) Prefs.UI_MODERN else Prefs.UI_LEGACY
        }
        b.tgMode.addOnButtonCheckedListener { _, _, isChecked ->
            if (!loaded || !isChecked) return@addOnButtonCheckedListener
            prefs.bindMode = when (b.tgMode.checkedButtonId) {
                b.btnLocal.id -> Prefs.MODE_LOCAL
                b.btnInternet.id -> Prefs.MODE_INTERNET
                else -> Prefs.MODE_LAN
            }
            maybePending()
        }
        b.etPort.doAfterTextChanged {
            if (!loaded) return@doAfterTextChanged
            val v = it?.toString()?.toIntOrNull()
            if (v != null && v in 1..65535) {
                prefs.port = v
                b.tilPort.error =
                    if (!NetworkUtils.isPortFree(v)) getString(R.string.port_in_use, v) else null
                maybePending()
            }
        }
        b.btnRandomPort.setOnClickListener { pickRandomPort() }
        b.etPath.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, a: Int, c: Int, d: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, c: Int, d: Int) {}
            override fun afterTextChanged(s: Editable?) {
                if (!loaded) return
                prefs.videoPath = s?.toString()?.trim().orEmpty()
                maybePending()
            }
        })
        b.btnBrowse.setOnClickListener { pickTree.launch(null) }

        b.swPowerSaver.setOnCheckedChangeListener { _, checked ->
            if (loaded) prefs.powerSaver = checked
        }
        b.swTextBox.setOnCheckedChangeListener { _, checked ->
            if (loaded) prefs.globalTextBoxEnabled = checked
        }
        b.etAdminUser.doAfterTextChanged {
            if (loaded) prefs.adminUser = it?.toString()?.trim()?.ifEmpty { "admin" } ?: "admin"
        }
        b.etAdminPass.doAfterTextChanged {
            if (loaded) prefs.adminPass = it?.toString().orEmpty()
        }

        b.btnBattery.setOnClickListener { requestBatteryExemption() }
        b.btnClearCache.setOnClickListener { clearCache() }
        b.btnOpenLogs.setOnClickListener {
            startActivity(Intent(requireContext(), LogsActivity::class.java))
        }
    }

    private fun pickRandomPort() {
        val port = NetworkUtils.findRandomAvailablePort()
        if (port != null) {
            b.etPort.setText(port.toString())
            Toast.makeText(requireContext(), getString(R.string.port_random_toast, port), Toast.LENGTH_SHORT).show()
        } else {
            Toast.makeText(requireContext(), R.string.port_none_free, Toast.LENGTH_SHORT).show()
        }
    }

    private fun maybePending() {
        if (ServerRuntime.isRunning() && prefs.hasPendingChanges()) showRestartBar()
    }

    private fun showRestartBar() {
        val root = _b?.root ?: return
        restartBar?.dismiss()
        val sb = Snackbar.make(root, R.string.restart_required, Snackbar.LENGTH_LONG)
            .setAction(R.string.restart_now) {
                ServerService.stop(requireContext())
                ServerService.start(requireContext())
            }
        restartBar = sb
        sb.show()
    }

    private fun requestBatteryExemption() {
        val pm = requireContext().getSystemService(Context.POWER_SERVICE) as PowerManager
        if (pm.isIgnoringBatteryOptimizations(requireContext().packageName)) {
            Toast.makeText(requireContext(), R.string.battery_ok, Toast.LENGTH_SHORT).show()
            return
        }
        try {
            startActivity(
                Intent(
                    Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
                    Uri.parse("package:${requireContext().packageName}")
                )
            )
        } catch (_: ActivityNotFoundException) {
            try {
                startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
            } catch (_: Exception) {
                Toast.makeText(requireContext(), R.string.battery_unavailable, Toast.LENGTH_SHORT).show()
            }
        } catch (_: SecurityException) {
            try {
                startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
            } catch (_: Exception) {
                Toast.makeText(requireContext(), R.string.battery_unavailable, Toast.LENGTH_SHORT).show()
            }
        }
    }

    private fun clearCache() {
        val ctx = requireContext()
        try {
            ctx.cacheDir?.deleteRecursively()
            ctx.codeCacheDir?.deleteRecursively()
        } catch (_: Exception) {
        }
        Toast.makeText(ctx, R.string.cache_cleared, Toast.LENGTH_SHORT).show()
    }

    private fun versionName(): String = try {
        val pi = requireContext().packageManager.getPackageInfo(requireContext().packageName, 0)
        pi.versionName ?: "4.0"
    } catch (_: Exception) {
        "4.0"
    }

    /** Best-effort tree URI -> absolute path for the common /storage/emulated/0 case. */
    private fun treeToPath(uri: Uri): String? = try {
        val doc = DocumentsContract.getTreeDocumentId(uri)
        if (doc.startsWith("primary:"))
            "/storage/emulated/0/" + doc.removePrefix("primary:").replace(":", "/")
        else null
    } catch (_: Exception) {
        null
    }

    override fun onDestroyView() {
        super.onDestroyView()
        _b = null
    }
}
