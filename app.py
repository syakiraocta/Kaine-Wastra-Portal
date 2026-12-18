import base64
import io
import os
import streamlit as st
from PIL import Image, ImageOps
from utils import (
    inject_global_css,
    init_session_state,
    load_catalog,
    get_image_path,
)

# 1. Konfigurasi halaman utama
st.set_page_config(
    page_title="Kainé — Slow Fashion & Kriya Nusantara",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# 2. Terapkan CSS global & state keranjang
inject_global_css()
init_session_state()

# 3. Ambil 3 foto dari masing-masing 5 kategori (Total 15 foto -> Grid 5x3)
@st.cache_data
def get_rich_grid_base64() -> list:
    df = load_catalog()
    b64_list = []
    if df.empty:
        return b64_list

    target_categories = [
        ("Kain & Fabric", 3),
        ("Wanita (Women)", 3),
        ("Pria (Men)", 3),
        ("Aksesori Fashion", 3),
        ("Home Decor", 3),
    ]

    used_paths = set()

    for kategori, jumlah in target_categories:
        sub_df = df[df["Kategori"] == kategori]
        taken = 0
        for _, row in sub_df.iterrows():
            filename = row["Foto Detail"] if (row["Foto Detail"] and taken == 1) else row["Foto"]
            path = get_image_path(row["Kategori"], filename)
            if path and os.path.exists(path) and path not in used_paths:
                used_paths.add(path)
                img = Image.open(path).convert("RGB")
                img = ImageOps.exif_transpose(img)
                img = ImageOps.fit(img, (340, 340), centering=(0.5, 0.5))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=72)
                b64_list.append(base64.b64encode(buf.getvalue()).decode("utf-8"))
                taken += 1
            if taken >= jumlah:
                break

    if len(b64_list) < 15:
        for _, row in df.iterrows():
            path = get_image_path(row["Kategori"], row["Foto"])
            if path and os.path.exists(path) and path not in used_paths:
                used_paths.add(path)
                img = Image.open(path).convert("RGB")
                img = ImageOps.exif_transpose(img)
                img = ImageOps.fit(img, (340, 340), centering=(0.5, 0.5))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=72)
                b64_list.append(base64.b64encode(buf.getvalue()).decode("utf-8"))
            if len(b64_list) >= 15:
                break

    return b64_list[:15]

grid_images = get_rich_grid_base64()

grid_html = "".join(
    [
        f'<div class="bg-tile" style="background-image: url(\'data:image/jpeg;base64,{b64}\');"></div>'
        for b64 in grid_images
    ]
)

# 4. CSS khusus Welcoming Page — Responsif penuh (Windows/Desktop & Mobile)
st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Great+Vibes&family=DM+Sans:wght@400;500;600;700&display=swap');

    .block-container {{
        padding: 0 !important;
        max-width: 100% !important;
        overflow-x: hidden !important;
    }}
    header {{
        visibility: hidden;
    }}
    /* Lapisan grid 15 foto (Desktop: 5 kolom x 3 baris) */
    .kaine-bg-grid {{
        position: fixed;
        top: 0;
        left: 0;
        width: 100vw;
        height: 100dvh;
        display: grid;
        grid-template-columns: repeat(5, 1fr);
        grid-template-rows: repeat(3, 1fr);
        gap: 5px;
        background-color: #241812;
        z-index: 0;
        overflow: hidden;
    }}
    .bg-tile {{
        width: 100%;
        height: 100%;
        background-size: cover;
        background-position: center;
        opacity: 0.34;
        filter: sepia(25%) contrast(100%);
    }}
    /* Overlay cokelat tua agar teks & tombol tajam */
    .kaine-bg-overlay {{
        position: fixed;
        top: 0;
        left: 0;
        width: 100vw;
        height: 100dvh;
        background: radial-gradient(
            circle at center,
            rgba(36, 24, 18, 0.68) 0%,
            rgba(28, 19, 14, 0.86) 100%
        );
        z-index: 1;
    }}
    /* Wrapper tengah layar (dinaikkan agar porsi baris 1 & 3 seimbang) */
    .kaine-hero-content {{
        position: relative;
        z-index: 2;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: flex-end;
        height: 60vh;
        width: 100vw;
        text-align: center;
        padding: 0 1.5rem 0.6rem 1.5rem;
        box-sizing: border-box;
    }}
    /* Judul Kainé diperbesar & otomatis menyesuaikan lebar layar */
    .kaine-hero-title {{
        font-family: 'Great Vibes', cursive !important;
        font-size: clamp(9.5rem, 18vw, 14rem) !important;
        font-weight: 400 !important;
        color: #FFFFFF !important;
        margin: 0 !important;
        line-height: 0.9 !important;
        text-shadow: 0 12px 38px rgba(0, 0, 0, 0.82);
    }}
    /* Subjudul rapi 1 baris di desktop */
    .kaine-hero-subtitle {{
        font-family: 'DM Sans', sans-serif !important;
        font-size: clamp(1.05rem, 1.45vw, 1.28rem) !important;
        font-weight: 500 !important;
        letter-spacing: 0.025em !important;
        color: #F5ECE3 !important;
        margin-top: 1.2rem !important;
        max-width: 760px !important;
        line-height: 1.4;
        text-shadow: 0 2px 14px rgba(0, 0, 0, 0.9);
    }}
    /* Posisi tombol tepat di tengah & naik mengikuti blok teks */
    div[data-testid="stElementContainer"]:has(button) {{
        position: relative !important;
        z-index: 3 !important;
        width: 100vw !important;
        display: flex !important;
        justify-content: center !important;
        margin-top: 2.0rem !important;
    }}
    div[data-testid="stButton"],
    div.stButton {{
        width: fit-content !important;
        display: inline-flex !important;
        justify-content: center !important;
    }}
    /* Tombol proporsional */
    div[data-testid="stButton"] button,
    div.stButton > button {{
        min-width: 240px !important;
        min-height: 50px !important;
        width: auto !important;
        height: auto !important;
        background-color: #E5C19B !important;
        border: 2px solid #FFFFFF !important;
        border-radius: 9px !important;
        padding: 0.72rem 2.3rem !important;
        box-shadow: 0 10px 26px rgba(0, 0, 0, 0.55) !important;
        transition: all 0.25s ease !important;
        white-space: nowrap !important;
    }}
    div[data-testid="stButton"] button,
    div[data-testid="stButton"] button div,
    div[data-testid="stButton"] button p,
    div[data-testid="stButton"] button span,
    div[data-testid="stButton"] [data-testid="stMarkdownContainer"] p {{
        font-family: 'DM Sans', sans-serif !important;
        font-size: 0.9rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.11em !important;
        text-transform: uppercase !important;
        color: #1F140E !important;
        margin: 0 !important;
        line-height: 1.2 !important;
    }}
    div[data-testid="stButton"] button:hover,
    div.stButton > button:hover {{
        background-color: #FFFFFF !important;
        border-color: #E5C19B !important;
        transform: translateY(-2px);
        box-shadow: 0 14px 30px rgba(0, 0, 0, 0.7) !important;
    }}

    /* Tablet / Laptop layar kecil */
    @media (max-width: 1024px) {{
        .kaine-hero-content {{
            height: 57vh;
        }}
        .kaine-hero-title {{
            font-size: clamp(7rem, 16vw, 10.5rem) !important;
        }}
        .kaine-hero-subtitle {{
            font-size: clamp(0.95rem, 1.8vw, 1.15rem) !important;
            max-width: 85% !important;
        }}
    }}

    /* HP / Mobile */
    @media (max-width: 768px) {{
        .kaine-bg-grid {{
            grid-template-columns: repeat(3, 1fr);
            grid-template-rows: repeat(5, 1fr);
        }}
        .kaine-hero-content {{
            height: 57dvh;
            padding: 0 1.2rem 0.5rem 1.2rem;
        }}
        .kaine-hero-title {{
            font-size: clamp(5.8rem, 24vw, 8.2rem) !important;
        }}
        .kaine-hero-subtitle {{
            font-size: 0.92rem !important;
            max-width: 92% !important;
            margin-top: 1rem !important;
            line-height: 1.45;
        }}
        div[data-testid="stElementContainer"]:has(button) {{
            margin-top: 1.6rem !important;
        }}
        div[data-testid="stButton"] button,
        div.stButton > button {{
            min-width: 210px !important;
            min-height: 46px !important;
            padding: 0.65rem 1.8rem !important;
        }}
        div[data-testid="stButton"] [data-testid="stMarkdownContainer"] p {{
            font-size: 0.82rem !important;
        }}
    }}
    </style>

    <div class="kaine-bg-grid">{grid_html}</div>
    <div class="kaine-bg-overlay"></div>
    <div class="kaine-hero-content">
        <div class="kaine-hero-title">Kainé</div>
        <div class="kaine-hero-subtitle">
            Slow fashion berakar pada kriya tekstil Nusantara dan pewarnaan alam.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Tombol masuk ke Beranda
if st.button("Jelajahi Koleksi"):
    st.switch_page("pages/1_Beranda.py")