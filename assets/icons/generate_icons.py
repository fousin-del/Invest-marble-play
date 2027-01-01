#!/usr/bin/env python3
"""투자마블 · D안(김사원 + 황금 주사위) 커스텀 런처 아이콘 생성기 (v4.2.2).

원본: assets/icons/icon_kim_dice_D_ultra.png (512×512 정사각 일러스트 원본)
출력: assets/icons/mipmap-<density>/{ic_launcher,ic_launcher_round,ic_launcher_foreground}.png

  · ic_launcher.png            — 레거시(API 24~25) 둥근 사각형 아이콘 (48..192px)
  · ic_launcher_round.png      — 원형 아이콘
  · ic_launcher_foreground.png — 어댑티브 아이콘 포그라운드(108dp 캔버스, 투명 배경,
                                  아트를 캔버스의 66%로 축소해 66dp 안전영역 안에 얼굴+주사위 중앙 배치)

assets/icons/ 의 PNG 는 커밋해 두고, scripts/patch_android_build.py 가 CI 에서
android/app/src/main/res/mipmap-<density>/ 로 복사한다.
"""
from __future__ import annotations

import pathlib

from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
SRC_ICON = HERE / "icon_kim_dice_D_ultra.png"

# (density, launcher_px, foreground_px) — Android 런처 아이콘 표준 크기
DENSITIES = (
    ("mdpi", 48, 108),
    ("hdpi", 72, 162),
    ("xhdpi", 96, 216),
    ("xxhdpi", 144, 324),
    ("xxxhdpi", 192, 432),
)

# 어댑티브 포그라운드: 108dp 캔버스 안에서 아트가 차지하는 비율.
# 0.66 → 71.3dp (가시 영역 72dp 를 거의 채우고, 얼굴·주사위는 66dp 안전원 안에 들어온다).
FOREGROUND_ART_FRAC = 0.66
# 레거시 아이콘 둥근 모서리 반경 비율 (기존 스타일 유지)
LEGACY_CORNER_FRAC = 0.22


def load_art() -> Image.Image:
    im = Image.open(SRC_ICON).convert("RGB")
    if im.size != (512, 512):
        im = im.resize((512, 512), Image.LANCZOS)
    return im


def masked_icon(art: Image.Image, size: int, round_shape: bool) -> Image.Image:
    """전체 아트를 size 로 리사이즈하고 둥근 사각형/원형 마스크를 씌운다 (모서리 투명)."""
    ss = 4
    big = size * ss
    scaled = art.resize((big, big), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(mask)
    if round_shape:
        d.ellipse((0, 0, big - 1, big - 1), fill=255)
    else:
        r = int(big * LEGACY_CORNER_FRAC)
        d.rounded_rectangle((0, 0, big - 1, big - 1), radius=r, fill=255)
    scaled.putalpha(mask)
    return scaled.resize((size, size), Image.LANCZOS)


def make_foreground(art: Image.Image, size: int) -> Image.Image:
    """어댑티브 포그라운드: 투명 108dp 캔버스 중앙에 아트를 66% 크기로 배치.

    아트 네 모서리는 부드럽게 페더링해 어댑티브 배경색(#1b3237)과 자연스럽게 이어진다.
    """
    ss = 2
    big = size * ss
    canvas = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    box = int(round(big * FOREGROUND_ART_FRAC))
    c = art.resize((box, box), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (box, box), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, box - 1, box - 1), radius=int(box * 0.10), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(int(box * 0.035)))
    c.putalpha(mask)
    canvas.alpha_composite(c, ((big - box) // 2, (big - box) // 2))
    return canvas.resize((size, size), Image.LANCZOS)


def main() -> None:
    art = load_art()
    print(f"[icons] D안 원본 {art.size} → mipmap 5종 생성")
    for density, launcher_px, fg_px in DENSITIES:
        out_dir = HERE / f"mipmap-{density}"
        out_dir.mkdir(parents=True, exist_ok=True)
        masked_icon(art, launcher_px, round_shape=False).save(out_dir / "ic_launcher.png")
        masked_icon(art, launcher_px, round_shape=True).save(out_dir / "ic_launcher_round.png")
        make_foreground(art, fg_px).save(out_dir / "ic_launcher_foreground.png")
        print(f"[icons] mipmap-{density}: ic_launcher {launcher_px}px · round {launcher_px}px · foreground {fg_px}px")


if __name__ == "__main__":
    main()
