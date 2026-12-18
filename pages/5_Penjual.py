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
SEED_MARKER = os.path.join(CACHE_DIR, ".seed_toko_v3.done")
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
    partners = set(CATALOG_STORES_ORDER)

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
            s = clean_cell(it.get("toko"))
            if s and norm_store(s) != "kainé":
                partners.add(s)

    order_rank = {norm_store(name): idx for idx, name in enumerate(CATALOG_STORES_ORDER)}
    return sorted(partners, key=lambda x: (order_rank.get(norm_store(x), 999), norm_store(x)))


def build_product_sales_df(orders: list, store_filter: str | None = None) -> pd.DataFrame:
    agg = {}
    target_store = norm_store(store_filter) if store_filter else None
    for o in orders:
        if o.get("status") == "Ditolak":
            continue
        for it in (o.get("items") or []):
            toko = clean_cell(it.get("toko")) or "Kainé"
            if target_store and norm_store(toko) != target_store:
                continue
            nama = it.get("nama") or "Produk Kainé"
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
    agg = {}
    for o in orders:
        if o.get("status") == "Ditolak":
            continue
        seen_stores = set()
        for it in (o.get("items") or []):
            toko = clean_cell(it.get("toko")) or "Kainé"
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
    .block-container {
        padding-top: 1.0rem !important;
        padding-bottom: 3rem !important;
        max-width: 1240px !important;
    }
    .portal-hdr-brand {
        font-family: 'Great Vibes', cursive !important;
        font-size: 3.1rem !important;
        color: #241812 !important;
        text-align: center !important;
        line-height: 1.25 !important;
    }
    .portal-title {
        font-family: 'Great Vibes', cursive !important;
        font-size: 2.8rem !important;
        color: #241812 !important;
        margin: 0.4rem 0 0.2rem 0 !important;
    }
    .portal-sub {
        color: #6B5649;
        font-size: 0.92rem;
        margin-bottom: 1.2rem;
    }
    .hub-num {
        font-family: 'Cormorant Garamond', serif;
        font-size: 1.35rem;
        font-weight: 700;
        color: #241812;
        margin-bottom: 0.25rem;
    }
    .hub-desc {
        color: #6B5649;
        font-size: 0.88rem;
        min-height: 2.8em;
        margin-bottom: 0.85rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Header khusus Portal: hanya Kainé + tombol Kembali di kanan atas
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
            st.markdown('<div class="hub-desc">Dashboard penjualan, konfirmasi pesanan, &amp; kurasi mitra.</div>', unsafe_allow_html=True)
            if st.button("Login Admin", key="hub_btn_admin", use_container_width=True):
                st.session_state["portal_view"] = "admin_dash" if st.session_state["admin_logged_in"] else "admin_login"
                st.rerun()

# ==========================================
# 2. SUB-HALAMAN: PENGAJUAN MITRA
# ==========================================
elif view == "apply":
    st.markdown("## Pengajuan Mitra Kainé")
    st.caption("Isi formulir di bawah ini untuk memulai proses kurasi.")

    s1, s2, s3, s4 = st.columns(4, gap="small")
    for col, title, desc in [
        (s1, "Step 1 · Pengajuan", "Profil, asal daerah, & katalog awal."),
        (s2, "Step 2 · Kurasi Produk", "Cek kualitas foto, cerita, & harga."),
        (s3, "Step 3 · Review Packaging", "Kesiapan koordinasi kado (+1–2 hari)."),
        (s4, "Step 4 · Keputusan Admin", "Perlu Revisi atau Disetujui."),
    ]:
        with col:
            with st.container(border=True):
                st.markdown(f"**{title}**")
                st.caption(desc)

    st.markdown("<br>", unsafe_allow_html=True)
    with st.form("form_pengajuan_mitra"):
        nama_toko = st.text_input("Nama Toko / Brand *")
        penanggung_jawab = st.text_input("Nama Penanggung Jawab *")
        col_a, col_b = st.columns(2)
        with col_a:
            email_mitra = st.text_input("Email Login Mitra *")
            kota = st.text_input("Asal Daerah / Kota *")
        with col_b:
            wa_mitra = st.text_input("Nomor WhatsApp Aktif *")
            kategori_utama = st.selectbox(
                "Kategori Utama",
                ["Aksesori Fashion", "Kain & Fabric", "Home Décor", "Pria (Men)", "Wanita (Women)"],
            )
        catatan_katalog = st.text_area("Ringkasan Produk & Bahan Alami")
        submitted = st.form_submit_button("Kirim Pengajuan", use_container_width=True)

        if submitted:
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
            masuk = st.form_submit_button("Masuk ke Dashboard Mitra", use_container_width=True)

            if masuk:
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
                    st.session_state["mitra_logged_in"] = {
                        "email": key,
                        "toko": approved_emails[key]["nama_toko"],
                    }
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
        if any(norm_store(it.get("toko")) == toko_key for it in (o.get("items") or []))
    ]
    toko_sales_df = build_product_sales_df(toko_orders, store_filter=toko_aktif)
    toko_status_df = build_status_df(toko_orders)

    pending_toko = [o for o in toko_orders if o.get("status") == "Menunggu Konfirmasi"]
    total_toko = sum(
        int(it.get("harga", 0)) * int(it.get("qty", 1))
        for o in toko_orders
        if o.get("status") != "Ditolak"
        for it in (o.get("items") or [])
        if norm_store(it.get("toko")) == toko_key
    )
    top_toko_prod = toko_sales_df.iloc[0]["Produk"] if not toko_sales_df.empty else "-"

    m1, m2, m3 = st.columns(3)
    m1.metric("Pesanan Masuk", len(toko_orders))
    m2.metric("Menunggu Konfirmasi", len(pending_toko))
    m3.metric("Nilai Pesanan Aktif", format_rupiah(total_toko))
    st.caption(f"Produk terlaris toko: **{top_toko_prod}**")

    t_grafik, t_pesanan = st.tabs(["Performa Penjualan", "Konfirmasi & Pesanan"])

    with t_grafik:
        g1, g2 = st.columns([1.4, 1.0], gap="medium")
        with g1:
            with st.container(border=True):
                st.markdown("### Produk Terlaris Toko")
                if toko_sales_df.empty:
                    st.info("Belum ada penjualan aktif untuk toko ini.")
                else:
                    chart = (
                        alt.Chart(toko_sales_df.head(6))
                        .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color="#3A281E")
                        .encode(
                            x=alt.X("Terjual:Q", title="Unit Terjual"),
                            y=alt.Y("Produk:N", sort="-x", title=None),
                            tooltip=["Produk", "Terjual", "Omzet"],
                        )
                        .properties(height=250)
                    )
                    st.altair_chart(chart, use_container_width=True)
        with g2:
            with st.container(border=True):
                st.markdown("### Status Pesanan Toko")
                if toko_status_df.empty:
                    st.info("Belum ada status pesanan.")
                else:
                    donut = (
                        alt.Chart(toko_status_df)
                        .mark_arc(innerRadius=52, outerRadius=96)
                        .encode(
                            theta=alt.Theta("Jumlah:Q"),
                            color=alt.Color("Status:N", legend=alt.Legend(orient="bottom", columns=2)),
                            tooltip=["Status", "Jumlah"],
                        )
                        .properties(height=250)
                    )
                    st.altair_chart(donut, use_container_width=True)

    with t_pesanan:
        if not toko_orders:
            st.info("Belum ada pesanan untuk toko ini.")
        else:
            status_filter_m = st.selectbox("Filter Status", ["Semua"] + FULFILLMENT_STEPS, key="mitra_status_filter")
            filtered_m = [o for o in toko_orders if status_filter_m == "Semua" or o.get("status") == status_filter_m]
            for o in filtered_m:
                oid = o.get("order_id", "-")
                cur_status = o.get("status", FULFILLMENT_STEPS[0])
                with st.container(border=True):
                    st.markdown(f"**{oid}** · {o.get('buyer_name', 'Pembeli')} · Status: `{cur_status}`")
                    st.caption(f"{o.get('created_at', '')}")
                    for it in (o.get("items") or []):
                        if norm_store(it.get("toko")) == toko_key:
                            st.write(f"• {it.get('nama')} × {it.get('qty', 1)} — {format_rupiah(it.get('harga', 0))}")

                    if cur_status == "Menunggu Konfirmasi":
                        k1, k2 = st.columns(2)
                        with k1:
                            if st.button("Terima Pesanan", key=f"m_acc_{oid}", use_container_width=True):
                                o["status"] = "Diproses / Dikemas"
                                save_order(o)
                                st.toast(f"Pesanan {oid} diterima dan masuk proses.")
                                st.rerun()
                        with k2:
                            if st.button("Tolak Pesanan", key=f"m_rej_{oid}", use_container_width=True):
                                o["status"] = "Ditolak"
                                save_order(o)
                                st.toast(f"Pesanan {oid} ditolak.")
                                st.rerun()
                    elif cur_status not in FINAL_STATUSES:
                        w_key = f"ms_{oid}"
                        idx_status = ACTIVE_PROCESS_STEPS.index(cur_status) if cur_status in ACTIVE_PROCESS_STEPS else 0
                        st.selectbox(
                            "Status Proses (otomatis tersimpan)",
                            ACTIVE_PROCESS_STEPS,
                            index=idx_status,
                            key=w_key,
                            on_change=on_order_status_change,
                            args=(o, w_key),
                        )

# ==========================================
# 5. SUB-HALAMAN: LOGIN ADMIN KAINÉ
# ==========================================
elif view == "admin_login":
    st.markdown("## Login Admin Kainé")
    st.caption("Masuk untuk membuka dashboard penjualan, konfirmasi pesanan, dan kurasi mitra.")

    with st.container(border=True):
        with st.form("form_login_admin"):
            user = st.text_input("Email / Username Admin")
            pwd = st.text_input("Password Admin", type="password")
            masuk = st.form_submit_button("Masuk ke Dashboard Admin", use_container_width=True)

            if masuk:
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
        st.caption("Ringkasan penjualan tertinggi, konfirmasi pesanan masuk, dan kurasi mitra.")
    with top_r:
        if st.button("Keluar", key="admin_logout", use_container_width=True):
            st.session_state["admin_logged_in"] = False
            st.session_state["portal_view"] = "admin_login"
            st.rerun()

    orders = load_orders()
    apps = load_applications()
    registered_partners = get_registered_partners(orders=orders, apps=apps)

    sales_df = build_product_sales_df(orders)
    status_df = build_status_df(orders)

    active_orders = [o for o in orders if o.get("status") != "Ditolak"]
    pending_orders = [o for o in orders if o.get("status") == "Menunggu Konfirmasi"]
    total_omzet = sum(int(o.get("total", 0) or 0) for o in active_orders)
    top_product = sales_df.iloc[0]["Produk"] if not sales_df.empty else "-"

    partners_pending_order = {
        clean_cell(it.get("toko"))
        for o in pending_orders
        for it in (o.get("items") or [])
        if clean_cell(it.get("toko"))
    }

    k1, k2, k3, k4, k5 = st.columns(5, gap="small")
    k1.metric("Total Omzet", format_rupiah(total_omzet))
    k2.metric("Menunggu Konfirmasi", len(pending_orders))
    k3.metric("Penjualan Tertinggi", top_product)
    k4.metric("Mitra Terdaftar", len(registered_partners))
    k5.metric("Mitra Menunggu Konfirmasi", len(partners_pending_order))

    tab_dash, tab_orders, tab_apps = st.tabs(["Ringkasan & Grafik", "Konfirmasi & Pesanan", "Mitra & Pengajuan"])

    with tab_dash:
        sub_kain, sub_mitra, sub_app = st.tabs([
            "Penjualan Kain & Produk",
            "Peringkat Mitra / Pengrajin",
            "Grafik Aplikasi",
        ])

        with sub_kain:
            partner_rank_filter = st.selectbox(
                "Filter Pengrajin / Mitra",
                ["Semua"] + registered_partners,
                key="rank_partner_filter",
            )
            selected_store = None if partner_rank_filter == "Semua" else partner_rank_filter
            filtered_sales_df = build_product_sales_df(orders, store_filter=selected_store)

            if filtered_sales_df.empty:
                st.info("Belum ada data penjualan untuk filter ini.")
            else:
                bar_chart = (
                    alt.Chart(filtered_sales_df.head(8))
                    .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color="#3A281E")
                    .encode(
                        x=alt.X("Terjual:Q", title="Unit Terjual"),
                        y=alt.Y("Produk:N", sort="-x", title=None),
                        color=alt.Color("Pengrajin / Mitra:N", legend=alt.Legend(title="Pengrajin / Mitra")),
                        tooltip=["Produk", "Pengrajin / Mitra", "Terjual", "Omzet"],
                    )
                    .properties(height=280)
                )
                st.altair_chart(bar_chart, use_container_width=True)

                st.markdown("### Papan Peringkat Produk Terlaris")
                show_sales = filtered_sales_df.copy()
                show_sales["Omzet"] = show_sales["Omzet"].apply(format_rupiah)
                st.dataframe(show_sales.reset_index(drop=True), use_container_width=True, hide_index=True)

        with sub_mitra:
            partner_sales_df = build_partner_sales_df(orders)
            if partner_sales_df.empty:
                st.info("Belum ada data performa mitra.")
            else:
                p_chart = (
                    alt.Chart(partner_sales_df)
                    .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color="#6B4C3B")
                    .encode(
                        x=alt.X("Omzet:Q", title="Omzet (Rp)"),
                        y=alt.Y("Pengrajin / Mitra:N", sort="-x", title=None),
                        tooltip=["Pengrajin / Mitra", "Pesanan", "Unit Terjual", "Omzet"],
                    )
                    .properties(height=260)
                )
                st.altair_chart(p_chart, use_container_width=True)

                st.markdown("### Papan Peringkat Pengrajin & Mitra")
                show_partners = partner_sales_df.copy()
                show_partners["Omzet"] = show_partners["Omzet"].apply(format_rupiah)
                st.dataframe(show_partners.reset_index(drop=True), use_container_width=True, hide_index=True)

        with sub_app:
            g1, g2 = st.columns(2, gap="medium")
            with g1:
                with st.container(border=True):
                    st.markdown("### Status Pesanan")
                    if status_df.empty:
                        st.info("Belum ada status pesanan.")
                    else:
                        donut_chart = (
                            alt.Chart(status_df)
                            .mark_arc(innerRadius=58, outerRadius=105)
                            .encode(
                                theta=alt.Theta("Jumlah:Q"),
                                color=alt.Color("Status:N", legend=alt.Legend(orient="bottom", columns=3)),
                                tooltip=["Status", "Jumlah"],
                            )
                            .properties(height=290)
                        )
                        st.altair_chart(donut_chart, use_container_width=True)
            with g2:
                with st.container(border=True):
                    st.markdown("### Tren Omzet Pesanan")
                    trend_rows = []
                    for o in active_orders:
                        tgl = str(o.get("created_at", ""))[:10]
                        if tgl:
                            trend_rows.append({"Tanggal": tgl, "Omzet": int(o.get("total", 0) or 0)})
                    if not trend_rows:
                        st.info("Belum ada tren omzet.")
                    else:
                        trend_df = (
                            pd.DataFrame(trend_rows)
                            .groupby("Tanggal", as_index=False)["Omzet"]
                            .sum()
                            .sort_values("Tanggal")
                        )
                        line_chart = (
                            alt.Chart(trend_df)
                            .mark_line(point=True, color="#3A281E")
                            .encode(
                                x=alt.X("Tanggal:N", title="Tanggal"),
                                y=alt.Y("Omzet:Q", title="Omzet (Rp)"),
                                tooltip=["Tanggal", "Omzet"],
                            )
                            .properties(height=290)
                        )
                        st.altair_chart(line_chart, use_container_width=True)

    with tab_orders:
        if not orders:
            st.info("Belum ada pesanan yang tercatat.")
        else:
            f1, f2 = st.columns(2, gap="small")
            with f1:
                status_filter = st.selectbox("Filter Status", ["Semua"] + FULFILLMENT_STEPS, key="adm_status_filter")
            with f2:
                partner_filter = st.selectbox("Filter Mitra", ["Semua"] + registered_partners, key="adm_partner_filter")

            priority_rank = {
                "Menunggu Konfirmasi": 0,
                "Diproses / Dikemas": 1,
                "Siap Kirim / Koordinasi Kado": 2,
                "Terkirim": 3,
                "Ditolak": 4,
            }

            filtered = []
            for o in orders:
                ok_status = status_filter == "Semua" or o.get("status") == status_filter
                order_stores = {norm_store(it.get("toko")) for it in (o.get("items") or [])}
                ok_partner = partner_filter == "Semua" or norm_store(partner_filter) in order_stores
                if ok_status and ok_partner:
                    filtered.append(o)

            filtered.sort(key=lambda x: (priority_rank.get(x.get("status", ""), 9), str(x.get("created_at", ""))))

            actionable = [o for o in filtered if o.get("status") not in FINAL_STATUSES]
            archived = [o for o in filtered if o.get("status") in FINAL_STATUSES]

            st.caption(
                f"Perlu tindakan/diproses: {len(actionable)} · Selesai/ditolak: {len(archived)} · Total tampil: {len(filtered)}"
            )

            def render_admin_order_card(o: dict):
                oid = o.get("order_id", "-")
                cur_status = o.get("status", FULFILLMENT_STEPS[0])
                stores_in_order = sorted(
                    {clean_cell(it.get("toko")) for it in (o.get("items") or []) if clean_cell(it.get("toko"))}
                )
                stores_label = ", ".join(stores_in_order) if stores_in_order else "Kainé"
                with st.container(border=True):
                    st.markdown(f"**{oid}** · {o.get('buyer_name', 'Pembeli')} · `{cur_status}`")
                    st.caption(f"Mitra: {stores_label} · Total: {format_rupiah(o.get('total', 0))} · {o.get('created_at', '')}")
                    for it in (o.get("items") or []):
                        st.write(f"• {it.get('nama')} ({it.get('toko', 'Kainé')}) × {it.get('qty', 1)}")

                    if cur_status == "Menunggu Konfirmasi":
                        a1, a2 = st.columns(2)
                        with a1:
                            if st.button("Terima Pesanan", key=f"adm_acc_{oid}", use_container_width=True):
                                o["status"] = "Diproses / Dikemas"
                                save_order(o)
                                st.toast(f"Pesanan {oid} diterima.")
                                st.rerun()
                        with a2:
                            if st.button("Tolak Pesanan", key=f"adm_rej_{oid}", use_container_width=True):
                                o["status"] = "Ditolak"
                                save_order(o)
                                st.toast(f"Pesanan {oid} ditolak.")
                                st.rerun()
                    elif cur_status not in FINAL_STATUSES:
                        w_key = f"adm_st_{oid}"
                        idx_status = ACTIVE_PROCESS_STEPS.index(cur_status) if cur_status in ACTIVE_PROCESS_STEPS else 0
                        st.selectbox(
                            "Status Proses (otomatis tersimpan)",
                            ACTIVE_PROCESS_STEPS,
                            index=idx_status,
                            key=w_key,
                            on_change=on_order_status_change,
                            args=(o, w_key),
                        )

            if not filtered:
                st.info("Tidak ada pesanan yang cocok dengan filter status dan mitra ini.")
            else:
                if actionable:
                    st.markdown("### Prioritas: Menunggu Persetujuan & Sedang Diproses")
                    for o in actionable:
                        render_admin_order_card(o)

                if archived:
                    expand_archive = status_filter in FINAL_STATUSES or not actionable
                    with st.expander(f"Riwayat Selesai & Ditolak ({len(archived)})", expanded=expand_archive):
                        for o in archived:
                            render_admin_order_card(o)

    with tab_apps:
        st.markdown("### Daftar Mitra Terdaftar")
        partner_rows = []
        for p in registered_partners:
            p_key = norm_store(p)
            order_count = sum(
                1 for o in orders
                if any(norm_store(it.get("toko")) == p_key for it in (o.get("items") or []))
            )
            partner_rows.append({
                "Mitra / Toko": p,
                "Jumlah Pesanan": order_count,
                "Status": "Mitra Aktif",
            })

        if partner_rows:
            st.dataframe(pd.DataFrame(partner_rows), use_container_width=True, hide_index=True)

        st.markdown("### Pengajuan Mitra Baru")
        if not apps:
            st.info("Belum ada pengajuan mitra baru.")
        else:
            for i, app in enumerate(apps):
                with st.container(border=True):
                    st.markdown(f"**{app.get('nama_toko')}** ({app.get('kota')}) · Status: `{app.get('status')}`")
                    st.caption(f"PJ: {app.get('penanggung_jawab')} · Email: {app.get('email')} · Kategori: {app.get('kategori', '-')}")
                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button("Setujui", key=f"app_ok_{i}", use_container_width=True):
                            apps[i]["status"] = "Disetujui"
                            save_applications(apps)
                            st.rerun()
                    with b2:
                        if st.button("Perlu Revisi", key=f"app_rev_{i}", use_container_width=True):
                            apps[i]["status"] = "Perlu Revisi"
                            save_applications(apps)
                            st.rerun()