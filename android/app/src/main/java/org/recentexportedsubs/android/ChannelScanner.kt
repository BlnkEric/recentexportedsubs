package org.recentexportedsubs.android

import org.json.JSONArray
import org.json.JSONException
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.nio.charset.StandardCharsets
import java.util.concurrent.Callable
import java.util.concurrent.ExecutionException
import java.util.concurrent.Executors

private const val maxPreviewBytes = 4 * 1024 * 1024
private const val maxCatalogBytes = 1024 * 1024
private const val maxServiceResponseBytes = 8 * 1024 * 1024

data class ChannelScanResult(
    val channel: String,
    val status: String,
    val configs: List<String> = emptyList(),
    val detail: String? = null,
    val title: String? = null,
)

data class SubscriptionGroup(
    val name: String,
    val count: Int,
    val url: String,
)

private val configPattern = Regex(
    """(?:vless|vmess|trojan|ss|ssr|hysteria2|hy2|tuic|wireguard|warp|ssh)://[^\s"'<>\\]+""",
    RegexOption.IGNORE_CASE,
)

fun extractConfigUris(html: String): List<String> {
    val text = decodeHtmlEntities(html.replace(Regex("(?is)<(script|style).*?</\\1>"), " ")
        .replace(Regex("(?s)<[^>]+>"), " "))
    return configPattern.findAll(text)
        .map { it.value.trimEnd('.', ',', ';', ')', ']', '"', '\'') }
        .filter(String::isNotEmpty)
        .distinct()
        .toList()
}

private fun decodeHtmlEntities(value: String): String =
    value.replace("&amp;", "&", ignoreCase = true)
        .replace("&quot;", "\"", ignoreCase = true)
        .replace("&#39;", "'", ignoreCase = true)
        .replace("&lt;", "<", ignoreCase = true)
        .replace("&gt;", ">", ignoreCase = true)
        .replace("&nbsp;", " ", ignoreCase = true)

class ChannelScanner {
    fun scan(channel: String): ChannelScanResult {
        val connection = URL("https://t.me/s/$channel").openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = 12_000
            connection.readTimeout = 20_000
            connection.useCaches = false
            connection.instanceFollowRedirects = false
            connection.setRequestProperty("Accept", "text/html")
            connection.setRequestProperty("User-Agent", "RecentExportedSubs-Android/0.1")
            val statusCode = connection.responseCode
            if (statusCode != HttpURLConnection.HTTP_OK) {
                return ChannelScanResult(channel, "HTTP$statusCode")
            }
            val body = connection.inputStream.use { readLimited(it, maxPreviewBytes) }
                .toString(StandardCharsets.UTF_8)
            if (body.contains("If you have Telegram, you can contact", ignoreCase = true)) {
                return ChannelScanResult(channel, "NO_PUBLIC_PREVIEW")
            }
            val title = Regex("(?is)<title[^>]*>(.*?)</title>")
                .find(body)?.groupValues?.get(1)?.let(::stripHtml)?.trim()
            return ChannelScanResult(channel, "OK", extractConfigUris(body), title = title)
        } catch (exception: IOException) {
            return ChannelScanResult(
                channel,
                "ERROR",
                detail = exception.message ?: "Network request failed.",
            )
        } catch (exception: IllegalArgumentException) {
            return ChannelScanResult(channel, "ERROR", detail = exception.message ?: "Preview was invalid.")
        } catch (exception: SecurityException) {
            return ChannelScanResult(channel, "ERROR", detail = "Network permission was denied.")
        } finally {
            connection.disconnect()
        }
    }

    fun scan(channels: List<String>): List<ChannelScanResult> {
        val executor = Executors.newFixedThreadPool(4)
        try {
            val tasks = channels.map { channel -> Callable { scan(channel) } }
            return executor.invokeAll(tasks).map { it.get() }
        } catch (exception: InterruptedException) {
            Thread.currentThread().interrupt()
            throw IllegalStateException("Channel scan was interrupted.", exception)
        } catch (exception: ExecutionException) {
            throw IllegalStateException(
                "A channel scan failed unexpectedly.",
                exception.cause ?: exception,
            )
        } finally {
            executor.shutdownNow()
        }
    }
}

class SubscriptionCatalog {
    fun load(): List<SubscriptionGroup> {
        val indexUrl = URL(
            "https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/index.json"
        )
        val connection = indexUrl.openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = 10_000
            connection.readTimeout = 20_000
            connection.useCaches = false
            connection.instanceFollowRedirects = false
            val statusCode = connection.responseCode
            if (statusCode != HttpURLConnection.HTTP_OK) {
                throw IllegalStateException("Public catalog returned HTTP $statusCode.")
            }
            val index = connection.inputStream.use {
                JSONObject(readLimited(it, maxCatalogBytes).toString(StandardCharsets.UTF_8))
            }
            val groups = index.optJSONObject("groups")
                ?: throw IllegalStateException("The public catalog has no groups.")
            return groups.keys().asSequence().map { name ->
                val metadata = groups.optJSONObject(name)
                    ?: throw IllegalStateException("Catalog entry '$name' is not valid.")
                require(name.matches(Regex("[A-Za-z0-9][A-Za-z0-9._-]{0,79}"))) {
                    "Catalog contains an invalid group name."
                }
                val filename = metadata.optString("file")
                require(filename == "$name.txt") { "Catalog entry '$name' has an invalid filename." }
                val count = metadata.optInt("count", -1)
                require(count >= 0) { "Catalog entry '$name' has an invalid count." }
                SubscriptionGroup(
                    name = name,
                    count = count,
                    url = "https://raw.githubusercontent.com/BlnkEric/recentexportedsubs/main/$filename",
                )
            }.sortedBy(SubscriptionGroup::name).toList()
        } catch (exception: JSONException) {
            throw IllegalStateException("The public catalog returned invalid JSON.", exception)
        } finally {
            connection.disconnect()
        }
    }
}

class LanScanner {
    fun scan(
        endpoint: String,
        token: String,
        channels: List<String>,
        allowCleartextLan: Boolean,
    ): List<ChannelScanResult> {
        val url = validatedServiceUrl(endpoint, allowCleartextLan)
        require(token.matches(Regex("[\\x21-\\x7E]{32,512}"))) {
            "The LAN service token must contain 32 to 512 printable ASCII characters."
        }
        val connection = url.openConnection() as HttpURLConnection
        try {
            connection.connectTimeout = 10_000
            connection.readTimeout = 120_000
            connection.useCaches = false
            connection.instanceFollowRedirects = false
            connection.requestMethod = "POST"
            connection.doOutput = true
            connection.setRequestProperty("Authorization", "Bearer $token")
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            val payload = JSONObject().put("channels", channels.joinToString("\n"))
                .toString().toByteArray(StandardCharsets.UTF_8)
            connection.outputStream.use { it.write(payload) }

            val statusCode = connection.responseCode
            val responseStream = if (statusCode in 200..299) connection.inputStream
            else connection.errorStream
            val response = try {
                responseStream?.use {
                    JSONObject(readLimited(it, maxServiceResponseBytes).toString(StandardCharsets.UTF_8))
                } ?: JSONObject()
            } catch (exception: JSONException) {
                throw IllegalStateException("The Linux service returned invalid JSON.", exception)
            }
            if (statusCode !in 200..299) {
                throw IllegalStateException(
                    response.optString("error").ifBlank { "LAN service returned HTTP $statusCode." }
                )
            }
            val results = response.optJSONArray("results")
                ?: throw IllegalStateException("LAN service returned no scan results.")
            return results.toChannelResults()
        } finally {
            connection.disconnect()
        }
    }
}

private fun JSONArray.toChannelResults(): List<ChannelScanResult> =
    (0 until length()).map { index ->
        val item = optJSONObject(index) ?: JSONObject()
        val configs = item.optJSONArray("configs").toStringList()
        ChannelScanResult(
            channel = item.optString("channel", "unknown"),
            status = item.optString("status", "ERROR"),
            configs = configs,
            detail = item.optString("detail").takeIf(String::isNotBlank),
        )
    }

private fun JSONArray?.toStringList(): List<String> =
    if (this == null) emptyList() else (0 until length()).mapNotNull { optString(it).takeIf(String::isNotBlank) }

internal fun validatedServiceUrl(endpoint: String, allowCleartextLan: Boolean): URL {
    val uri = try {
        java.net.URI(endpoint.trim())
    } catch (exception: Exception) {
        throw IllegalArgumentException("Enter a valid service URL.", exception)
    }
    require(uri.scheme.equals("https", ignoreCase = true) || uri.scheme.equals("http", ignoreCase = true)) {
        "Use an https service URL, or a private LAN http URL."
    }
    require(uri.host != null && uri.rawUserInfo == null && uri.rawQuery == null && uri.rawFragment == null) {
        "The service URL cannot contain credentials, a query, or a fragment."
    }
    require(uri.rawPath.isNullOrEmpty() || uri.rawPath == "/") {
        "Enter the service base URL without an API path."
    }
    if (uri.scheme.equals("http", ignoreCase = true)) {
        require(allowCleartextLan) { "Confirm that this is a trusted LAN before using HTTP." }
        val host = uri.host ?: throw IllegalArgumentException("The LAN address must be an IPv4 address.")
        require(host.matches(Regex("(\\d{1,3}\\.){3}\\d{1,3}"))) {
            "HTTP is allowed only for a private IPv4 address."
        }
        val address = java.net.InetAddress.getByName(host)
        require(
            address.isSiteLocalAddress || address.isLoopbackAddress || address.isLinkLocalAddress
        ) { "HTTP is allowed only for a private LAN address." }
    }
    return URL(uri.toASCIIString().trimEnd('/') + "/api/scan-configs")
}

private fun stripHtml(value: String): String =
    decodeHtmlEntities(value.replace(Regex("(?s)<[^>]+>"), " "))

private fun readLimited(input: java.io.InputStream, maxBytes: Int): ByteArray {
    val output = ByteArrayOutputStream()
    val buffer = ByteArray(8192)
    while (true) {
        val count = input.read(buffer)
        if (count < 0) break
        require(output.size() + count <= maxBytes) { "Response exceeds the $maxBytes byte limit." }
        output.write(buffer, 0, count)
    }
    return output.toByteArray()
}
