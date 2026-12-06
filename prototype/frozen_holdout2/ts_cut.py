"""Strumieniowe cięcie fragmentu MPEG-TS po pierwszej klatce kluczowej (bez Range).

Fragment HLS zaczyna się od klatki kluczowej. Czytamy pakiety TS po 188 B i liczymy początki PES
(flaga PUSI) na ścieżce wideo; czytanie kończy się na początku PES nr `n_pes` (licząc od PES
z klatką kluczową = 0). n_pes = 2: klatka kluczowa + następny PES (drugie pole przy przeplocie
PAFF / początek następnej klatki, którego dekoder potrzebuje, żeby domknąć klatkę). Pomiar
6.12 na 190 pełnych fragmentach 21 kanałów: zawsze się dekoduje, mediana ~140 KB, p95 ~290 KB.
Bezpiecznik: najwyżej `cap` bajtów (700 KB jak dotąd). Gdy pierwszy PES wideo nie ma NAL IDR (5)
ani SPS (7), zwraca None (wywołujący czyta wtedy zwykłe `cap` bajtów).
"""

TS = 188


def _payload(pkt):
    afc = (pkt[3] >> 4) & 3
    if not afc & 1:
        return b""
    off = 4 + (1 + pkt[4] if afc & 2 else 0)
    return pkt[off:] if off < TS else b""


class KeyframeCutter:
    """Karmiony kolejnymi kawałkami strumienia; `done` = mamy już klatkę kluczową, `length` = ile bajtów zostawić."""

    def __init__(self, n_pes=2, cap=700_000):
        self.n_pes, self.cap = n_pes, cap
        self.buf = bytearray()
        self.pos = 0              # pozycja pierwszego nieprzeczytanego pakietu w buf
        self.vpid = None
        self.pes = 0              # liczba początków PES wideo
        self.key_ok = None
        self.length = None
        self.done = False

    def feed(self, chunk):
        if self.done:
            return True
        self.buf += chunk
        while self.pos + TS <= len(self.buf):
            p = self.buf[self.pos:self.pos + TS]
            if p[0] != 0x47:
                self.done, self.length = True, None          # zgubiona synchronizacja → zwykłe cap
                return True
            pid = ((p[1] & 0x1F) << 8) | p[2]
            pusi = p[1] & 0x40
            if pusi:
                pl = _payload(p)
                if self.vpid is None and len(pl) >= 4 and pl[:3] == b"\x00\x00\x01" and 0xE0 <= pl[3] <= 0xEF:
                    self.vpid = pid
                if pid == self.vpid:
                    if self.pes == self.n_pes:
                        self.done, self.length = True, self.pos
                        return True
                    self.pes += 1
            if pid == self.vpid and self.pes == 1 and self.key_ok is None:
                es = bytes(_payload(p))
                for k in range(len(es) - 3):
                    if es[k] == 0 and es[k + 1] == 0 and es[k + 2] == 1 and (es[k + 3] & 0x1F) in (5, 7):
                        self.key_ok = True
                        break
            self.pos += TS
            if self.pos >= self.cap:
                self.done, self.length = True, self.cap
                return True
        return False

    def result(self):
        """Liczba bajtów do zostawienia albo None (brak klatki kluczowej na początku: czytaj `cap`)."""
        if not self.key_ok:
            return None
        return self.length if self.length is not None else len(self.buf)


def cut_length(data, n_pes=2, cap=700_000):
    c = KeyframeCutter(n_pes, cap)
    c.feed(data[:cap])
    return c.result()


def read_keyframe(resp, n_pes=2, cap=700_000, chunk=16 * 1024):
    """Czyta z odpowiedzi HTTP do końca pierwszej klatki kluczowej (albo do `cap`). → bajty."""
    c = KeyframeCutter(n_pes, cap)
    data = bytearray()
    while not c.done:
        b = resp.read(chunk)
        if not b:
            break
        data += b
        c.feed(b)
    n = c.result()
    if n is None:                                   # nie rozpoznano: dociągnij do cap
        while len(data) < cap:
            b = resp.read(min(chunk, cap - len(data)))
            if not b:
                break
            data += b
        return bytes(data[:cap])
    return bytes(data[:n])
