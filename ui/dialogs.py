"""
NöbetMatik Modern Uyarı, Onay Diyalogları ve Toast Bildirim Merkezi.

Klasik Windows `tkinter.messagebox` pencerelerinin yerine `ui.theme` ve `ui.icons`
ile bütünleşen, Açık/Koyu tema uyumlu, semantik ikon rozetli ve yıkıcı işlem
korumalı modern pencereler sağlar.
"""
import ctypes
import os
import tkinter as tk
from tkinter import messagebox as _tk_mb
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
try:
    from unittest import mock as _unittest_mock
except ImportError:
    _unittest_mock = None

import customtkinter as ctk

from ui import theme
from ui.icons import get_icon
from ui.theme import FONT_FAMILY

# tkinter.messagebox sabitleri ile tam uyumluluk
OK = "ok"
CANCEL = "cancel"
YES = "yes"
NO = "no"
INFO = "info"
WARNING = "warning"
ERROR = "error"
QUESTION = "question"

_SUCCESS_KEYWORDS = (
    "başarı",
    "kayıt",
    "kaydedil",
    "kopyalandı",
    "tamamlandı",
    "hazır",
    "güncel",
    "gönderildi",
    "temizlendi",
    "optimize",
    "eşitlendi",
)

_DESTRUCTIVE_KEYWORDS = (
    "sil",
    "sıfırla",
    "temizle",
    "üzerine yaz",
    "kaldır",
    "çıkar",
)


class ToastNotification(ctk.CTkFrame):
    """
    Ekranın sağ alt köşesinde beliren ve isteğe bağlı aksiyon düğmesi ("Geri Al" vb.)
    sunabilen, kullanıcı akışını kesmeyen modern bildirim kapsülü.
    """

    def __init__(
        self,
        master,
        message: str,
        toast_type: str = "success",
        duration_ms: int = 2800,
        action_text: Optional[str] = None,
        action_command: Optional[Callable[[], None]] = None,
    ):
        bg_colors = {
            "success": ("#10B981", "#059669"),
            "info": ("#0284C7", "#0369A1"),
            "warning": ("#F59E0B", "#D97706"),
            "danger": ("#EF4444", "#DC2626"),
            "error": ("#EF4444", "#DC2626"),
        }
        icon_names = {
            "success": "check",
            "info": "info",
            "warning": "alert_triangle",
            "danger": "x",
            "error": "x",
        }
        fallback_glyphs = {
            "success": "✓",
            "info": "i",
            "warning": "!",
            "danger": "✕",
            "error": "✕",
        }
        bg, _border = bg_colors.get(toast_type, bg_colors["success"])
        icon_name = icon_names.get(toast_type, "check")
        fallback_glyph = fallback_glyphs.get(toast_type, "✓")

        super().__init__(
            master,
            fg_color="#1E293B",
            corner_radius=10,
            border_width=1,
            border_color="#334155",
        )
        self.duration_ms = duration_ms
        self._after_id = None

        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(padx=14, pady=10)

        badge = ctk.CTkFrame(inner, fg_color=bg, corner_radius=6, width=22, height=22)
        badge.pack(side="left", padx=(0, 10))
        badge.pack_propagate(False)

        icon_img = None
        try:
            icon_img = get_icon(icon_name, color="#FFFFFF", size=13, master=master)
        except Exception:
            icon_img = None

        if icon_img is not None:
            lbl_i = ctk.CTkLabel(badge, text="", image=icon_img)
        else:
            lbl_i = ctk.CTkLabel(
                badge,
                text=fallback_glyph,
                font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
                text_color="#FFFFFF",
            )
        lbl_i.pack(expand=True)

        lbl_m = ctk.CTkLabel(
            inner,
            text=message,
            font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
            text_color="#F8FAFC",
            wraplength=360,
            justify="left",
        )
        lbl_m.pack(side="left", padx=(0, 10))

        self.btn_action = None
        if action_text and action_command:
            def _on_toast_action():
                self.dismiss()
                try:
                    action_command()
                except Exception:
                    pass

            btn_act = ctk.CTkButton(
                inner,
                text=action_text,
                width=62,
                height=24,
                corner_radius=6,
                fg_color="#334155",
                hover_color="#475569",
                text_color="#FFFFFF",
                font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
                command=_on_toast_action,
            )
            btn_act.pack(side="left", padx=(0, 8))
            self.btn_action = btn_act

        close_img = None
        try:
            close_img = get_icon("x", color="#94A3B8", size=12, master=master)
        except Exception:
            close_img = None

        btn_x = ctk.CTkButton(
            inner,
            text="" if close_img is not None else "✕",
            image=close_img,
            width=22,
            height=22,
            corner_radius=8,
            fg_color="transparent",
            hover_color="#334155",
            text_color="#94A3B8",
            font=ctk.CTkFont(family=FONT_FAMILY, size=10),
            command=self.dismiss,
        )
        btn_x.pack(side="right")

        self.place(relx=0.98, rely=0.94, anchor="se")
        self.lift()
        if self.duration_ms and self.duration_ms > 0:
            self._after_id = self.after(self.duration_ms, self.dismiss)

    def dismiss(self):
        try:
            if hasattr(self, "_after_id") and self._after_id:
                self.after_cancel(self._after_id)
                self._after_id = None
        except Exception:
            pass
        try:
            self.place_forget()
            self.destroy()
        except Exception:
            pass


def _resolve_toplevel(parent: Any) -> Optional[tk.Misc]:
    """Verilen widget'tan (veya aktif varsayılan kökten) canlı bir Toplevel/Tk bulur."""
    target = parent
    if target is None:
        target = getattr(tk, "_default_root", None)
    if target is None:
        return None
    try:
        if not target.winfo_exists():
            target = getattr(tk, "_default_root", None)
            if target is None or not target.winfo_exists():
                return None
        top = target.winfo_toplevel()
        if top is not None and top.winfo_exists():
            return top
    except Exception:
        pass
    return None


def _is_window_withdrawn(win: Optional[tk.Misc]) -> bool:
    if win is None:
        return True
    try:
        return str(win.state()).lower() == "withdrawn"
    except Exception:
        return False


def _compact_toast_text(message: str) -> str:
    """Çok satırlı mesajları tek/kısa satırlı okunaklı Toast metnine dönüştürür."""
    lines = [ln.strip() for ln in str(message or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    # Dosya yolu gibi uzun ikinci satırlar varsa daha kompakt biçimde birleştir
    joined = " — ".join(lines) if len(lines) <= 2 else " · ".join(lines)
    if len(joined) > 135:
        joined = joined[:132].rstrip() + "..."
    return joined


def show_toast(
    parent: Any,
    message: str,
    toast_type: str = "success",
    duration_ms: int = 3000,
    action_text: Optional[str] = None,
    action_command: Optional[Callable[[], None]] = None,
) -> bool:
    """
    Aktif pencere üzerinde (MainApp veya açık herhangi bir alt diyalog) sağ alt köşede
    kayan modern Toast bildirimi gösterir. Pencere gizliyse False döner.
    """
    top = _resolve_toplevel(parent)
    if top is None or _is_window_withdrawn(top):
        return False

    compact_msg = _compact_toast_text(message)
    if hasattr(top, "show_toast") and callable(top.show_toast):
        try:
            top.show_toast(
                compact_msg,
                toast_type=toast_type,
                duration_ms=duration_ms,
                action_text=action_text,
                action_command=action_command,
            )
            return True
        except Exception:
            pass

    try:
        prev = getattr(top, "_active_toast", None)
        if prev is not None:
            prev.dismiss()
    except Exception:
        pass

    try:
        toast = ToastNotification(
            top,
            message=compact_msg,
            toast_type=toast_type,
            duration_ms=duration_ms,
            action_text=action_text,
            action_command=action_command,
        )
        top._active_toast = toast
        return True
    except Exception:
        return False


def _apply_windows_titlebar_theme(win: tk.Toplevel, mode: str) -> None:
    """Windows 10/11 üzerinde koyu modda pencere başlık çubuğunu da koyulaştırır."""
    if os.name != "nt":
        return
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        if not hwnd:
            hwnd = win.winfo_id()
        value = ctypes.c_int(1 if mode == "dark" else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)
            )
    except Exception:
        pass


class ModernMessageDialog(ctk.CTkToplevel):
    """
    Semantik ikon rozeti, yumuşak yüzey hiyerarşisi, koyu/açık tema uyumu,
    isteğe bağlı teknik detay açılımı ve güvenli klavye kısayollarına sahip
    özel uyarı ve onay penceresi.
    """

    def __init__(
        self,
        parent: Any,
        title: str,
        message: str,
        kind: str = "info",
        buttons: Optional[Sequence[Tuple[str, Any, str]]] = None,
        default_value: Any = "ok",
        cancel_value: Any = None,
        danger: bool = False,
        icon_name: Optional[str] = None,
        details: Optional[str] = None,
    ):
        resolved_parent = _resolve_toplevel(parent)
        super().__init__(resolved_parent)

        self._parent_top = resolved_parent
        self.kind = kind if kind in ("info", "success", "warning", "error", "question", "danger") else "info"
        if danger and self.kind == "question":
            self.kind = "danger"
        self.danger = bool(danger or self.kind == "danger")
        self.result: Any = cancel_value
        self.cancel_value: Any = cancel_value
        self.default_value: Any = cancel_value if self.danger else default_value
        self.details_text: str = (details or "").strip()
        self.is_details_open: bool = False
        self.action_buttons: Dict[Any, ctk.CTkButton] = {}

        if buttons is None:
            buttons = [("Tamam", default_value, "danger" if self.danger else "primary")]
        self._button_specs: List[Tuple[str, Any, str]] = list(buttons)

        mode = theme.get_theme_mode()
        self._mode = mode

        if mode == "dark":
            surface_bg = "#1E293B"
            footer_bg = "#172033"
            divider_col = "#334155"
            title_col = "#F8FAFC"
            body_col = "#CBD5E1"
            muted_col = "#94A3B8"
            textbox_bg = "#0F172A"
            sec_btn_bg = "#273549"
            sec_btn_hover = "#334155"
            sec_btn_border = "#475569"
            sec_btn_text = "#E2E8F0"
            kind_tokens = {
                "info": ("#3B82F6", "#172554", "#60A5FA", "info"),
                "success": ("#10B981", "#064E3B", "#34D399", "check_circle"),
                "warning": ("#F59E0B", "#451A03", "#FBBF24", "alert_triangle"),
                "error": ("#EF4444", "#450A0A", "#F87171", "x_circle"),
                "question": ("#3B82F6", "#172554", "#60A5FA", "help_circle"),
                "danger": ("#EF4444", "#450A0A", "#F87171", "trash"),
            }
        else:
            surface_bg = "#FFFFFF"
            footer_bg = "#F8FAFC"
            divider_col = "#E2E8F0"
            title_col = "#0F172A"
            body_col = "#334155"
            muted_col = "#64748B"
            textbox_bg = "#F8FAFC"
            sec_btn_bg = "#FFFFFF"
            sec_btn_hover = "#F1F5F9"
            sec_btn_border = "#CBD5E1"
            sec_btn_text = "#334155"
            kind_tokens = {
                "info": ("#2563EB", "#EFF6FF", "#2563EB", "info"),
                "success": ("#059669", "#ECFDF5", "#059669", "check_circle"),
                "warning": ("#D97706", "#FFFBEB", "#D97706", "alert_triangle"),
                "error": ("#DC2626", "#FEF2F2", "#DC2626", "x_circle"),
                "question": ("#2563EB", "#EFF6FF", "#2563EB", "help_circle"),
                "danger": ("#DC2626", "#FEF2F2", "#DC2626", "trash"),
            }

        accent_col, badge_bg, badge_fg, default_icon = kind_tokens[self.kind]
        resolved_icon = icon_name or default_icon

        self.title(str(title or "NöbetMatik"))
        self.resizable(False, False)
        self.configure(fg_color=surface_bg)
        self._surface_bg = surface_bg
        self._textbox_bg = textbox_bg
        self._divider_col = divider_col
        self._body_col = body_col
        self._muted_col = muted_col
        self._sec_btn_hover = sec_btn_hover

        # Üst semantik vurgu şeridi
        accent_bar = ctk.CTkFrame(self, fg_color=accent_col, height=3, corner_radius=0)
        accent_bar.pack(side="top", fill="x")

        # Ana içerik alanı
        body_frame = ctk.CTkFrame(self, fg_color=surface_bg, corner_radius=0)
        body_frame.pack(side="top", fill="both", expand=True, padx=24, pady=(20, 18))

        content_row = ctk.CTkFrame(body_frame, fg_color="transparent")
        content_row.pack(fill="both", expand=True)

        badge = ctk.CTkFrame(
            content_row,
            fg_color=badge_bg,
            corner_radius=12,
            width=42,
            height=42,
        )
        badge.pack(side="left", anchor="nw", padx=(0, 16), pady=(2, 0))
        badge.pack_propagate(False)

        badge_icon = get_icon(resolved_icon, color=badge_fg, size=22, master=self)
        lbl_icon = ctk.CTkLabel(badge, text="", image=badge_icon)
        lbl_icon.pack(expand=True)

        text_col = ctk.CTkFrame(content_row, fg_color="transparent")
        text_col.pack(side="left", fill="both", expand=True)

        lbl_title = ctk.CTkLabel(
            text_col,
            text=str(title or "Bilgi"),
            font=ctk.CTkFont(family=FONT_FAMILY, size=15, weight="bold"),
            text_color=title_col,
            anchor="w",
            justify="left",
            wraplength=350,
        )
        lbl_title.pack(fill="x", anchor="w", pady=(0, 6))

        msg_str = str(message or "").strip()
        is_long_msg = len(msg_str) > 480 or msg_str.count("\n") > 11

        if is_long_msg:
            msg_box = ctk.CTkTextbox(
                text_col,
                width=355,
                height=165,
                font=ctk.CTkFont(family=FONT_FAMILY, size=12.5),
                fg_color=textbox_bg,
                text_color=body_col,
                border_width=1,
                border_color=divider_col,
                corner_radius=8,
                wrap="word",
            )
            msg_box.pack(fill="both", expand=True)
            msg_box.insert("1.0", msg_str)
            msg_box.configure(state="disabled")
        else:
            lbl_msg = ctk.CTkLabel(
                text_col,
                text=msg_str,
                font=ctk.CTkFont(family=FONT_FAMILY, size=13),
                text_color=body_col,
                anchor="nw",
                justify="left",
                wraplength=355,
            )
            lbl_msg.pack(fill="x", anchor="w")

        # İsteğe bağlı teknik detay açılır paneli
        self.btn_toggle_detail = None
        self.detail_frame = None
        self.detail_box = None
        self.btn_copy_detail = None

        if self.details_text:
            detail_ctrl_row = ctk.CTkFrame(body_frame, fg_color="transparent")
            detail_ctrl_row.pack(fill="x", pady=(12, 0))

            self.btn_toggle_detail = ctk.CTkButton(
                detail_ctrl_row,
                text="▼ Teknik detayları göster",
                font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
                fg_color="transparent",
                hover_color=sec_btn_hover,
                text_color=muted_col,
                height=26,
                corner_radius=6,
                anchor="w",
                command=self._toggle_details,
            )
            self.btn_toggle_detail.pack(side="left")

            self.btn_copy_detail = ctk.CTkButton(
                detail_ctrl_row,
                text="Kopyala",
                width=74,
                height=26,
                corner_radius=6,
                fg_color=sec_btn_bg,
                hover_color=sec_btn_hover,
                border_width=1,
                border_color=sec_btn_border,
                text_color=sec_btn_text,
                font=ctk.CTkFont(family=FONT_FAMILY, size=11, weight="bold"),
                command=self._copy_details,
            )
            self.btn_copy_detail.pack(side="right")

            self.detail_frame = ctk.CTkFrame(body_frame, fg_color="transparent")
            self.detail_box = ctk.CTkTextbox(
                self.detail_frame,
                height=96,
                font=ctk.CTkFont(family="Consolas", size=11),
                fg_color=textbox_bg,
                text_color=body_col,
                border_width=1,
                border_color=divider_col,
                corner_radius=8,
                wrap="word",
            )
            self.detail_box.pack(fill="both", expand=True)
            self.detail_box.insert("1.0", self.details_text)
            self.detail_box.configure(state="disabled")

        # İnce ayırıcı + alt aksiyon çubuğu
        divider = ctk.CTkFrame(self, fg_color=divider_col, height=1, corner_radius=0)
        divider.pack(side="top", fill="x")

        footer = ctk.CTkFrame(self, fg_color=footer_bg, corner_radius=0)
        footer.pack(side="bottom", fill="x")

        btn_inner = ctk.CTkFrame(footer, fg_color="transparent")
        btn_inner.pack(fill="x", padx=22, pady=13)

        style_map = {
            "primary": {
                "fg_color": "#2563EB",
                "hover_color": "#1D4ED8",
                "text_color": "#FFFFFF",
                "border_width": 0,
                "border_color": "#2563EB",
            },
            "success": {
                "fg_color": "#059669",
                "hover_color": "#047857",
                "text_color": "#FFFFFF",
                "border_width": 0,
                "border_color": "#059669",
            },
            "warning": {
                "fg_color": "#D97706",
                "hover_color": "#B45309",
                "text_color": "#FFFFFF",
                "border_width": 0,
                "border_color": "#D97706",
            },
            "danger": {
                "fg_color": "#DC2626",
                "hover_color": "#B91C1C",
                "text_color": "#FFFFFF",
                "border_width": 0,
                "border_color": "#DC2626",
            },
            "secondary": {
                "fg_color": sec_btn_bg,
                "hover_color": sec_btn_hover,
                "text_color": sec_btn_text,
                "border_width": 1,
                "border_color": sec_btn_border,
            },
            "ghost": {
                "fg_color": "transparent",
                "hover_color": sec_btn_hover,
                "text_color": muted_col,
                "border_width": 0,
                "border_color": sec_btn_bg,
            },
        }

        has_three_buttons = len(self._button_specs) >= 3
        right_specs: List[Tuple[str, Any, str]] = []
        left_specs: List[Tuple[str, Any, str]] = []
        for idx, spec in enumerate(self._button_specs):
            btn_text, btn_val, btn_style = spec
            if has_three_buttons and idx == len(self._button_specs) - 1 and btn_val == cancel_value:
                left_specs.append(spec)
            else:
                right_specs.append(spec)

        for btn_text, btn_val, btn_style in left_specs:
            st = style_map.get(btn_style, style_map["ghost"])
            b = ctk.CTkButton(
                btn_inner,
                text=btn_text,
                height=34,
                width=max(90, len(btn_text) * 8 + 26),
                corner_radius=8,
                font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
                command=lambda v=btn_val: self._choose(v),
                **st,
            )
            b.pack(side="left")
            self.action_buttons[btn_val] = b

        # Sağ hizalı butonları istenen soldan-sağa sırada yerleştir
        for i, (btn_text, btn_val, btn_style) in enumerate(reversed(right_specs)):
            st = style_map.get(btn_style, style_map["secondary"])
            b = ctk.CTkButton(
                btn_inner,
                text=btn_text,
                height=34,
                width=max(94, len(btn_text) * 8 + 28),
                corner_radius=8,
                font=ctk.CTkFont(family=FONT_FAMILY, size=12, weight="bold"),
                command=lambda v=btn_val: self._choose(v),
                **st,
            )
            b.pack(side="right", padx=(10 if i > 0 else 0, 0))
            self.action_buttons[btn_val] = b

        self.bind("<Escape>", lambda _e: self._choose(self.cancel_value))
        self.bind("<Return>", lambda _e: self._choose(self.default_value))
        self.protocol("WM_DELETE_WINDOW", lambda: self._choose(self.cancel_value))

        _apply_windows_titlebar_theme(self, mode)
        self._fit_and_center()

    def _toggle_details(self) -> None:
        if self.detail_frame is None or self.btn_toggle_detail is None:
            return
        self.is_details_open = not self.is_details_open
        if self.is_details_open:
            self.detail_frame.pack(fill="both", expand=True, pady=(8, 0))
            self.btn_toggle_detail.configure(text="▲ Teknik detayları gizle")
        else:
            self.detail_frame.pack_forget()
            self.btn_toggle_detail.configure(text="▼ Teknik detayları göster")
        self._fit_and_center(reposition=False)

    def _copy_details(self) -> None:
        if not self.details_text:
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(self.details_text)
            if self.btn_copy_detail is not None:
                self.btn_copy_detail.configure(text="Kopyalandı ✓")
        except Exception:
            pass

    def _fit_and_center(self, reposition: bool = True) -> None:
        self.update_idletasks()
        w = max(430, min(560, self.winfo_reqwidth() + 8))
        h = max(175, min(640, self.winfo_reqheight()))
        if not reposition:
            try:
                cur_x = self.winfo_x()
                cur_y = self.winfo_y()
                self.geometry(f"{w}x{h}+{cur_x}+{cur_y}")
                return
            except Exception:
                pass

        try:
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            if self._parent_top is not None and not _is_window_withdrawn(self._parent_top):
                px = self._parent_top.winfo_rootx()
                py = self._parent_top.winfo_rooty()
                pw = self._parent_top.winfo_width()
                ph = self._parent_top.winfo_height()
                if pw > 1 and ph > 1:
                    x = px + (pw - w) // 2
                    y = py + (ph - h) // 2
                else:
                    x = (sw - w) // 2
                    y = (sh - h) // 2
            else:
                x = (sw - w) // 2
                y = (sh - h) // 2
            x = max(12, min(x, max(12, sw - w - 12)))
            y = max(12, min(y, max(12, sh - h - 40)))
            self.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            self.geometry(f"{w}x{h}")

    def _choose(self, value: Any) -> None:
        self.result = value
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass

    def show_modal(self) -> Any:
        try:
            if self._parent_top is not None and not _is_window_withdrawn(self._parent_top):
                self.transient(self._parent_top)
        except Exception:
            pass
        try:
            self.grab_set()
        except Exception:
            pass
        try:
            self.lift()
            focus_key = self.cancel_value if self.danger else self.default_value
            focus_btn = self.action_buttons.get(focus_key)
            if focus_btn is not None:
                focus_btn.focus_set()
            else:
                self.focus_force()
        except Exception:
            pass
        try:
            self.wait_window(self)
        except Exception:
            pass
        return self.result


def _tk_mock_delegate(fn_name: str, title: str, message: str, parent: Any = None):
    """Testlerde `tkinter.messagebox.<fn>` patch edildiyse doğrudan mock sonucu döner."""
    fn = getattr(_tk_mb, fn_name, None)
    if _unittest_mock is not None and isinstance(fn, _unittest_mock.NonCallableMock):
        return True, fn(title, message, parent=parent)
    return False, None


def _infer_info_kind(title: str, message: str) -> str:
    txt = f"{title} {message}".lower()
    for kw in _SUCCESS_KEYWORDS:
        if kw in txt:
            return "success"
    return "info"


def _infer_destructive(title: str, message: str) -> bool:
    txt = f"{title} {message}".lower()
    return any(kw in txt for kw in _DESTRUCTIVE_KEYWORDS)


def showinfo(
    title: str = "Bilgi",
    message: str = "",
    parent: Any = None,
    *,
    ok_text: str = "Tamam",
    toast: bool = False,
    toast_type: Optional[str] = None,
    details: Optional[str] = None,
    **kwargs,
):
    mocked, m_res = _tk_mock_delegate("showinfo", title, message, parent=parent)
    if mocked:
        return m_res

    inferred_kind = _infer_info_kind(title, message)
    if toast:
        resolved_toast = toast_type or ("success" if inferred_kind == "success" else "info")
        if show_toast(parent, message or title, toast_type=resolved_toast):
            return OK
        # Pencere gizliyse headless akışı bloklamadan güvenle dön
        top = _resolve_toplevel(parent)
        if top is None or _is_window_withdrawn(top):
            return OK

    btn_style = "success" if inferred_kind == "success" else "primary"
    dlg = ModernMessageDialog(
        parent=parent,
        title=title,
        message=message,
        kind=inferred_kind,
        buttons=[(ok_text, OK, btn_style)],
        default_value=OK,
        cancel_value=OK,
        details=details,
    )
    return dlg.show_modal()


def showwarning(
    title: str = "Uyarı",
    message: str = "",
    parent: Any = None,
    *,
    ok_text: str = "Tamam",
    details: Optional[str] = None,
    **kwargs,
):
    mocked, m_res = _tk_mock_delegate("showwarning", title, message, parent=parent)
    if mocked:
        return m_res

    dlg = ModernMessageDialog(
        parent=parent,
        title=title,
        message=message,
        kind="warning",
        buttons=[(ok_text, OK, "warning")],
        default_value=OK,
        cancel_value=OK,
        details=details,
    )
    return dlg.show_modal()


def showerror(
    title: str = "Hata",
    message: str = "",
    parent: Any = None,
    *,
    ok_text: str = "Tamam",
    details: Optional[str] = None,
    **kwargs,
):
    mocked, m_res = _tk_mock_delegate("showerror", title, message, parent=parent)
    if mocked:
        return m_res

    dlg = ModernMessageDialog(
        parent=parent,
        title=title,
        message=message,
        kind="error",
        buttons=[(ok_text, OK, "danger")],
        default_value=OK,
        cancel_value=OK,
        details=details,
    )
    return dlg.show_modal()


def askyesno(
    title: str = "Onay",
    message: str = "",
    parent: Any = None,
    *,
    yes_text: str = "Evet",
    no_text: str = "Hayır",
    danger: Optional[bool] = None,
    icon: Optional[str] = None,
    **kwargs,
) -> bool:
    mocked, m_res = _tk_mock_delegate("askyesno", title, message, parent=parent)
    if mocked:
        return bool(m_res)

    is_danger = _infer_destructive(title, message) if danger is None else bool(danger)
    dlg = ModernMessageDialog(
        parent=parent,
        title=title,
        message=message,
        kind="danger" if is_danger else "question",
        buttons=[
            (no_text, False, "secondary"),
            (yes_text, True, "danger" if is_danger else "primary"),
        ],
        default_value=False if is_danger else True,
        cancel_value=False,
        danger=is_danger,
        icon_name=icon,
    )
    return bool(dlg.show_modal())


def askokcancel(
    title: str = "Onay",
    message: str = "",
    parent: Any = None,
    *,
    ok_text: str = "Tamam",
    cancel_text: str = "İptal",
    danger: Optional[bool] = None,
    icon: Optional[str] = None,
    **kwargs,
) -> bool:
    mocked, m_res = _tk_mock_delegate("askokcancel", title, message, parent=parent)
    if mocked:
        return bool(m_res)

    is_danger = _infer_destructive(title, message) if danger is None else bool(danger)
    dlg = ModernMessageDialog(
        parent=parent,
        title=title,
        message=message,
        kind="danger" if is_danger else "question",
        buttons=[
            (cancel_text, False, "secondary"),
            (ok_text, True, "danger" if is_danger else "primary"),
        ],
        default_value=False if is_danger else True,
        cancel_value=False,
        danger=is_danger,
        icon_name=icon,
    )
    return bool(dlg.show_modal())


def askyesnocancel(
    title: str = "Onay",
    message: str = "",
    parent: Any = None,
    *,
    yes_text: str = "Evet",
    no_text: str = "Hayır",
    cancel_text: str = "İptal",
    danger: bool = False,
    icon: Optional[str] = None,
    **kwargs,
) -> Optional[bool]:
    mocked, m_res = _tk_mock_delegate("askyesnocancel", title, message, parent=parent)
    if mocked:
        return m_res

    dlg = ModernMessageDialog(
        parent=parent,
        title=title,
        message=message,
        kind="danger" if danger else "question",
        buttons=[
            (no_text, False, "secondary"),
            (yes_text, True, "danger" if danger else "primary"),
            (cancel_text, None, "ghost"),
        ],
        default_value=True if not danger else None,
        cancel_value=None,
        danger=danger,
        icon_name=icon,
    )
    return dlg.show_modal()
