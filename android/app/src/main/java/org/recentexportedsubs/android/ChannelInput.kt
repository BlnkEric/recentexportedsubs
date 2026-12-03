package org.recentexportedsubs.android

import java.net.URI

private val channelNamePattern = Regex("[A-Za-z][A-Za-z0-9_]{3,30}[A-Za-z0-9]")
private const val maxChannels = 50

fun normalizeChannels(input: String): List<String> {
    val channels = linkedMapOf<String, String>()
    val errors = mutableListOf<String>()

    input.split(Regex("[\\n,]+")).forEachIndexed { index, item ->
        val value = item.trim()
        if (value.isEmpty()) return@forEachIndexed

        val username = try {
            when {
                value.startsWith("https://", ignoreCase = true) -> {
                    val link = URI(value)
                    require(link.scheme.equals("https", ignoreCase = true))
                    require(link.host?.lowercase() in setOf("t.me", "telegram.me"))
                    require(link.port == -1 && link.rawUserInfo == null)
                    require(link.rawQuery == null && link.rawFragment == null)
                    val path = link.path.split("/").filter(String::isNotEmpty)
                        .let { parts -> if (parts.size == 2 && parts[0].equals("s", true)) parts.drop(1) else parts }
                    require(path.size == 1) { "Use a public channel link, not an invite or post link." }
                    path.single()
                }
                value.startsWith("@") -> value.drop(1)
                value.contains("://") || value.contains('/') || value.contains('?') || value.contains('#') ->
                    error("Use a public https://t.me/username channel link.")
                else -> value
            }
        } catch (exception: Exception) {
            errors += "Line ${index + 1}: ${exception.message ?: "Invalid channel link."}"
            return@forEachIndexed
        }

        if (!channelNamePattern.matches(username)) {
            errors += "Line ${index + 1}: Telegram usernames must be 5 to 32 letters, numbers, or underscores."
            return@forEachIndexed
        }
        channels.putIfAbsent(username.lowercase(), username)
    }

    require(errors.isEmpty()) { errors.joinToString(" ") }
    require(channels.isNotEmpty()) { "Add at least one public Telegram channel." }
    require(channels.size <= maxChannels) { "Add no more than $maxChannels channels per scan." }
    return channels.values.toList()
}
