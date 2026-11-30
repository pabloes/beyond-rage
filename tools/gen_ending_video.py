"""Render both Wolx ending videos from the gpt-image stills and local masters."""

from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageOps


ASSETS = Path(__file__).resolve().parents[1] / "assets"
SIZE = (1280, 720)
FPS = 24
TRANSITION_SECONDS = 0.5
CLICK_FADE_SECONDS = 0.02
# Measured silent lead of each master, in whole frames so picture and audio shift
# together: ES music starts ~1.05 s, EN rises from ~2.45 s. The song plays from
# its real start at t=0; intro, touch and v01 share its first phrase.
MASTER_TRIM_FRAMES = {"es": 24, "en": 57}
OPENING_SHOTS = 3
# The owner asked to hold `touch` 2 s longer; v01 and v02 split what is left before v03.
TOUCH_EXTRA_FRAMES = 2 * FPS
VIGNETTE_INNER, VIGNETTE_OUTER = 0.5, 1.3  # elliptical radius (1 = frame edge midpoints)
WORK = Path(__file__).parent / ".ar44"
SHOTS = [
    "intro", "touch", *(f"v{i:02}" for i in range(1, 35)),
    "outro_1", "outro_2", "outro_3", "outro_4", "final",
]
MEMORY_SHOTS = {f"v{i:02}" for i in range(1, 25)}

# Estimated entrances from each master, in storyboard order. The opening
# attacks were checked in the spectrogram. Singing still needs lyric-by-lyric review.
# The first two and last boundaries also cover the instrumental picture beats.
CUTS = {
    "es": [
        0, 0.62,
        1.17, 5.97, 8.72, 11.43,
        14.10, 17.10, 19.80, 22.65,
        25.67, 28.60, 31.47, 34.37, 37.05, 40.02,
        42.84, 45.55, 48.30, 51.30,
        54.32, 57.22, 60.10, 62.98, 65.92, 68.82,
        71.62, 74.30, 77.15, 80.04,
        82.86, 85.72, 88.58, 91.48, 94.40, 97.28,
        102.05, 107.78, 113.52, 119.24, 125.62, 131.12,
    ],
    "en": [
        0, 1.70,
        2.78, 8.25, 12.18, 14.44,
        18.10, 22.24, 25.56, 29.65,
        34.55, 37.81, 41.07, 44.33, 47.60, 50.85,
        54.09, 57.35, 60.61, 63.87,
        66.87, 69.75, 72.63, 75.51, 78.39, 81.27,
        84.15, 87.03, 89.91, 92.79,
        95.67, 98.55, 101.43, 104.31, 107.19, 110.07,
        117.06, 124.42, 130.47, 137.60, 140.95, 142.96,
    ],
}


def render_still(shot, path):
    with Image.open(ASSETS / "images" / "ending" / f"{shot}.jpg") as original:
        image = ImageOps.fit(original.convert("RGB"), SIZE, Image.Resampling.LANCZOS)
    if shot in MEMORY_SHOTS:
        # Wide smoothstep falloff on a frame-shaped ellipse: corners go dark, no hard edge.
        y, x = np.mgrid[0:SIZE[1], 0:SIZE[0]]
        radius = np.hypot((x + 0.5) / (SIZE[0] / 2) - 1, (y + 0.5) / (SIZE[1] / 2) - 1)
        t = np.clip((radius - VIGNETTE_INNER) / (VIGNETTE_OUTER - VIGNETTE_INNER), 0, 1)
        light = 0.06 + 0.94 * (1 - t * t * (3 - 2 * t))
        image = Image.fromarray((np.asarray(image) * light[..., None]).round().astype(np.uint8))
    image.save(path)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


def render(lang, folder):
    trim = MASTER_TRIM_FRAMES[lang]
    # From v02 on, every cut keeps its master time minus the trim (whole frames).
    shifted = [round(t * FPS) - trim for t in CUTS[lang][OPENING_SHOTS:]]
    touch_end = round(shifted[0] * 2 / OPENING_SHOTS) + TOUCH_EXTRA_FRAMES
    cuts = [0, round(shifted[0] / OPENING_SHOTS), touch_end,
            (touch_end + shifted[1]) // 2, *shifted[1:]]
    clips = []
    previous = None
    for index, (shot, start, end) in enumerate(zip(SHOTS, cuts[:-1], cuts[1:], strict=True)):
        still, clip = folder / f"{shot}.png", folder / f"{lang}_{index:02}.mp4"
        frames = end - start
        if not still.exists():
            render_still(shot, still)
        inputs = ["-framerate", FPS, "-i", still]
        filters = ["[0:v]loop=loop=-1:size=1[current]"]
        if previous is None:
            filters.append("[current]fade=t=in:s=0:n=10[picture]")
        else:
            inputs += ["-framerate", FPS, "-i", previous]
            length = min(TRANSITION_SECONDS, (frames - 1) / FPS)
            filters.append("[1:v]loop=loop=-1:size=1[previous]")
            filters.append(
                f"[current][previous]blend=all_expr='A*T/{length}+B*(1-T/{length})'"
                f":enable='lt(t,{length})'[picture]"
            )
        finish = "format=yuv420p"
        if shot == "final":
            finish += f",fade=t=out:s={max(0, frames - 25)}:n=24"
        filters.append(f"[picture]{finish}[video]")
        ffmpeg(*inputs, "-filter_complex_threads", 2, "-filter_complex", ";".join(filters),
               "-map", "[video]", "-frames:v", frames, "-an", "-c:v", "libx264", "-crf", 20,
               "-threads", 3, "-preset", "fast", clip)
        clips.append(f"file {clip.name}")
        previous = still
    manifest = folder / f"{lang}.ffconcat"
    manifest.write_text("\n".join(clips) + "\n")
    output = folder / f"ending_{lang}.mp4"
    master = ASSETS / "audio" / f"end_{lang}.mp3"
    ffmpeg("-f", "concat", "-i", manifest, "-i", master,
           "-filter_complex", f"[1:a]atrim=start={trim / FPS:.6f},asetpts=PTS-STARTPTS,"
           f"afade=t=in:d={CLICK_FADE_SECONDS}[audio]",
           "-map", "0:v:0", "-map", "[audio]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
           "-movflags", "+faststart", "-shortest", output)
    return output


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="ending-", dir=WORK) as folder:
        outputs = [render(lang, Path(folder)) for lang in CUTS]
        for output in outputs:
            shutil.copyfile(output, ASSETS / "video" / output.name)
