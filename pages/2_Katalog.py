import os
import random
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
)

DEFAULT_WA_NUMBER = "000000000000"

st.set_page_config(
    page_title="Katalog — Kainé",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_global_css()
init_session_state()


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


def normalize_wa_number(raw_number) -> str:
    digits = re.sub(r"\D", "", clean_cell(raw_number))
    if not digits:
        return DEFAULT_WA_NUMBER
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    elif digits.startswith("8"):
        digits = "62" + digits
    return digits


def parse_number(val, default=0.0) -> float:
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


def is_fabric_category(kategori: str, nama: str = "") -> bool:
    text = f"{kategori or ''} {nama or ''}".lower()
    return any(w in text for w in ["kain", "fabric", "wastra", "yard", "meteran", "lembaran"])


def is_hidden_care_card(row, col_nama_ref, col_kat_ref) -> bool:
    nama_txt = clean_cell(row.get(col_nama_ref)).lower() if col_nama_ref else ""
    kat_txt = clean_cell(row.get(col_kat_ref)).lower() if col_kat_ref else ""
    is_care_card = any(k in nama_txt for k in ["thank you", "care card", "care guide"])
    is_in_progress_pkg = "packaging" in kat_txt and ("dalam proses" in nama_txt or is_care_card)
    return is_care_card or is_in_progress_pkg


def interleave_dataframe_by_store(df_in: pd.DataFrame, store_col: str = "_toko_resolved", seed: int = 42) -> pd.DataFrame:
    """Acak susunan katalog secara selang-seling (round-robin) antar toko agar tidak ngeblok."""
    if df_in.empty or store_col not in df_in.columns:
        return df_in

    rng = random.Random(seed)
    buckets = {}
    for idx, store_val in df_in[store_col].items():
        key = clean_cell(store_val) or "Belum terdata"
        buckets.setdefault(key, []).append(idx)

    store_keys = list(buckets.keys())
    rng.shuffle(store_keys)

    shuffled_queues = {}
    max_len = 0
    for k in store_keys:
        idxs = list(buckets[k])
        rng.shuffle(idxs)
        shuffled_queues[k] = idxs
        if len(idxs) > max_len:
            max_len = len(idxs)

    ordered_indices = []
    for pos in range(max_len):
        for k in store_keys:
            queue = shuffled_queues[k]
            if pos < len(queue):
                ordered_indices.append(queue[pos])

    return df_in.loc[ordered_indices]


@st.cache_data
def load_excel_store_data(excel_path: str = "Kaine_Katalog.xlsx") -> dict:
    """Baca pemetaan SKU->Toko, Kategori->Toko, daftar toko, dan WA toko dari seluruh sheet Excel."""
    result = {
        "sku_to_store": {},
        "cat_to_stores": {},
        "store_wa": {},
        "store_list": [],
        "sheets_info": {},
    }
    if not os.path.exists(excel_path):
        return result
    try:
        xl = pd.ExcelFile(excel_path)
        for sheet in xl.sheet_names:
            sub = xl.parse(sheet)
            if sub.empty:
                continue
            result["sheets_info"][sheet] = list(sub.columns)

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
                    if store_val not in result["store_list"]:
                        result["store_list"].append(store_val)

                    if wa_col:
                        wa_val = clean_cell(r.get(wa_col))
                        if wa_val:
                            result["store_wa"][store_val] = normalize_wa_number(wa_val)

                    if sku_col:
                        sku_val = clean_cell(r.get(sku_col))
                        if sku_val:
                            result["sku_to_store"][sku_val] = store_val

                    if cat_col:
                        cat_val = clean_cell(r.get(cat_col))
                        if cat_val:
                            lst = result["cat_to_stores"].setdefault(cat_val, [])
                            if store_val not in lst:
                                lst.append(store_val)
    except Exception:
        pass
    return result


@st.cache_data
def load_cropped_image(path: str, size=(400, 360)):
    if not path or not os.path.exists(path):
        return None
    img = Image.open(path).convert("RGB")
    img = ImageOps.exif_transpose(img)
    return ImageOps.fit(img, size, centering=(0.5, 0.5))


def add_item_to_cart_with_store(
    sku: str,
    nama: str,
    kategori: str,
    harga: int,
    toko: str,
    wa_toko: str,
    foto: str,
    qty: int = 1,
):
    cart = st.session_state.setdefault("cart", {})
    if not isinstance(cart, dict):
        cart = {}
        st.session_state["cart"] = cart

    if sku in cart and isinstance(cart[sku], dict):
        cart[sku]["qty"] = int(cart[sku].get("qty", 0)) + int(qty)
        cart[sku]["toko"] = toko
        cart[sku]["wa_toko"] = wa_toko
    else:
        cart[sku] = {
            "sku": sku,
            "ukuran": "All Size",
            "nama": nama,
            "kategori": kategori,
            "harga": int(harga),
            "toko": toko,
            "wa_toko": wa_toko,
            "foto": foto,
            "qty": int(qty),
            "selected": True,
        }


df = load_catalog()
excel_stores = load_excel_store_data()

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.05rem !important;
        padding-bottom: 2.5rem !important;
        max-width: 1360px !important;
    }
    .katalog-header-title {
        font-family: 'Great Vibes', cursive;
        font-size: 2.2rem;
        color: #3D2E25;
        margin: 0;
        line-height: 1.1;
    }
    .katalog-header-sub {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.84rem;
        color: #6B5649;
        margin: 0.1rem 0 0.75rem 0;
    }
    .prod-count {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.8rem;
        color: #7A6457;
        margin: 0.25rem 0 0.75rem 0;
    }
    .prod-cat {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.66rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #8C7362;
        margin-top: 0.35rem;
        margin-bottom: 0.05rem;
    }
    .prod-title {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.86rem;
        font-weight: 700;
        color: #241812;
        margin-bottom: 0.1rem;
        min-height: 2.2em;
        line-height: 1.2;
    }
    .prod-store {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.73rem;
        color: #7A6457;
        margin-bottom: 0.18rem;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .prod-spec {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.7rem;
        color: #5C4B40;
        background: #F4ECE1;
        border: 1px solid #E5D9CC;
        border-radius: 5px;
        padding: 0.2rem 0.45rem;
        margin-bottom: 0.35rem;
        line-height: 1.3;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .prod-price {
        font-family: 'DM Sans', sans-serif;
        font-size: 0.88rem;
        font-weight: 700;
        color: #4A3B32;
        margin-bottom: 0.35rem;
    }
    .img-placeholder {
        background-color: #EDE5D8;
        color: #7A6457;
        height: 185px;
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-family: 'DM Sans', sans-serif;
        font-size: 0.8rem;
    }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        padding: 0.55rem !important;
        border-radius: 10px !important;
    }
    div.stButton > button {
        padding: 0.28rem 0.45rem !important;
        font-size: 0.76rem !important;
        min-height: 32px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Header 2-bar konsisten (tanpa tombol Penjual di interface guest; Katalog aktif = cokelat tua)
render_kaine_header(active_page="katalog", show_portal_button=True, show_subnav=True)

st.markdown('<div class="katalog-header-title">Katalog Kainé</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="katalog-header-sub">Kurasi kriya, batik, dan tekstil lokal pilihan langsung dari pengrajinnya.</div>',
    unsafe_allow_html=True,
)

if df.empty:
    st.warning("Data katalog belum tersedia atau file Excel tidak ditemukan.")
    st.stop()

col_nama = find_column(df.columns, ["Nama Produk", "Produk", "Nama"]) or df.columns[0]
col_sku = find_column(df.columns, ["Kode Produk", "SKU", "Kode", "ID Produk"])
col_kat = find_column(df.columns, ["Kategori", "Category"]) or "Kategori"
col_harga = find_column(df.columns, ["Harga (Rp)", "Harga", "Price"])
col_toko = find_column(
    df.columns,
    ["Toko", "Penjual", "Toko / Penjual", "Nama Toko", "Mitra", "Merchant", "Seller", "Store", "UMKM"],
)
col_wa = find_column(
    df.columns,
    ["No WA", "WhatsApp", "WA", "WA Toko", "No WhatsApp", "No HP", "Telepon", "Kontak"],
)
col_size = find_column(df.columns, ["Ukuran", "Size", "Dimensi"])
col_satuan = find_column(df.columns, ["Satuan", "Unit", "Tipe Kain", "Jenis Satuan"])
col_meter_per_pcs = find_column(
    df.columns,
    ["Meter Per Pcs", "Konversi Meter", "Panjang Per Pcs", "Panjang (m)", "Panjang Meter"],
)
col_min_meter = find_column(
    df.columns,
    ["Minimal Meter", "Min Meter", "Min Order", "Minimal Order", "Min Beli"],
)

df = df.copy()
hidden_mask = df.apply(lambda r: is_hidden_care_card(r, col_nama, col_kat), axis=1)
df = df[~hidden_mask].reset_index(drop=True)


def resolve_store_name(row, sku_val: str, kat_val: str, row_idx: int) -> str:
    if "packaging" in (kat_val or "").lower():
        return "Kainé"
    if col_toko:
        val = clean_cell(row.get(col_toko))
        if val:
            return val
    if sku_val in excel_stores["sku_to_store"]:
        return excel_stores["sku_to_store"][sku_val]
    cat_stores = excel_stores["cat_to_stores"].get(kat_val, [])
    if cat_stores:
        return cat_stores[row_idx % len(cat_stores)]
    if excel_stores["store_list"]:
        return excel_stores["store_list"][row_idx % len(excel_stores["store_list"])]
    return "Belum terdata"


def resolve_store_wa(row, toko_label: str) -> str:
    if toko_label == "Kainé":
        return DEFAULT_WA_NUMBER
    if col_wa:
        val = clean_cell(row.get(col_wa))
        if val:
            return normalize_wa_number(val)
    return excel_stores["store_wa"].get(toko_label, DEFAULT_WA_NUMBER)


def build_fabric_spec_text(row, kat_val: str, nama_val: str) -> str:
    size_val = clean_cell(row.get(col_size)) if col_size else ""
    satuan_val = clean_cell(row.get(col_satuan)) if col_satuan else ""
    meter_pcs = parse_number(row.get(col_meter_per_pcs), 0.0) if col_meter_per_pcs else 0.0
    min_meter = parse_number(row.get(col_min_meter), 0.0) if col_min_meter else 0.0

    combined = f"{kat_val} {nama_val} {size_val} {satuan_val}".lower()
    is_yard = any(k in combined for k in ["yard", "yd", "meteran", "roll"])

    if not is_fabric_category(kat_val, nama_val):
        return f"Ukuran: {size_val}" if size_val else ""

    parts = []
    if size_val:
        parts.append(f"Size: {size_val}")
    if meter_pcs > 0:
        parts.append(f"1 pcs = {meter_pcs:g} m")
    if is_yard:
        min_lbl = f"{min_meter:g} m" if min_meter > 0 else "sesuai toko"
        parts.append(f"Yard · Min {min_lbl}")
    elif not parts:
        parts.append("CO per pcs")
    return " · ".join(parts)


skus = [
    clean_cell(r.get(col_sku)) if (col_sku and clean_cell(r.get(col_sku))) else f"PROD_{i}"
    for i, (_, r) in enumerate(df.iterrows())
]
tokos = [
    resolve_store_name(r, skus[i], clean_cell(r.get(col_kat)) or "Kainé", i)
    for i, (_, r) in enumerate(df.iterrows())
]
was = [resolve_store_wa(r, tokos[i]) for i, (_, r) in enumerate(df.iterrows())]

df["_sku_resolved"] = skus
df["_toko_resolved"] = tokos
df["_wa_resolved"] = was

f_search, f_cat, f_store, f_sort, f_reshuffle = st.columns([2, 1.25, 1.25, 1.15, 0.8])

with f_search:
    search_query = st.text_input("Cari produk", placeholder="Cari motif, kain, kemeja, scarf...")

with f_cat:
    kat_options = ["Semua Kategori"] + sorted(df[col_kat].dropna().astype(str).unique().tolist())
    preset_kat = st.session_state.pop("selected_category", None)
    default_kat_idx = kat_options.index(preset_kat) if preset_kat in kat_options else 0
    selected_kat = st.selectbox("Kategori", kat_options, index=default_kat_idx)

with f_store:
    store_vals = sorted(
        s for s in df["_toko_resolved"].dropna().astype(str).unique().tolist() if s != "Belum terdata"
    )
    if "Belum terdata" in df["_toko_resolved"].values:
        store_vals.append("Belum terdata")
    store_options = ["Semua Toko"] + store_vals
    selected_store = st.selectbox("Toko / Penjual", store_options)

with f_sort:
    sort_option = st.selectbox(
        "Urutkan",
        ["Default", "Harga Terendah", "Harga Tertinggi", "Nama A-Z"],
    )

with f_reshuffle:
    st.markdown("<div style='height: 1.68rem;'></div>", unsafe_allow_html=True)
    if st.button("Acak", use_container_width=True, help="Acak ulang urutan antar toko"):
        st.session_state["katalog_shuffle_seed"] = int(st.session_state.get("katalog_shuffle_seed", 42)) + 1
        st.rerun()

filtered_df = df.copy()

if search_query.strip():
    q = search_query.strip().lower()
    filtered_df = filtered_df[
        filtered_df[col_nama].astype(str).str.lower().str.contains(q, na=False)
        | filtered_df[col_kat].astype(str).str.lower().str.contains(q, na=False)
        | filtered_df["_toko_resolved"].astype(str).str.lower().str.contains(q, na=False)
    ]

if selected_kat != "Semua Kategori":
    filtered_df = filtered_df[filtered_df[col_kat].astype(str) == selected_kat]

if selected_store != "Semua Toko":
    filtered_df = filtered_df[filtered_df["_toko_resolved"] == selected_store]

if sort_option == "Default":
    shuffle_seed = int(st.session_state.get("katalog_shuffle_seed", 42))
    filtered_df = interleave_dataframe_by_store(filtered_df, store_col="_toko_resolved", seed=shuffle_seed)
elif sort_option == "Harga Terendah" and col_harga:
    filtered_df = filtered_df.sort_values(by=col_harga, ascending=True, na_position="last")
elif sort_option == "Harga Tertinggi" and col_harga:
    filtered_df = filtered_df.sort_values(by=col_harga, ascending=False, na_position="last")
elif sort_option == "Nama A-Z":
    filtered_df = filtered_df.sort_values(by=col_nama, ascending=True, na_position="last")

st.markdown(
    f'<div class="prod-count">Menampilkan <strong>{len(filtered_df)}</strong> koleksi pilihan</div>',
    unsafe_allow_html=True,
)

if filtered_df.empty:
    st.info("Tidak ada produk yang sesuai dengan pencarian atau filter Anda.")
    st.stop()

COLS_PER_ROW = 4
rows_list = list(filtered_df.iterrows())

for start_idx in range(0, len(rows_list), COLS_PER_ROW):
    cols = st.columns(COLS_PER_ROW, gap="small")
    chunk = rows_list[start_idx : start_idx + COLS_PER_ROW]

    for col_idx, (df_idx, row) in enumerate(chunk):
        with cols[col_idx]:
            with st.container(border=True):
                kat_val = clean_cell(row.get(col_kat)) or "Kainé"
                foto_name = clean_cell(row.get("Foto"))
                path = get_image_path(kat_val, foto_name)
                img_obj = load_cropped_image(path, size=(400, 360))

                if img_obj:
                    st.image(img_obj, use_container_width=True)
                else:
                    st.markdown(
                        '<div class="img-placeholder">📷 Foto belum tersedia</div>',
                        unsafe_allow_html=True,
                    )

                nama = clean_cell(row.get(col_nama)) or "Produk Kainé"
                sku = str(row["_sku_resolved"])
                toko_label = str(row["_toko_resolved"])
                wa_label = str(row["_wa_resolved"])
                harga_raw = row.get(col_harga, 0) if col_harga else 0
                harga_val = int(parse_number(harga_raw, 0))

                spec_text = build_fabric_spec_text(row, kat_val, nama)

                st.markdown(f'<div class="prod-cat">{kat_val}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="prod-title">{nama}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="prod-store">🏪 {toko_label}</div>', unsafe_allow_html=True)
                if spec_text:
                    st.markdown(f'<div class="prod-spec" title="{spec_text}">{spec_text}</div>', unsafe_allow_html=True)
                st.markdown(f'<div class="prod-price">{format_rupiah(harga_val)}</div>', unsafe_allow_html=True)

                b_detail, b_cart = st.columns(2, gap="small")
                with b_detail:
                    if st.button("Detail", key=f"det_{sku}_{df_idx}", use_container_width=True):
                        st.session_state["selected_sku"] = sku
                        st.switch_page("pages/3_Detail_Produk.py")
                with b_cart:
                    if st.button("+ Keranjang", key=f"add_{sku}_{df_idx}", use_container_width=True):
                        add_item_to_cart_with_store(
                            sku=sku,
                            nama=nama,
                            kategori=kat_val,
                            harga=harga_val,
                            toko=toko_label,
                            wa_toko=wa_label,
                            foto=foto_name,
                            qty=1,
                        )
                        st.toast(f"✅ {nama} ({toko_label}) ditambahkan ke keranjang!")
                        st.rerun()