import sys, glob, os, importlib.util
import numpy as np
from PIL import Image
spec = importlib.util.spec_from_file_location("ap", "/home/user/catchup-test/prototype/adprobe.py")
ap = importlib.util.module_from_spec(spec); spec.loader.exec_module(ap)
d = sys.argv[1]
load = lambda f: np.asarray(Image.open(f).convert("L").resize((ap.W, ap.H), Image.BILINEAR), dtype=np.float32)
learn = [load(f) for f in sorted(glob.glob(d + "/srodek_*.jpg"))]
m = ap.Model([ap.grad(g) for g in learn])
print("mask px", int(m.mask.sum()), "comps", [(c["px"], c["box"]) for c in m.comps])
for f in sorted(glob.glob(d + "/start_*.jpg")):
    e, n = m.features(load(f)); print(os.path.basename(f), "%.2f %.2f" % (e, n))
