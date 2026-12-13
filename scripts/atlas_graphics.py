#!/usr/bin/env python3
"""Apply ATLAS editorial graphics to rendered map scenes.

The map remains the hero: a compact yellow chapter slug at the top and a
high-contrast fact card near the bottom, inspired by the supplied reference.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
YELLOW = (255, 207, 36, 255)
INK = (13, 18, 24, 238)
WHITE = (255, 255, 255, 255)
MUTED = (211, 220, 229, 255)

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def make_overlay(title, kicker, stat, detail, out):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Top editorial slug
    d.rounded_rectangle((54, 70, 1026, 232), radius=28, fill=YELLOW, outline=(20,20,20,255), width=5)
    d.text((88, 88), kicker.upper(), font=font(27, True), fill=(24,28,31,255))
    d.text((88, 127), title.upper(), font=font(48, True), fill=(10,14,18,255))
    # Small chapter marker
    d.rounded_rectangle((900, 91, 990, 145), radius=16, fill=(15,20,25,255))
    d.text((922, 99), "ATLAS", font=font(22, True), fill=YELLOW)
    # Lower fact card, designed to leave map visible
    d.rounded_rectangle((54, 1450, 1026, 1838), radius=30, fill=INK, outline=(255,255,255,215), width=3)
    d.text((92, 1490), stat, font=font(76, True), fill=YELLOW)
    d.text((94, 1600), detail, font=font(34, True), fill=WHITE)
    d.line((92, 1680, 988, 1680), fill=(255,255,255,100), width=2)
    d.text((94, 1710), "THE MAP IS NOT THE TERRITORY", font=font(25, True), fill=MUTED)
    d.text((94, 1760), "GEOGRAPHY • SCALE • PROJECTION", font=font(21), fill=MUTED)
    im.save(out)

def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: atlas_graphics.py input-scenes.json output-dir")
    config_path, outdir = Path(sys.argv[1]), Path(sys.argv[2])
    config = json.loads(config_path.read_text())
    outdir.mkdir(parents=True, exist_ok=True)
    scenes = [
        ("01_globe.mp4", "THE GREENLAND ILLUSION", "WHY MAPS MISLEAD", "2.17 MILLION km²", "GREENLAND'S REAL AREA"),
        ("02_africa.mp4", "THE TRUE SCALE", "GREENLAND vs AFRICA", "14× LARGER", "AFRICA COVERS ABOUT 30 MILLION km²"),
        ("03_mercator.mp4", "THE MERCATOR EFFECT", "WHY THE NORTH LOOKS HUGE", "POLEWARD = STRETCHED", "MERCATOR DISTORTS AREA"),
    ]
    for filename, title, kicker, stat, detail in scenes:
        src = outdir / filename
        if not src.exists():
            raise SystemExit(f"missing rendered scene: {src}")
        with tempfile.TemporaryDirectory() as td:
            overlay = Path(td) / "overlay.png"
            make_overlay(title, kicker, stat, detail, overlay)
            target = outdir / filename.replace(".mp4", "_atlas.mp4")
            subprocess.run([
                "ffmpeg", "-y", "-i", str(src), "-loop", "1", "-i", str(overlay),
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]",
                "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "19", "-c:a", "copy", "-shortest", str(target)
            ], check=True)
        target.replace(src)
        print(f"Styled {filename}")

if __name__ == "__main__":
    main()
