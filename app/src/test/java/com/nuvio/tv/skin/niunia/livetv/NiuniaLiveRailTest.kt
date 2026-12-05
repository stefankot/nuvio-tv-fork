package com.nuvio.tv.skin.niunia.livetv

import com.nuvio.tv.reshaped.livetv.LiveTvChannel
import com.nuvio.tv.reshaped.livetv.LiveTvProgramme
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * 05.12 (właściciel: „programy nie mają miniaturek mimo że takie są dostępne w EPG”): emisja bez obrazka bierze obrazek
 * tego samego odcinka z innej emisji, a gdy go nie ma — najnowszy obrazek programu; obrazek emisji zostaje bez zmian.
 */
class NiuniaLiveRailTest {
    private val h = 3_600_000L
    private val ch = LiveTvChannel(id = "c", name = "Polsat Cafe", streamUrl = "http://x/c", guideKey = "k")
    private fun a(start: Long, title: String, image: String? = null) =
        NiuniaAiring(ch, LiveTvProgramme(title, start, start + h, image = image), NiuniaAiringKind.ARCHIVE)

    @Test fun sameEpisodeImageFirstThenNewestOfShow() {
        val got = NiuniaLiveRail.shareImages(listOf(
            a(10 * h, "Gry małżeńskie (215)"),
            a(9 * h, "Gry małżeńskie (215)", image = "http://img/215"),
            a(8 * h, "Gry małżeńskie (214)"),
            a(7 * h, "Gry małżeńskie (213)", image = "http://img/213"),
        )).map { it.programme.image }
        assertEquals(listOf("http://img/215", "http://img/215", "http://img/215", "http://img/213"), got)
    }

    @Test fun withoutAnyImageNothingChanges() {
        val list = listOf(a(10 * h, "Raport smogowy"), a(8 * h, "Raport smogowy"))
        assertEquals(list, NiuniaLiveRail.shareImages(list))
    }
}
