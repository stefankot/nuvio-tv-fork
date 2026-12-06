import sys, os, glob
from PIL import Image, ImageDraw
d, out, prefix = sys.argv[1], sys.argv[2], sys.argv[3]
cols = int(sys.argv[4]) if len(sys.argv) > 4 else 8
w, h = int(sys.argv[5]) if len(sys.argv) > 5 else 320, 0
files = sorted(glob.glob(os.path.join(d, prefix + "*.jpg")), key=lambda p: (lambda s: (-1 if s[0]=='-' else 1) * (int(s[1:3])*60+int(s[4:6])))(os.path.basename(p)[len(prefix):len(prefix)+6]))
scores = {}
tl = os.path.join(d, "timeline.csv")
if os.path.exists(tl):
    for line in open(tl).read().splitlines()[1:]:
        o, s, lab, f = line.split(",")
        scores[f] = (s, lab)
ims = [Image.open(f) for f in files]
h = int(w * ims[0].height / ims[0].width)
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGB", (cols * w, rows * (h + 18)), "black")
dr = ImageDraw.Draw(sheet)
for i, (f, im) in enumerate(zip(files, ims)):
    x, y = (i % cols) * w, (i // cols) * (h + 18)
    sheet.paste(im.resize((w, h)), (x, y + 18))
    s = scores.get(os.path.basename(f))
    dr.text((x + 3, y + 3), os.path.basename(f)[len(prefix):-4] + (f"  {s[0]} {s[1]}" if s else ""), fill="yellow")
sheet.save(out, quality=80)
print(out, sheet.size, len(ims))
