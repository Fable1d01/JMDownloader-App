#!/usr/bin/env python3
"""为 JMDownloader 生成 Windows 应用图标。

绘制一个带下载箭头和 "JM" 字标的青色圆角方块，然后将多分辨率的 .ico
写入 Flutter Windows runner 的资源目录。

在 worker venv 中（它装有 Pillow）从仓库根目录运行：
    services/jm_worker/.venv/Scripts/python.exe scripts/make_icon.py

每当品牌标识变更时重新运行；它覆盖生成的 .ico 就是 runner 通过
Runner.rc（IDI_APP_ICON）编译进去的图标。
"""
from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont

# 母版画布先画得很大，再缩放到每个图标尺寸，这样边缘
# 保持平滑。青色与应用的 Material 种子色（Colors.teal）一致。
MASTER = 1024
TEAL = (0, 121, 107, 255)
TEAL_DARK = (0, 77, 64, 255)
WHITE = (255, 255, 255, 255)

# Windows 在 .ico 中期望的尺寸；资源管理器/任务栏会挑选合适的那个。
ICO_SIZES = [16, 24, 32, 48, 64, 128, 256]

OUT = os.path.join(
    os.path.dirname(__file__),
    "..",
    "apps",
    "flutter_desktop",
    "windows",
    "runner",
    "resources",
    "app_icon.ico",
)


def _load_font(size: int) -> ImageFont.FreeTypeFont:
    # 优先使用粗体系统字体；不可用时回退到 Pillow 的默认字体。
    for name in ("arialbd.ttf", "Arialbd.ttf", "seguisb.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _vertical_gradient(size: int, top: tuple, bottom: tuple) -> Image.Image:
    grad = Image.new("RGBA", (size, size))
    px = grad.load()
    for y in range(size):
        t = y / (size - 1)
        px_row = tuple(
            round(top[i] + (bottom[i] - top[i]) * t) for i in range(4)
        )
        for x in range(size):
            px[x, y] = px_row
    return grad


def draw_master() -> Image.Image:
    img = Image.new("RGBA", (MASTER, MASTER), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 带淡淡青色渐变的圆角背景方块。
    margin = MASTER // 12
    radius = MASTER // 5
    tile_box = (margin, margin, MASTER - margin, MASTER - margin)

    mask = Image.new("L", (MASTER, MASTER), 0)
    ImageDraw.Draw(mask).rounded_rectangle(tile_box, radius=radius, fill=255)
    gradient = _vertical_gradient(MASTER, TEAL, TEAL_DARK)
    img.paste(gradient, (0, 0), mask)

    # 下载箭头：一条竖直的箭杆、一个 V 形箭头，以及一条底部托盘。
    cx = MASTER // 2
    stem_w = MASTER // 9
    stem_top = MASTER * 0.30
    stem_bottom = MASTER * 0.58
    draw.rounded_rectangle(
        (cx - stem_w // 2, stem_top, cx + stem_w // 2, stem_bottom),
        radius=stem_w // 2,
        fill=WHITE,
    )

    head_half = MASTER // 6
    head_top = MASTER * 0.52
    head_tip = MASTER * 0.70
    draw.polygon(
        [
            (cx - head_half, head_top),
            (cx + head_half, head_top),
            (cx, head_tip),
        ],
        fill=WHITE,
    )

    tray_w = MASTER // 3
    tray_h = MASTER // 12
    tray_y = MASTER * 0.74
    draw.rounded_rectangle(
        (cx - tray_w // 2, tray_y, cx + tray_w // 2, tray_y + tray_h),
        radius=tray_h // 2,
        fill=WHITE,
    )

    # 靠近方块顶部的 "JM" 字标。
    font = _load_font(MASTER // 5)
    text = "JM"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(
        (cx - tw // 2 - bbox[0], MASTER * 0.20 - th // 2 - bbox[1]),
        text,
        font=font,
        fill=WHITE,
    )

    return img


def main() -> None:
    master = draw_master()
    frames = [
        master.resize((s, s), Image.LANCZOS) for s in ICO_SIZES
    ]
    out_path = os.path.abspath(OUT)
    # 传入 sizes= 时，Pillow 会把所有提供的尺寸都写入同一个 .ico。
    frames[-1].save(
        out_path,
        format="ICO",
        sizes=[(s, s) for s in ICO_SIZES],
        append_images=frames[:-1],
    )
    print(f">> wrote {out_path}")


if __name__ == "__main__":
    main()
