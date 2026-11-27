"""timeline.py <rec.mkv> <sheet.png> [count] : when the original's picture changes, and a sheet of sample pictures"""
import os
import sys

from PIL import Image, ImageDraw

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frames import distinct

fr = list(distinct(sys.argv[1]))
n = int(sys.argv[3]) if len(sys.argv) > 3 else 12
print('distinct pictures: %d, captures %d..%d' % (len(fr), fr[0][0], fr[-1][0]))
pick = [fr[int(k * (len(fr) - 1) / max(1, n - 1))] for k in range(n)]
sheet = Image.new('RGB', (4 * 446, ((n + 3) // 4) * 418), (255, 0, 255))
for k, (i, im) in enumerate(pick):
    x, y = (k % 4) * 446, (k // 4) * 418
    sheet.paste(im.resize((440, 402), Image.NEAREST), (x, y + 14))
    ImageDraw.Draw(sheet).text((x + 2, y + 2), 'capture %d' % i, fill=(0, 0, 0))
sheet.save(sys.argv[2])
