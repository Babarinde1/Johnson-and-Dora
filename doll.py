"""Pictures for Johnson (doll folder) and Dora (dora folder)."""
import math
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = {}


def picture(folder, name):
    path = os.path.join(HERE, folder, name + ".png")
    if not os.path.exists(path):
        path = os.path.join(HERE, folder, "sad.png")
    if path not in CACHE:
        CACHE[path] = Image.open(path).convert("RGBA")
    return CACHE[path]


def frame(state, f, perched, talking, size, who="Johnson", look=0):
    two = 1 + (f // 6) % 2
    dx, dy = 0, math.sin(f * 0.12) * 2
    if state in ("walk", "wave", "clap", "dance", "cry"):
        name = state + str(two)
    elif state in ("jump", "drag", "fall"):
        name = "jump"
        if state == "jump":
            dy = -abs(math.sin(f * 0.2)) * 36
    elif state in ("sit", "sleep", "eat", "sad", "angry"):
        name = state
    elif perched:
        name = "perch" + str(1 + (f // 11) % 2)
    else:
        name = "talk" if talking and f % 8 < 4 else "blink" if f % 90 < 4 else "stand"
    if name == "stand" and look:
        name = "lookl" if look < 0 else "lookr"
    if state == "dance":
        dx = math.sin(f * 0.35) * 16
    boy = who == "Johnson"
    pic = picture("doll" if boy else "dora", name)
    img = Image.new("RGBA", size)
    img.paste(pic, (int((size[0] / 2 - 130 if boy else 0) + dx), int((58 if boy else 0) + dy)), pic)
    return img
