package org.recentexportedsubs.android

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ChannelInputTest {
    @Test
    fun normalizesNamesAndPublicLinksWithoutDuplicates() {
        assertEquals(
            listOf("Example", "Another"),
            normalizeChannels("@Example\nhttps://t.me/Example\nhttps://t.me/s/Another"),
        )
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsInviteLinks() {
        normalizeChannels("https://t.me/+inviteCode")
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsTooManyChannels() {
        normalizeChannels((0 until 51).joinToString("\n") { "channel_$it" })
    }

    @Test
    fun extractsVisibleConfigLinksAndDecodesHtmlAmpersands() {
        val links = extractConfigUris(
            """<div>vless://id@example.com:443?security=tls&amp;type=ws</div>
                <script>vless://not-visible@example.com:443</script>""",
        )
        assertEquals(1, links.size)
        assertTrue(links.single().contains("&type=ws"))
    }

    @Test
    fun acceptsHttpsServiceUrlWithoutDisablingCertificateChecks() {
        assertEquals(
            "https://scanner.example/api/scan-configs",
            validatedServiceUrl("https://scanner.example/", false).toString(),
        )
    }

    @Test(expected = IllegalArgumentException::class)
    fun requiresExplicitTrustBeforeHttp() {
        validatedServiceUrl("http://192.168.1.20:8765", false)
    }

    @Test
    fun allowsHttpOnlyForAnExplicitPrivateLanAddress() {
        assertEquals(
            "http://192.168.1.20:8765/api/scan-configs",
            validatedServiceUrl("http://192.168.1.20:8765", true).toString(),
        )
    }
}
