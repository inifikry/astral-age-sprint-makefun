#!/usr/bin/env python3
"""Hand in the Astral Age Sprint entry.

The video itself is made ahead of time by make_video.py. This program
only delivers the sheet of its stills: it copies keyframes.jpg, the
8-still sheet sampled from video.mp4, to the output directory as
entry.png and prints where it put it.
"""
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")


def main():
    sheet = os.path.join(HERE, "keyframes.jpg")
    target = os.path.join(OUT_DIR, "entry.png")
    os.makedirs(OUT_DIR, exist_ok=True)
    shutil.copyfile(sheet, target)
    print(target)


if __name__ == "__main__":
    main()
