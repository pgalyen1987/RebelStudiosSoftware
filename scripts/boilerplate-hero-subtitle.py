#!/usr/bin/env python3
"""Repaint the subtitle line on the boilerplate hero banner.

The banner shipped on 2026-09-08 read "License gate - settings - build tooling", which by
2026-12-07 contradicted the page directly under it: the kit's free plugin has no licence
gate, and putting one there is the near-miss that gets plugins rejected from wordpress.org.
No source file for the banner survives, so the text band is rebuilt from the image itself:
the background is a smooth gradient, so each column is interpolated between the clean rows
above and below the text, and the new line is drawn in the same face (DejaVu Sans, the
fallback the original was rendered with) at the measured size, colour and baselines. Face and size are not guessed: rendering the
ORIGINAL line back over the rebuilt band and diffing against the real pixels picks
Liberation Sans 28 (the Arial-metric fallback a Linux browser uses) at baselines 438/470.

    python3 scripts/boilerplate-hero-subtitle.py [--check]

--check re-measures the result instead of writing it.
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SRC = "images/products/wp-plugin-boilerplate/shot-1.png"
FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
BAND = (410, 480)          # rows to rebuild; measured clean above 411 and below 477
REF = ((400, 410), (480, 490))
X, BASELINES, SIZE = 85, (438, 470), 28
INK = (207, 215, 234)      # modal glyph colour of the original subtitle
LINES = ("One-command scaffolder · settings · build-to-zip.",
         "The free plugin has no licence gate. That is the point.")


def main(check=False):
    im = Image.open(SRC).convert("RGB")
    a = np.asarray(im).astype(float)
    (t0, t1), (b0, b1) = REF
    top, bot = a[t0:t1].mean(0), a[b0:b1].mean(0)        # per-column background, above and below
    y0, y1 = BAND
    for y in range(y0, y1):
        f = (y - (t0 + t1) / 2) / ((b0 + b1) / 2 - (t0 + t1) / 2)
        a[y] = top + (bot - top) * f
    out = Image.fromarray(np.rint(a).astype("uint8"))
    draw = ImageDraw.Draw(out)
    font = ImageFont.truetype(FONT, SIZE)
    for text, baseline in zip(LINES, BASELINES):
        draw.text((X, baseline), text, font=font, fill=INK, anchor="ls")
        right = X + draw.textlength(text, font=font)
        print(f"{right:7.1f}px  {text}")
        if right > 780:
            sys.exit("line runs into the artwork on the right; shorten it")
    if check:
        return
    out.save(SRC)
    print(f"wrote {SRC}")


if __name__ == "__main__":
    main("--check" in sys.argv)
