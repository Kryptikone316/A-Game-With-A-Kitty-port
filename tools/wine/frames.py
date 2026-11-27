"""Reading recordings of the original: the distinct pictures, in order, as PIL images."""
import subprocess
from PIL import Image

W, H = 220, 201


def distinct(path):
    """yields (index of the first captured picture, image) each time the picture changes"""
    cmd = ['flatpak-spawn', '--host', 'ffmpeg', '-loglevel', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    last, i = None, 0
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        if b != last:
            last = b
            yield i, Image.frombytes('RGB', (W, H), b)
        i += 1
    p.wait()
