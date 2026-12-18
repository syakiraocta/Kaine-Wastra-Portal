import os
import re
import urllib.parse
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageOps

# ==========================================
# KONFIGURASI UTAMA
# ==========================================
EXCEL_FILE = "Kaine_Katalog.xlsx"
SHEET_NAME = "Katalog"
WA_NUMBER = "6287766291174"  # Fallback jika Secrets belum diisi

CATEGORY_FOLDER_MAP = {
    "Aksesori Fashion": "Accessories",
    "Kain & Fabric": "Fabric",
    "Home Decor": "Home Decor",
    "Pria (Men)": "Man",
    "Packaging": "Packaging",
    "Wanita (Women)": "Women",
}


def get_whatsapp_number(raw_phone: str | None = None) -> str:
    """Normalisasi nomor WA ke format 628xxxxxxxxxx (utamakan Secrets)."""
    candidates = [raw_phone or ""]
    try:
        candidates.append(st.secrets.get("WHATSAPP_PHONE", ""))
    except Exception:
        pass
    candidates.append(os.environ.get("WHATSAPP_PHONE", ""))
    candidates.append(WA_NUMBER)

    for cand in candidates:
        digits = re.sub(r"\D", "", str(cand or "").strip())
        if not digits:
            continue
        if digits.startswith("0"):
            digits = "62" + digits[1:]
        elif digits.startswith("8"):
            digits = "62" + digits
        if digits.startswith("628") and 10 <= len(digits) <= 15:
            return digits
    return ""


def build_whatsapp_link(items_summary: str, total_harga: int, raw_phone: str | None = None) -> str:
    """Membuat link checkout WhatsApp otomatis."""
    phone = get_whatsapp_number(raw_phone)
    if not phone:
        return ""
    pesan = (
        f"Halo *Kainé*, saya ingin memesan produk berikut:\n\n"
        f"{items_summary}\n"
        f"*Total Estimasi:* {format_rupiah(total_harga)}\n"
        f"*(Sudah termasuk gratis Thank You & Care Card - PACK_04)*\n\n"
        f"Mohon info ketersediaan stok dan ongkos kirim. Terima kasih!"
    )
    return f"https://wa.me/{phone}?text={urllib.parse.quote(pesan)}"
