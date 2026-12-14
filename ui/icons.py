"""
Pillow Tabanlı 4x Supersampled Monokrom Vektör İkon Motoru.
Emoji yerine tüm arayüzde tutarlı, yüksek DPI uyumlu ve Açık/Koyu tema destekli
CTkImage ikonları üretir ve önbellekler.
"""
import functools
import weakref
from typing import Any, Optional, Tuple
from PIL import Image, ImageDraw, ImageTk
import customtkinter as ctk


class _MasterCTkImage(ctk.CTkImage):
    """Çoklu Tk kökü açıldığında PhotoImage'ı doğru Tk yorumlayıcısına weakref ile bağlar."""

    def __init__(self, light_image=None, dark_image=None, size=(20, 20), master: Any = None):
        self._master_ref = None
        if master is not None:
            try:
                self._master_ref = weakref.ref(master)
            except TypeError:
                self._master_ref = None
        super().__init__(light_image=light_image, dark_image=dark_image, size=size)

    def _resolve_master(self) -> Any:
        ref = getattr(self, "_master_ref", None)
        return ref() if ref is not None else None

    def _get_scaled_light_photo_image(self, scaled_size: Tuple[int, int]):
        if scaled_size in self._scaled_light_photo_images:
            return self._scaled_light_photo_images[scaled_size]
        resized = self._light_image.resize(scaled_size)
        master = self._resolve_master()
        img = ImageTk.PhotoImage(resized, master=master) if master is not None else ImageTk.PhotoImage(resized)
        self._scaled_light_photo_images[scaled_size] = img
        return img

    def _get_scaled_dark_photo_image(self, scaled_size: Tuple[int, int]):
        if scaled_size in self._scaled_dark_photo_images:
            return self._scaled_dark_photo_images[scaled_size]
        resized = self._dark_image.resize(scaled_size)
        master = self._resolve_master()
        img = ImageTk.PhotoImage(resized, master=master) if master is not None else ImageTk.PhotoImage(resized)
        self._scaled_dark_photo_images[scaled_size] = img
        return img

    def __del__(self):
        self._master_ref = None


def clear_icon_cache() -> None:
    """Önbellekteki tüm üretilmiş ikon görüntülerini temizler."""
    _get_pil_icon.cache_clear()


@functools.lru_cache(maxsize=256)
def _get_pil_icon(name: str, color: str, size: int) -> Image.Image:
    return _draw_lucide_icon(name, color, size)


def _draw_lucide_icon(name: str, color: str, size: int) -> Image.Image:
    """Belirtilen ikonu 4x ölçekli kanvas üzerinde çizip LANCZOS ile küçültür."""
    scale = 4
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = max(4, round(s * 0.14))
    w = max(2, round(s * 0.11))  # 16px'de ~1.75px çizgi kalınlığı
    x0, y0 = pad, pad
    x1, y1 = s - pad, s - pad
    cx, cy = s / 2.0, s / 2.0

    def line(pts, width=w):
        draw.line(pts, fill=color, width=width, joint="curve")

    def circle(cx_p, cy_p, r_p, fill=None, outline=color, width=w):
        draw.ellipse((cx_p - r_p, cy_p - r_p, cx_p + r_p, cy_p + r_p), fill=fill, outline=outline, width=width)

    def rrect(bx0, by0, bx1, by1, r_p, fill=None, outline=color, width=w):
        draw.rounded_rectangle((bx0, by0, bx1, by1), radius=r_p, fill=fill, outline=outline, width=width)

    n = (name or "").strip().lower()

    if n == "shield":
        pts = [
            (cx, y0),
            (x1 - w * 0.3, y0 + s * 0.12),
            (x1 - w * 0.3, cy + s * 0.04),
            (cx, y1),
            (x0 + w * 0.3, cy + s * 0.04),
            (x0 + w * 0.3, y0 + s * 0.12),
            (cx, y0),
        ]
        line(pts)
        line([(cx - s * 0.14, cy + s * 0.01), (cx - s * 0.03, cy + s * 0.12), (cx + s * 0.17, cy - s * 0.10)])

    elif n == "calendar":
        top_y = y0 + s * 0.12
        rrect(x0, top_y, x1, y1, r_p=round(s * 0.10))
        line([(x0 + s * 0.20, y0), (x0 + s * 0.20, top_y + s * 0.08)])
        line([(x1 - s * 0.20, y0), (x1 - s * 0.20, top_y + s * 0.08)])
        line([(x0, top_y + s * 0.20), (x1, top_y + s * 0.20)])

    elif n == "sun_horizon":
        hy = y1 - s * 0.14
        line([(x0, hy), (x1, hy)])
        draw.arc((cx - s * 0.20, hy - s * 0.20, cx + s * 0.20, hy + s * 0.20), start=180, end=360, fill=color, width=w)
        line([(cx, y0 + s * 0.06), (cx, y0 + s * 0.18)])
        line([(x0 + s * 0.12, y0 + s * 0.18), (x0 + s * 0.20, y0 + s * 0.26)])
        line([(x1 - s * 0.12, y0 + s * 0.18), (x1 - s * 0.20, y0 + s * 0.26)])

    elif n == "repeat":
        line([(x0 + s * 0.08, cy - s * 0.18), (x1 - s * 0.06, cy - s * 0.18)])
        line([(x1 - s * 0.20, cy - s * 0.30), (x1 - s * 0.05, cy - s * 0.18), (x1 - s * 0.20, cy - s * 0.06)])
        line([(x1 - s * 0.08, cy + s * 0.18), (x0 + s * 0.06, cy + s * 0.18)])
        line([(x0 + s * 0.20, cy + s * 0.06), (x0 + s * 0.05, cy + s * 0.18), (x0 + s * 0.20, cy + s * 0.30)])

    elif n == "users":
        r_head = s * 0.12
        circle(cx - s * 0.12, y0 + s * 0.20, r_head)
        draw.arc((x0, cy + s * 0.04, cx + s * 0.18, y1 + s * 0.26), start=185, end=355, fill=color, width=w)
        draw.arc((cx + s * 0.04, y0 + s * 0.08, cx + s * 0.28, y0 + s * 0.32), start=270, end=90, fill=color, width=w)
        draw.arc((cx + s * 0.05, cy + s * 0.04, x1, y1 + s * 0.26), start=270, end=355, fill=color, width=w)

    elif n == "user":
        r_head = s * 0.14
        circle(cx, y0 + s * 0.20, r_head)
        draw.arc((x0 + s * 0.04, cy + s * 0.04, x1 - s * 0.04, y1 + s * 0.30), start=185, end=355, fill=color, width=w)

    elif n == "map_pin":
        r_outer = s * 0.25
        draw.arc((cx - r_outer, y0, cx + r_outer, y0 + r_outer * 2), start=165, end=375, fill=color, width=w)
        line([(cx - r_outer * 0.94, y0 + r_outer * 1.25), (cx, y1), (cx + r_outer * 0.94, y0 + r_outer * 1.25)])
        circle(cx, y0 + r_outer, s * 0.08)

    elif n == "zap":
        pts = [
            (cx + s * 0.04, y0),
            (x0 + s * 0.08, cy + s * 0.04),
            (cx + s * 0.02, cy + s * 0.04),
            (cx - s * 0.04, y1),
            (x1 - s * 0.08, cy - s * 0.04),
            (cx - s * 0.02, cy - s * 0.04),
            (cx + s * 0.04, y0),
        ]
        line(pts)

    elif n == "download":
        line([(cx, y0), (cx, cy + s * 0.14)])
        line([(cx - s * 0.18, cy - s * 0.02), (cx, cy + s * 0.16), (cx + s * 0.18, cy - s * 0.02)])
        line([(x0, y1 - s * 0.14), (x0, y1), (x1, y1), (x1, y1 - s * 0.14)])

    elif n == "bar_chart":
        bw = max(2, round(w * 1.25))
        line([(x0 + s * 0.10, y1), (x0 + s * 0.10, cy + s * 0.04)], width=bw)
        line([(cx, y1), (cx, y0 + s * 0.06)], width=bw)
        line([(x1 - s * 0.10, y1), (x1 - s * 0.10, cy - s * 0.12)], width=bw)

    elif n == "book_open":
        line([(cx, y0 + s * 0.10), (cx, y1 - s * 0.04)])
        line([(x0, y0 + s * 0.06), (cx - s * 0.04, y0 + s * 0.12), (cx - s * 0.04, y1 - s * 0.02), (x0, y1 - s * 0.08), (x0, y0 + s * 0.06)])
        line([(x1, y0 + s * 0.06), (cx + s * 0.04, y0 + s * 0.12), (cx + s * 0.04, y1 - s * 0.02), (x1, y1 - s * 0.08), (x1, y0 + s * 0.06)])

    elif n == "database":
        eh = s * 0.16
        draw.ellipse((x0 + s * 0.04, y0, x1 - s * 0.04, y0 + eh * 1.4), outline=color, width=w)
        line([(x0 + s * 0.04, y0 + eh * 0.7), (x0 + s * 0.04, y1 - eh * 0.7)])
        line([(x1 - s * 0.04, y0 + eh * 0.7), (x1 - s * 0.04, y1 - eh * 0.7)])
        draw.arc((x0 + s * 0.04, cy - eh * 0.5, x1 - s * 0.04, cy + eh * 0.9), start=0, end=180, fill=color, width=w)
        draw.arc((x0 + s * 0.04, y1 - eh * 1.4, x1 - s * 0.04, y1), start=0, end=180, fill=color, width=w)

    elif n == "settings":
        circle(cx, cy, s * 0.14)
        circle(cx, cy, s * 0.28)
        for deg in (0, 45, 90, 135, 180, 225, 270, 315):
            import math
            rad = math.radians(deg)
            rx0 = cx + math.cos(rad) * s * 0.28
            ry0 = cy + math.sin(rad) * s * 0.28
            rx1 = cx + math.cos(rad) * s * 0.37
            ry1 = cy + math.sin(rad) * s * 0.37
            line([(rx0, ry0), (rx1, ry1)], width=max(2, round(w * 1.1)))

    elif n == "bell":
        r = s * 0.24
        draw.arc((cx - r, y0 + s * 0.04, cx + r, y0 + s * 0.04 + r * 2), start=180, end=360, fill=color, width=w)
        line([(cx - r, y0 + s * 0.04 + r), (x0 + s * 0.04, y1 - s * 0.16), (x1 - s * 0.04, y1 - s * 0.16), (cx + r, y0 + s * 0.04 + r)])
        draw.arc((cx - s * 0.10, y1 - s * 0.22, cx + s * 0.10, y1 - s * 0.02), start=0, end=180, fill=color, width=w)

    elif n == "message_circle":
        draw.arc((x0, y0, x1, y1), start=0, end=215, fill=color, width=w)
        draw.arc((x0, y0, x1, y1), start=245, end=360, fill=color, width=w)
        line([(x0 + s * 0.12, y1 - s * 0.16), (x0, y1), (x0 + s * 0.22, y1 - s * 0.06)])

    elif n == "chevron_left":
        line([(cx + s * 0.12, y0 + s * 0.08), (cx - s * 0.12, cy), (cx + s * 0.12, y1 - s * 0.08)])

    elif n == "chevron_right":
        line([(cx - s * 0.12, y0 + s * 0.08), (cx + s * 0.12, cy), (cx - s * 0.12, y1 - s * 0.08)])

    elif n == "undo":
        draw.arc((x0 + s * 0.10, cy - s * 0.12, x1 - s * 0.04, y1 + s * 0.06), start=220, end=20, fill=color, width=w)
        line([(x0 + s * 0.12, cy - s * 0.06), (x0 + s * 0.12, cy - s * 0.28)])
        line([(x0 + s * 0.12, cy - s * 0.06), (x0 + s * 0.34, cy - s * 0.06)])

    elif n == "redo":
        draw.arc((x0 + s * 0.04, cy - s * 0.12, x1 - s * 0.10, y1 + s * 0.06), start=160, end=320, fill=color, width=w)
        line([(x1 - s * 0.12, cy - s * 0.06), (x1 - s * 0.12, cy - s * 0.28)])
        line([(x1 - s * 0.12, cy - s * 0.06), (x1 - s * 0.34, cy - s * 0.06)])

    elif n == "arrows_left_right":
        line([(x0 + s * 0.04, cy - s * 0.16), (x1 - s * 0.04, cy - s * 0.16)])
        line([(x1 - s * 0.18, cy - s * 0.28), (x1 - s * 0.04, cy - s * 0.16), (x1 - s * 0.18, cy - s * 0.04)])
        line([(x1 - s * 0.04, cy + s * 0.16), (x0 + s * 0.04, cy + s * 0.16)])
        line([(x0 + s * 0.18, cy + s * 0.04), (x0 + s * 0.04, cy + s * 0.16), (x0 + s * 0.18, cy + s * 0.28)])

    elif n == "printer":
        rrect(x0 + s * 0.14, y0, x1 - s * 0.14, y0 + s * 0.26, r_p=round(s * 0.04))
        rrect(x0, y0 + s * 0.22, x1, cy + s * 0.22, r_p=round(s * 0.06))
        rrect(x0 + s * 0.14, cy + s * 0.08, x1 - s * 0.14, y1, r_p=round(s * 0.04))

    elif n == "more_horizontal":
        dr = max(2, round(s * 0.06))
        circle(cx - s * 0.24, cy, dr, fill=color)
        circle(cx, cy, dr, fill=color)
        circle(cx + s * 0.24, cy, dr, fill=color)

    elif n == "check":
        line([(x0 + s * 0.04, cy + s * 0.02), (cx - s * 0.04, y1 - s * 0.14), (x1 - s * 0.04, y0 + s * 0.12)])

    elif n == "globe":
        r = (x1 - x0) / 2.0
        circle(cx, cy, r)
        line([(x0, cy), (x1, cy)])
        draw.ellipse((cx - r * 0.45, cy - r, cx + r * 0.45, cy + r), outline=color, width=w)

    elif n == "refresh":
        draw.arc((x0 + s * 0.04, y0 + s * 0.04, x1 - s * 0.04, y1 - s * 0.04), start=35, end=315, fill=color, width=w)
        line([(x1 - s * 0.06, y0 + s * 0.10), (x1 - s * 0.06, y0 + s * 0.30), (x1 - s * 0.24, y0 + s * 0.26)])

    elif n == "sun":
        circle(cx, cy, s * 0.16)
        import math
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            line([
                (cx + math.cos(rad) * s * 0.25, cy + math.sin(rad) * s * 0.25),
                (cx + math.cos(rad) * s * 0.36, cy + math.sin(rad) * s * 0.36),
            ])

    elif n == "moon":
        circle(cx, cy, s * 0.31, fill=color, outline=None, width=0)
        draw.ellipse((cx - s * 0.05, y0 - s * 0.06, x1 + s * 0.12, cy + s * 0.18), fill=(0, 0, 0, 0))

    elif n == "plus":
        line([(cx, y0 + s * 0.06), (cx, y1 - s * 0.06)])
        line([(x0 + s * 0.06, cy), (x1 - s * 0.06, cy)])

    elif n == "x":
        line([(x0 + s * 0.10, y0 + s * 0.10), (x1 - s * 0.10, y1 - s * 0.10)])
        line([(x1 - s * 0.10, y0 + s * 0.10), (x0 + s * 0.10, y1 - s * 0.10)])

    elif n == "file_text":
        rrect(x0 + s * 0.06, y0, x1 - s * 0.06, y1, r_p=round(s * 0.08))
        line([(x0 + s * 0.18, cy - s * 0.08), (x1 - s * 0.18, cy - s * 0.08)])
        line([(x0 + s * 0.18, cy + s * 0.08), (x1 - s * 0.18, cy + s * 0.08)])
        line([(x0 + s * 0.18, cy + s * 0.24), (cx + s * 0.06, cy + s * 0.24)])

    elif n == "send":
        pts = [
            (x1 - s * 0.04, y0 + s * 0.06),
            (x0 + s * 0.04, cy - s * 0.02),
            (cx, cy + s * 0.06),
            (cx + s * 0.06, y1 - s * 0.04),
            (x1 - s * 0.04, y0 + s * 0.06),
        ]
        line(pts)

    elif n == "scale":
        line([(cx, y0 + s * 0.06), (cx, y1 - s * 0.06)])
        line([(x0 + s * 0.16, y1 - s * 0.06), (x1 - s * 0.16, y1 - s * 0.06)])
        line([(x0 + s * 0.06, y0 + s * 0.18), (x1 - s * 0.06, y0 + s * 0.18)])
        line([(x0 + s * 0.10, y0 + s * 0.18), (x0 + s * 0.02, cy + s * 0.08), (x0 + s * 0.22, cy + s * 0.08), (x0 + s * 0.10, y0 + s * 0.18)])
        line([(x1 - s * 0.10, y0 + s * 0.18), (x1 - s * 0.22, cy + s * 0.08), (x1 - s * 0.02, cy + s * 0.08), (x1 - s * 0.10, y0 + s * 0.18)])

    elif n == "copy":
        rrect(x0 + s * 0.18, y0, x1, y1 - s * 0.18, r_p=round(s * 0.06))
        rrect(x0, y0 + s * 0.18, x1 - s * 0.18, y1, r_p=round(s * 0.06))

    elif n == "type":
        line([(x0 + s * 0.08, y0 + s * 0.08), (x1 - s * 0.08, y0 + s * 0.08)])
        line([(cx, y0 + s * 0.08), (cx, y1 - s * 0.08)])
        line([(cx - s * 0.14, y1 - s * 0.08), (cx + s * 0.14, y1 - s * 0.08)])

    elif n == "panel_left_close":
        rrect(x0, y0 + s * 0.06, x1, y1 - s * 0.06, r_p=round(s * 0.08))
        line([(x0 + s * 0.28, y0 + s * 0.06), (x0 + s * 0.28, y1 - s * 0.06)])
        line([(cx + s * 0.16, cy - s * 0.14), (cx + s * 0.02, cy), (cx + s * 0.16, cy + s * 0.14)])

    elif n == "panel_left_open":
        rrect(x0, y0 + s * 0.06, x1, y1 - s * 0.06, r_p=round(s * 0.08))
        line([(x0 + s * 0.28, y0 + s * 0.06), (x0 + s * 0.28, y1 - s * 0.06)])
        line([(cx + s * 0.02, cy - s * 0.14), (cx + s * 0.16, cy), (cx + s * 0.02, cy + s * 0.14)])

    elif n == "info":
        r = (x1 - x0) / 2.0
        circle(cx, cy, r)
        line([(cx, cy - s * 0.02), (cx, y1 - s * 0.22)])
        circle(cx, y0 + s * 0.23, max(1.5, w * 0.42), fill=color, outline=None, width=0)

    elif n == "check_circle":
        r = (x1 - x0) / 2.0
        circle(cx, cy, r)
        line([(cx - s * 0.18, cy + s * 0.02), (cx - s * 0.03, cy + s * 0.15), (cx + s * 0.20, cy - s * 0.13)])

    elif n == "alert_triangle":
        pts = [
            (cx, y0 + s * 0.04),
            (x1, y1 - s * 0.04),
            (x0, y1 - s * 0.04),
            (cx, y0 + s * 0.04),
        ]
        line(pts)
        line([(cx, cy - s * 0.08), (cx, y1 - s * 0.26)])
        circle(cx, y1 - s * 0.16, max(1.5, w * 0.42), fill=color, outline=None, width=0)

    elif n == "x_circle":
        r = (x1 - x0) / 2.0
        circle(cx, cy, r)
        d = s * 0.14
        line([(cx - d, cy - d), (cx + d, cy + d)])
        line([(cx + d, cy - d), (cx - d, cy + d)])

    elif n == "help_circle":
        r = (x1 - x0) / 2.0
        circle(cx, cy, r)
        draw.arc(
            (cx - s * 0.12, y0 + s * 0.18, cx + s * 0.12, cy + s * 0.02),
            start=190,
            end=35,
            fill=color,
            width=w,
        )
        line([(cx + s * 0.11, cy - s * 0.05), (cx, cy + s * 0.06), (cx, cy + s * 0.11)])
        circle(cx, y1 - s * 0.20, max(1.5, w * 0.42), fill=color, outline=None, width=0)

    elif n == "trash":
        line([(x0 + s * 0.06, y0 + s * 0.18), (x1 - s * 0.06, y0 + s * 0.18)])
        line([(cx - s * 0.14, y0 + s * 0.18), (cx - s * 0.11, y0 + s * 0.04), (cx + s * 0.11, y0 + s * 0.04), (cx + s * 0.14, y0 + s * 0.18)])
        line([(x0 + s * 0.14, y0 + s * 0.18), (x0 + s * 0.19, y1 - s * 0.04), (x1 - s * 0.19, y1 - s * 0.04), (x1 - s * 0.14, y0 + s * 0.18)])
        line([(cx - s * 0.08, y0 + s * 0.32), (cx - s * 0.07, y1 - s * 0.18)])
        line([(cx + s * 0.08, y0 + s * 0.32), (cx + s * 0.07, y1 - s * 0.18)])

    else:
        circle(cx, cy, s * 0.18)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def get_icon(
    name: str,
    color: str = "#0F172A",
    size: int = 16,
    dark_color: Optional[str] = None,
    master: Any = None,
) -> ctk.CTkImage:
    """
    Monokrom vektör-stili ikon üretir ve önbellekten CTkImage döner.
    `PIL.Image` önbelleklenir; `master` verildiğinde PhotoImage doğrudan ilgili Tk
    köküne bağlanır ve çoklu kök testlerinde `pyimage does not exist` hatasını önler.
    """
    dk = dark_color or color
    light_img = _get_pil_icon(name, color, size)
    dark_img = light_img if dk == color else _get_pil_icon(name, dk, size)
    resolved_master = None
    if master is not None:
        try:
            resolved_master = master.winfo_toplevel()
        except Exception:
            resolved_master = master
    return _MasterCTkImage(light_image=light_img, dark_image=dark_img, size=(size, size), master=resolved_master)
