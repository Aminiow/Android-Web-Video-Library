package com.webmedialive.library

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.appcompat.app.AppCompatDelegate
import androidx.core.content.ContextCompat
import androidx.core.os.LocaleListCompat
import androidx.fragment.app.Fragment
import com.webmedialive.library.databinding.ActivityMainBinding

/**
 * Single-activity host with a bottom navigation bar and four fragments:
 * Home/Server, Library, Upload, Settings. Theme + language are applied process-wide
 * through AppCompatDelegate so switching them never stops the running server.
 */
class MainActivity : AppCompatActivity() {

    private lateinit var b: ActivityMainBinding
    private lateinit var prefs: Prefs

    private val reqNotif =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        prefs = Prefs(this)
        applyTheme(prefs.themeMode)
        applyLocale(prefs.languageTag)
        super.onCreate(savedInstanceState)

        b = ActivityMainBinding.inflate(layoutInflater)
        setContentView(b.root)

        askPermissions()

        b.bottomNav.setOnItemSelectedListener { item ->
            val tag = when (item.itemId) {
                R.id.nav_home -> TAG_HOME
                R.id.nav_library -> TAG_LIBRARY
                R.id.nav_upload -> TAG_UPLOAD
                else -> TAG_SETTINGS
            }
            showFragment(tag)
            true
        }

        val startTag = savedInstanceState?.getString(KEY_TAB) ?: TAG_HOME
        b.bottomNav.selectedItemId = when (startTag) {
            TAG_LIBRARY -> R.id.nav_library
            TAG_UPLOAD -> R.id.nav_upload
            TAG_SETTINGS -> R.id.nav_settings
            else -> R.id.nav_home
        }
    }

    private fun showFragment(tag: String) {
        val fm = supportFragmentManager
        val tx = fm.beginTransaction()
        for (f in fm.fragments) {
            if (f.isAdded) tx.hide(f)
        }
        val existing = fm.findFragmentByTag(tag)
        if (existing == null) {
            tx.add(R.id.fragmentContainer, newFragment(tag), tag)
        } else {
            tx.show(existing)
        }
        tx.commit()
    }

    private fun newFragment(tag: String): Fragment = when (tag) {
        TAG_LIBRARY -> LibraryFragment()
        TAG_UPLOAD -> UploadFragment()
        TAG_SETTINGS -> SettingsFragment()
        else -> HomeFragment()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        outState.putString(KEY_TAB, tabFromId(b.bottomNav.selectedItemId))
    }

    private fun tabFromId(id: Int): String = when (id) {
        R.id.nav_library -> TAG_LIBRARY
        R.id.nav_upload -> TAG_UPLOAD
        R.id.nav_settings -> TAG_SETTINGS
        else -> TAG_HOME
    }
    /** Show/hide a "restart required" badge on the Home tab. */
    fun setPendingBadge(show: Boolean) {
        val badge = if (show) b.bottomNav.getOrCreateBadge(R.id.nav_home)
        else b.bottomNav.getBadge(R.id.nav_home) ?: return
        badge.isVisible = show
        if (show) badge.text = "!"
    }

    /** Switch the bottom navigation to the Home/Server tab. */
    fun goHome() {
        b.bottomNav.selectedItemId = R.id.nav_home
    }

    private fun askPermissions() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED
        ) {
            reqNotif.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
    }

    companion object {
        private const val TAG_HOME = "home"
        private const val TAG_LIBRARY = "library"
        private const val TAG_UPLOAD = "upload"
        private const val TAG_SETTINGS = "settings"
        private const val KEY_TAB = "active_tab"

        fun applyTheme(mode: Int) {
            val night = when (mode) {
                Prefs.THEME_DARK -> AppCompatDelegate.MODE_NIGHT_YES
                Prefs.THEME_SYSTEM -> AppCompatDelegate.MODE_NIGHT_FOLLOW_SYSTEM
                else -> AppCompatDelegate.MODE_NIGHT_NO
            }
            AppCompatDelegate.setDefaultNightMode(night)
        }

        fun applyLocale(tag: String) {
            AppCompatDelegate.setApplicationLocales(LocaleListCompat.forLanguageTags(tag))
        }
    }
}
