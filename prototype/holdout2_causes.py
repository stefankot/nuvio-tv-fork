"""Ręczna klasyfikacja 36 błędów holdout 2 (6 naraz), po odczycie wyników; SPRAWDZENIE_2026-12-06.md, sekcja 4."""
CAUSE = {}
for k in ["PL: Polsat HD|2026-12-04 10:40", "PL: Nowa TV HD|2026-12-05 06:30", "PL: Nowa TV HD|2026-12-03 15:00",
          "PL: TV Republika|2026-12-03 07:30", "PL: Metro HD|2026-12-04 12:40", "PL: Eurosport 1 HD|2026-12-04 18:30"]:
    CAUSE[k] = "C: start poza oknem szukania (EPG −120…+480 s)"
for k in ["PL: TVN 24|2026-12-03 12:00", "PL: Polsat News HD|2026-12-03 07:00", "PL: Polsat News HD|2026-12-04 14:00",
          "PL: Polsat News HD|2026-12-05 18:15", "PL: Polsat 2 HD|2026-12-03 09:30", "PL: wPolsce.pl HD|2026-12-04 09:00",
          "PL: wPolsce.pl HD|2026-12-05 11:00", "PL: TV Puls 2|2026-12-03 15:00"]:
    CAUSE[k] = "B: czołówka programu bez logo kanału – lądowanie przy logo ucina początek (szkodliwe)"
for k in ["PL: wPolsce.pl HD|2026-12-03 20:45", "PL: Eurosport 1 HD|2026-12-03 16:30", "PL: TVP 1 HD|2026-12-05 18:00"]:
    CAUSE[k] = "D: brak modelu logo (pusta maska) albo inne logo w transmisji"
for k in ["PL: Nowa TV HD|2026-12-04 19:10", "PL: Polsat HD|2026-12-05 11:55"]:
    CAUSE[k] = "E: krótki blok reklam w oknie (< 15 s albo 2 fragmenty)"
CAUSE["PL: TVP 2 HD|2026-12-04 06:30"] = "F: niejednoznaczna prawda"
for k in ["PL: TTV|2026-12-04 11:35", "PL: TTV|2026-12-05 20:00", "PL: Zoom TV|2026-12-04 07:00", "PL: WP|2026-12-05 08:05",
          "PL: WP|2026-12-03 16:00", "PL: Super Polsat HD|2026-12-03 17:25", "PL: Polsat Play HD|2026-12-03 10:30",
          "PL: Polsat Play HD|2026-12-04 12:30", "PL: AXN|2026-12-05 07:45", "PL: AXN|2026-12-03 11:35",
          "PL: AXN|2026-12-04 19:05", "PL: Comedy Сentral HD|2026-12-03 07:00", "PL: Comedy Сentral HD|2026-12-05 19:00",
          "PL: Discovery HD|2026-12-04 10:00", "PL: Discovery HD|2026-12-05 14:00", "PL: Eurosport 1 HD|2026-12-05 08:25"]:
    CAUSE[k] = ("A: logo kanału widoczne w przerwie przed programem (na zapowiedziach, a na części kanałów także "
                    "na reklamach) – detektor nie widzi bloku albo bierze zapowiedzi za program")

