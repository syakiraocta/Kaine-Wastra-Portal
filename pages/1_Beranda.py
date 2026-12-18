import os
import re
import pandas as pd
import streamlit as st
from PIL import Image, ImageOps
from utils import (
    inject_global_css,
    init_session_state,
    load_catalog,
    get_image_path,
    format_rupiah,
    render_kaine_header,
    render_page_nav,
    CATEGORY_FOLDER_MAP,
)

DEFAULT_WA_NUMBER = "000000000000"

st.set_page_config(
    page_title="Beranda — Kainé",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_global_css()
init_session_state()


def clean_cell(val) -> str:
    if val is None:
        return ""
    try:
        if pd.isna(val):
            return ""
    except (TypeError, ValueError):
        pass
    s = str(val).strip()
    return "" if s.lower() in ("nan", "none", "-") else s


def norm_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name or "").strip().lower())


def find_column(columns, candidates):
    norm_map = {norm_col(c): c for c in columns}
    for cand in candidates:
        key = norm_col(cand)
        if key in norm_map:
            return norm_map[key]
    for norm_key, orig in norm_map.items():
        if any(norm_col(cand) in norm_key for cand in candidates):
            return orig
    return None


def parse_number(val, default: int = 0) -> int:
    s = clean_cell(val)
    if not s:
        return default
    m = re.search(r"\d[\d.,]*", s)
    if not m:
        return default
    digits = re.sub(r"\D", "", m.group(0))
    return int(digits) if digits else default


def is_hidden_care_card(nama_txt: str, kat_txt: str) -> bool:
    n = (nama_txt or "").lower()
    k = (kat_txt or "").lower()
    is_care = any(w in n for w in ["thank you", "care card", "care guide"])
    return is_care or ("packaging" in k and "dalam proses" in n)


@st.cache_data
def load_beranda_thumb(path: str, size=(420, 420)):
    if not path or not os.path.exists(path):
        return None
    img = Image.open(path).convert("RGB")
    img = ImageOps.exif_transpose(img)
    return ImageOps.fit(img, size, centering=(0.5, 0.5))


def add_item_to_cart(sku: str, nama: str, kategori: str, harga: int, toko: str, foto: str, qty: int = 1):
    cart = st.session_state.setdefault("cart", {})
    if not isinstance(cart, dict):
        cart = {}
        st.session_state["cart"] = cart
    if sku in cart and isinstance(cart[sku], dict):
        cart[sku]["qty"] = int(cart[sku].get("qty", 0)) + int(qty)
    else:
        cart[sku] = {
            "sku": sku,
            "ukuran": "All Size",
            "nama": nama,
            "kategori": kategori,
            "harga": int(harga),
            "toko": toko,
            "wa_toko": DEFAULT_WA_NUMBER,
            "foto": foto,
            "qty": int(qty),
            "selected": True,
        }


@st.dialog("Deskripsi Produk", width="medium")
def show_product_popup(item: dict):
    left, right = st.columns([1.0, 1.3], gap="small")
    with left:
        thumb = load_beranda_thumb(get_image_path(item["kategori"], item["foto"]), size=(420, 420))
        if thumb:
            st.image(thumb, use_container_width=True)
        else:
            st.markdown('<div class="img-empty">Foto belum tersedia</div>', unsafe_allow_html=True)
    with right:
        st.caption(item["kategori"].upper())
        st.markdown(f"### {item['nama']}")
        st.caption(f"🏪 {item['toko']} · `{item['sku']}`")
        st.markdown(f"**{format_rupiah(item['harga'])}**")
        st.write(item["deskripsi"])

        a1, a2 = st.columns(2, gap="small")
        with a1:
            if st.button("Halaman Detail", use_container_width=True, key=f"pdlg_det_{item['sku']}"):
                st.session_state["selected_sku"] = item["sku"]
                st.switch_page("pages/3_Detail_Produk.py")
        with a2:
            if st.button("+ Keranjang", type="primary", use_container_width=True, key=f"pdlg_add_{item['sku']}"):
                add_item_to_cart(
                    sku=item["sku"],
                    nama=item["nama"],
                    kategori=item["kategori"],
                    harga=item["harga"],
                    toko=item["toko"],
                    foto=item["foto"],
                    qty=1,
                )
                st.toast(f"✅ {item['nama']} ditambahkan ke keranjang!")
                st.rerun()


st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.0rem !important;
        padding-bottom: 3rem !important;
        max-width: 1320px !important;
    }
    div[data-testid="stDialog"] > div > div {
        max-width: 660px !important;
        width: 92vw !important;
        border-radius: 14px !important;
    }
    .hero-box {
        background: #F4ECE1;
        border: 1px solid #E5D9CC;
        border-radius: 12px;
        padding: 1.5rem 1.75rem;
        margin-bottom: 0.9rem;
    }
    .hero-kicker {
        font-size: 0.72rem;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: #7A6457;
        margin-bottom: 0.25rem;
    }
    .hero-brand {
        font-family: 'Great Vibes', cursive;
        font-size: 2.6rem;
        color: #241812;
        line-height: 1.1;
        margin-bottom: 0.35rem;
    }
    .hero-copy {
        color: #4A3B32;
        font-size: 0.95rem;
        margin: 0;
    }
    .section-title {
        font-family: 'Cormorant Garamond', serif;
        font-size: 1.85rem;
        font-weight: 700;
        color: #241812;
        margin: 1.35rem 0 0.15rem 0;
    }
    .section-sub {
        color: #6B5649;
        font-size: 0.88rem;
        margin-bottom: 0.85rem;
    }
    .cat-title {
        font-weight: 700;
        font-size: 0.98rem;
        color: #241812;
        margin-top: 0.45rem;
    }
    .cat-meta {
        font-size: 0.78rem;
        color: #7A6457;
        margin-bottom: 0.45rem;
    }
    .cat-preview-box {
        background: #F7F2EA;
        border: 1px solid #E5D9CC;
        border-radius: 8px;
        padding: 0.55rem 0.7rem;
        font-size: 0.79rem;
        color: #4A3B32;
        line-height: 1.45;
        margin-bottom: 0.55rem;
    }
    .feat-cat {
        font-size: 0.68rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #8C7362;
    }
    .feat-title {
        font-weight: 700;
        font-size: 0.95rem;
        color: #241812;
        line-height: 1.25;
        margin: 0.1rem 0 0.2rem 0;
    }
    .feat-store {
        font-size: 0.76rem;
        color: #7A6457;
        margin-bottom: 0.35rem;
    }
    .feat-desc {
        font-size: 0.82rem;
        color: #4A3B32;
        line-height: 1.45;
        min-height: 3.6em;
        margin-bottom: 0.45rem;
    }
    .feat-price {
        font-weight: 700;
        font-size: 0.92rem;
        color: #241812;
        margin-bottom: 0.45rem;
    }
    .img-empty {
        background: #EDE5D8;
        color: #7A6457;
        height: 190px;
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 0.82rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# 1. Header atas (Kainé + Portal)
render_kaine_header(active_page="beranda", show_portal_button=True, show_subnav=False)

# 2. Kotak Hero
st.markdown(
    """
    <div class="hero-box">
        <div class="hero-kicker">Kriya Tekstil &amp; Gaya Hidup</div>
        <div class="hero-brand">Kainé</div>
        <p class="hero-copy">Tekstil Nusantara berbahan serat alami dan pewarnaan alam untuk keseharian Anda.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# 3. Navigasi 3 halaman tepat di bawah kotak hero
render_page_nav(active_page="beranda", key_prefix="home_nav")
st.markdown("<hr style='margin: 0.75rem 0 1.1rem 0; border-color: #E5D9CC;'>", unsafe_allow_html=True)

df = load_catalog()
if df.empty:
    st.info("Katalog belum dapat dimuat.")
    st.stop()

col_nama = find_column(df.columns, ["Nama Produk", "Produk", "Nama"]) or df.columns[0]
col_sku = find_column(df.columns, ["Kode Produk", "SKU", "Kode", "ID Produk"])
col_kat = find_column(df.columns, ["Kategori", "Category"]) or "Kategori"
col_harga = find_column(df.columns, ["Harga (Rp)", "Harga", "Price"])
col_toko = find_column(df.columns, ["Toko", "Penjual", "Mitra", "Merchant", "Seller"])
col_foto = find_column(df.columns, ["Foto", "Foto Utama", "Gambar"])
col_desc = find_column(
    df.columns,
    ["Deskripsi", "Deskripsi Produk", "Cerita", "Keterangan", "Detail", "Catatan"],
)

rows = []
for idx, r in df.iterrows():
    nama = clean_cell(r.get(col_nama)) or "Produk Kainé"
    kat = clean_cell(r.get(col_kat)) or "Kainé"
    if is_hidden_care_card(nama, kat):
        continue
    sku = clean_cell(r.get(col_sku)) if col_sku else ""
    if not sku:
        sku = f"PROD_{idx}"
    toko = clean_cell(r.get(col_toko)) or ("Kainé" if "packaging" in kat.lower() else "Mitra Kainé")
    harga = parse_number(r.get(col_harga), 0) if col_harga else 0
    foto = clean_cell(r.get(col_foto)) if col_foto else ""
    desc = clean_cell(r.get(col_desc)) if col_desc else ""
    if not desc:
        desc = f"Koleksi {kat.lower()} pilihan dari {toko} dengan sentuhan kriya lokal."
    rows.append({
        "sku": sku,
        "nama": nama,
        "kategori": kat,
        "harga": harga,
        "toko": toko,
        "foto": foto,
        "deskripsi": desc,
    })

clean_df = pd.DataFrame(rows)

# ==========================================
# 4. JELAJAHI KATEGORI (BOX DI ATAS, 1 TOMBOL DI BAWAH)
# ==========================================
st.markdown('<div class="section-title">Jelajahi Kategori</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="section-sub">Lihat ringkasan barang di atas, lalu buka langsung kategorinya di Katalog.</div>',
    unsafe_allow_html=True,
)

categories = list(CATEGORY_FOLDER_MAP.keys())
for cat_val in clean_df["kategori"].dropna().unique().tolist():
    if cat_val not in categories:
        categories.append(cat_val)

CAT_COLS = 3
for start in range(0, len(categories), CAT_COLS):
    cols = st.columns(CAT_COLS, gap="medium")
    for i, cat_name in enumerate(categories[start : start + CAT_COLS]):
        sub = clean_df[clean_df["kategori"] == cat_name]
        count_items = len(sub)
        sample_stores = sorted({s for s in sub["toko"].tolist() if s})[:2]
        sample_foto = sub["foto"].iloc[0] if (not sub.empty and sub["foto"].iloc[0]) else ""
        thumb = load_beranda_thumb(get_image_path(cat_name, sample_foto), size=(420, 300))

        preview_lines = [f"• {r['nama']}" for _, r in sub.head(3).iterrows()]
        if count_items > 3:
            preview_lines.append(f"+ {count_items - 3} lainnya")
        preview_html = "<br>".join(preview_lines) if preview_lines else "Belum ada barang."

        with cols[i]:
            with st.container(border=True):
                if thumb:
                    st.image(thumb, use_container_width=True)
                else:
                    st.markdown('<div class="img-empty">Kategori Kainé</div>', unsafe_allow_html=True)

                store_hint = ", ".join(sample_stores) if sample_stores else "Kurasi Kainé"
                st.markdown(f'<div class="cat-title">{cat_name}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="cat-meta">{count_items} produk · {store_hint}</div>', unsafe_allow_html=True)

                st.markdown(f'<div class="cat-preview-box">{preview_html}</div>', unsafe_allow_html=True)

                if st.button("Buka di Katalog", key=f"open_cat_{cat_name}", use_container_width=True):
                    st.session_state["selected_category"] = cat_name
                    st.switch_page("pages/2_Katalog.py")

# ==========================================
# 5. PRODUK PILIHAN (DENGAN DESKRIPSI)
# ==========================================
st.markdown('<div class="section-title">Produk Pilihan</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="section-sub">Baca ringkasan deskripsi tiap koleksi, buka detailnya, atau masukkan ke keranjang.</div>',
    unsafe_allow_html=True,
)

featured = clean_df.head(6)
FEAT_COLS = 3
for start in range(0, len(featured), FEAT_COLS):
    cols = st.columns(FEAT_COLS, gap="medium")
    chunk = featured.iloc[start : start + FEAT_COLS]
    for i, (_, item) in enumerate(chunk.iterrows()):
        item_dict = item.to_dict()
        thumb = load_beranda_thumb(get_image_path(item_dict["kategori"], item_dict["foto"]), size=(420, 420))
        short_desc = item_dict["deskripsi"]
        if len(short_desc) > 125:
            short_desc = short_desc[:122].rstrip() + "..."

        with cols[i]:
            with st.container(border=True):
                if thumb:
                    st.image(thumb, use_container_width=True)
                else:
                    st.markdown('<div class="img-empty">Foto belum tersedia</div>', unsafe_allow_html=True)

                st.markdown(f'<div class="feat-cat">{item_dict["kategori"]}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="feat-title">{item_dict["nama"]}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="feat-store">🏪 {item_dict["toko"]}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="feat-desc">{short_desc}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="feat-price">{format_rupiah(item_dict["harga"])}</div>', unsafe_allow_html=True)

                b1, b2 = st.columns(2, gap="small")
                with b1:
                    if st.button("Deskripsi", key=f"feat_desc_{item_dict['sku']}_{start}_{i}", use_container_width=True):
                        show_product_popup(item_dict)
                with b2:
                    if st.button("+ Keranjang", key=f"feat_add_{item_dict['sku']}_{start}_{i}", use_container_width=True):
                        add_item_to_cart(
                            sku=item_dict["sku"],
                            nama=item_dict["nama"],
                            kategori=item_dict["kategori"],
                            harga=item_dict["harga"],
                            toko=item_dict["toko"],
                            foto=item_dict["foto"],
                            qty=1,
                        )
                        st.toast(f"✅ {item_dict['nama']} ditambahkan ke keranjang!")
                        st.rerun()