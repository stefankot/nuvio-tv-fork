package com.nuvio.tv.skin.niunia.livetv

import android.content.Context
import android.os.SystemClock
import android.util.Log
import com.nuvio.tv.fork.tv.AlertKind
import com.nuvio.tv.fork.tv.TvStore
import com.nuvio.tv.fork.tv.index.TvTextIndex
import com.nuvio.tv.fork.tv.plus.GuideDbBridge
import com.nuvio.tv.reshaped.livetv.LiveTvCatchupLinks
import com.nuvio.tv.reshaped.livetv.LiveTvChannel
import com.nuvio.tv.reshaped.livetv.LiveTvClock
import com.nuvio.tv.reshaped.livetv.LiveTvPlaybackRegistry
import com.nuvio.tv.reshaped.livetv.LiveTvProgramme
import com.nuvio.tv.reshaped.livetv.LiveTvRepository
import com.nuvio.tv.ui.navigation.Screen
import com.nuvio.tv.ui.reshaped.livetv.LIVE_TV_ADDON_NAME
import com.nuvio.tv.ui.reshaped.livetv.LIVE_TV_CONTENT_TYPE
import com.nuvio.tv.ui.screens.player.PlayerMediaSourceFactory
import java.io.File
import java.util.concurrent.ConcurrentHashMap
import org.json.JSONArray
import org.json.JSONObject

private const val TAG = "ForkNiunia"

/**
 * 05.12 (właściciel: „Oglądaj dalej jest puste, a ulubione nie wyświetla programów, które polubiłem, o ile nie są na żywo…
 * wszystkie powinny być dostępne, wyświetlać się, prowadzić do programów, a nie kanałów na żywo”; „kafelki ładują się bardzo
 * wolno, przez minutę «brak programów»”). Rząd kafelków nad przewodnikiem Niuni:
 * - tylko programy, które da się obejrzeć TERAZ — na żywo albo z archiwum kanału; nic przyszłego, żadnych samych kanałów;
 * - „Oglądaj dalej”: niedokończone (z archiwum i oglądane na żywo), OK = od miejsca, w którym skończono;
 * - „Ulubione”: wszystkie dostępne emisje ulubionych programów (na żywo, potem archiwum od najnowszej), po kolei z każdego;
 * - „Wszystkie”: Oglądaj dalej, potem po jednej emisji ulubionych i ostatnio oglądanych programów, potem to, co leci na
 *   ostatnio oglądanych i ulubionych kanałach;
 * - wynik zapisany na dysku (osobno dla profilu i filtra) — po wejściu kafelki są od razu, świeże dochodzą w tle.
 * Liczone poza wątkiem UI.
 */
internal object NiuniaLiveRail {
    const val MAX = 24
    private const val CONTINUE_IN_ALL = 6
    private const val SHOWS_IN_ALL = 12
    private const val FILL_ALL_TO = 10
    private const val AIRINGS_TTL_MS = 10 * MIN_MS
    private const val ARCHIVE_PAST_MS = 7 * DAY_MS
    private const val HISTORY_CHANNELS = 12

    /** Da się obejrzeć teraz: leci albo minął i jest w archiwum kanału. */
    fun watchable(ch: LiveTvChannel, p: LiveTvProgramme, now: Long): Boolean =
        isLive(p, now) || (p.stopEpochMs <= now && LiveTvCatchupLinks.isPlayable(ch.catchup, p, now))

    /** Rząd dla filtra osobistego (Wszystkie, Ulubione, Oglądaj dalej); kategorie liczy ekran (tylko na żywo). */
    fun compute(c: Context, filter: NiuniaLiveFilter, channels: List<LiveTvChannel>, favUrls: Set<String>, now: Long): List<NiuniaLiveTile> {
        val t0 = SystemClock.elapsedRealtime()
        val out = when (filter) {
            NiuniaLiveFilter.Continue -> continueTiles(channels, now)
            NiuniaLiveFilter.Favourites -> favouriteTiles(c, channels, TvStore.favoriteShows.value, now)
            else -> allTiles(c, channels, favUrls, now)
        }
        Log.i(TAG, "rząd: ${filter.id} — ${out.size} kafelków (na żywo ${out.count { it.mark == NiuniaTileMark.LIVE }}, " +
            "dalej ${out.count { it.mark == NiuniaTileMark.RESUME }}, z obrazkiem ${out.count { !it.programme?.image.isNullOrBlank() }}) " +
            "w ${SystemClock.elapsedRealtime() - t0} ms")
        return out
    }

    /** „Oglądaj dalej”: niedokończone (≥ 30 s, < 90 %), które da się obejrzeć — z archiwum albo dalej na żywo. */
    fun continueTiles(channels: List<LiveTvChannel>, now: Long): List<NiuniaLiveTile> {
        val byUrl = NiuniaListMaps.byUrl(channels)
        var gone = 0
        val out = TvStore.resume.value.filter { it.started }.sortedByDescending { it.updatedMs }.mapNotNull { r ->
            val ch = byUrl[r.channelUrl] ?: return@mapNotNull null
            val p = LiveTvRepository.schedule(ch.guideKey).firstOrNull { it.startEpochMs == r.startMs }
                ?.let { if (it.image.isNullOrBlank() && !r.image.isNullOrBlank()) it.copy(image = r.image) else it }
                ?: LiveTvProgramme(title = r.title, startEpochMs = r.startMs, stopEpochMs = r.stopMs, image = r.image, episode = r.episode)
            if (!watchable(ch, p, now)) { gone++; return@mapNotNull null }
            NiuniaLiveTile(ch, p, NiuniaTileMark.RESUME, r.fraction, isSeries(p))
        }.distinctBy { it.key }.take(MAX)
        if (gone > 0) Log.i(TAG, "rząd: oglądaj dalej — $gone niedokończonych już nie ma w archiwum (pominięte)")
        return out
    }

    /** „Ulubione”: emisje ulubionych programów — najpierw wszystkie na żywo, potem archiwum po kolei z każdego programu. */
    fun favouriteTiles(c: Context, channels: List<LiveTvChannel>, favShows: Set<String>, now: Long): List<NiuniaLiveTile> {
        if (favShows.isEmpty()) return emptyList()
        val newKeys = newEpisodeKeys()
        val perShow = showsByRecency(favShows).map { k -> ordered(airings(c, k, channels, now)) }
        val out = LinkedHashMap<String, NiuniaLiveTile>()
        perShow.forEach { l -> l.filter { it.kind == NiuniaAiringKind.LIVE }.forEach { a -> tileOf(a, now, newKeys).let { out.putIfAbsent(it.key, it) } } }
        val rest = perShow.map { l -> l.filter { it.kind != NiuniaAiringKind.LIVE } }
        var i = 0
        while (out.size < MAX && rest.any { i < it.size }) {
            for (l in rest) if (i < l.size && out.size < MAX) tileOf(l[i], now, newKeys).let { out.putIfAbsent(it.key, it) }
            i++
        }
        return out.values.take(MAX)
    }

    /** „Wszystkie”: Oglądaj dalej, po jednej emisji ulubionych i ostatnich programów, potem to, co leci na moich kanałach. */
    fun allTiles(c: Context, channels: List<LiveTvChannel>, favUrls: Set<String>, now: Long): List<NiuniaLiveTile> {
        val out = LinkedHashMap<String, NiuniaLiveTile>()
        fun add(t: NiuniaLiveTile) { if (out.size < MAX) out.putIfAbsent(t.key, t) }
        continueTiles(channels, now).take(CONTINUE_IN_ALL).forEach(::add)
        val newKeys = newEpisodeKeys()
        val shows = showsByRecency(TvStore.favoriteShows.value + TvStore.recent.value.map { it.key }).take(SHOWS_IN_ALL)
        for (k in shows) ordered(airings(c, k, channels, now)).firstOrNull { tileOf(it, now, newKeys).key !in out }?.let { add(tileOf(it, now, newKeys)) }
        if (out.size < FILL_ALL_TO) {
            // Mało historii: programy, które lecą na ostatnio oglądanych, potem ulubionych kanałach (zawsze program, nie sam kanał).
            val byUrl = NiuniaListMaps.byUrl(channels)
            val current = LiveTvRepository.uiState.value.currentProgrammes
            val chans = TvStore.recentChannels.value.mapNotNull { byUrl[it.streamUrl] } + channels.filter { it.streamUrl in favUrls }
            for (ch in chans.distinctBy { it.streamUrl }) {
                if (out.size >= FILL_ALL_TO) break
                val p = current[ch.guideKey]?.takeIf { isLive(it, now) } ?: continue
                add(tileFor(ch, p, now))
            }
        }
        return out.values.toList()
    }

    private fun newEpisodeKeys(): Set<String> =
        TvStore.alerts.value.filter { it.kind == AlertKind.NEW_EPISODE }.mapTo(HashSet()) { it.airing.guideKey + "|" + it.airing.startMs }

    /** Programy od ostatnio oglądanego; nigdy nieoglądane na końcu (alfabetycznie). */
    private fun showsByRecency(keys: Collection<String>): List<String> {
        val last = HashMap<String, Long>()
        TvStore.recent.value.forEach { last.merge(it.key, it.lastViewedMs, ::maxOf) }
        TvStore.resume.value.forEach { r -> last.merge(NiuniaFavShowsCache.key(r.title), r.updatedMs, ::maxOf) }
        return keys.filter { it.isNotEmpty() }.distinct().sortedWith(compareByDescending<String> { last[it] ?: 0L }.thenBy { it })
    }

    /** Emisje jednego programu: nieobejrzane najpierw (na żywo, potem archiwum od najnowszej), ten sam odcinek raz. */
    private fun ordered(list: List<NiuniaAiring>): List<NiuniaAiring> = list
        .sortedBy { if (TvStore.resumeFor(it.channel.streamUrl, it.programme.startEpochMs)?.watched == true) 1 else 0 }
        .distinctBy { NiuniaProgrammeAirings.episodeOf(it.programme) ?: ("@" + it.programme.startEpochMs) }

    private fun tileOf(a: NiuniaAiring, now: Long, newKeys: Set<String>): NiuniaLiveTile {
        val t = tileFor(a.channel, a.programme, now)
        return if (a.channel.guideKey + "|" + a.programme.startEpochMs in newKeys)
            t.copy(mark = NiuniaTileMark.NEW, extra = NiuniaProgrammeAirings.episodeOf(a.programme)) else t
    }

    private class Show(val title: String?, val keys: Set<String>)

    /** Tytuł do szukania w bazie (z polskimi znakami) i kanały, na których program widziano. */
    private fun showInfo(key: String): Show {
        var title = TvStore.favoriteShowTitle(key)
        val keys = LinkedHashSet<String>()
        TvStore.recent.value.filter { it.key == key }.forEach { if (title == null) title = it.title; keys += it.guideKey }
        TvStore.resume.value.filter { NiuniaFavShowsCache.key(it.title) == key }.forEach { if (title == null) title = it.title; keys += it.guideKey }
        TvStore.alerts.value.filter { it.showKey == key }.forEach { if (title == null) title = it.showTitle; keys += it.airing.guideKey }
        // Indeks tytułów (przewodnik −12 h…+36 h; tytuły bez polskich znaków) — tylko kanały, na których program leci.
        key.split(' ').filter { it.length >= 3 }.maxByOrNull { it.length }?.let { w ->
            TvTextIndex.titles(w).forEach { (t, ks) -> if (NiuniaFavShowsCache.key(t) == key) keys += ks }
        }
        return Show(title?.let { NiuniaProgrammeAirings.showName(it) }, keys)
    }

    private val cache = ConcurrentHashMap<String, Pair<Long, List<NiuniaAiring>>>()

    /** Po zmianie listy kanałów albo przewodnika emisje liczone od nowa. */
    fun forget() = cache.clear()

    /** Emisje programu [showKey], które da się obejrzeć teraz (bez przyszłych); pamięć na [AIRINGS_TTL_MS]. Wołać w tle. */
    fun airings(c: Context, showKey: String, channels: List<LiveTvChannel>, now: Long): List<NiuniaAiring> {
        cache[showKey]?.let { (at, list) -> if (now - at in 0 until AIRINGS_TTL_MS) return list.filter { watchable(it.channel, it.programme, now) } }
        val t0 = SystemClock.elapsedRealtime()
        val show = showInfo(showKey)
        fun same(p: LiveTvProgramme) = NiuniaFavShowsCache.key(p.title) == showKey
        val found = HashMap<String, MutableMap<Long, LiveTvProgramme>>()
        fun put(k: String, p: LiveTvProgramme) {
            val m = found.getOrPut(k) { HashMap() }
            val old = m[p.startEpochMs]
            if (old == null || (old.image.isNullOrBlank() && !p.image.isNullOrBlank())) m[p.startEpochMs] = p
        }
        for (k in show.keys) for (p in LiveTvRepository.schedule(k)) if (same(p)) put(k, p)
        var from = "pamięć"
        val byTitle = show.title?.let { GuideDbBridge.findTitle(c, it, now) }
        if (byTitle != null) {
            from = "baza po tytule"
            byTitle.forEach { (k, list) -> for (p in list) if (same(p)) put(k, p) }
        } else {
            for (k in show.keys.take(HISTORY_CHANNELS)) GuideDbBridge.history(c, k, now - ARCHIVE_PAST_MS)?.let { list ->
                from = "baza po kanałach"
                for (p in list) if (same(p)) put(k, p)
            }
        }
        if (showKey in TvStore.favoriteShows.value && TvStore.favoriteShowTitle(showKey) == null) {
            found.values.asSequence().flatMap { it.values.asSequence() }.firstOrNull()?.let { TvStore.rememberShowTitle(showKey, NiuniaProgrammeAirings.showName(it.title)) }
        }
        val picked = NiuniaProgrammeAirings.pick(found.mapValues { it.value.values.toList() }, channels, now,
            sameChannel = { TvTextIndex.sameChannelKey(it.name) },
            playable = { ch, p -> LiveTvCatchupLinks.isPlayable(ch.catchup, p, now) })
            .filter { it.kind != NiuniaAiringKind.SOON }
        val list = shareImages(picked)
        // Pusty wynik (np. zaraz po starcie, zanim baza przewodnika jest gotowa) nie zostaje w pamięci.
        if (list.isNotEmpty()) cache[showKey] = now to list
        Log.i(TAG, "rząd: „${show.title ?: showKey}” — ${list.size} emisji do obejrzenia (na żywo ${list.count { it.kind == NiuniaAiringKind.LIVE }}, " +
            "z obrazkiem ${list.count { !it.programme.image.isNullOrBlank() }}), źródło: $from, kanały ${show.keys.size}, ${SystemClock.elapsedRealtime() - t0} ms")
        return list
    }

    /**
     * Emisja bez obrazka dostaje obrazek tego samego odcinka z innej emisji, a gdy go nie ma — najnowszy obrazek programu
     * (właściciel 05.12: „programy nie mają miniaturek mimo że takie są dostępne w EPG”).
     */
    internal fun shareImages(list: List<NiuniaAiring>): List<NiuniaAiring> {
        val byEpisode = HashMap<String, String>()
        var any: String? = null
        list.sortedByDescending { it.programme.startEpochMs }.forEach { a ->
            val img = a.programme.image?.takeIf { it.isNotBlank() } ?: return@forEach
            NiuniaProgrammeAirings.episodeOf(a.programme)?.let { byEpisode.putIfAbsent(it, img) }
            if (any == null) any = img
        }
        val fallback = any ?: return list
        return list.map { a ->
            if (!a.programme.image.isNullOrBlank()) a
            else NiuniaAiring(a.channel, a.programme.copy(image = NiuniaProgrammeAirings.episodeOf(a.programme)?.let { byEpisode[it] } ?: fallback), a.kind)
        }
    }

    // ------------------------------------------------------------ kafelki na dysku (od razu po wejściu)

    private fun file(c: Context, profileId: Int, filterId: String): File =
        File(File(c.applicationContext.filesDir, "fork_tv"), "niunia_rail_${profileId}_${filterId.replace(Regex("[^A-Za-z0-9_-]"), "_").take(40)}.json")

    fun save(c: Context, profileId: Int, filterId: String, tiles: List<NiuniaLiveTile>) {
        val arr = JSONArray()
        tiles.forEach { t ->
            val p = t.programme ?: return@forEach
            arr.put(JSONObject().put("u", t.channel.streamUrl).put("t", p.title).put("s", p.startEpochMs).put("e", p.stopEpochMs)
                .put("i", p.image ?: "").put("ep", p.episode ?: "").put("m", t.mark.name).put("x", t.extra ?: ""))
        }
        val f = file(c, profileId, filterId)
        try {
            f.parentFile?.mkdirs()
            val tmp = File(f.path + ".tmp")
            tmp.writeText(arr.toString())
            if (!tmp.renameTo(f)) { f.delete(); tmp.renameTo(f) }
        } catch (e: Exception) {
            Log.w(TAG, "rząd: zapis kafelków $filterId: ${e.javaClass.simpleName}: ${e.message}")
        }
    }

    /** Zapisany rząd — tylko to, co dalej da się obejrzeć; znaczniki i postęp liczone na teraz. */
    fun load(c: Context, profileId: Int, filterId: String, channels: List<LiveTvChannel>, now: Long): List<NiuniaLiveTile> {
        val f = file(c, profileId, filterId)
        if (!f.isFile) return emptyList()
        return try {
            val byUrl = NiuniaListMaps.byUrl(channels)
            val arr = JSONArray(f.readText())
            val out = ArrayList<NiuniaLiveTile>()
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                val ch = byUrl[o.getString("u")] ?: continue
                val p = LiveTvProgramme(title = o.getString("t"), startEpochMs = o.getLong("s"), stopEpochMs = o.getLong("e"),
                    image = o.optString("i").takeIf { it.isNotBlank() }, episode = o.optString("ep").takeIf { it.isNotBlank() })
                if (!watchable(ch, p, now)) continue
                out += when (o.optString("m")) {
                    NiuniaTileMark.RESUME.name -> {
                        val r = TvStore.resumeFor(ch.streamUrl, p.startEpochMs)?.takeIf { it.started } ?: continue
                        NiuniaLiveTile(ch, p, NiuniaTileMark.RESUME, r.fraction, isSeries(p))
                    }
                    NiuniaTileMark.NEW.name -> tileFor(ch, p, now).copy(mark = NiuniaTileMark.NEW, extra = o.optString("x").takeIf { it.isNotBlank() })
                    else -> tileFor(ch, p, now)
                }
            }
            Log.i(TAG, "rząd: $filterId z dysku — ${out.size} z ${arr.length()} kafelków dalej do obejrzenia")
            out
        } catch (e: Exception) {
            Log.w(TAG, "rząd: odczyt kafelków $filterId: ${e.javaClass.simpleName}: ${e.message}")
            emptyList()
        }
    }

    // ------------------------------------------------------------ wznowienie od miejsca

    /**
     * Kafelek „Oglądaj dalej” (i emisja z archiwum zaczęta wcześniej): archiwum od zapisanego miejsca (10 s wcześniej),
     * do końca programu. null — kanał nie ma archiwum od tego miejsca (wtedy ekran włącza od początku albo na żywo).
     */
    suspend fun resumeRoute(channel: LiveTvChannel, programme: LiveTvProgramme, positionMs: Long, profileId: Int): String? {
        val from = (positionMs - 10_000L).coerceAtLeast(programme.startEpochMs)
        val replay = LiveTvRepository.replayChannel(channel, from, programme.stopEpochMs) ?: return null
        val playback = replay.playback
        val playerUrl = PlayerMediaSourceFactory.normalizePlaybackRequest(playback.streamUrl, playback.headers).url
        LiveTvPlaybackRegistry.register(playerUrl, listUrl = channel.streamUrl, catchup = true, window = replay.window)
        return Screen.Player.createRoute(
            streamUrl = playback.streamUrl,
            title = programme.title,
            streamName = channel.name,
            headers = playback.headers,
            contentType = LIVE_TV_CONTENT_TYPE,
            logo = LiveTvRepository.uiState.value.logoFor(channel),
            addonName = LIVE_TV_ADDON_NAME,
            streamDescription = "${channel.name}  ·  ${LiveTvClock.formatSpan(programme)}",
            profileId = profileId,
        )
    }
}
