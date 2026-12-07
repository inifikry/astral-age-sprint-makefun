#!/usr/bin/env python3
"""Build video.mp4 for the Astral Age Sprint entry.

Seven original stills become seven moving shots in a 60 second vertical
video (1080x1920, H.264 + AAC). Each still gets a slow Ken Burns move so
every frame of the video is a frame of a shot that plays, never a frozen
still. The ambient soundtrack is synthesized with ffmpeg alone: layered
sine pads plus soft chimes, no samples and nothing borrowed.

Run from this directory:  python3 make_video.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
FPS = 30
W, H = 1080, 1920
XFADE = 0.5

# (still file, raw seconds, ken-burns style)
SHOTS = [
    ("shots/media-generation-shot-0-opening-0-2f5b033f-699c-44e7-911c-67ac9b527f36.webp", 8, "zin"),
    ("shots/shot-1-path.webp", 8, "pan_r"),
    ("shots/shot-2-orb.webp", 8, "zout"),
    ("shots/media-generation-shot-3-temple-0-a025eb10-cb4f-4a4e-992e-4a60cb8ae601.webp", 8, "pan_u"),
    ("shots/shot-4-spell.webp", 8, "zin"),
    ("shots/media-generation-shot-5-sea-0-e218b813-4b07-4912-82bf-674c42fd48bf.webp", 8, "pan_l"),
    ("shots/shot-7-fixed.webp", 15, "zin_slow"),
]


def run(cmd, what):
    print("+", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout)
        print(r.stderr, file=sys.stderr)
        raise SystemExit(f"{what} failed")
    return r


def zoompan_filter(style, frames):
    """Slow Ken Burns move over one still. Input is scaled to 1296x2304
    first so zooming in to 1080x1920 never upscales past the source."""
    n = frames - 1
    if style == "zin":
        z = f"1+0.10*on/{n}"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    elif style == "zin_slow":
        z = f"1+0.08*on/{n}"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    elif style == "zout":
        z = f"1.10-0.10*on/{n}"
        x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)"
    elif style == "pan_r":
        z = "1.08"
        x = f"(iw-iw/zoom)*on/{n}"
        y = "(ih-ih/zoom)/2"
    elif style == "pan_l":
        z = "1.08"
        x = f"(iw-iw/zoom)*(1-on/{n})"
        y = "(ih-ih/zoom)/2"
    elif style == "pan_u":
        z = "1.08"
        x = "(iw-iw/zoom)/2"
        y = f"(ih-ih/zoom)*(1-on/{n})"
    return (
        f"scale=1296:2304,"
        f"zoompan=z='{z}':d={frames}:x='{x}':y='{y}':s={W}x{H}:fps={FPS}"
    )


def build_segments():
    os.makedirs(BUILD, exist_ok=True)
    paths = []
    for i, (still, secs, style) in enumerate(SHOTS):
        frames = secs * FPS
        out = os.path.join(BUILD, f"seg-{i}.mp4")
        run([
            "ffmpeg", "-v", "error", "-y",
            "-i", os.path.join(HERE, still),
            "-vf", zoompan_filter(style, frames),
            "-frames:v", str(frames),
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            out,
        ], f"segment {i}")
        paths.append(out)
    return paths


def build_video_only(segments):
    """Chain the segments with 0.5 s crossfades. Raw lengths sum to 63 s,
    six overlaps of 0.5 s give exactly 60 s."""
    out = os.path.join(BUILD, "video_only.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for p in segments:
        cmd += ["-i", p]
    total = 0.0
    filt = ""
    prev = "[0:v]"
    for i in range(1, len(segments)):
        total += SHOTS[i - 1][1]
        offset = total - i * XFADE
        filt += f"{prev}[{i}:v]xfade=transition=fade:duration={XFADE}:offset={offset}[x{i}];"
        prev = f"[x{i}]"
    filt = filt[:-1]  # drop trailing semicolon
    cmd += ["-filter_complex", filt, "-map", prev,
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", str(FPS), out]
    run(cmd, "xfade chain")
    return out


def build_audio():
    """Original ambient bed: four slow sine pads with a gentle tremolo,
    plus eight soft chime notes spread across the minute."""
    out = os.path.join(BUILD, "audio.m4a")
    cmd = ["ffmpeg", "-v", "error", "-y"]
    pad_freqs = [110.0, 164.81, 220.0, 277.18]
    for f in pad_freqs:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency={f}:duration=60"]
    chimes = [
        (523.25, 4000), (659.25, 11000), (783.99, 18000), (1046.50, 26000),
        (587.33, 33000), (698.46, 41000), (880.00, 48000), (1046.50, 55000),
    ]
    for f, _ in chimes:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency={f}:duration=2"]
    filt = ""
    labels = []
    for i in range(len(pad_freqs)):
        filt += f"[{i}:a]tremolo=f=0.1:d=0.5,volume=0.10[pad{i}];"
        labels.append(f"[pad{i}]")
    for j, (_, delay) in enumerate(chimes):
        k = len(pad_freqs) + j
        filt += (f"[{k}:a]adelay={delay}|{delay},"
                 f"afade=t=out:st=1.2:d=0.8,volume=0.16[ch{j}];")
        labels.append(f"[ch{j}]")
    n = len(labels)
    filt += "".join(labels) + f"amix=inputs={n}:normalize=0,"
    filt += "afade=t=in:st=0:d=2,afade=t=out:st=57:d=3,volume=0.9,"
    filt += "aresample=48000[aout]"
    cmd += ["-filter_complex", filt, "-map", "[aout]",
            "-c:a", "aac", "-b:a", "128k", out]
    run(cmd, "audio bed")
    return out


def mux(video, audio):
    out = os.path.join(HERE, "video.mp4")
    run([
        "ffmpeg", "-v", "error", "-y",
        "-i", video, "-i", audio,
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "copy",
        "-movflags", "+faststart", "-shortest", out,
    ], "mux")
    return out


def verify(path):
    r = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,width,height",
        "-show_entries", "format=duration,size",
        "-of", "json", path,
    ], capture_output=True, text=True)
    info = json.loads(r.stdout)
    streams = {(s["codec_type"], s["codec_name"]) for s in info["streams"]}
    video = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    dur = float(info["format"]["duration"])
    size = int(info["format"]["size"])
    print(f"video.mp4: {video['width']}x{video['height']}, "
          f"{dur:.2f}s, {size / 1048576:.1f} MiB, streams={sorted(streams)}")
    assert (video["width"], video["height"]) == (W, H), "wrong frame size"
    assert 59 <= dur <= 61, f"wrong duration {dur}"
    assert ("video", "h264") in streams, "no h264 stream"
    assert ("audio", "aac") in streams, "no aac stream"
    assert size < 100 * 1024 * 1024, "over 100 MiB"
    print("video.mp4 OK")


def main():
    segments = build_segments()
    video = build_video_only(segments)
    audio = build_audio()
    out = mux(video, audio)
    verify(out)


if __name__ == "__main__":
    main()
