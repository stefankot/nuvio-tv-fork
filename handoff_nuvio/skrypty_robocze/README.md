# Skrypty robocze z sesji (6.12.2026)

Pomocnicze skrypty, których używałem do przebiegów, diagnostyki i etykietowania prawdy. To nie jest część
detektora, ale pokazują, jak powstawały wyniki.

- Ścieżki do lokalnej playlisty zamienione na `PLAYLISTA.m3u8`, a katalog roboczy na `$SCRATCH`.
- Playlista z tokenem **nie** jest dołączona i nigdy nie trafia do repozytorium.

| Plik | Do czego |
|---|---|
| `v21.sh` | Przebieg v2.1 na holdoucie 3 i 2 (`run_v2.py`, pamięć kanałów) |
| `abl.sh` | Ablacje A/B (cofanie granicy jak v1, bez krótkich LOW) na obu holdoutach |
| `run_v4.sh`, `run_fix.sh`, `run_holdout.sh`, `run_opt.sh` | Wcześniejsze przebiegi v1 (`adprobe.py`) na zbiorach z 4–5.12 i holdoucie 1 |
| `ov.sh`, `ov_all.sh`, `dn.sh`, `next_gt.sh` | Etykietowanie prawdy: arkusz przeglądowy okna startu, gęste klatki wokół punktu, następny program do oznaczenia (`prototype/gt_sheet.py`) |
| `diag_h3.py` | Diagnoza różnic v1/v2 na holdoucie 3 |
| `dbg_plan.py`, `sim_land.py`, `sim_rise.py` | Symulacje planera i lądowania na zapisanych klatkach |
| `m_loo.py` | Mediana przesunięcia startu per kanał, leave-one-out (wynik: nie skraca czasu) |
| `smoke_v2.py` | Szybki test dymny v2 |
| `sync_repo.py` | Kopiowanie plików do repozytorium (tryby `base` / `klatki`) ze strażnikiem: bez `segments.json`, `.ts`, `.npy`, playlist |
| `sheet.py`, `mock_server.py` | Arkusz klatek; atrapa serwera IPTV (localhost) z pierwszych testów |
| `pl_channels.json` | Lista kanałów PL u dostawcy: nazwa, id EPG, dni archiwum, grupa. Bez adresów |
| `kopie_wersji/` | Wersje detektora sprzed zmian: przed planerem (5.12), v1 przed v2, v2 przed fallbackiem PROMO; `catchup_probe.py` sprzed poprawek |

Archiwum EPG (`7.1.xml.gz`, ~60 MB, programy 1–7.12) zostało w katalogu roboczym sesji i nie jest dołączone.
Wybór programów holdoutów ma już czasy z EPG (`prototype/holdout*_selection.json`).
