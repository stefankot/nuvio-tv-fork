import http.server, io, os, sys, tarfile, time, datetime as dt
ROOT = sys.argv[1]; PORT = int(sys.argv[2])
S = int(time.time()) - 24*3600; S -= S % 60
def xt(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y%m%d%H%M%S +0000")
xml = f'''<?xml version="1.0" encoding="utf-8"?><tv>
<channel id="tvn.pl"><display-name>TVN</display-name></channel>
<channel id="tvn24"><display-name>TVN24 HD</display-name></channel>
<programme start="{xt(S-3600)}" stop="{xt(S)}" channel="tvn.pl"><title>Poprzedni</title></programme>
<programme start="{xt(S)}" stop="{xt(S+720)}" channel="tvn.pl"><title>Testowy program</title></programme>
<programme start="{xt(S)}" stop="{xt(S+720)}" channel="tvn24"><title>Fakty testowe</title></programme>
</tv>'''.encode()
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w:gz") as tf:
    ti = tarfile.TarInfo("epg.xml"); ti.size = len(xml); tf.addfile(ti, io.BytesIO(xml))
EPG = buf.getvalue()
M3U = f'''#EXTM3U url-tvg="http://127.0.0.1:{PORT}/epg.xml.tar.gz"
#EXTINF:-1 tvg-id="tvn.pl" tvg-name="TVN HD" catchup="shift" catchup-days="7" group-title="PL",TVN HD
http://127.0.0.1:{PORT}/ch/tvn/mono.m3u8
#EXTINF:-1 tvg-id="" catchup="flussonic" catchup-days="7" group-title="PL",TVN24 HD
http://127.0.0.1:{PORT}/ch/tvn24/index.m3u8
#EXTINF:-1 tvg-id="polsat" catchup="append" catchup-source="?utc={{utc}}&lutc={{lutc}}" catchup-days="3",Polsat HD
http://127.0.0.1:{PORT}/ch/ts/stream.ts
#EXTINF:-1 tvg-id="x" group-title="PL",Bez catchupu
http://127.0.0.1:{PORT}/ch/x/index.m3u8
'''.encode()
MASTER = b"""#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=800000,RESOLUTION=480x270
/v0/index.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=200000,RESOLUTION=240x136
/v1/index.m3u8
"""
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def log_message(self, *a): pass
    def send_bytes(self, b, ct):
        self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p.endswith("/playlist.m3u8") and p.startswith("/pl/"): return self.send_bytes(M3U, "audio/x-mpegurl")
        if p == "/epg.xml.tar.gz": return self.send_bytes(EPG, "application/gzip")
        if p.startswith("/ch/ts/"): return self.send_bytes(open(os.path.join(ROOT, "progressive.ts"), "rb").read(), "video/mp2t")
        if p.startswith("/ch/") and p.endswith(".m3u8"): return self.send_bytes(MASTER, "application/vnd.apple.mpegurl")
        time.sleep(0.05)
        return super().do_GET()
http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
