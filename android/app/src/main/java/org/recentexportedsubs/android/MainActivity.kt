package org.recentexportedsubs.android

import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.res.Configuration
import android.graphics.Color
import android.os.Bundle
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.ImageButton
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.io.IOException
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private val worker = Executors.newSingleThreadExecutor()
    private val preferences by lazy {
        getSharedPreferences("recent-exported-subs", Context.MODE_PRIVATE)
    }

    private lateinit var channelInput: EditText
    private lateinit var serverUrlInput: EditText
    private lateinit var serverTokenInput: EditText
    private lateinit var allowCleartext: CheckBox
    private lateinit var statusText: TextView
    private lateinit var catalogStatus: TextView
    private lateinit var catalogRows: LinearLayout
    private lateinit var resultRows: LinearLayout
    private lateinit var copyConfigsButton: Button
    private lateinit var phoneScanButton: Button
    private lateinit var serverScanButton: Button
    private var lastConfigs: List<String> = emptyList()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val dark = preferences.getBoolean("dark", systemPrefersDark())
        setTheme(if (dark) R.style.AppTheme_Dark else R.style.AppTheme)
        window.statusBarColor = if (dark) color("#19211C") else color("#F5F4ED")
        window.navigationBarColor = window.statusBarColor
        if (!dark) {
            window.decorView.systemUiVisibility =
                View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
        } else {
            window.decorView.systemUiVisibility = 0
        }
        setContentView(buildScreen(dark))
    }

    override fun onDestroy() {
        worker.shutdownNow()
        super.onDestroy()
    }

    private fun buildScreen(dark: Boolean): View {
        val page = color(if (dark) "#19211C" else "#F5F4ED")
        val surface = color(if (dark) "#232E27" else "#FFFEFA")
        val ink = color(if (dark) "#EFF3EB" else "#202A26")
        val muted = color(if (dark) "#C0CDC1" else "#4A5750")
        val accent = color(if (dark) "#8FC5A3" else "#28624D")

        val scroll = ScrollView(this).apply {
            setBackgroundColor(page)
            isFillViewport = true
            isVerticalScrollBarEnabled = false
            isHorizontalScrollBarEnabled = false
            clipToPadding = false
            setPadding(dp(20), dp(12), dp(20), dp(28))
        }
        val content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT,
            )
        }
        scroll.addView(content)

        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }
        header.addView(text("Recent Exported Subs", 18f, ink, bold = true), LinearLayout.LayoutParams(0, dp(52), 1f))
        val themeButton = ImageButton(this).apply {
            setImageResource(if (dark) R.drawable.ic_sun else R.drawable.ic_moon)
            contentDescription = if (dark) "Switch to light theme" else "Switch to dark theme"
            setBackgroundColor(surface)
            imageTintList = android.content.res.ColorStateList.valueOf(accent)
            minimumWidth = dp(48)
            minimumHeight = dp(48)
            setOnClickListener {
                preferences.edit().putBoolean("dark", !dark).apply()
                recreate()
            }
        }
        header.addView(themeButton)
        content.addView(header)

        content.addView(text("Scan public channels.", 30f, ink, bold = true).apply {
            setPadding(0, dp(20), 0, dp(6))
        })
        content.addView(text(
            "Read recent Telegram previews, find visible configuration links, or copy a public subscription file.",
            16f,
            muted,
        ))

        section(content, "Public subscriptions", ink, accent)
        content.addView(text(
            "These files are published by this project and are public. Copy a file URL into a compatible client.",
            14f,
            muted,
        ))
        val catalogButton = button("Load public subscriptions", accent).apply {
            setOnClickListener { loadCatalog(accent, ink, muted) }
        }
        content.addView(catalogButton, fullWidth())
        catalogStatus = text(
            "Load the catalog to see the current public files.",
            14f,
            muted,
        ).apply { setPadding(0, dp(8), 0, 0) }
        content.addView(catalogStatus)
        catalogRows = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        content.addView(catalogRows, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT,
        ).apply { bottomMargin = dp(16) })

        section(content, "Scan your channels", ink, accent)
        content.addView(label("Public Telegram channels", ink))
        channelInput = EditText(this).apply {
            setText(preferences.getString("channels", ""))
            hint = "@channelname\nhttps://t.me/anotherchannel"
            minLines = 4
            maxLines = 8
            gravity = Gravity.TOP or Gravity.START
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or
                InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            setTextColor(ink)
            setHintTextColor(muted)
            textSize = 16f
            setPadding(dp(12), dp(10), dp(12), dp(10))
            backgroundTintList = android.content.res.ColorStateList.valueOf(accent)
        }
        content.addView(channelInput, fullWidth().apply { topMargin = dp(4) })
        content.addView(text(
            "Use one public username or t.me link per line. Private invites and post links are rejected.",
            13f,
            muted,
        ).apply { setPadding(0, dp(6), 0, dp(4)) })

        phoneScanButton = button("Scan on this phone", accent).apply {
            setOnClickListener { scanOnPhone() }
        }
        content.addView(phoneScanButton, fullWidth())
        copyConfigsButton = button("Copy config links", accent).apply {
            isEnabled = false
            setOnClickListener {
                copyText("Public channel configs", lastConfigs.joinToString("\n"))
                showToast("Copied ${lastConfigs.size} config link${if (lastConfigs.size == 1) "" else "s"}.")
            }
        }
        content.addView(copyConfigsButton, fullWidth().apply { topMargin = dp(8) })
        statusText = text(
            "Your scan results will appear here.",
            14f,
            muted,
        ).apply {
            setPadding(0, dp(8), 0, dp(0))
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        content.addView(statusText)
        resultRows = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }
        content.addView(resultRows, LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.WRAP_CONTENT,
        ).apply { bottomMargin = dp(16) })

        section(content, "Use your Linux scanner", ink, accent)
        content.addView(text(
            "Optional. Set up the LAN API on your own computer, then enter its address and token. HTTPS is preferred. HTTP is allowed only for a private IPv4 address after you confirm that the Wi-Fi network is trusted.",
            14f,
            muted,
        ))
        serverUrlInput = EditText(this).apply {
            setText(preferences.getString("server-url", ""))
            hint = "https://scanner.example or http://192.168.1.10:8765"
            setSingleLine(true)
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            setTextColor(ink)
            setHintTextColor(muted)
            setPadding(dp(12), dp(10), dp(12), dp(10))
            backgroundTintList = android.content.res.ColorStateList.valueOf(accent)
        }
        content.addView(serverUrlInput, fullWidth().apply { topMargin = dp(8) })
        serverTokenInput = EditText(this).apply {
            hint = "LAN API token"
            setSingleLine(true)
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD
            setTextColor(ink)
            setHintTextColor(muted)
            setPadding(dp(12), dp(10), dp(12), dp(10))
            backgroundTintList = android.content.res.ColorStateList.valueOf(accent)
        }
        content.addView(serverTokenInput, fullWidth().apply { topMargin = dp(8) })
        allowCleartext = CheckBox(this).apply {
            text = "I trust this LAN for HTTP. Other devices on it may observe the connection."
            setTextColor(ink)
            textSize = 14f
        }
        content.addView(allowCleartext, fullWidth())
        serverScanButton = button("Scan with my Linux service", accent).apply {
            setOnClickListener { scanWithServer() }
        }
        content.addView(serverScanButton, fullWidth())

        section(content, "Limits and privacy", ink, accent)
        content.addView(text(
            "The phone contacts Telegram's public preview or the server you configure. This app does not join channels, test proxy nodes, or certify configurations as safe. Copying a config list is not the same as hosting a subscription URL. Imported proxy entries can contain credentials and connect through third-party servers.",
            14f,
            muted,
        ))
        return scroll
    }

    private fun loadCatalog(accent: Int, ink: Int, muted: Int) {
        catalogStatus.text = "Loading public files..."
        worker.execute {
            try {
                val groups = SubscriptionCatalog().load()
                runOnUiThread {
                    catalogRows.removeAllViews()
                    groups.forEach { group ->
                        val row = LinearLayout(this).apply {
                            orientation = LinearLayout.HORIZONTAL
                            gravity = Gravity.CENTER_VERTICAL
                            setPadding(0, dp(6), 0, dp(6))
                        }
                        row.addView(
                            text("${group.name} · ${group.count} entries", 15f, ink),
                            LinearLayout.LayoutParams(0, dp(48), 1f),
                        )
                        row.addView(button("Copy URL", accent).apply {
                            setOnClickListener {
                                copyText("${group.name} subscription URL", group.url)
                                showToast("Copied ${group.name} URL.")
                            }
                        })
                        catalogRows.addView(row)
                    }
                    catalogStatus.text = if (groups.isEmpty()) {
                        "No subscription files are published."
                    } else {
                        "Loaded ${groups.size} public subscription files."
                    }
                }
            } catch (exception: IOException) {
                runOnUiThread { reportCatalogFailure(exception) }
            } catch (exception: IllegalArgumentException) {
                runOnUiThread { reportCatalogFailure(exception) }
            } catch (exception: IllegalStateException) {
                runOnUiThread { reportCatalogFailure(exception) }
            } catch (exception: SecurityException) {
                runOnUiThread { reportCatalogFailure(exception) }
            }
        }
    }

    private fun scanOnPhone() {
        val channels = readChannels() ?: return
        setBusy(true)
        lastConfigs = emptyList()
        copyConfigsButton.isEnabled = false
        statusText.text = "Reading Telegram public previews..."
        resultRows.removeAllViews()
        worker.execute {
            try {
                val results = ChannelScanner().scan(channels)
                runOnUiThread { showResults(results) }
            } catch (exception: IllegalStateException) {
                runOnUiThread { reportFailure(exception) }
            } finally {
                runOnUiThread { setBusy(false) }
            }
        }
    }

    private fun scanWithServer() {
        val channels = readChannels() ?: return
        if (channels.size > 10) {
            statusText.text = "The Linux service accepts up to 10 channels per scan."
            return
        }
        val endpoint = serverUrlInput.text.toString().trim()
        val token = serverTokenInput.text.toString()
        if (endpoint.isBlank()) {
            statusText.text = "Enter your Linux scanner address."
            serverUrlInput.requestFocus()
            return
        }
        if (!token.matches(Regex("[\\x21-\\x7E]{32,512}"))) {
            statusText.text = "Enter the scanner's 32 to 512 character printable ASCII token."
            serverTokenInput.requestFocus()
            return
        }
        val allowCleartextForRequest = allowCleartext.isChecked
        preferences.edit().putString("server-url", endpoint).apply()
        setBusy(true)
        lastConfigs = emptyList()
        copyConfigsButton.isEnabled = false
        statusText.text = "Contacting your Linux scanner..."
        resultRows.removeAllViews()
        worker.execute {
            try {
                val results = LanScanner().scan(
                    endpoint = endpoint,
                    token = token,
                    channels = channels,
                    allowCleartextLan = allowCleartextForRequest,
                )
                runOnUiThread { showResults(results) }
            } catch (exception: IOException) {
                runOnUiThread { reportFailure(exception) }
            } catch (exception: IllegalArgumentException) {
                runOnUiThread { reportFailure(exception) }
            } catch (exception: IllegalStateException) {
                runOnUiThread { reportFailure(exception) }
            } catch (exception: SecurityException) {
                runOnUiThread { reportFailure(exception) }
            } finally {
                runOnUiThread { setBusy(false) }
            }
        }
    }

    private fun reportFailure(exception: Exception) {
        lastConfigs = emptyList()
        copyConfigsButton.isEnabled = false
        statusText.text = exception.message ?: "The request could not be completed."
    }

    private fun reportCatalogFailure(exception: Exception) {
        catalogStatus.text = "Could not load catalog: ${exception.message ?: "Network request failed."}"
    }

    private fun readChannels(): List<String>? {
        return try {
            val channels = normalizeChannels(channelInput.text.toString())
            preferences.edit().putString("channels", channels.joinToString("\n") { "@$it" }).apply()
            channels
        } catch (exception: IllegalArgumentException) {
            statusText.text = exception.message ?: "Check the channel names."
            channelInput.requestFocus()
            null
        }
    }

    private fun showResults(results: List<ChannelScanResult>) {
        resultRows.removeAllViews()
        lastConfigs = results.flatMap(ChannelScanResult::configs).distinct()
        copyConfigsButton.isEnabled = lastConfigs.isNotEmpty()
        val count = lastConfigs.size
        statusText.text = "${results.size} channel${if (results.size == 1) "" else "s"} checked. " +
            "$count configuration link${if (count == 1) "" else "s"} found."
        results.forEach { result ->
            val title = result.title?.takeIf(String::isNotBlank)?.let { "\n$it" }.orEmpty()
            val detail = result.detail?.let { "\n$it" }.orEmpty()
            resultRows.addView(
                text("@${result.channel}: ${result.status}$title$detail", 14f, currentTextColor())
                    .apply { setPadding(0, dp(8), 0, dp(4)) },
            )
        }
    }

    private fun setBusy(busy: Boolean) {
        phoneScanButton.isEnabled = !busy
        serverScanButton.isEnabled = !busy
        channelInput.isEnabled = !busy
        copyConfigsButton.isEnabled = !busy && lastConfigs.isNotEmpty()
    }

    private fun section(parent: LinearLayout, title: String, ink: Int, accent: Int) {
        parent.addView(text(title, 21f, ink, bold = true).apply {
            setPadding(0, dp(28), 0, dp(8))
        })
        val rule = View(this).apply { setBackgroundColor(accent) }
        parent.addView(rule, LinearLayout.LayoutParams(dp(42), dp(2)).apply {
            bottomMargin = dp(10)
        })
    }

    private fun label(value: String, ink: Int): TextView =
        text(value, 15f, ink, bold = true).apply { setPadding(0, dp(10), 0, dp(2)) }

    private fun text(value: String, size: Float, color: Int, bold: Boolean = false): TextView =
        TextView(this).apply {
            text = value
            textSize = size
            setTextColor(color)
            if (bold) setTypeface(typeface, android.graphics.Typeface.BOLD)
            setLineSpacing(dp(2).toFloat(), 1f)
        }

    private fun button(value: String, accent: Int): Button =
        Button(this).apply {
            text = value
            isAllCaps = false
            textSize = 15f
            setTextColor(if (accent == color("#8FC5A3")) color("#15241B") else color("#FFFEFA"))
            backgroundTintList = android.content.res.ColorStateList.valueOf(accent)
            minHeight = dp(48)
            setPadding(dp(12), dp(4), dp(12), dp(4))
        }

    private fun fullWidth(): LinearLayout.LayoutParams =
        LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)

    private fun copyText(label: String, value: String) {
        val clipboard = getSystemService(CLIPBOARD_SERVICE) as ClipboardManager
        clipboard.setPrimaryClip(ClipData.newPlainText(label, value))
    }

    private fun showToast(message: String) {
        Toast.makeText(this, message, Toast.LENGTH_SHORT).show()
    }

    private fun systemPrefersDark(): Boolean =
        (resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) ==
            Configuration.UI_MODE_NIGHT_YES

    private fun currentTextColor(): Int =
        if (preferences.getBoolean("dark", systemPrefersDark())) color("#EFF3EB") else color("#202A26")

    private fun color(hex: String): Int = Color.parseColor(hex)
    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()
}
