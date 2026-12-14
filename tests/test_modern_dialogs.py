import os
from pathlib import Path
import tkinter as tk
import unittest
from unittest.mock import patch

import customtkinter as ctk

import ui.theme as theme
from ui import dialogs
from ui.dialogs import ModernMessageDialog, ToastNotification, show_toast
from ui.icons import clear_icon_cache, get_icon


class TestModernDialogs(unittest.TestCase):
    def setUp(self):
        theme.set_app_theme("light")

    def tearDown(self):
        theme.set_app_theme("light")

    def test_alert_icons_render_cleanly(self):
        clear_icon_cache()
        root = ctk.CTk()
        root.withdraw()
        try:
            for icon_name in ("info", "check_circle", "alert_triangle", "x_circle", "help_circle", "trash"):
                img = get_icon(icon_name, color="#DC2626", size=22, master=root)
                self.assertIsNotNone(img)
        finally:
            root.destroy()

    def test_dialog_variants_light_and_dark(self):
        root = ctk.CTk()
        root.withdraw()
        try:
            for mode, expected_surface in (("light", "#FFFFFF"), ("dark", "#1E293B")):
                theme.set_app_theme(mode)
                for kind in ("info", "success", "warning", "error", "question", "danger"):
                    dlg = ModernMessageDialog(
                        root,
                        title=f"Başlık ({kind})",
                        message="Test mesaj içeriği",
                        kind=kind,
                        details="Detay satırı 1\nDetay satırı 2" if kind == "error" else None,
                    )
                    dlg.update_idletasks()
                    self.assertEqual(str(dlg.cget("fg_color")).upper(), expected_surface)

                    if kind == "error":
                        self.assertIsNotNone(dlg.btn_toggle_detail)
                        self.assertFalse(dlg.is_details_open)
                        dlg.btn_toggle_detail.invoke()
                        self.assertTrue(dlg.is_details_open)
                        dlg.btn_copy_detail.invoke()
                        self.assertIn("Kopyalandı", dlg.btn_copy_detail.cget("text"))
                    dlg.destroy()
        finally:
            root.destroy()

    def test_danger_confirmation_styling_and_safe_default(self):
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = ModernMessageDialog(
                root,
                title="Öğretmen Silme Onayı",
                message="'AHMET YILMAZ' adlı öğretmeni silmek istiyor musunuz?",
                kind="question",
                buttons=[
                    ("Vazgeç", False, "secondary"),
                    ("Öğretmeni Sil", True, "danger"),
                ],
                default_value=True,
                cancel_value=False,
                danger=True,
            )
            dlg.update_idletasks()
            btn_delete = dlg.action_buttons[True]
            self.assertEqual(str(btn_delete.cget("fg_color")).upper(), "#DC2626")
            self.assertEqual(dlg.default_value, False)

            # Yanlışlıkla Enter basılırsa silme yerine güvenli iptal (False) seçilmeli
            dlg.event_generate("<Return>")
            dlg.update()
            self.assertEqual(dlg.result, False)
        finally:
            root.destroy()

    def test_three_button_yes_no_cancel_results(self):
        root = ctk.CTk()
        root.withdraw()
        try:
            for target_val in (True, False, None):
                dlg = ModernMessageDialog(
                    root,
                    title="Çıkış Onayı",
                    message="Kaydedilmemiş değişiklikleriniz var.",
                    kind="question",
                    buttons=[
                        ("Kaydetmeden Çık", False, "secondary"),
                        ("Kaydet ve Çık", True, "primary"),
                        ("Vazgeç", None, "ghost"),
                    ],
                    default_value=True,
                    cancel_value=None,
                )
                dlg.update_idletasks()
                dlg.action_buttons[target_val].invoke()
                self.assertIs(dlg.result, target_val)
        finally:
            root.destroy()

    def test_tk_messagebox_patch_passthrough(self):
        with patch("tkinter.messagebox.askyesno", return_value=True) as mock_ask:
            res = dialogs.askyesno("Onay", "Test?", danger=True, yes_text="Sil")
            self.assertTrue(res)
            mock_ask.assert_called_once()

        with patch("tkinter.messagebox.showinfo", return_value="ok") as mock_info:
            res2 = dialogs.showinfo("Bilgi", "Kaydedildi", toast=True)
            self.assertEqual(res2, "ok")
            mock_info.assert_called_once()

        with patch("tkinter.messagebox.showerror", return_value="ok") as mock_err:
            res3 = dialogs.showerror("Hata", "Sorun oluştu")
            self.assertEqual(res3, "ok")
            mock_err.assert_called_once()

    def test_show_toast_on_standalone_toplevel(self):
        root = ctk.CTk()
        root.geometry("600x400+40+40")
        root.update_idletasks()
        root.update()
        try:
            shown = show_toast(root, "Ayarlar kaydedildi", toast_type="success", duration_ms=0)
            self.assertTrue(shown)
            toast = getattr(root, "_active_toast", None)
            self.assertIsInstance(toast, ToastNotification)
            toast.dismiss()
        finally:
            root.destroy()

    def test_no_legacy_tkinter_messagebox_imports_in_ui(self):
        ui_dir = Path("ui")
        offenders = []
        for py_file in sorted(ui_dir.glob("*.py")):
            if py_file.name == "dialogs.py":
                continue
            txt = py_file.read_text(encoding="utf-8")
            for idx, line in enumerate(txt.splitlines(), 1):
                if "tkinter" in line and "messagebox" in line:
                    offenders.append(f"{py_file.name}:{idx}: {line.strip()}")
        self.assertEqual(offenders, [], f"Eski tkinter.messagebox importları kaldı: {offenders}")


if __name__ == "__main__":
    unittest.main()
