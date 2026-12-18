import json
import os
import re
from datetime import datetime
import altair as alt
import pandas as pd
import streamlit as st
from utils import (
    inject_global_css,
    init_session_state,
    load_catalog,
    format_rupiah,
)

st.set_page_config(
    page_title="Portal Kainé",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_global_css()
init_session_state()

CACHE_DIR = ".kaine_cache"
ORDERS_DIR = os.path.join(CACHE_DIR, "orders")
APPS_FILE = os.path.join(CACHE_DIR, "applications.json")
CONTROLS_FILE = os.path.join(CACHE_DIR, "kaine_controls.json")
SEED_MARKER = os.path.join(CACHE_DIR, ".seed_toko_v3.done")
EXCEL_PATH = "Kaine_Katalog.xlsx"
os.makedirs(ORDERS_DIR, exist_ok=True)
os.makedirs(CACHE_DIR, exist_ok=True)

ADMIN_USER = "admin@kaine.id"
ADMIN_PASS = "kaine2026"

DEFAULT_MITRA_ACCOUNTS = {
    "jlamprang@kaine.id": {"pass": "mitra123", "toko": "Jlamprang Atelier"},
    "laras@kaine.id": {"pass": "mitra123", "toko": "Laras Buketan"},
    "karsa@kaine.id": {"pass": "mitra123", "toko": "Karsa Pesisir"},
    "rupatujuh@kaine.id": {"pass": "mitra123", "toko": "Rupa Tujuh"},
    "omahmalam@kaine.id": {"pass": "mitra123", "toko": "Omah Malam"},
    "kaine@kaine.id": {"pass": "mitra123", "toko": "Kainé"},
}

CATALOG_STORES_ORDER = [
    "Jlamprang Atelier",
    "Laras Buketan",
    "Karsa Pesisir",
    "Rupa Tujuh",
    "Omah Malam",
]

CATEGORY_TYPE_MAP = {
    "kain & fabric": "Kain / Wastra",
    "kain": "Kain / Wastra",
    "fabric": "Kain / Wastra",
    "wastra": "Kain / Wastra",
    "aksesori fashion": "Aksesori",
    "aksesori": "Aksesori",
    "accessories": "Aksesori",
    "home decor": "Home Décor",
    "home décor": "Home Décor",
    "homedecor": "Home Décor",
    "pria (men)": "Busana Pria",
    "pria": "Busana Pria",
    "men": "Busana Pria",
    "wanita (women)": "Busana Wanita",
    "wanita": "Busana Wanita",
    "women": "Busana Wanita",
    "packaging": "Packaging",
}

FULFILLMENT_STEPS = [
    "Menunggu Konfirmasi",
    "Diproses / Dikemas",
    "Siap Kirim / Koordinasi Kado",
    "Terkirim",
    "Ditolak",
]

FINAL_STATUSES = {"Terkirim", "Ditolak"}
ACTIVE_PROCESS_STEPS = [
    "Diproses / Dikemas",
    "Siap Kirim / Koordinasi Kado",
    "Terkirim",
]

SEED_ORDERS = [
    {
        "order_id": "ORD-20261201-01",
        "buyer_name": "Nadia Pratama",
        "created_at": "2026-12-01 10:15",
        "status": "Terkirim",
        "total": 450000,
        "items": [
            {"nama": "Kain Batik Jlamprang Alam", "kategori": "Kain & Fabric", "toko": "Jlamprang Atelier", "harga": 110000, "qty": 3},
            {"nama": "Greeting Card Wastra Botanical", "kategori": "Packaging", "toko": "Kainé", "harga": 40000, "qty": 3},
        ],
    },
    {
        "order_id": "ORD-20261203-02",
        "buyer_name": "Raka Wijaya",
        "created_at": "2026-12-03 14:40",
        "status": "Terkirim",
        "total": 595000,
        "items": [
            {"nama": "Blouse Buketan Linen", "kategori": "Wanita (Women)", "toko": "Laras Buketan", "harga": 385000, "qty": 1},
            {"nama": "Sarung Bantal Malam", "kategori": "Home Décor", "toko": "Omah Malam", "harga": 210000, "qty": 1},
        ],
    },
    {
        "order_id": "ORD-20261205-03",
        "buyer_name": "Clarissa Tan",
        "created_at": "2026-12-05 09:20",
        "status": "Terkirim",
        "total": 440000,
        "items": [
            {"nama": "Scarf Perca Rupa Tujuh", "kategori": "Aksesori Fashion", "toko": "Rupa Tujuh", "harga": 220000, "qty": 2},
        ],
    },
    {
        "order_id": "ORD-20261207-04",
        "buyer_name": "Dimas Saputra",
        "created_at": "2026-12-07 16:05",
        "status": "Siap Kirim / Koordinasi Kado",
        "total": 495000,
        "items": [
            {"nama": "Kemeja Batik Pesisir", "kategori": "Pria (Men)", "toko": "Karsa Pesisir", "harga": 275000, "qty": 1},
            {"nama": "Kain Batik Jlamprang Alam", "kategori": "Kain & Fabric", "toko": "Jlamprang Atelier", "harga": 110000, "qty": 2},
        ],
    },
    {
        "order_id": "ORD-20261209-05",
        "buyer_name": "Ayu Lestari",
        "created_at": "2026-12-09 11:30",
        "status": "Siap Kirim / Koordinasi Kado",
        "total": 465000,
        "items": [
            {"nama": "Dress Buketan Katun", "kategori": "Wanita (Women)", "toko": "Laras Buketan", "harga": 315000, "qty": 1},
            {"nama": "Selendang Rupa Tujuh", "kategori": "Aksesori Fashion", "toko": "Rupa Tujuh", "harga": 150000, "qty": 1},
        ],
    },
    {
        "order_id": "ORD-20261211-06",
        "buyer_name": "Bima Santoso",
        "created_at": "2026-12-11 13:50",
        "status": "Diproses / Dikemas",
        "total": 390000,
        "items": [
            {"nama": "Taplak Meja Omah Malam", "kategori": "Home Décor", "toko": "Omah Malam", "harga": 195000, "qty": 2},
        ],
    },
    {
        "order_id": "ORD-20261213-07",
        "buyer_name": "Sinta Maharani",
        "created_at": "2026-12-13 15:10",
        "status": "Diproses / Dikemas",
        "total": 330000,
        "items": [
            {"nama": "Kain Batik Jlamprang Alam", "kategori": "Kain & Fabric", "toko": "Jlamprang Atelier", "harga": 110000, "qty": 3},
        ],
    },
    {
        "order_id": "ORD-20261215-08",
        "buyer_name": "Kevin Halim",
        "created_at": "2026-12-15 08:45",
        "status": "Menunggu Konfirmasi",
        "total": 525000,
        "items": [
            {"nama": "Linen Kasual Karsa", "kategori": "Pria (Men)", "toko": "Karsa Pesisir", "harga": 365000, "qty": 1},
            {"nama": "Greeting Card Wastra Botanical", "kategori": "Packaging", "toko": "Kainé", "harga": 40000, "qty": 4},
        ],
    },
    {
        "order_id": "ORD-20261216-09",
        "buyer_name": "Dewi Anggraini",
        "created_at": "2026-12-16 17:20",
        "status": "Menunggu Konfirmasi",
        "total": 440000,
        "items": [
            {"nama": "Scrunchie & Pouch Rupa", "kategori": "Aksesori Fashion", "toko": "Rupa Tujuh", "harga": 220000, "qty": 2},
        ],
    },
    {
        "order_id": "ORD-20261218-10",
        "buyer_name": "Fajar Nugroho",
        "created_at": "2026-12-18 12:05",
        "status": "Ditolak",
        "total": 275000,
        "items": [
            {"nama": "Kemeja Batik Pesisir", "kategori": "Pria (Men)", "toko": "Karsa Pesisir", "harga": 275000, "qty": 1},
        ],
    },
]

SEED_APPLICATIONS = [
    {
        "id": "APP-20261210-01",
        "nama_toko": "Sekar and Co",
        "penanggung_jawab": "Ratna Kusuma",
        "email": "sekar@kaine.id",
        "kota": "Pekalongan",
        "wa": "081234567890",
        "kategori": "Kain & Fabric",
        "catatan": "Batik tulis pewarna indigo alami & kain blacu.",
        "status": "Menunggu Kurasi",
        "tanggal": "2026-12-10 09:30",
    },
    {
        "id": "APP-20261212-02",
        "nama_toko": "Loom and Co",
        "penanggung_jawab": "Hendra Wijaya",
        "email": "loom@kaine.id",
        "kota": "Yogyakarta",
        "wa": "081398765432",
        "kategori": "Home Décor",
        "catatan": "Runner meja & sarung bantal tenun ATBM.",
        "status": "Menunggu Kurasi",
        "tanggal": "2026-12-12 14:15",
    },
    {
        "id": "APP-20261214-03",
        "nama_toko": "Griya Manggala",
        "penanggung_jawab": "Tari Wulandari",
        "email": "griya@kaine.id",
        "kota": "Solo",
        "wa": "085611223344",
        "kategori": "Aksesori Fashion",
        "catatan": "Selendang lurik & pouch serat alami.",
        "status": "Perlu Revisi",
        "tanggal": "2026-12-14 11:00",
    },
]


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


def norm_store(val) -> str:
    return re.sub(r"\s+", " ", clean_cell(val)).lower()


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


def parse_price_int(val) -> int:
    s = clean_cell(val)
    if not s:
        return 0
    digits = re.sub(r"[^\d]", "", s)
    return int(digits) if digits else 0


def format_product_type_label(kategori: str, nama: str = "") -> str:
    key = re.sub(r"\s+", " ", clean_cell(kategori)).lower()
    if key in CATEGORY_TYPE_MAP:
        return CATEGORY_TYPE_MAP[key]
    for k, label in CATEGORY_TYPE_MAP.items():
        if k in key:
            return label
    text = f"{key} {clean_cell(nama).lower()}"
    if any(w in text for w in ["kain", "fabric", "wastra", "batik", "lurik", "tenun"]):
        return "Kain / Wastra"
    if any(w in text for w in ["scarf", "selendang", "pouch", "tas", "dompet", "aksesori"]):
        return "Aksesori"
    if any(w in text for w in ["bantal", "taplak", "runner", "dekor", "decor"]):
        return "Home Décor"
    if any(w in text for w in ["kemeja", "pria", "men"]):
        return "Busana Pria"
    if any(w in text for w in ["blouse", "dress", "wanita", "women"]):
        return "Busana Wanita"
    if "packaging" in text or "card" in text or "box" in text:
        return "Packaging"
    return clean_cell(kategori) or "Produk Kainé"


@st.cache_data
def load_excel_store_lookup(excel_path: str = EXCEL_PATH) -> dict:
    lookup = {
        "name_to_store": {},
        "sku_to_store": {},
        "cat_to_stores": {},
        "store_list": [],
    }
    if not os.path.exists(excel_path):
        return lookup
    try:
        xl = pd.ExcelFile(excel_path)
        for sheet in xl.sheet_names:
            sub = xl.parse(sheet)
            if sub.empty:
                continue
            name_col = find_column(sub.columns, ["Nama Produk", "Nama", "Produk"])
            sku_col = find_column(sub.columns, ["Kode Produk", "SKU", "Kode", "ID Produk"])
            cat_col = find_column(sub.columns, ["Kategori", "Category"])
            store_col = find_column(
                sub.columns,
                ["Toko", "Penjual", "Nama Toko", "Toko / Penjual", "Mitra", "Merchant", "Seller", "Store", "UMKM", "Pengrajin"],
            )
            if store_col:
                for _, r in sub.iterrows():
                    store_val = clean_cell(r.get(store_col))
                    if not store_val:
                        continue
                    if store_val not in lookup["store_list"]:
                        lookup["store_list"].append(store_val)
                    if name_col:
                        n_val = clean_cell(r.get(name_col))
                        if n_val:
                            lookup["name_to_store"][n_val.lower()] = store_val
                    if sku_col:
                        s_val = clean_cell(r.get(sku_col))
                        if s_val:
                            lookup["sku_to_store"][s_val] = store_val
                    if cat_col:
                        c_val = clean_cell(r.get(cat_col))
                        if c_val:
                            lst = lookup["cat_to_stores"].setdefault(c_val.lower(), [])
                            if store_val not in lst:
                                lst.append(store_val)
    except Exception:
        pass
    return lookup


def resolve_synced_store(
    nama: str,
    kategori: str,
    row_store: str,
    lookup: dict,
    sku: str = "",
) -> str:
    if "packaging" in (kategori or "").lower():
        return "Kainé"
    cleaned_row = clean_cell(row_store)
    if cleaned_row and norm_store(cleaned_row) != "belum terdata":
        return cleaned_row
    if nama and nama.lower() in lookup.get("name_to_store", {}):
        return lookup["name_to_store"][nama.lower()]
    if sku and sku in lookup.get("sku_to_store", {}):
        return lookup["sku_to_store"][sku]
    cat_stores = lookup.get("cat_to_stores", {}).get((kategori or "").lower(), [])
    if cat_stores:
        return cat_stores[0]
    if "fabric" in (kategori or "").lower() or "kain" in (kategori or "").lower():
        return "Jlamprang Atelier"
    return "Kainé"


def load_applications() -> list:
    if not os.path.exists(APPS_FILE):
        save_applications(SEED_APPLICATIONS)
        return list(SEED_APPLICATIONS)
    try:
        with open(APPS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and data:
            return data
        save_applications(SEED_APPLICATIONS)
        return list(SEED_APPLICATIONS)
    except Exception:
        return list(SEED_APPLICATIONS)


def save_applications(apps: list):
    with open(APPS_FILE, "w", encoding="utf-8") as f:
        json.dump(apps, f, ensure_ascii=False, indent=2)


def load_kaine_controls() -> dict:
    default = {"hoard_stock": {}, "fabric_discounts": {}}
    if not os.path.exists(CONTROLS_FILE):
        return default
    try:
        with open(CONTROLS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data.setdefault("hoard_stock", {})
            data.setdefault("fabric_discounts", {})
            return data
    except Exception:
        pass
    return default


def save_kaine_controls(controls: dict):
    with open(CONTROLS_FILE, "w", encoding="utf-8") as f:
        json.dump(controls, f, ensure_ascii=False, indent=2)


def ensure_seed_orders():
    if not os.path.exists(SEED_MARKER):
        for fname in os.listdir(ORDERS_DIR):
            if fname.startswith("ORD-202612") and fname.endswith(".json"):
                try:
                    os.remove(os.path.join(ORDERS_DIR, fname))
                except OSError:
                    pass
        save_applications(SEED_APPLICATIONS)
        with open(SEED_MARKER, "w", encoding="utf-8") as f:
            f.write("v3")

    for o in SEED_ORDERS:
        fpath = os.path.join(ORDERS_DIR, f"{o['order_id']}.json")
        if not os.path.exists(fpath):
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(o, f, ensure_ascii=False, indent=2)


def load_orders() -> list:
    ensure_seed_orders()
    orders = []
    if not os.path.isdir(ORDERS_DIR):
        return orders
    for fname in sorted(os.listdir(ORDERS_DIR), reverse=True):
        if not fname.endswith(".json"):
            continue
        fpath = os.path.join(ORDERS_DIR, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and data.get("order_id"):
                data["_file"] = fpath
                orders.append(data)
        except Exception:
            continue
    return orders


def save_order(order: dict):
    fpath = order.get("_file")
    if not fpath:
        oid = order.get("order_id") or datetime.now().strftime("ORD-%Y%m%d%H%M%S")
        fpath = os.path.join(ORDERS_DIR, f"{oid}.json")
    payload = {k: v for k, v in order.items() if k != "_file"}
    with open(fpath, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def on_order_status_change(order: dict, widget_key: str):
    new_status = st.session_state.get(widget_key)
    if new_status and new_status != order.get("status"):
        order["status"] = new_status
        save_order(order)
        st.session_state["portal_toast_msg"] = f"Status {order.get('order_id')} diperbarui ke {new_status}."


def get_registered_partners(orders: list | None = None, apps: list | None = None) -> list:
    lookup = load_excel_store_lookup()
    partners = set(CATALOG_STORES_ORDER) | set(lookup.get("store_list") or [])
    df = load_catalog()
    if not df.empty:
        col_toko = find_column(
            df.columns,
            ["Toko", "Nama Toko", "Penjual", "Mitra", "Nama Mitra", "Merchant", "Seller", "Brand", "Pengrajin"],
        )
        if col_toko:
            for val in df[col_toko].dropna().tolist():
                s = clean_cell(val)
                if s:
                    partners.add(s)

    for app in (apps or []):
        if app.get("status") == "Disetujui":
            s = clean_cell(app.get("nama_toko"))
            if s:
                partners.add(s)

    for o in (orders or []):
        for it in (o.get("items") or []):
            s = resolve_synced_store(
                nama=clean_cell(it.get("nama")),
                kategori=clean_cell(it.get("kategori")),
                row_store=clean_cell(it.get("toko")),
                lookup=lookup,
            )
            if s and norm_store(s) != "kainé":
                partners.add(s)

    order_rank = {norm_store(name): idx for idx, name in enumerate(CATALOG_STORES_ORDER)}
    return sorted(partners, key=lambda x: (order_rank.get(norm_store(x), 999), norm_store(x)))


def build_product_sales_df(orders: list, store_filter: str | None = None) -> pd.DataFrame:
    lookup = load_excel_store_lookup()
    agg = {}
    target_store = norm_store(store_filter) if store_filter else None
    for o in orders:
        if o.get("status") == "Ditolak":
            continue
        for it in (o.get("items") or []):
            nama = it.get("nama") or "Produk Kainé"
            kat = clean_cell(it.get("kategori")) or "Kainé"
            toko = resolve_synced_store(nama, kat, clean_cell(it.get("toko")), lookup)
            if target_store and norm_store(toko) != target_store:
                continue
            qty = int(it.get("qty", 1) or 1)
            harga = int(it.get("harga", 0) or 0)
            key = (nama, toko)
            entry = agg.setdefault(key, {"Produk": nama, "Pengrajin / Mitra": toko, "Terjual": 0, "Omzet": 0})
            entry["Terjual"] += qty
            entry["Omzet"] += qty * harga
    if not agg:
        return pd.DataFrame(columns=["Produk", "Pengrajin / Mitra", "Terjual", "Omzet"])
    return pd.DataFrame(agg.values()).sort_values(by=["Terjual", "Omzet"], ascending=[False, False])


def build_partner_sales_df(orders: list) -> pd.DataFrame:
    lookup = load_excel_store_lookup()
    agg = {}
    for o in orders:
        if o.get("status") == "Ditolak":
            continue
        seen_stores = set()
        for it in (o.get("items") or []):
            nama = clean_cell(it.get("nama"))
            kat = clean_cell(it.get("kategori")) or "Kainé"
            toko = resolve_synced_store(nama, kat, clean_cell(it.get("toko")), lookup)
            qty = int(it.get("qty", 1) or 1)
            harga = int(it.get("harga", 0) or 0)
            entry = agg.setdefault(
                toko,
                {"Pengrajin / Mitra": toko, "Pesanan": 0, "Unit Terjual": 0, "Omzet": 0},
            )
            entry["Unit Terjual"] += qty
            entry["Omzet"] += qty * harga
            toko_key = norm_store(toko)
            if toko_key not in seen_stores:
                entry["Pesanan"] += 1
                seen_stores.add(toko_key)
    if not agg:
        return pd.DataFrame(columns=["Pengrajin / Mitra", "Pesanan", "Unit Terjual", "Omzet"])
    return pd.DataFrame(agg.values()).sort_values(by=["Omzet", "Unit Terjual"], ascending=[False, False])


def build_status_df(orders: list) -> pd.DataFrame:
    counts = {s: 0 for s in FULFILLMENT_STEPS}
    for o in orders:
        st_name = o.get("status") or FULFILLMENT_STEPS[0]
        counts[st_name] = counts.get(st_name, 0) + 1
    return pd.DataFrame([{"Status": k, "Jumlah": v} for k, v in counts.items() if v > 0])


if "portal_view" not in st.session_state:
    entry = st.session_state.pop("portal_entry_mode", None)
    st.session_state["portal_view"] = "apply" if entry == "apply" else "hub"

if "mitra_logged_in" not in st.session_state:
    st.session_state["mitra_logged_in"] = None
if "admin_logged_in" not in st.session_state:
    st.session_state["admin_logged_in"] = False

toast_msg = st.session_state.pop("portal_toast_msg", None)
if toast_msg:
    st.toast(toast_msg)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.0rem !important; padding-bottom: 3rem !important; max-width: 1240px !important; }
    .portal-hdr-brand { font-family: 'Great Vibes', cursive !important; font-size: 3.1rem !important; color: #241812 !important; text-align: center !important; line-height: 1.25 !important; }
    .portal-title { font-family: 'Great Vibes', cursive !important; font-size: 2.8rem !important; color: #241812 !important; margin: 0.4rem 0 0.2rem 0 !important; }
    .portal-sub { color: #6B5649; font-size: 0.92rem; margin-bottom: 1.2rem; }
    .hub-num { font-family: 'Cormorant Garamond', serif; font-size: 1.35rem; font-weight: 700; color: #241812; margin-bottom: 0.25rem; }
    .hub-desc { color: #6B5649; font-size: 0.88rem; min-height: 2.8em; margin-bottom: 0.85rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

_, h_brand, h_back = st.columns([1.2, 6.6, 1.4], vertical_alignment="center")
with h_brand:
    st.markdown('<div class="portal-hdr-brand">Kainé</div>', unsafe_allow_html=True)
with h_back:
    if st.button("Kembali", key="portal_back_home", use_container_width=True):
        st.switch_page("pages/1_Beranda.py")

st.markdown("<hr style='margin: 0.4rem 0 1.25rem 0; border-color: #E5D9CC;'>", unsafe_allow_html=True)

view = st.session_state["portal_view"]
if view != "hub":
    if st.button("← Kembali ke Menu Portal", key="portal_back_hub"):
        st.session_state["portal_view"] = "hub"
        st.rerun()

# ==========================================
# 1. MENU UTAMA PORTAL
# ==========================================
if view == "hub":
    st.markdown('<div class="portal-title">Portal Kemitraan &amp; Admin</div>', unsafe_allow_html=True)
    st.markdown('<div class="portal-sub">Pilih jalur masuk untuk melanjutkan.</div>', unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3, gap="medium")
    with c1:
        with st.container(border=True):
            st.markdown('<div class="hub-num">1. Pengajuan Mitra</div>', unsafe_allow_html=True)
            st.markdown('<div class="hub-desc">Daftar &amp; masuk alur kurasi Admin Kainé.</div>', unsafe_allow_html=True)
            if st.button("Ajukan Mitra", key="hub_btn_apply", use_container_width=True):
                st.session_state["portal_view"] = "apply"
                st.rerun()
    with c2:
        with st.container(border=True):
            st.markdown('<div class="hub-num">2. Login Mitra</div>', unsafe_allow_html=True)
            st.markdown('<div class="hub-desc">Dashboard penjualan, pesanan, &amp; konfirmasi toko mitra.</div>', unsafe_allow_html=True)
            if st.button("Login Mitra", key="hub_btn_mitra", use_container_width=True):
                st.session_state["portal_view"] = "mitra_dash" if st.session_state["mitra_logged_in"] else "mitra_login"
                st.rerun()
    with c3:
        with st.container(border=True):
            st.markdown('<div class="hub-num">3. Login Admin Kainé</div>', unsafe_allow_html=True)
            st.markdown('<div class="hub-desc">Dashboard penjualan, stok nimbun, diskon kain, &amp; kurasi mitra.</div>', unsafe_allow_html=True)
            if st.button("Login Admin", key="hub_btn_admin", use_container_width=True):
                st.session_state["portal_view"] = "admin_dash" if st.session_state["admin_logged_in"] else "admin_login"
                st.rerun()

# ==========================================
# 2. SUB-HALAMAN: PENGAJUAN MITRA
# ==========================================
elif view == "apply":
    st.markdown("## Pengajuan Mitra Kainé")
    st.caption("Isi formulir di bawah ini untuk memulai proses kurasi.")
    with st.form("form_pengajuan_mitra"):
        nama_toko = st.text_input("Nama Toko / Brand *")
        penanggung_jawab = st.text_input("Nama Penanggung Jawab *")
        col_a, col_b = st.columns(2)
        with col_a:
            email_mitra = st.text_input("Email Login Mitra *")
            kota = st.text_input("Asal Daerah / Kota *")
        with col_b:
            wa_mitra = st.text_input("Nomor WhatsApp Aktif *")
            kategori_utama = st.selectbox("Kategori Utama", ["Aksesori Fashion", "Kain & Fabric", "Home Décor", "Pria (Men)", "Wanita (Women)"])
        catatan_katalog = st.text_area("Ringkasan Produk & Bahan Alami")
        if st.form_submit_button("Kirim Pengajuan", use_container_width=True):
            if not (nama_toko.strip() and penanggung_jawab.strip() and email_mitra.strip() and kota.strip()):
                st.error("Mohon lengkapi field wajib (*).")
            else:
                apps = load_applications()
                apps.append({
                    "id": f"APP-{datetime.now().strftime('%Y%m%d%H%M%S')}",
                    "nama_toko": nama_toko.strip(),
                    "penanggung_jawab": penanggung_jawab.strip(),
                    "email": email_mitra.strip().lower(),
                    "kota": kota.strip(),
                    "wa": wa_mitra.strip(),
                    "kategori": kategori_utama,
                    "catatan": catatan_katalog.strip(),
                    "status": "Menunggu Kurasi",
                    "tanggal": datetime.now().strftime("%Y-%m-%d %H:%M"),
                })
                save_applications(apps)
                st.success("Pengajuan berhasil dikirim dan masuk antrean kurasi Admin Kainé.")

# ==========================================
# 3. SUB-HALAMAN: LOGIN MITRA
# ==========================================
elif view == "mitra_login":
    st.markdown("## Login Mitra")
    with st.container(border=True):
        with st.form("form_login_mitra"):
            email = st.text_input("Email Mitra")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Masuk ke Dashboard Mitra", use_container_width=True):
                key = email.strip().lower()
                acc = DEFAULT_MITRA_ACCOUNTS.get(key)
                approved_emails = {
                    (a.get("email") or "").strip().lower(): a
                    for a in load_applications()
                    if a.get("status") == "Disetujui"
                }
                if acc and password == acc["pass"]:
                    st.session_state["mitra_logged_in"] = {"email": key, "toko": acc["toko"]}
                    st.session_state["portal_view"] = "mitra_dash"
                    st.rerun()
                elif key in approved_emails and len(password.strip()) >= 4:
                    st.session_state["mitra_logged_in"] = {"email": key, "toko": approved_emails[key]["nama_toko"]}
                    st.session_state["portal_view"] = "mitra_dash"
                    st.rerun()
                else:
                    st.error("Email atau password mitra tidak sesuai.")

# ==========================================
# 4. SUB-HALAMAN: DASHBOARD MITRA
# ==========================================
elif view == "mitra_dash":
    session_mitra = st.session_state.get("mitra_logged_in")
    if not session_mitra:
        st.session_state["portal_view"] = "mitra_login"
        st.rerun()

    toko_aktif = session_mitra["toko"]
    toko_key = norm_store(toko_aktif)
    lookup = load_excel_store_lookup()
    top_l, top_r = st.columns([5, 1.4], vertical_alignment="center")
    with top_l:
        st.markdown(f"## Dashboard Mitra — {toko_aktif}")
        st.caption(f"Akun: {session_mitra['email']}")
    with top_r:
        if st.button("Keluar", key="mitra_logout", use_container_width=True):
            st.session_state["mitra_logged_in"] = None
            st.session_state["portal_view"] = "mitra_login"
            st.rerun()

    all_orders = load_orders()
    toko_orders = [
        o for o in all_orders
        if any(
            norm_store(resolve_synced_store(clean_cell(it.get("nama")), clean_cell(it.get("kategori")), clean_cell(it.get("toko")), lookup)) == toko_key
            for it in (o.get("items") or [])
        )
    ]
    toko_sales_df = build_product_sales_df(toko_orders, store_filter=toko_aktif)
    toko_status_df = build_status_df(toko_orders)

    pending_toko = [o for o in toko_orders if o.get("status") == "Menunggu Konfirmasi"]
    total_toko = sum(
        int(it.get("harga", 0)) * int(it.get("qty", 1))
        for o in toko_orders if o.get("status") != "Ditolak"
        for it in (o.get("items") or [])
        if norm_store(resolve_synced_store(clean_cell(it.get("nama")), clean_cell(it.get("kategori")), clean_cell(it.get("toko")), lookup)) == toko_key
    )
    m1, m2, m3 = st.columns(3)
    m1.metric("Pesanan Masuk", len(toko_orders))
    m2.metric("Menunggu Konfirmasi", len(pending_toko))
    m3.metric("Nilai Pesanan Aktif", format_rupiah(total_toko))

    t_grafik, t_pesanan = st.tabs(["Performa Penjualan", "Konfirmasi & Pesanan"])
    with t_grafik:
        g1, g2 = st.columns([1.4, 1.0], gap="medium")
        with g1:
            with st.container(border=True):
                st.markdown("### Produk Terlaris Toko")
                if toko_sales_df.empty:
                    st.info("Belum ada penjualan aktif untuk toko ini.")
                else:
                    chart = alt.Chart(toko_sales_df.head(6)).mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color="#3A281E").encode(
                        x=alt.X("Terjual:Q", title="Unit Terjual"),
                        y=alt.Y("Produk:N", sort="-x", title=None),
                        tooltip=["Produk", "Terjual", "Omzet"],
                    ).properties(height=250)
                    st.altair_chart(chart, use_container_width=True)
        with g2:
            with st.container(border=True):
                st.markdown("### Status Pesanan Toko")
                if toko_status_df.empty:
                    st.info("Belum ada status pesanan.")
                else:
                    donut = alt.Chart(toko_status_df).mark_arc(innerRadius=52, outerRadius=96).encode(
                        theta=alt.Theta("Jumlah:Q"),
                        color=alt.Color("Status:N", legend=alt.Legend(orient="bottom", columns=2)),
                        tooltip=["Status", "Jumlah"],
                    ).properties(height=250)
                    st.altair_chart(donut, use_container_width=True)
    with t_pesanan:
        if not toko_orders:
            st.info("Belum ada pesanan untuk toko ini.")
        else:
            status_filter_m = st.selectbox("Filter Status", ["Semua"] + FULFILLMENT_STEPS, key="mitra_status_filter")
            for o in [o for o in toko_orders if status_filter_m == "Semua" or o.get("status") == status_filter_m]:
                oid = o.get("order_id", "-")
                cur_status = o.get("status", FULFILLMENT_STEPS[0])
                with st.container(border=True):
                    st.markdown(f"**{oid}** · {o.get('buyer_name', 'Pembeli')} · Status: `{cur_status}`")
                    for it in (o.get("items") or []):
                        s_toko = resolve_synced_store(clean_cell(it.get("nama")), clean_cell(it.get("kategori")), clean_cell(it.get("toko")), lookup)
                        if norm_store(s_toko) == toko_key:
                            st.write(f"• {it.get('nama')} × {it.get('qty', 1)} — {format_rupiah(it.get('harga', 0))}")
                    if cur_status == "Menunggu Konfirmasi":
                        k1, k2 = st.columns(2)
                        if k1.button("Terima Pesanan", key=f"m_acc_{oid}", use_container_width=True):
                            o["status"] = "Diproses / Dikemas"
                            save_order(o)
                            st.rerun()
                        if k2.button("Tolak Pesanan", key=f"m_rej_{oid}", use_container_width=True):
                            o["status"] = "Ditolak"
                            save_order(o)
                            st.rerun()
                    elif cur_status not in FINAL_STATUSES:
                        w_key = f"ms_{oid}"
                        idx_status = ACTIVE_PROCESS_STEPS.index(cur_status) if cur_status in ACTIVE_PROCESS_STEPS else 0
                        st.selectbox("Status Proses", ACTIVE_PROCESS_STEPS, index=idx_status, key=w_key, on_change=on_order_status_change, args=(o, w_key))

# ==========================================
# 5. SUB-HALAMAN: LOGIN ADMIN KAINÉ
# ==========================================
elif view == "admin_login":
    st.markdown("## Login Admin Kainé")
    with st.container(border=True):
        with st.form("form_login_admin"):
            user = st.text_input("Email / Username Admin")
            pwd = st.text_input("Password Admin", type="password")
            if st.form_submit_button("Masuk ke Dashboard Admin", use_container_width=True):
                if user.strip().lower() == ADMIN_USER and pwd == ADMIN_PASS:
                    st.session_state["admin_logged_in"] = True
                    st.session_state["portal_view"] = "admin_dash"
                    st.rerun()
                else:
                    st.error("Kredensial admin tidak valid.")

# ==========================================
# 6. SUB-HALAMAN: DASHBOARD ADMIN KAINÉ
# ==========================================
elif view == "admin_dash":
    if not st.session_state.get("admin_logged_in"):
        st.session_state["portal_view"] = "admin_login"
        st.rerun()

    top_l, top_r = st.columns([5, 1.4], vertical_alignment="center")
    with top_l:
        st.markdown("## Dashboard Admin Kainé")
        st.caption("Ringkasan penjualan, stok nimbun, diskon kain, dan kurasi mitra.")
    with top_r:
        if st.button("Keluar", key="admin_logout", use_container_width=True):
            st.session_state["admin_logged_in"] = False
            st.session_state["portal_view"] = "admin_login"
            st.rerun()

    orders = load_orders()
    apps = load_applications()
    controls = load_kaine_controls()
    lookup = load_excel_store_lookup()
    registered_partners = get_registered_partners(orders=orders, apps=apps)

    sales_df = build_product_sales_df(orders)
    active_orders = [o for o in orders if o.get("status") != "Ditolak"]
    pending_orders = [o for o in orders if o.get("status") == "Menunggu Konfirmasi"]
    total_omzet = sum(int(o.get("total", 0) or 0) for o in active_orders)
    top_product = sales_df.iloc[0]["Produk"] if not sales_df.empty else "-"

    k1, k2, k3, k4 = st.columns(4, gap="small")
    k1.metric("Total Omzet", format_rupiah(total_omzet))
    k2.metric("Menunggu Konfirmasi", len(pending_orders))
    k3.metric("Penjualan Tertinggi", top_product)
    k4.metric("Mitra Terdaftar", len(registered_partners))

    tab_dash, tab_orders, tab_apps, tab_controls = st.tabs([
        "Ringkasan & Grafik",
        "Konfirmasi & Pesanan",
        "Mitra & Pengajuan",
        "Stok Nimbun & Diskon Kain",
    ])

    with tab_dash:
        sub_kain, sub_mitra = st.tabs(["Penjualan Kain & Produk", "Peringkat Mitra / Pengrajin"])
        with sub_kain:
            partner_rank_filter = st.selectbox("Filter Pengrajin / Mitra", ["Semua"] + registered_partners, key="rank_partner_filter")
            selected_store = None if partner_rank_filter == "Semua" else partner_rank_filter
            filtered_sales_df = build_product_sales_df(orders, store_filter=selected_store)
            if filtered_sales_df.empty:
                st.info("Belum ada data penjualan untuk filter ini.")
            else:
                bar_chart = alt.Chart(filtered_sales_df.head(8)).mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color="#3A281E").encode(
                    x=alt.X("Terjual:Q", title="Unit Terjual"),
                    y=alt.Y("Produk:N", sort="-x", title=None),
                    tooltip=["Produk", "Pengrajin / Mitra", "Terjual", "Omzet"],
                ).properties(height=280)
                st.altair_chart(bar_chart, use_container_width=True)
                st.dataframe(filtered_sales_df, use_container_width=True, hide_index=True)
        with sub_mitra:
            partner_df = build_partner_sales_df(orders)
            if partner_df.empty:
                st.info("Belum ada data peringkat mitra.")
            else:
                st.dataframe(partner_df, use_container_width=True, hide_index=True)

    with tab_orders:
        if not orders:
            st.info("Belum ada pesanan masuk.")
        else:
            for o in orders:
                oid = o.get("order_id", "-")
                cur_status = o.get("status", FULFILLMENT_STEPS[0])
                with st.container(border=True):
                    st.markdown(f"**{oid}** · {o.get('buyer_name', 'Pembeli')} · Total: **{format_rupiah(o.get('total', 0))}** · `{cur_status}`")
                    w_key = f"as_{oid}"
                    idx_all = FULFILLMENT_STEPS.index(cur_status) if cur_status in FULFILLMENT_STEPS else 0
                    st.selectbox("Ubah Status", FULFILLMENT_STEPS, index=idx_all, key=w_key, on_change=on_order_status_change, args=(o, w_key))

    with tab_apps:
        if not apps:
            st.info("Belum ada pengajuan mitra.")
        else:
            for idx, app in enumerate(apps):
                with st.container(border=True):
                    st.markdown(f"**{app.get('nama_toko')}** ({app.get('kota')}) · Status: `{app.get('status')}`")
                    st.caption(f"PJ: {app.get('penanggung_jawab')} · Kategori: {app.get('kategori')} · WA: {app.get('wa')}")
                    c_ok, c_rev = st.columns(2)
                    if c_ok.button("Setujui Mitra", key=f"app_ok_{idx}", use_container_width=True):
                        app["status"] = "Disetujui"
                        save_applications(apps)
                        st.rerun()
                    if c_rev.button("Perlu Revisi", key=f"app_rev_{idx}", use_container_width=True):
                        app["status"] = "Perlu Revisi"
                        save_applications(apps)
                        st.rerun()

    with tab_controls:
        st.markdown("### Pengaturan Stok Nimbun & Diskon Kain")
        df_cat = load_catalog()
        name_col = find_column(df_cat.columns, ["Nama Produk", "Nama", "Produk"]) if not df_cat.empty else None
        sku_col = find_column(df_cat.columns, ["Kode Produk", "SKU", "Kode", "ID Produk"]) if not df_cat.empty else None
        toko_col = find_column(df_cat.columns, ["Toko", "Nama Toko", "Penjual", "Mitra", "Pengrajin"]) if not df_cat.empty else None
        harga_col = find_column(df_cat.columns, ["Harga (Rp)", "Harga", "Price"]) if not df_cat.empty else None
        kat_col = find_column(df_cat.columns, ["Kategori", "Category"]) if not df_cat.empty else None

        catalog_rows = {}
        if not df_cat.empty and name_col:
            for _, r in df_cat.iterrows():
                nama_p = clean_cell(r.get(name_col))
                if not nama_p:
                    continue
                kat_raw = clean_cell(r.get(kat_col)) if kat_col else "Kainé"
                sku_raw = clean_cell(r.get(sku_col)) if sku_col else ""
                row_store = clean_cell(r.get(toko_col)) if toko_col else ""
                catalog_rows[nama_p] = {
                    "Produk": nama_p,
                    "Kategori": kat_raw or "Kainé",
                    "Jenis Produk": format_product_type_label(kat_raw, nama_p),
                    "Pengrajin": resolve_synced_store(nama_p, kat_raw, row_store, lookup, sku=sku_raw),
                    "Harga": parse_price_int(r.get(harga_col)) if harga_col else 0,
                }

        sales_map = {}
        for o in active_orders:
            for it in (o.get("items") or []):
                nama_i = clean_cell(it.get("nama"))
                if not nama_i:
                    continue
                sales_map[nama_i] = sales_map.get(nama_i, 0) + int(it.get("qty", 1) or 1)
                kat_i = clean_cell(it.get("kategori")) or "Kainé"
                catalog_rows.setdefault(nama_i, {
                    "Produk": nama_i,
                    "Kategori": kat_i,
                    "Jenis Produk": format_product_type_label(kat_i, nama_i),
                    "Pengrajin": resolve_synced_store(nama_i, kat_i, clean_cell(it.get("toko")), lookup),
                    "Harga": parse_price_int(it.get("harga")),
                })

        hoard_dict = controls.get("hoard_stock") or {}
        for nama_h, stok_h in hoard_dict.items():
            if int(stok_h or 0) > 0:
                meta_h = catalog_rows.get(nama_h, {})
                kat_h = meta_h.get("Kategori") or "Kainé"
                catalog_rows.setdefault(nama_h, {
                    "Produk": nama_h,
                    "Kategori": kat_h,
                    "Jenis Produk": format_product_type_label(kat_h, nama_h),
                    "Pengrajin": resolve_synced_store(nama_h, kat_h, "", lookup),
                    "Harga": 0,
                })

        fabric_names = sorted(catalog_rows.keys())
        if not fabric_names:
            st.info("Belum ada daftar produk/kain yang bisa diatur.")
        else:
            chosen_fabric = st.selectbox(
                "Pilih Produk / Kain",
                options=fabric_names,
                index=None,
                placeholder="Pilih produk atau kain...",
                key="ctrl_fabric",
            )
            if chosen_fabric:
                cur_hoard = int(hoard_dict.get(chosen_fabric, 0) or 0)
                cur_disc = (controls.get("fabric_discounts") or {}).get(chosen_fabric, {"active": False, "type": "percent", "value": 0})

                c1, c2, c3, c4 = st.columns([1.2, 1.0, 1.2, 1.2])
                with c1:
                    hoard_qty = st.number_input("Stok Nimbun (Buffer)", min_value=0, max_value=999, value=cur_hoard, step=1, key="ctrl_hoard")
                with c2:
                    disc_active = st.checkbox("Aktifkan Diskon", value=bool(cur_disc.get("active", False)), key="ctrl_disc_active")
                with c3:
                    disc_type = st.selectbox("Tipe Diskon", ["percent", "fixed"], index=0 if cur_disc.get("type") == "percent" else 1, key="ctrl_disc_type")
                with c4:
                    disc_val = st.number_input("Nilai Diskon (% / Rp)", min_value=0, value=int(cur_disc.get("value", 0)), step=5, key="ctrl_disc_val")

                if st.button("Simpan Pengaturan Produk", type="primary", use_container_width=True):
                    controls["hoard_stock"][chosen_fabric] = int(hoard_qty)
                    controls["fabric_discounts"][chosen_fabric] = {
                        "active": bool(disc_active),
                        "type": disc_type,
                        "value": int(disc_val),
                    }
                    save_kaine_controls(controls)
                    st.success(f"Pengaturan stok nimbun & diskon untuk **{chosen_fabric}** tersimpan.")
                    st.rerun()
            else:
                st.caption("Pilih produk atau kain terlebih dahulu untuk mengatur stok nimbun dan diskon.")

        st.markdown("#### Ringkasan Konfigurasi Aktif")
        disc_dict = controls.get("fabric_discounts") or {}
        all_keys = sorted(set(hoard_dict.keys()) | set(disc_dict.keys()))
        rows = []
        for idx_k, k in enumerate(all_keys, start=1):
            d = disc_dict.get(k, {})
            meta = catalog_rows.get(k, {})
            kat_k = meta.get("Kategori", "Kainé")
            rows.append({
                "No": idx_k,
                "Produk": k,
                "Jenis Produk": meta.get("Jenis Produk", format_product_type_label(kat_k, k)),
                "Pengrajin": resolve_synced_store(k, kat_k, meta.get("Pengrajin", ""), lookup),
                "Harga": format_rupiah(meta.get("Harga", 0)),
                "Stok Nimbun": int(hoard_dict.get(k, 0) or 0),
                "Diskon Aktif": "Ya" if d.get("active") else "Tidak",
                "Tipe": d.get("type", "-"),
                "Nilai": d.get("value", 0),
            })
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.caption("Belum ada pengaturan produk yang disimpan.")

        st.markdown("---")
        st.markdown("### Antrean Prioritas Stok Nimbun (Prioritas Tinggi)")

        high_priority_rows = []
        for nama_p, info in catalog_rows.items():
            stok_nimbun = int(hoard_dict.get(nama_p, 0) or 0)
            terjual = int(sales_map.get(nama_p, 0))
            if stok_nimbun >= 5 or (stok_nimbun > 0 and terjual <= 2):
                high_priority_rows.append({
                    "Produk": info["Produk"],
                    "Jenis Produk": info["Jenis Produk"],
                    "Pengrajin": info["Pengrajin"],
                    "Harga": format_rupiah(info["Harga"]),
                    "Stok Nimbun": stok_nimbun,
                    "Terjual": terjual,
                    "Prioritas": "Tinggi",
                })

        # Fallback simulasi 3 item prioritas tinggi jika stok nimbun aktif belum terisi
        if not high_priority_rows:
            sim_candidates = [
                ("Kain Batik Jlamprang Alam", "Kain & Fabric", "Jlamprang Atelier", 110000, 12, 2),
                ("Scarf Perca Rupa Tujuh", "Aksesori Fashion", "Rupa Tujuh", 220000, 9, 2),
                ("Taplak Meja Omah Malam", "Home Décor", "Omah Malam", 195000, 8, 2),
            ]
            for nama_s, kat_s, toko_s, harga_s, stok_s, terjual_s in sim_candidates:
                meta_s = catalog_rows.get(nama_s, {})
                high_priority_rows.append({
                    "Produk": nama_s,
                    "Jenis Produk": meta_s.get("Jenis Produk") or format_product_type_label(kat_s, nama_s),
                    "Pengrajin": resolve_synced_store(nama_s, kat_s, meta_s.get("Pengrajin") or toko_s, lookup),
                    "Harga": format_rupiah(meta_s.get("Harga") or harga_s),
                    "Stok Nimbun": int(hoard_dict.get(nama_s, stok_s) or stok_s),
                    "Terjual": int(sales_map.get(nama_s, terjual_s)),
                    "Prioritas": "Tinggi",
                })

        priority_df = (
            pd.DataFrame(high_priority_rows)
            .sort_values(by=["Stok Nimbun", "Terjual"], ascending=[False, True])
            .head(3)
            .reset_index(drop=True)
        )
        priority_df.insert(0, "No", priority_df.index + 1)

        st.dataframe(
            priority_df[["No", "Produk", "Jenis Produk", "Pengrajin", "Harga", "Stok Nimbun", "Terjual", "Prioritas"]],
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("### Pilih Produk untuk Diskon Besar-Besaran")
        candidates = priority_df["Produk"].tolist()
        picked_items = st.multiselect(
            "Pilih produk prioritas tinggi",
            options=candidates,
            default=[],
            placeholder="Pilih produk untuk diskon besar-besaran...",
            key="bulk_sell_picks",
        )
        b1, b2 = st.columns([1.2, 1.4])
        with b1:
            bulk_pct = st.selectbox("Diskon Besar (%)", [20, 30, 40, 50], index=1, key="bulk_sell_pct")
        with b2:
            if st.button("Terapkan Diskon ke Pilihan", type="primary", use_container_width=True, key="apply_bulk_sell"):
                if not picked_items:
                    st.warning("Pilih minimal satu produk terlebih dahulu.")
                else:
                    for p_name in picked_items:
                        controls["fabric_discounts"][p_name] = {
                            "active": True,
                            "type": "percent",
                            "value": int(bulk_pct),
                        }
                    save_kaine_controls(controls)
                    st.success(f"Diskon {bulk_pct}% diterapkan ke {len(picked_items)} produk pilihan.")
                    st.rerun()
