# Nuvio IPTV — stan prac

## NAJPIERW (6.12.2026)

Plan wdrożenia gotowy: [`PLAN_WDROZENIA.md`](PLAN_WDROZENIA.md). **Czeka na akceptację właściciela** (decyzje D1–D12,
szczególnie D6 — domyślny stan przełącznika w forku — i D11 — zakres P12).

Po akceptacji: nowa sesja w środowisku „Nuvio Niunia” (pełna sieć: Google Maven, Gradle, Maven OwnTV), gałąź
`claude/iptv-app-audit-guidelines-pb63os`, polecenie:

> Kontynuuj wdrożenie Nuvio IPTV według `iptv/docs/PLAN_WDROZENIA.md` (plan zaakceptowany; D6: …, D11: …).
> Zacznij od fazy F0. Po każdej fazie: testy, commit, push i aktualizacja `iptv/docs/STAN.md`.

## Historia

- 6.12.2026 — analiza: OwnTV `61ef7d6`, OwnTV_Core `3edf94b`, 12 repozytoriów dawców (licencje zgodne z GPLv3),
  szwy S0–S8 zlokalizowane w kodzie, gałąź `aktualizacja-1205` sprawdzona (plik wpięcia N1 identyczny z `main`).
  Sesja bez dostępu do Google Maven/Gradle/Maven OwnTV i bez KVM — build i emulator w kolejnej sesji.
