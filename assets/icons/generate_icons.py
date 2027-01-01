#!/usr/bin/env python3
"""투자마블 · 김사원 스튜디오 커스텀 런처 아이콘 생성기 (v4.1.7).

원본: downloads/kimsawon_logo_B.png (다크 에메랄드 배경 + 금색 타이/다이아몬드 크레스트 + 하단 텍스트)
출력: assets/icons/mipmap-<density>/{ic_launcher,ic_launcher_round,ic_launcher_foreground}.png

  · ic_launcher.png            — 레거시(API 24~25) 둥근 사각형 아이콘 (48..192px)
  · ic_launcher_round.png      — 원형 아이콘
  · ic_launcher_foreground.png — 어댑티브 아이콘 포그라운드(108dp 캔버스, 투명 배경, 66dp 안전영역 안에 크레스트)

assets/icons/ 의 PNG 는 커밋해 두고, scripts/patch_android_build.py 가 CI 에서
android/app/src/main/res/mipmap-<density>/ 로 복사한다.
"""
from __future__ import annotations

import pathlib

import numpy as np
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
SRC_LOGO = HERE / "kimsawon_logo_B.png"

BG_COLOR = (5, 32, 20)  # #052014 — 딥 에메랄드 (로고 배경과 동일 톤)

# (density, launcher_px, foreground_px) — Android 런처 아이콘 표준 크기
DENSITIES = (
    ("mdpi", 48, 108),
    ("hdpi", 72, 162),
    ("xhdpi", 96, 216),
    ("xxhdpi", 144, 324),
    ("xxxhdpi", 192, 432),
)

CREST_SAFE_LUM = (23.0, 190.0)  # 배경 휘도 → 금색 휘도 (알파 추출용)


def load_crest() -> Image.Image:
    """로고에서 금색 크레스트만 투명 배경 RGBA 로 잘라낸다 (하단 'KIM SAWON STUDIO' 텍스트 제외)."""
    im = Image.open(SRC_LOGO).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    lum = 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
    bg_lum, gold_lum = CREST_SAFE_LUM
    alpha = np.clip((lum - bg_lum) / (gold_lum - bg_lum), 0.0, 1.0)
    alpha[745:, :] = 0.0  # 하단 로고 텍스트 제거
    ys, xs = np.nonzero(alpha > 0.35)
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    # 정사각형 크롭 (크레스트 중심)
    cx, cy = (x0 + x1 + 1) / 2.0, (y0 + y1 + 1) / 2.0
    side = max(x1 - x0 + 1, y1 - y0 + 1) * 1.04
    half = side / 2.0
    sx0, sy0 = int(round(cx - half)), int(round(cy - half))
    sx1, sy1 = int(round(cx + half)), int(round(cy + half))
    # 경계 보정
    sx0 = max(0, sx0); sy0 = max(0, sy0)
    sx1 = min(im.width, sx1); sy1 = min(im.height, sy1)
    rgb = a[sy0:sy1, sx0:sx1].astype(np.uint8)
    al = (alpha[sy0:sy1, sx0:sx1] * 255.0).clip(0, 255).astype(np.uint8)
    rgba = np.dstack([rgb, al])
    crest = Image.fromarray(rgba, "RGBA")
    # 정사각형으로 패딩 (투명)
    s = max(crest.width, crest.height)
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    canvas.paste(crest, ((s - crest.width) // 2, (s - crest.height) // 2))
    return canvas


def fit_crest(crest: Image.Image, box_px: int) -> Image.Image:
    """크레스트 정사각 크롭을 box_px 정사각형에 맞춰 Lanczos 리사이즈."""
    return crest.resize((box_px, box_px), Image.LANCZOS)


def make_legacy(crest: Image.Image, size: int, round_shape: bool, crest_frac: float) -> Image.Image:
    """레거시 런처 아이콘 (둥근 사각형 또는 원형) — 배경 위에 크레스트 합성."""
    ss = 4  # supersampling
    big = size * ss
    icon = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    bg = Image.new("RGBA", (big, big), BG_COLOR + (255,))
    mask = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(mask)
    if round_shape:
        d.ellipse((0, 0, big - 1, big - 1), fill=255)
    else:
        r = int(big * 0.22)
        d.rounded_rectangle((0, 0, big - 1, big - 1), radius=r, fill=255)
    icon.paste(bg, (0, 0), mask)
    box = int(big * crest_frac)
    c = fit_crest(crest, box)
    icon.alpha_composite(c, ((big - box) // 2, (big - box) // 2))
    return icon.resize((size, size), Image.LANCZOS)


def make_foreground(crest: Image.Image, size: int) -> Image.Image:
    """어댑티브 포그라운드: 투명 캔버스에 크레스트를 안전영역(66/108 ≈ 61%) 안에 중앙 배치."""
    ss = 2
    big = size * ss
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    box = int(round(big * 0.58))
    c = fit_crest(crest, box)
    canvas.alpha_composite(c, ((big - box) // 2, (big - box) // 2))
    return canvas.resize((size, size), Image.LANCZOS)


def main() -> None:
    crest = load_crest()
    print(f"[icons] crest crop {crest.size}")
    for density, launcher_px, fg_px in DENSITIES:
        out_dir = HERE / f"mipmap-{density}"
        out_dir.mkdir(parents=True, exist_ok=True)
        make_legacy(crest, launcher_px, round_shape=False, crest_frac=0.74).save(out_dir / "ic_launcher.png")
        make_legacy(crest, launcher_px, round_shape=True, crest_frac=0.66).save(out_dir / "ic_launcher_round.png")
        make_foreground(crest, fg_px).save(out_dir / "ic_launcher_foreground.png")
        print(f"[icons] mipmap-{density}: ic_launcher {launcher_px}px · round {launcher_px}px · foreground {fg_px}px")


if __name__ == "__main__":
    main()
