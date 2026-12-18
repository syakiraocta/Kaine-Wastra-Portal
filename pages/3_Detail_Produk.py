import os
import re
import urllib.parse
import pandas as pd
import streamlit as st
from PIL import Image, ImageOps
from utils import (
    inject_global_css,
    init_session_state,
    load_catalog,
    get_image_path,
    get_whatsapp_number,
)

FALLBACK_WA_NUMBER = "6287766291174"

# Isi pemetaan manual di sini jika kolom toko di Excel kosong / belum terhubung
MANUAL_SKU_STORE = {}
MANUAL_CATEGORY_STORE = {}

st.set_page_config(
    page_title="Detail Produk — Kainé",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_global_css()
init_session_state()


def get_default_wa_number() -> str:
    return get_whatsapp_number() or FALLBACK_WA_NUMBER


def get_cart_page_path() -> str:
    for candidate in ("pages/4_keranjang.py", "pages/4_Keranjang.py"):
        if os.path.exists(candidate):
            return candidate
    return "pages/4_keranjang.py"


def go_back_to_full_catalog():
    st.session_state.pop("selected_sku", None)
    st.session_state.pop("checkout_focus_key", None)
    st.switch_page("pages/2_Katalog.py")


def normalize_col_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name or "").strip().lower())


def find_column(columns, candidates):
    norm_map = {normalize_col_name(c): c for c in columns}
    for cand in candidates:
        key = normalize_col_name(cand)
        if key in norm_map:
            return norm_map[key]
    for norm_key, orig in norm_map.items():
        if any(normalize_col_name(cand) in norm_key for cand in candidates):
            return orig
    return None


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


def parse_number(val, default: float = 0.0) -> float:
    s = clean_cell(val)
    if not s:
        return default
    s = s.replace(",", ".")
    m = re.search(r"\d+(?:\.\d+)?", s)
    if not m:
        return default
    try:
        return float(m.group(0))
    except ValueError:
        return default


def estimate_meters_from_size_text(size_text: str) -> float:
    s = clean_cell(size_text).lower().replace(",", ".")
    if not s:
        return 0.0
    cm_matches = re.findall(r"(\d+(?:\.\d+)?)\s*cm", s)
    if cm_matches:
        vals = [float(x) for x in cm_matches]
        return max(vals) / 100.0
    m_match = re.search(r"(\d+(?:\.\d+)?)\s*m\b", s)
    if m_match:
        return float(m_match.group(1))
    return 0.0


def normalize_wa_number(raw_number) -> str:
    fallback = get_default_wa_number()
    digits = re.sub(r"\D", "", clean_cell(raw_number))
    if not digits or set(digits) == {"0"}:
        return fallback
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    elif digits.startswith("8"):
        digits = "62" + digits
    if not digits.startswith("628") or not (10 <= len(digits) <= 15):
        return fallback
    return digits


@st.cache_data
def load_excel_store_lookup(excel_path: str = "Kaine_Katalog.xlsx") -> dict:
    lookup = {"sku_to_store": {}, "cat_to_stores": {}, "store_wa": {}}
    if not os.path.exists(excel_path):
        return lookup
    try:
        xl = pd.ExcelFile(excel_path)
        for sheet in xl.sheet_names:
            sub = xl.parse(sheet)
            if sub.empty:
                continue
            sku_col = find_column(sub.columns, ["Kode Produk", "SKU", "Kode", "ID Produk"])
            cat_col = find_column(sub.columns, ["Kategori", "Category"])
            store_col = find_column(
                sub.columns,
                ["Toko", "Penjual", "Nama Toko", "Toko / Penjual", "Mitra", "Merchant", "Seller", "Store", "UMKM"],
            )
            wa_col = find_column(
                sub.columns,
                ["No WA", "WhatsApp", "WA", "WA Toko", "No WhatsApp", "No HP", "Telepon", "Kontak"],
            )
            if store_col:
                for _, r in sub.iterrows():
                    store_val = clean_cell(r.get(store_col))
                    if not store_val:
                        continue
                    if wa_col:
                        wa_val = clean_cell(r.get(wa_col))
                        if wa_val:
                            lookup["store_wa"][store_val] = normalize_wa_number(wa_val)
                    if sku_col:
                        sku_val = clean_cell(r.get(sku_col))
                        if sku_val:
                            lookup["sku_to_store"][sku_val] = store_val
                    if cat_col:
                        cat_val = clean_cell(r.get(cat_col))
                        if cat_val:
                            lst = lookup["cat_to_stores"].setdefault(cat_val, [])
                            if store_val not in lst:
                                lst.append(store_val)
    except Exception:
        pass
    return lookup


def extract_store_wa(row_dict: dict, toko_val: str, store_lookup: dict) -> str:
    for key in ["No WA", "WhatsApp", "WA", "WA Toko", "No WhatsApp", "No HP", "Telepon", "Kontak"]:
        val = clean_cell(row_dict.get(key))
        if val:
            return normalize_wa_number(val)
    if toko_val in store_lookup.get("store_wa", {}):
        return store_lookup["store_wa"][toko_val]
    return get_default_wa_number()


def format_rupiah(value) -> str:
    try:
        return f"Rp {int(float(value)):,}".replace(",", ".")
    except (ValueError, TypeError):
        return f"Rp {value}"


@st.cache_data
def load_cropped_image(path: str, size=(600, 720)):
    if not path or not os.path.exists(path):
        return None
    img = Image.open(path).convert("RGB")
    img = ImageOps.exif_transpose(img)
    return ImageOps.fit(img, size, centering=(0.5, 0.5))


def is_non_fabric_goods(kategori: str, nama: str) -> bool:
    text = f"{kategori} {nama}".lower()
    non_fabric_kw = [
        "home decor", "homedecor", "decor", "accessories", "aksesoris",
        "coaster", "tatakan", "pouch", "tas", "bag", "dompet", "kipas",
        "lilin", "candle", "packaging", "box", "keranjang", "craft", "kriya",
    ]
    return any(w in text for w in non_fabric_kw)


def is_fabric_item(kategori: str, nama: str, size_val: str, satuan_val: str) -> bool:
    if is_non_fabric_goods(kategori, nama):
        return False
    cat_k = (kategori or "").lower()
    if any(w in cat_k for w in ["kain", "fabric", "wastra", "tekstil"]):
        return True
    text = f"{nama} {size_val} {satuan_val}".lower()
    return any(
        w in text
        for w in ["kain gulungan", "kain meteran", "kain lurik", "selendang", "yard", "meteran", "lembaran"]
    )


def is_yard_fabric(kategori: str, nama: str, size_val: str, satuan_val: str) -> bool:
    """True hanya jika memang kain gulungan/meteran/yard (bukan selendang/kain panjang per pcs)."""
    if not is_fabric_item(kategori, nama, size_val, satuan_val):
        return False
    text = f"{kategori} {nama} {size_val} {satuan_val}".lower()
    if any(w in text for w in ["selendang", "scarf", "syal", "lembaran", "potong", "kain panjang"]):
        return False
    return any(w in text for w in ["yard", "yd", "meteran", "roll", "gulungan", "per meter"])


def detect_apparel_type(kategori: str, nama: str):
    if is_non_fabric_goods(kategori, nama):
        return None
    text = f"{kategori or ''} {nama or ''}".lower()
    if any(k in text for k in ["rok", "skirt"]):
        return "rok"
    if any(k in text for k in ["pria", "men", "kemeja", "shirt", "batik pria"]):
        return "pria"
    if any(k in text for k in ["wanita", "women", "dress", "blouse", "tunik", "baju"]):
        return "wanita"
    return None


def get_size_chart_df(apparel_type: str) -> pd.DataFrame:
    if apparel_type == "rok":
        return pd.DataFrame(
            [
                {"Ukuran": "S", "Lingkar Pinggang": "66–70 cm", "Lingkar Pinggul": "90–94 cm", "Panjang Rok": "88–90 cm"},
                {"Ukuran": "M", "Lingkar Pinggang": "71–75 cm", "Lingkar Pinggul": "95–99 cm", "Panjang Rok": "90–92 cm"},
                {"Ukuran": "L", "Lingkar Pinggang": "76–82 cm", "Lingkar Pinggul": "100–106 cm", "Panjang Rok": "92–94 cm"},
                {"Ukuran": "XL", "Lingkar Pinggang": "83–89 cm", "Lingkar Pinggul": "107–113 cm", "Panjang Rok": "94–96 cm"},
            ]
        )
    if apparel_type == "pria":
        return pd.DataFrame(
            [
                {"Ukuran": "S", "Lebar Dada": "50 cm", "Panjang Baju": "70 cm", "Panjang Lengan": "24 cm"},
                {"Ukuran": "M", "Lebar Dada": "53 cm", "Panjang Baju": "72 cm", "Panjang Lengan": "25 cm"},
                {"Ukuran": "L", "Lebar Dada": "56 cm", "Panjang Baju": "74 cm", "Panjang Lengan": "26 cm"},
                {"Ukuran": "XL", "Lebar Dada": "59 cm", "Panjang Baju": "76 cm", "Panjang Lengan": "27 cm"},
            ]
        )
    return pd.DataFrame(
        [
            {"Ukuran": "S", "Lingkar Dada": "88–92 cm", "Panjang Baju": "64–68 cm", "Panjang Lengan": "54 cm"},
            {"Ukuran": "M", "Lingkar Dada": "93–97 cm", "Panjang Baju": "66–70 cm", "Panjang Lengan": "55 cm"},
            {"Ukuran": "L", "Lingkar Dada": "98–104 cm", "Panjang Baju": "68–72 cm", "Panjang Lengan": "56 cm"},
            {"Ukuran": "XL", "Lingkar Dada": "105–112 cm", "Panjang Baju": "70–74 cm", "Panjang Lengan": "57 cm"},
        ]
    )


def add_item_to_cart(
    sku: str,
    row_data: dict,
    qty: int = 1,
    size_label: str = "All Size",
    toko_label: str = "Belum terdata",
    wa_toko: str = "",
    select_only_this: bool = False,
) -> str:
    cart = st.session_state.setdefault("cart", {})
    if not isinstance(cart, dict):
        cart = {}
        st.session_state["cart"] = cart

    nama = clean_cell(row_data.get("Nama Produk")) or clean_cell(row_data.get("Kode Produk")) or sku
    kategori = clean_cell(row_data.get("Kategori")) or "Kainé"
    harga_raw = row_data.get("Harga (Rp)", row_data.get("Harga", 0))
    harga = int(parse_number(harga_raw, 0))
    foto = clean_cell(row_data.get("Foto"))
    cart_key = f"{sku}__{size_label}" if size_label and size_label != "All Size" else sku
    safe_wa = normalize_wa_number(wa_toko)

    if select_only_this:
        for _, v in cart.items():
            if isinstance(v, dict):
                v["selected"] = False

    if cart_key in cart and isinstance(cart[cart_key], dict):
        cart[cart_key]["qty"] = int(cart[cart_key].get("qty", 0)) + int(qty)
        cart[cart_key]["toko"] = toko_label
        cart[cart_key]["wa_toko"] = safe_wa
        cart[cart_key]["selected"] = True
    else:
        cart[cart_key] = {
            "sku": sku,
            "ukuran": size_label,
            "nama": nama,
            "kategori": kategori,
            "harga": harga,
            "toko": toko_label,
            "wa_toko": safe_wa,
            "foto": foto,
            "qty": int(qty),
            "selected": True,
        }
    return cart_key


def go_to_payment_or_cart(cart_key: str):
    st.session_state["checkout_focus_key"] = cart_key
    st.session_state["open_payment_section"] = True
    for candidate in ("pages/6_Payment.py", "pages/5_Payment.py", get_cart_page_path()):
        if os.path.exists(candidate):
            st.switch_page(candidate)
            return
    st.switch_page(get_cart_page_path())


df = load_catalog()
store_lookup = load_excel_store_lookup()
cart = st.session_state.get("cart", {})
total_items = sum(
    item["qty"] if isinstance(item, dict) else int(item)
    for item in cart.values()
) if isinstance(cart, dict) else 0

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Great+Vibes&family=DM+Sans:wght@400;500;600;700&display=swap');
    .stApp { background-color: #FAF7F2; }
    .block-container { padding-top: 0.7rem !important; padding-bottom: 3rem !important; max-width: 1280px !important; }
    header { visibility: hidden; height: 0px; }
    .nav-logo { font-family: 'Great Vibes', cursive !important; font-size: 2.3rem !important; color: #241812 !important; line-height: 1 !important; }
    .detail-cat { font-family: 'DM Sans', sans-serif; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.12em; color: #8C7362; font-weight: 600; }
    .detail-title { font-family: 'DM Sans', sans-serif; font-size: 2rem; font-weight: 700; color: #241812; margin: 0.25rem 0 0.4rem 0; line-height: 1.2; }
    .detail-price { font-family: 'DM Sans', sans-serif; font-size: 1.4rem; font-weight: 700; color: #4A3B32; margin-bottom: 1rem; }
    .detail-meta { background: #FFFFFF; border: 1px solid #EAE0D5; border-radius: 12px; padding: 1.1rem 1.3rem; margin-bottom: 1rem; color: #5C4B40; font-family: 'DM Sans', sans-serif; font-size: 0.92rem; line-height: 1.65; }
    .info-box { background: #F5EFE6; border: 1px solid #DECBB4; border-radius: 12px; padding: 1rem 1.2rem; margin: 0.75rem 0 1rem 0; color: #3D2E25; font-family: 'DM Sans', sans-serif; font-size: 0.9rem; line-height: 1.55; }
    </style>
    """,
    unsafe_allow_html=True,
)

cart_page_path = get_cart_page_path()
nav_logo, nav_sp, nav_home, nav_cat, nav_seller, nav_cart = st.columns([2, 2.2, 1.0, 1.0, 1.0, 1.3])
with nav_logo:
    st.markdown('<div class="nav-logo">Kainé</div>', unsafe_allow_html=True)
with nav_home:
    if st.button("Beranda", use_container_width=True):
        st.switch_page("pages/1_Beranda.py")
with nav_cat:
    if st.button("Katalog", use_container_width=True):
        go_back_to_full_catalog()
with nav_seller:
    if st.button("Penjual", use_container_width=True):
        st.switch_page("pages/5_Penjual.py")
with nav_cart:
    cart_label = f"Keranjang ({total_items})" if total_items > 0 else "Keranjang"
    if st.button(cart_label, use_container_width=True):
        st.switch_page(cart_page_path)

st.markdown("<hr style='margin: 0.4rem 0 1.2rem 0; border-color: #E5D9CC;'>", unsafe_allow_html=True)

if df.empty:
    st.warning("Katalog kosong.")
    st.stop()

col_sku = find_column(df.columns, ["Kode Produk", "SKU", "Kode", "ID Produk"])
col_toko = find_column(df.columns, ["Toko", "Penjual", "Toko / Penjual", "Nama Toko", "Mitra", "UMKM"])
col_size = find_column(df.columns, ["Ukuran", "Size", "Dimensi"])
col_satuan = find_column(df.columns, ["Satuan", "Unit", "Tipe Kain", "Jenis Satuan"])
col_meter_pcs = find_column(df.columns, ["Meter Per Pcs", "Konversi Meter", "Panjang Per Pcs", "Panjang (m)", "Panjang Meter"])
col_min_meter = find_column(df.columns, ["Minimal Meter", "Min Meter", "Min Order", "Minimal Order", "Min Beli"])

selected_sku = st.session_state.get("selected_sku")
if not selected_sku:
    st.info("Belum ada produk yang dipilih. Kembali ke tampilan katalog penuh.")
    if st.button("Buka Katalog Penuh", type="primary"):
        go_back_to_full_catalog()
    st.stop()

product_row = None
if col_sku:
    matches = df[df[col_sku].astype(str).str.strip() == str(selected_sku).strip()]
    if not matches.empty:
        product_row = matches.iloc[0]

if product_row is None:
    st.warning(f"Produk dengan kode `{selected_sku}` tidak ditemukan di katalog.")
    if st.button("Kembali ke Katalog Penuh", type="primary"):
        go_back_to_full_catalog()
    st.stop()

row_dict = product_row.to_dict()
sku_val = clean_cell(row_dict.get(col_sku)) if col_sku else "PRODUK_KAINE"
nama_val = clean_cell(row_dict.get("Nama Produk")) or sku_val
kategori_val = clean_cell(row_dict.get("Kategori")) or "Kainé"
harga_val = int(parse_number(row_dict.get("Harga (Rp)", row_dict.get("Harga", 0)), 0))

toko_val = clean_cell(row_dict.get(col_toko)) if col_toko else ""
if not toko_val:
    toko_val = MANUAL_SKU_STORE.get(sku_val) or store_lookup.get("sku_to_store", {}).get(sku_val, "")
if not toko_val:
    toko_val = MANUAL_CATEGORY_STORE.get(kategori_val, "")
if not toko_val:
    cat_stores = store_lookup.get("cat_to_stores", {}).get(kategori_val, [])
    toko_val = cat_stores[0] if cat_stores else "Belum terdata"

wa_toko = extract_store_wa(row_dict, toko_val, store_lookup)
wa_store_label = "Kainé" if toko_val == "Belum terdata" else toko_val

size_val = clean_cell(row_dict.get(col_size)) if col_size else ""
satuan_val = clean_cell(row_dict.get(col_satuan)) if col_satuan else ""
meter_per_pcs = parse_number(row_dict.get(col_meter_pcs), 0.0) if col_meter_pcs else 0.0
if meter_per_pcs <= 0:
    meter_per_pcs = estimate_meters_from_size_text(size_val)
min_meter_excel = parse_number(row_dict.get(col_min_meter), 0.0) if col_min_meter else 0.0

deskripsi_val = (
    clean_cell(row_dict.get("Deskripsi"))
    or clean_cell(row_dict.get("Keterangan"))
    or "Karya kriya & tekstil Nusantara dengan serat alami dan pewarnaan alam."
)

is_fabric = is_fabric_item(kategori_val, nama_val, size_val, satuan_val)
is_yard = is_yard_fabric(kategori_val, nama_val, size_val, satuan_val)
apparel_type = detect_apparel_type(kategori_val, nama_val)

img_col, info_col = st.columns([1.05, 1.15], gap="large")

with img_col:
    foto_utama = get_image_path(kategori_val, row_dict.get("Foto", ""))
    img_utama = load_cropped_image(foto_utama, size=(600, 720))
    if img_utama:
        st.image(img_utama, use_container_width=True)
    else:
        st.info("Foto utama belum tersedia.")

    foto_detail_name = clean_cell(row_dict.get("Foto Detail"))
    if foto_detail_name:
        foto_detail = get_image_path(kategori_val, foto_detail_name)
        img_detail = load_cropped_image(foto_detail, size=(600, 420))
        if img_detail:
            st.caption("Detail Tekstur / Motif")
            st.image(img_detail, use_container_width=True)

with info_col:
    st.markdown(f'<div class="detail-cat">{kategori_val}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="detail-title">{nama_val}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="detail-price">{format_rupiah(harga_val)}</div>', unsafe_allow_html=True)

    size_display = size_val or "Sesuai katalog"
    meter_display = f"±{meter_per_pcs:g} meter" if meter_per_pcs > 0 else "sesuai ukuran potongan"

    meta_html = f"""
    <div class="detail-meta">
        <div><strong>Kode / SKU:</strong> {sku_val}</div>
        <div><strong>Toko / Pengrajin:</strong> {toko_val}</div>
        <div><strong>Ukuran:</strong> {size_display}</div>
    """
    if is_yard and meter_per_pcs > 0:
        meta_html += f"<div><strong>Estimasi per pcs:</strong> {meter_display}</div>"
    meta_html += f"<div style='margin-top: 0.6rem;'>{deskripsi_val}</div></div>"

    if apparel_type:
        tab_desc, tab_size = st.tabs(["Deskripsi Produk", "Size Chart"])
        with tab_desc:
            st.markdown(meta_html, unsafe_allow_html=True)
        with tab_size:
            st.caption(f"Panduan ukuran ({apparel_type.title()}) — toleransi jahitan tangan ±1–2 cm.")
            st.dataframe(get_size_chart_df(apparel_type), use_container_width=True, hide_index=True)
        selected_size = st.selectbox("Pilih Ukuran", ["S", "M", "L", "XL"], index=1)
    else:
        st.markdown(meta_html, unsafe_allow_html=True)
        selected_size = size_val or "All Size"

    # 1. Kain gulungan / meteran / yard
    if is_yard:
        min_meter_eff = min_meter_excel if min_meter_excel > 0 else (meter_per_pcs if meter_per_pcs > 0 else 2.0)
        pcs_line = f"1 pcs setara {meter_display}" if meter_per_pcs > 0 else "tersedia per pcs"
        st.markdown(
            f"""
            <div class="info-box">
                <strong>Ketentuan Kain Meteran / Yard:</strong><br>
- <strong>Per pcs:</strong> Bisa tambah ke keranjang atau checkout di Kainé ({pcs_line}).<br>
- <strong>Custom panjang:</strong> Minimal order <strong>{min_meter_eff:g} meter</strong> — untuk kebutuhan meter tertentu bisa langsung chat WhatsApp toko.
            </div>
            """,
            unsafe_allow_html=True,
        )

        qty_pcs = st.number_input("Jumlah (pcs)", min_value=1, max_value=50, value=1, step=1)
        a1, a2 = st.columns(2)
        with a1:
            if st.button("Tambah ke Keranjang", use_container_width=True):
                add_item_to_cart(
                    sku_val, row_dict, qty=int(qty_pcs), size_label=selected_size,
                    toko_label=toko_val, wa_toko=wa_toko, select_only_this=False,
                )
                st.toast(f"✅ {qty_pcs} pcs {nama_val} masuk keranjang!")
                st.rerun()
        with a2:
            if st.button("Checkout di Kainé", use_container_width=True, type="primary"):
                ck = add_item_to_cart(
                    sku_val, row_dict, qty=int(qty_pcs), size_label=selected_size,
                    toko_label=toko_val, wa_toko=wa_toko, select_only_this=True,
                )
                go_to_payment_or_cart(ck)

        custom_meter = st.number_input(
            "Kebutuhan panjang kain (meter — via WhatsApp)",
            min_value=float(min_meter_eff),
            max_value=200.0,
            value=float(min_meter_eff),
            step=0.5,
        )
        est_pcs = (custom_meter / meter_per_pcs) if meter_per_pcs > 0 else None
        est_note = f" (setara ±{est_pcs:.1f} pcs)" if est_pcs else ""
        wa_msg = (
            f"Halo {wa_store_label}, saya ingin menanyakan/memesan kain meteran:\n"
            f"Produk: {nama_val} ({sku_val})\n"
            f"Ukuran: {size_display}\n"
            f"Minimal beli: {min_meter_eff:g} meter\n"
            f"Kebutuhan: {custom_meter:g} meter{est_note}"
        )
        wa_url = f"https://wa.me/{wa_toko}?text={urllib.parse.quote(wa_msg)}"
        st.link_button("Pesan Sekian Meter → Go to WhatsApp", wa_url, use_container_width=True)

    # 2. Kain lembaran / selendang / kain panjang (per pcs)
    elif is_fabric:
        st.markdown(
            f"""
            <div class="info-box">
                <strong>Penjualan Per Pcs:</strong><br>
                Produk ini dijual <strong>per pcs</strong> (ukuran {size_display}). Silakan pilih jumlah lalu tambah ke keranjang atau checkout langsung di Kainé.
            </div>
            """,
            unsafe_allow_html=True,
        )

        qty_pcs = st.number_input("Jumlah (pcs)", min_value=1, max_value=50, value=1, step=1)
        a1, a2 = st.columns(2)
        with a1:
            if st.button("Tambah ke Keranjang", use_container_width=True):
                add_item_to_cart(
                    sku_val, row_dict, qty=int(qty_pcs), size_label=selected_size,
                    toko_label=toko_val, wa_toko=wa_toko, select_only_this=False,
                )
                st.toast(f"✅ {qty_pcs} pcs {nama_val} masuk keranjang!")
                st.rerun()
        with a2:
            if st.button("Checkout di Kainé", use_container_width=True, type="primary"):
                ck = add_item_to_cart(
                    sku_val, row_dict, qty=int(qty_pcs), size_label=selected_size,
                    toko_label=toko_val, wa_toko=wa_toko, select_only_this=True,
                )
                go_to_payment_or_cart(ck)

    # 3. Barang non-kain (Home Decor / Accessories / Kriya / Busana)
    else:
        qty = st.number_input("Jumlah (pcs)", min_value=1, max_value=50, value=1, step=1)
        a1, a2 = st.columns(2)
        with a1:
            if st.button("Tambah ke Keranjang", use_container_width=True):
                add_item_to_cart(
                    sku_val, row_dict, qty=int(qty), size_label=selected_size,
                    toko_label=toko_val, wa_toko=wa_toko, select_only_this=False,
                )
                st.toast(f"✅ {qty}x {nama_val} ({selected_size}) masuk keranjang!")
                st.rerun()
        with a2:
            if st.button("Checkout di Kainé", use_container_width=True, type="primary"):
                ck = add_item_to_cart(
                    sku_val, row_dict, qty=int(qty), size_label=selected_size,
                    toko_label=toko_val, wa_toko=wa_toko, select_only_this=True,
                )
                go_to_payment_or_cart(ck)

        st.markdown(
            """
            <div class="info-box">
                <strong>Pesanan Quantity Besar (Lusin / Kodi / Custom):</strong><br>
                Butuh stok banyak untuk event, hampers, atau reseller? Hubungi langsung penjual via WhatsApp untuk negosiasi harga &amp; ketersediaan.
            </div>
            """,
            unsafe_allow_html=True,
        )
        bulk_preset = st.selectbox(
            "Paket Quantity Besar",
            ["12 pcs (1 Lusin)", "20 pcs (1 Kodi)", "24 pcs (2 Lusin)", "50 pcs", "Custom"],
        )
        if bulk_preset == "Custom":
            bulk_qty = st.number_input("Jumlah pesanan besar (pcs)", min_value=10, max_value=1000, value=36, step=1)
            bulk_label = f"{int(bulk_qty)} pcs (Custom)"
        else:
            bulk_qty = int(re.search(r"\d+", bulk_preset).group(0))
            bulk_label = bulk_preset

        bulk_msg = (
            f"Halo {wa_store_label}, saya ingin menanyakan pesanan quantity besar:\n"
            f"Produk: {nama_val} ({sku_val})\n"
            f"Kategori: {kategori_val}\n"
            f"Ukuran/Varian: {selected_size}\n"
            f"Kebutuhan: {bulk_label}"
        )
        bulk_wa_url = f"https://wa.me/{wa_toko}?text={urllib.parse.quote(bulk_msg)}"
        st.link_button(f"Tanya Grosir / {bulk_label} → WhatsApp Toko", bulk_wa_url, use_container_width=True)

    if st.button("Kembali ke Katalog", use_container_width=True):
        go_back_to_full_catalog()
