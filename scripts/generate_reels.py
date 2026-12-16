"""
NöbetMatik v2.4.1 Beta — Instagram Reels / YouTube Shorts Tanıtım Videosu (1080x1920, 30 fps, H.264) ve Kapak Görseli Üreticisi.
%100 anonim ATATÜRK ORTAOKULU ekran görüntülerini kullanır.
Çıktılar:
  - dist/NobetMatik_v2.4.1_Reels.mp4
  - dist/NobetMatik_v2.4.1_Reels_Kapak.png
  (ve kolay paylaşım için Masaüstü kopyaları)
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT_DIR / "dist"
SCREENSHOTS_DIR = ROOT_DIR / "docs" / "screenshots"
ICON_PATH = ROOT_DIR / "assets" / "app_icon.png"

WIDTH = 1080
HEIGHT = 1920
FPS = 30

# Editorial / Swiss Institutional renk paleti
COLOR_NAVY = (13, 27, 54)
COLOR_NAVY_CARD = (22, 41, 79)
COLOR_PAPER = (246, 244, 238)
COLOR_WHITE = (255, 255, 255)
COLOR_INK = (13, 27, 54)
COLOR_SLATE = (67, 81, 102)
COLOR_MUTED = (100, 116, 139)
COLOR_BLUE = (29, 78, 216)
COLOR_BLUE_LIGHT = (239, 246, 255)
COLOR_BLUE_BORDER = (191, 219, 254)
COLOR_EMERALD = (4, 120, 87)
COLOR_EMERALD_SOFT = (236, 253, 245)
COLOR_AMBER = (180, 83, 9)
COLOR_AMBER_SOFT = (254, 243, 199)
COLOR_BORDER = (210, 203, 188)


def _load_font(filename: str, size: int) -> ImageFont.FreeTypeFont:
    font_path = Path(r"C:\Windows\Fonts") / filename
    if not font_path.exists():
        font_path = Path(r"C:\Windows\Fonts\segoeui.ttf")
    return ImageFont.truetype(str(font_path), size=size)


FONTS = {
    "black_72": _load_font("seguibl.ttf", 72),
    "black_64": _load_font("seguibl.ttf", 64),
    "bold_54": _load_font("segoeuib.ttf", 54),
    "bold_46": _load_font("segoeuib.ttf", 46),
    "bold_40": _load_font("segoeuib.ttf", 40),
    "bold_36": _load_font("segoeuib.ttf", 36),
    "bold_30": _load_font("segoeuib.ttf", 30),
    "semi_34": _load_font("seguisb.ttf", 34),
    "semi_28": _load_font("seguisb.ttf", 28),
    "semi_25": _load_font("seguisb.ttf", 25),
    "reg_32": _load_font("segoeui.ttf", 32),
    "reg_28": _load_font("segoeui.ttf", 28),
    "reg_24": _load_font("segoeui.ttf", 24),
}


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur = ""
    for w in words:
        trial = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), trial, font=font)
        if (bbox[2] - bbox[0]) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_multiline(
    draw: ImageDraw.ImageDraw,
    xy: Tuple[int, int],
    lines: List[str],
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, ...],
    line_gap: int = 12,
    align: str = "left",
    max_width: int = 900,
) -> int:
    x, y = xy
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        lx = x + (max_width - w) // 2 if align == "center" else x
        draw.text((lx, y), line, font=font, fill=fill)
        y += h + line_gap
    return y


def make_grid_background(dark: bool) -> Image.Image:
    base_color = COLOR_NAVY if dark else COLOR_PAPER
    grid_color = (26, 46, 86) if dark else (235, 230, 218)
    img = Image.new("RGB", (WIDTH, HEIGHT), base_color)
    draw = ImageDraw.Draw(img)
    step = 54 if dark else 48
    for x in range(0, WIDTH, step):
        draw.line([(x, 0), (x, HEIGHT)], fill=grid_color, width=1)
    for y in range(0, HEIGHT, step):
        draw.line([(0, y), (WIDTH, y)], fill=grid_color, width=1)

    # Üstte hafif vurgu şeridi
    accent_bar = (29, 78, 216) if dark else (29, 78, 216)
    draw.rectangle([0, 0, WIDTH, 10], fill=accent_bar)
    return img


BG_NAVY = make_grid_background(dark=True)
BG_PAPER = make_grid_background(dark=False)


def paste_alpha(canvas: Image.Image, overlay: Image.Image, xy: Tuple[int, int] = (0, 0), opacity: float = 1.0) -> None:
    if opacity <= 0.0:
        return
    if opacity < 1.0:
        ov = overlay.copy()
        alpha = ov.getchannel("A").point(lambda a: int(a * opacity))
        ov.putalpha(alpha)
        canvas.alpha_composite(ov, dest=xy)
    else:
        canvas.alpha_composite(overlay, dest=xy)


def build_pill_layer(
    text: str,
    bg: Tuple[int, int, int],
    fg: Tuple[int, int, int],
    border: Optional[Tuple[int, int, int]] = None,
    font_key: str = "semi_25",
    pad_x: int = 24,
    pad_y: int = 12,
    check_color: Optional[Tuple[int, int, int]] = None,
) -> Image.Image:
    font = FONTS[font_key]
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = dummy.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    icon_space = 30 if check_color else 0
    w = tw + pad_x * 2 + icon_space
    h = th + pad_y * 2 + 4
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(
        [0, 0, w - 1, h - 1],
        radius=h // 2,
        fill=(*bg, 255),
        outline=(*border, 255) if border else None,
        width=2 if border else 0,
    )
    if check_color:
        cx, cy = pad_x + 2, h // 2
        d.line(
            [(cx, cy + 1), (cx + 6, cy + 7), (cx + 17, cy - 6)],
            fill=(*check_color, 255),
            width=4,
            joint="curve",
        )
    d.text((pad_x + icon_space - bbox[0], pad_y - bbox[1]), text, font=font, fill=(*fg, 255))
    return layer


def build_window_card(
    shot_img: Image.Image,
    title: str,
    zoom: float,
    pan_xy: Tuple[float, float],
    card_w: int = 948,
) -> Image.Image:
    """Ken Burns kırpmalı editöryal tarayıcı çerçevesi oluşturur."""
    bar_h = 46
    sw, sh = shot_img.size
    crop_w = int(sw / zoom)
    crop_h = int(sh / zoom)
    max_x = max(0, sw - crop_w)
    max_y = max(0, sh - crop_h)
    cx = int(max_x * pan_xy[0])
    cy = int(max_y * pan_xy[1])
    cropped = shot_img.crop((cx, cy, cx + crop_w, cy + crop_h))

    img_h = int(card_w * sh / sw)
    resized = cropped.resize((card_w, img_h), Image.Resampling.LANCZOS)

    total_h = bar_h + img_h
    pad = 28  # gölge payı
    outer = Image.new("RGBA", (card_w + pad * 2, total_h + pad * 2), (0, 0, 0, 0))

    # Gölge katmanı
    shadow = Image.new("RGBA", outer.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([pad, pad + 10, pad + card_w, pad + total_h + 10], radius=20, fill=(13, 27, 54, 64))
    shadow = shadow.filter(ImageFilter.GaussianBlur(16))
    outer.alpha_composite(shadow)

    # Kart içeriği (maskelenmiş köşeler)
    card = Image.new("RGBA", (card_w, total_h), (*COLOR_WHITE, 255))
    cd = ImageDraw.Draw(card)
    cd.rectangle([0, 0, card_w, bar_h], fill=(241, 239, 232, 255))
    cd.line([(0, bar_h), (card_w, bar_h)], fill=(*COLOR_BORDER, 255), width=2)
    # Pencere noktaları
    for i, dot_col in enumerate([(220, 38, 38), (245, 158, 11), (16, 185, 129)]):
        dx = 22 + i * 22
        cd.ellipse([dx, 16, dx + 13, 29], fill=(*dot_col, 210))
    cd.text((98, 11), title, font=FONTS["reg_24"], fill=(*COLOR_SLATE, 255))
    card.paste(resized, (0, bar_h))

    mask = Image.new("L", (card_w, total_h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, card_w - 1, total_h - 1], radius=18, fill=255)
    card_masked = Image.new("RGBA", (card_w, total_h), (0, 0, 0, 0))
    card_masked.paste(card, (0, 0), mask)

    # Kenarlık çiz
    border_layer = Image.new("RGBA", (card_w, total_h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(border_layer)
    bd.rounded_rectangle([0, 0, card_w - 1, total_h - 1], radius=18, outline=(185, 178, 162, 255), width=2)
    card_masked.alpha_composite(border_layer)

    outer.alpha_composite(card_masked, dest=(pad, pad))
    return outer


def draw_progress_and_chrome(canvas: Image.Image, progress: float, dark: bool) -> None:
    d = ImageDraw.Draw(canvas)
    track_col = (44, 66, 110, 255) if dark else (222, 216, 203, 255)
    fill_col = (96, 165, 250, 255) if dark else (*COLOR_BLUE, 255)
    bar_x0, bar_x1, bar_y = 66, WIDTH - 66, 118
    d.rounded_rectangle([bar_x0, bar_y, bar_x1, bar_y + 8], radius=4, fill=track_col)
    fill_w = max(12, int((bar_x1 - bar_x0) * max(0.0, min(1.0, progress))))
    d.rounded_rectangle([bar_x0, bar_y, bar_x0 + fill_w, bar_y + 8], radius=4, fill=fill_col)

    brand_col = (203, 213, 225, 255) if dark else (*COLOR_SLATE, 255)
    d.text((66, 140), "NöbetMatik v2.4.1 Beta", font=FONTS["semi_25"], fill=brand_col)


def render_hook_scene(local_t: float, duration: float, progress: float) -> Image.Image:
    canvas = BG_NAVY.convert("RGBA")
    draw_progress_and_chrome(canvas, progress, dark=True)

    # 1. Kırmızı/Kehribar uyarı rozeti
    p1 = ease_out_cubic(local_t / 0.45)
    badge = build_pill_layer("SAAT 08:20  •  OKUL İDARESİ", bg=(220, 38, 38), fg=COLOR_WHITE, font_key="bold_30")
    paste_alpha(canvas, badge, (66, int(290 + 28 * (1 - p1))), p1)

    # 2. Ana kanca metni
    p2 = ease_out_cubic((local_t - 0.15) / 0.55)
    if p2 > 0:
        txt_layer = Image.new("RGBA", (WIDTH, 900), (0, 0, 0, 0))
        td = ImageDraw.Draw(txt_layer)
        lines1 = wrap_text(td, "Öğretmen sabah raporlu aradı.", FONTS["black_72"], 920)
        next_y = draw_multiline(td, (66, 0), lines1, FONTS["black_72"], (*COLOR_WHITE, 255), line_gap=16)

        p3 = ease_out_cubic((local_t - 0.65) / 0.55)
        if p3 > 0:
            lines2 = wrap_text(td, "Hangi nöbetçinin o saat dersi boş?", FONTS["bold_54"], 920)
            next_y = draw_multiline(
                td,
                (66, next_y + 34),
                lines2,
                FONTS["bold_54"],
                (147, 197, 253, int(255 * p3)),
                line_gap=14,
            )

        p4 = ease_out_cubic((local_t - 1.25) / 0.55)
        if p4 > 0:
            card_box = Image.new("RGBA", (WIDTH, 220), (0, 0, 0, 0))
            cd = ImageDraw.Draw(card_box)
            cd.rounded_rectangle(
                [66, 0, 960, 170],
                radius=18,
                fill=(*COLOR_NAVY_CARD, int(255 * p4)),
                outline=(59, 130, 246, int(190 * p4)),
                width=2,
            )
            cd.text((100, 34), "Excel'de boş ders aramayı bırakın.", font=FONTS["bold_36"], fill=(255, 255, 255, int(255 * p4)))
            cd.text(
                (100, 92),
                "NöbetMatik saniyeler içinde çözer.",
                font=FONTS["semi_28"],
                fill=(110, 231, 183, int(255 * p4)),
            )
            paste_alpha(canvas, card_box, (0, int(900 + 26 * (1 - p4))), 1.0)

        paste_alpha(canvas, txt_layer, (0, int(410 + 30 * (1 - p2))), p2)

    return canvas.convert("RGB")


def render_feature_scene(
    local_t: float,
    duration: float,
    progress: float,
    kicker: str,
    headline: str,
    subline: str,
    shot_img: Image.Image,
    window_title: str,
    pills: List[str],
    zoom_start: float,
    zoom_end: float,
    pan_start: Tuple[float, float],
    pan_end: Tuple[float, float],
    accent_new: bool = False,
) -> Image.Image:
    canvas = BG_PAPER.convert("RGBA")
    draw_progress_and_chrome(canvas, progress, dark=False)

    # Kicker rozeti
    p1 = ease_out_cubic(local_t / 0.40)
    pill_bg = COLOR_AMBER_SOFT if accent_new else COLOR_BLUE_LIGHT
    pill_fg = COLOR_AMBER if accent_new else COLOR_BLUE
    pill_bd = (245, 158, 11) if accent_new else COLOR_BLUE_BORDER
    badge = build_pill_layer(kicker, bg=pill_bg, fg=pill_fg, border=pill_bd, font_key="bold_30")
    paste_alpha(canvas, badge, (66, int(218 + 20 * (1 - p1))), p1)

    # Başlık + alt açıklama
    p2 = ease_out_cubic((local_t - 0.10) / 0.45)
    if p2 > 0:
        head_layer = Image.new("RGBA", (WIDTH, 420), (0, 0, 0, 0))
        hd = ImageDraw.Draw(head_layer)
        h_lines = wrap_text(hd, headline, FONTS["black_64"], 930)
        ny = draw_multiline(hd, (66, 0), h_lines, FONTS["black_64"], (*COLOR_INK, 255), line_gap=12)
        s_lines = wrap_text(hd, subline, FONTS["reg_32"], 920)
        draw_multiline(hd, (66, ny + 18), s_lines, FONTS["reg_32"], (*COLOR_SLATE, 255), line_gap=10)
        paste_alpha(canvas, head_layer, (0, int(300 + 24 * (1 - p2))), p2)

    # Ekran görüntüsü çerçevesi (Ken Burns)
    p3 = ease_out_cubic((local_t - 0.22) / 0.55)
    if p3 > 0:
        k_t = min(1.0, local_t / max(0.1, duration))
        zoom = zoom_start + (zoom_end - zoom_start) * k_t
        px = pan_start[0] + (pan_end[0] - pan_start[0]) * k_t
        py = pan_start[1] + (pan_end[1] - pan_start[1]) * k_t
        card = build_window_card(shot_img, window_title, zoom=zoom, pan_xy=(px, py), card_w=948)
        card_x = (WIDTH - card.width) // 2
        card_y = int(680 + 36 * (1 - p3))
        paste_alpha(canvas, card, (card_x, card_y), p3)

    # Alt özellik rozetleri (güvenli alanda: y=1355..1520, x<=920)
    p4 = ease_out_cubic((local_t - 0.48) / 0.50)
    if p4 > 0:
        cur_x, cur_y = 66, int(1360 + 20 * (1 - p4))
        for pill_text in pills:
            pl = build_pill_layer(
                pill_text,
                bg=COLOR_WHITE,
                fg=COLOR_INK,
                border=COLOR_BORDER,
                font_key="semi_28",
                pad_x=22,
                pad_y=12,
                check_color=COLOR_EMERALD,
            )
            if cur_x + pl.width > 930:
                cur_x = 66
                cur_y += pl.height + 14
            paste_alpha(canvas, pl, (cur_x, cur_y), p4)
            cur_x += pl.width + 14

    return canvas.convert("RGB")


def render_cta_scene(
    local_t: float,
    duration: float,
    progress: float,
    icon_img: Image.Image,
    platform: str = "instagram",
) -> Image.Image:
    canvas = BG_NAVY.convert("RGBA")
    draw_progress_and_chrome(canvas, progress, dark=True)

    p1 = ease_out_cubic(local_t / 0.45)
    icon_resized = icon_img.resize((132, 132), Image.Resampling.LANCZOS)
    paste_alpha(canvas, icon_resized, (66, int(290 + 24 * (1 - p1))), p1)

    p2 = ease_out_cubic((local_t - 0.12) / 0.50)
    if p2 > 0:
        txt_layer = Image.new("RGBA", (WIDTH, 920), (0, 0, 0, 0))
        td = ImageDraw.Draw(txt_layer)
        td.text((66, 0), "NöbetMatik v2.4.1 Beta", font=FONTS["black_72"], fill=(*COLOR_WHITE, 255))
        lines = wrap_text(td, "Okul idarecileri için tamamen ücretsiz.", FONTS["bold_46"], 910)
        ny = draw_multiline(td, (66, 108), lines, FONTS["bold_46"], (110, 231, 183, 255), line_gap=12)

        sub = wrap_text(
            td,
            "Kurulum gerektirmez • Tek klasörden çalışır • Veriler yalnızca okul bilgisayarınızda kalır",
            FONTS["reg_32"],
            910,
        )
        draw_multiline(td, (66, ny + 26), sub, FONTS["reg_32"], (203, 213, 225, 255), line_gap=12)
        paste_alpha(canvas, txt_layer, (0, int(465 + 24 * (1 - p2))), p2)

    p3 = ease_out_cubic((local_t - 0.45) / 0.50)
    if p3 > 0:
        cta_box = Image.new("RGBA", (WIDTH, 320), (0, 0, 0, 0))
        cd = ImageDraw.Draw(cta_box)
        if platform == "youtube":
            btn_text = "Ücretsiz İndirme Linki Açıklamada"
            sub_text = "Açıklama ve sabitlenmiş yorumdaki bağlantıya dokunun"
            foot_text = "NöbetMatik  •  Açık Kaynak Masaüstü Uygulaması"
            btn_font = FONTS["bold_40"]
        else:
            btn_text = "Ücretsiz İndirme Linki Profilde"
            sub_text = "Biyografideki bağlantıya dokunun"
            foot_text = "@nobetmatik  •  Açık Kaynak Masaüstü Uygulaması"
            btn_font = FONTS["bold_46"]

        cd.rounded_rectangle([66, 0, 956, 126], radius=18, fill=(*COLOR_BLUE, 255))
        tb = cd.textbbox((0, 0), btn_text, font=btn_font)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        tx = 66 + (890 - tw) // 2 - tb[0]
        ty = (126 - th) // 2 - tb[1]
        cd.text((tx, ty), btn_text, font=btn_font, fill=(*COLOR_WHITE, 255))
        cd.text((70, 160), sub_text, font=FONTS["semi_28"], fill=(191, 219, 254, 255))
        cd.text((70, 210), foot_text, font=FONTS["reg_28"], fill=(148, 163, 184, 255))
        paste_alpha(canvas, cta_box, (0, int(980 + 26 * (1 - p3))), p3)

    return canvas.convert("RGB")


def build_cover_image(shot_img: Image.Image, icon_img: Image.Image, out_path: Path) -> None:
    """Instagram Reels / grid uyumlu yüksek kontrastlı 1080x1920 kapak görseli üretir."""
    canvas = BG_NAVY.convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    # Merkez vurgu alanı (hem 9:16 hem 1:1 grid kırpmasında okunur)
    icon_resized = icon_img.resize((104, 104), Image.Resampling.LANCZOS)
    canvas.alpha_composite(icon_resized, dest=(68, 390))
    draw.text((196, 405), "NöbetMatik", font=FONTS["bold_46"], fill=(*COLOR_WHITE, 255))
    draw.text((196, 464), "Okul Nöbet & İkame Asistanı", font=FONTS["reg_28"], fill=(148, 163, 184, 255))

    badge = build_pill_layer("ÜCRETSİZ  •  v2.4.1 BETA", bg=COLOR_EMERALD, fg=COLOR_WHITE, font_key="bold_30")
    canvas.alpha_composite(badge, dest=(68, 540))

    h_lines = wrap_text(draw, "Okul nöbetini dakikalar içinde çözün.", FONTS["black_72"], 940)
    ny = draw_multiline(draw, (68, 635), h_lines, FONTS["black_72"], (*COLOR_WHITE, 255), line_gap=14)
    draw.text(
        (68, ny + 14),
        "e-Okul / aSc / Bilsa • Kısmi Saatli İkame • Çoklu İdareci",
        font=FONTS["semi_28"],
        fill=(147, 197, 253, 255),
    )

    card = build_window_card(shot_img, "NöbetMatik v2.4.1 — Haftalık Nöbet Matrisi", zoom=1.02, pan_xy=(0.5, 0.5), card_w=948)
    canvas.alpha_composite(card, dest=((WIDTH - card.width) // 2, 910))

    canvas.convert("RGB").save(out_path, format="PNG", optimize=True)


def generate_reels(platform: str = "instagram"):
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    desktop_dir = Path.home() / "Desktop"

    shots: Dict[str, Image.Image] = {
        "weekly": Image.open(SCREENSHOTS_DIR / "01_haftalik_nobet.png").convert("RGB"),
        "daily": Image.open(SCREENSHOTS_DIR / "02_gunun_ozeti.png").convert("RGB"),
        "sub": Image.open(SCREENSHOTS_DIR / "03_ikame_asistani.png").convert("RGB"),
        "reports": Image.open(SCREENSHOTS_DIR / "08_raporlar.png").convert("RGB"),
    }
    icon_img = Image.open(ICON_PATH).convert("RGBA")

    scenes = [
        {"kind": "hook", "duration": 3.5},
        {
            "kind": "feature",
            "duration": 4.0,
            "kicker": "01  •  ADİL NÖBET DAĞITIMI",
            "headline": "Haftalık nöbet çizelgesi dakikalar içinde hazır",
            "subline": "e-Okul, aSc ve Bilsa ders programlarını otomatik okur; kıdem ve muafiyetleri korur.",
            "shot": shots["weekly"],
            "window_title": "NöbetMatik — Haftalık Nöbet Çizelgesi",
            "pills": ["e-Okul PDF", "aSc Timetables", "Bilsa", "Gini Adalet Skoru"],
            "zoom_start": 1.0,
            "zoom_end": 1.08,
            "pan_start": (0.2, 0.3),
            "pan_end": (0.8, 0.5),
            "accent_new": False,
        },
        {
            "kind": "feature",
            "duration": 4.5,
            "kicker": "02  •  v2.4.1 YENİLİĞİ",
            "headline": "Sadece eksik ders saatlerine çakışmasız ikame",
            "subline": "Öğretmen 3–5. derslerde yoksa yalnızca o saatleri seçin; Md. 16 ek dersini doğru işaretleyin.",
            "shot": shots["sub"],
            "window_title": "NöbetMatik — Kısmi Saatli İkame Asistanı",
            "pills": ["Kısmi Ders Yokluğu", "Md. 16 Ek Ders Uyumu", "Sıfır Çakışma"],
            "zoom_start": 1.02,
            "zoom_end": 1.12,
            "pan_start": (0.4, 0.45),
            "pan_end": (0.55, 0.72),
            "accent_new": True,
        },
        {
            "kind": "feature",
            "duration": 4.0,
            "kicker": "03  •  CANLI SABAH TAKİBİ",
            "headline": "Günün nöbetçileri, boş sınıflar ve WhatsApp",
            "subline": "O gün kimin nerede görevli olduğunu ve müsait öğretmen havuzunu tek ekranda görün.",
            "shot": shots["daily"],
            "window_title": "NöbetMatik — Günün Özeti Panosu",
            "pills": ["Canlı Boş Sınıf", "Tek Tıkla WhatsApp", "Müsait Kadro"],
            "zoom_start": 1.0,
            "zoom_end": 1.10,
            "pan_start": (0.5, 0.2),
            "pan_end": (0.7, 0.65),
            "accent_new": False,
        },
        {
            "kind": "feature",
            "duration": 4.0,
            "kicker": "04  •  İDARE EKİBİNE ÖZEL",
            "headline": "Birden fazla idareciyle aynı ağda çalışın",
            "subline": "Müdür ve müdür yardımcıları okul içi ağdan eşzamanlı yönetip resmî PDF/Excel alır.",
            "shot": shots["reports"],
            "window_title": "NöbetMatik — Çoklu İdareci & Belge Merkezi",
            "pills": ["Çoklu İdareci (LAN)", "PDF / Excel / Word", "%100 Çevrimdışı"],
            "zoom_start": 1.0,
            "zoom_end": 1.09,
            "pan_start": (0.35, 0.25),
            "pan_end": (0.65, 0.7),
            "accent_new": False,
        },
        {"kind": "cta", "duration": 4.0},
    ]

    total_duration = sum(s["duration"] for s in scenes)
    total_frames = int(round(total_duration * FPS))
    fade_frames = 6  # 0.20 sn yumuşak geçiş

    # Sahne başlangıç/bitiş sürelerini hesapla
    ranges = []
    cur = 0.0
    for sc in scenes:
        ranges.append((cur, cur + sc["duration"], sc))
        cur += sc["duration"]

    def render_scene_at(sc: dict, local_t: float, global_progress: float) -> Image.Image:
        if sc["kind"] == "hook":
            return render_hook_scene(local_t, sc["duration"], global_progress)
        if sc["kind"] == "cta":
            return render_cta_scene(local_t, sc["duration"], global_progress, icon_img, platform=platform)
        return render_feature_scene(
            local_t=local_t,
            duration=sc["duration"],
            progress=global_progress,
            kicker=sc["kicker"],
            headline=sc["headline"],
            subline=sc["subline"],
            shot_img=sc["shot"],
            window_title=sc["window_title"],
            pills=sc["pills"],
            zoom_start=sc["zoom_start"],
            zoom_end=sc["zoom_end"],
            pan_start=sc["pan_start"],
            pan_end=sc["pan_end"],
            accent_new=sc["accent_new"],
        )

    out_name = "NobetMatik_v2.4.1_YouTube_Shorts.mp4" if platform == "youtube" else "NobetMatik_v2.4.1_Reels.mp4"
    out_mp4 = DIST_DIR / out_name
    writer = cv2.VideoWriter(
        str(out_mp4),
        cv2.CAP_MSMF,
        cv2.VideoWriter_fourcc(*"H264"),
        FPS,
        (WIDTH, HEIGHT),
    )
    if not writer.isOpened():
        raise RuntimeError("H.264 VideoWriter açılamadı!")

    try:
        for frame_idx in range(total_frames):
            t = frame_idx / FPS
            progress = frame_idx / max(1, total_frames - 1)

            scene_idx = len(ranges) - 1
            for i, (s0, s1, _) in enumerate(ranges):
                if s0 <= t < s1:
                    scene_idx = i
                    break

            s0, s1, sc = ranges[scene_idx]
            local_t = t - s0
            img = render_scene_at(sc, local_t, progress)

            # Önceki sahneden ilk fade_frames karede yumuşak çapraz geçiş
            frames_into = int(round(local_t * FPS))
            if scene_idx > 0 and frames_into < fade_frames:
                prev_s0, _, prev_sc = ranges[scene_idx - 1]
                prev_img = render_scene_at(prev_sc, t - prev_s0, progress)
                alpha = (frames_into + 1) / (fade_frames + 1)
                img = Image.blend(prev_img, img, alpha)

            bgr = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
            writer.write(bgr)
    finally:
        writer.release()

    if platform != "youtube":
        out_cover = DIST_DIR / "NobetMatik_v2.4.1_Reels_Kapak.png"
        build_cover_image(shots["weekly"], icon_img, out_cover)
        if desktop_dir.exists():
            shutil.copy2(out_cover, desktop_dir / out_cover.name)
        print(f"Cover generated: {out_cover}")

    if desktop_dir.exists():
        shutil.copy2(out_mp4, desktop_dir / out_mp4.name)

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"Video generated ({platform}): {out_mp4} ({size_mb:.2f} MB, {total_frames} frames @ {FPS}fps)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", choices=["instagram", "youtube"], default="instagram")
    args = parser.parse_args()
    generate_reels(platform=args.platform)
