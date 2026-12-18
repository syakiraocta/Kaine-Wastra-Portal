import io
import json
import os
import re
import uuid
from datetime import datetime
from urllib.parse import quote
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageOps
from utils import (
    inject_global_css,
    init_session_state,
    load_catalog,
    get_image_path,
    format_rupiah,
    render_kaine_header,
)

CACHE_DIR = os.path.join(".kaine_cache", "carts")
GUEST_FALLBACK_PATH = os.path.join(CACHE_DIR, "guest_default.json")
PAYMENT_STATUS_DIR = os.path.join(".kaine_cache", "payments")
ORDERS_ARCHIVE_DIR = os.path.join(".kaine_cache", "orders")
CONTROLS_FILE = os.path.join(".kaine_cache", "kaine_controls.json")

QRIS_IMAGE_CANDIDATES = [
    os.path.join("assets", "qris_kaine.png"),
    os.path.join("assets", "qris_kaine.jpg"),
    os.path.join("assets", "qris_kaine.jpeg"),
    "qris_kaine.png",
]
QRIS_PAYLOAD_CANDIDATES = [
    os.path.join("assets", "qris_payload.txt"),
    "qris_payload.txt",
]

PROMO_CODES = {
    "KAINE10": {"type": "percent", "value": 10, "label": "Diskon 10%"},
    "HEMAT25K": {"type": "fixed", "value": 25000, "label": "Potongan Rp25.000"},
}

try:
    import qrcode
    HAS_QRCODE = True
except ImportError:
    HAS_QRCODE = False

st.set_page_config(
    page_title="Keranjang — Kainé",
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


def get_admin_wa_number() -> str:
    raw = ""
    try:
        raw = st.secrets.get("WHATSAPP_PHONE", "")
    except Exception:
        raw = ""
    if not raw:
        raw = os.environ.get("WHATSAPP_PHONE", "")
    digits = re.sub(r"\D", "", clean_cell(raw))
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    elif digits.startswith("8"):
        digits = "62" + digits
    if not digits.startswith("62") or not (10 <= len(digits) <= 15) or set(digits) == {"0"}:
        return ""
    return digits


def normalize_wa_number(raw_number) -> str:
    digits = re.sub(r"\D", "", clean_cell(raw_number))
    if not digits:
        return get_admin_wa_number()
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    elif digits.startswith("8"):
        digits = "62" + digits
    return digits


def validate_phone_id(raw_phone: str) -> tuple[bool, str, str]:
    cleaned = re.sub(r"[\s\-().]", "", clean_cell(raw_phone))
    if not cleaned:
        return False, "", "Nomor WhatsApp wajib diisi."
    if cleaned.startswith("+"):
        cleaned = cleaned[1:]
    if not cleaned.isdigit():
        return False, "", "Nomor WhatsApp hanya boleh berisi angka."
    if cleaned.startswith("0"):
        normalized = "62" + cleaned[1:]
    elif cleaned.startswith("8"):
        normalized = "62" + cleaned
    else:
        normalized = cleaned
    if not normalized.startswith("628") or not (10 <= len(normalized) <= 15):
        return False, "", "Masukkan nomor HP/WA valid (contoh: 081234567890 atau 6281234567890)."
    return True, normalized, ""


def compute_fabric_item_discount(nama: str, line_total: int, controls: dict) -> tuple[int, str]:
    discounts = controls.get("fabric_discounts") or {}
    cfg = discounts.get(nama)
    if not isinstance(cfg, dict) or not cfg.get("active") or line_total <= 0:
        return 0, ""
    dtype = clean_cell(cfg.get("type")).lower()
    val = int(parse_number(cfg.get("value"), 0))
    if val <= 0:
        return 0, ""
    if dtype == "percent":
        disc = int(round(line_total * (min(val, 100) / 100.0)))
        label = f"Diskon Kain {min(val, 100)}%"
    else:
        disc = min(val, line_total)
        label = f"Potongan Kain {format_rupiah(disc)}"
    return max(0, disc), label


def compute_promo_discount(subtotal: int, code: str) -> tuple[int, str]:
    norm = clean_cell(code).upper()
    if not norm or subtotal <= 0:
        return 0, ""
    promo = PROMO_CODES.get(norm)
    if not promo:
        return 0, ""
    if promo["type"] == "percent":
        disc = int(round(subtotal * (promo["value"] / 100.0)))
    else:
        disc = int(promo["value"])
    disc = max(0, min(disc, subtotal))
    return disc, f"{norm} ({promo['label']})"


def build_wa_url(order_data: dict) -> str:
    wa_target = get_admin_wa_number()
    if not wa_target:
        return ""
    lines = [
        "Halo Kainé, saya mau konfirmasi pesanan:",
        f"Order ID: {order_data['order_id']}",
        f"Nama: {order_data['buyer_name']}",
        f"No. WA: {order_data['buyer_phone']}",
        f"Metode: {order_data['method']}",
    ]
    if order_data.get("fabric_discount_total", 0) > 0:
        lines.append(f"Diskon Kain: -{format_rupiah(order_data['fabric_discount_total'])}")
    if order_data.get("promo_label"):
        lines.append(f"Promo: {order_data['promo_label']} (-{format_rupiah(order_data.get('promo_discount_amount', 0))})")
    lines.append(f"Total Bayar: {format_rupiah(order_data['grand_total'])}")
    return f"https://wa.me/{wa_target}?text={quote(chr(10).join(lines))}"


def find_qris_image_path() -> str:
    for p in QRIS_IMAGE_CANDIDATES:
        if os.path.exists(p):
            return p
    return ""


def load_static_qris_payload() -> str:
    env_payload = clean_cell(os.environ.get("KAINE_QRIS_PAYLOAD"))
    if env_payload:
        return env_payload
    for p in QRIS_PAYLOAD_CANDIDATES:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    txt = clean_cell(f.read())
                if txt:
                    return txt
            except Exception:
                pass
    return ""


@st.cache_data
def make_qr_png_bytes(payload: str) -> bytes | None:
    if not HAS_QRCODE or not payload:
        return None
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=7,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#241812", back_color="#FAF7F2").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_qris_widget(qris_img_path: str, static_payload: str, fallback_text: str, order_id: str, nominal_str: str):
    if qris_img_path:
        st.image(qris_img_path, caption="QRIS Merchant Kainé", use_container_width=True)
        return
    if static_payload and HAS_QRCODE:
        st.image(make_qr_png_bytes(static_payload), caption="QRIS Statis Kainé", use_container_width=True)
        return
    if HAS_QRCODE:
        st.image(make_qr_png_bytes(fallback_text), caption="QR Tagihan Kainé", use_container_width=True)
        return
    qr_text = static_payload or fallback_text
    safe_text = json.dumps(qr_text)
    safe_id = re.sub(r"[^a-zA-Z0-9_]", "_", order_id)
    components.html(
        f"""
        <div style="display:flex;flex-direction:column;align-items:center;background:#FAF7F2;padding:10px;border:1px solid #E5D9CC;border-radius:10px;">
            <div id="qr_{safe_id}"></div>
            <div style="font-family:'DM Sans',sans-serif;font-size:11px;color:#5C4B40;margin-top:6px;">{nominal_str}</div>
        </div>
        <script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"></script>
        <script>
            new QRCode(document.getElementById("qr_{safe_id}"), {{
                text: {safe_text}, width: 156, height: 156,
                colorDark: "#241812", colorLight: "#FAF7F2",
                correctLevel: QRCode.CorrectLevel.M
            }});
        </script>
        """,
        height=205,
    )


def trigger_scroll_to_payment(nonce: str):
    components.html(
        f"""
        <script>
            (function() {{
                const doc = window.parent ? window.parent.document : document;
                let attempts = 0;
                const tryScroll = () => {{
                    attempts += 1;
                    const el = doc.getElementById("kaine-payment-box");
                    if (el) {{ el.scrollIntoView({{ behavior: "smooth", block: "start" }}); return; }}
                    if (attempts < 12) setTimeout(tryScroll, 80);
                }};
                setTimeout(tryScroll, 60);
            }})();
        </script>
        """,
        height=0,
    )


def get_payment_status_path(order_id: str) -> str:
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", order_id)
    os.makedirs(PAYMENT_STATUS_DIR, exist_ok=True)
    return os.path.join(PAYMENT_STATUS_DIR, f"{safe_id}.json")


def write_payment_status(order_id: str, status: str, channel: str = ""):
    path = get_payment_status_path(order_id)
    payload = {
        "order_id": order_id,
        "status": status,
        "channel": channel,
        "updated_at": datetime.now().strftime("%d %b %Y %H:%M:%S"),
    }
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
    except Exception:
        pass


def archive_paid_order(order_data: dict):
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(order_data.get("order_id") or ""))
    if not safe_id:
        return
    os.makedirs(ORDERS_ARCHIVE_DIR, exist_ok=True)
    record = dict(order_data)
    record["status"] = "Tagihan Sudah Dibayar"
    record["paid_at"] = datetime.now().strftime("%d %b %Y %H:%M:%S")
    fulfillment = {
        (clean_cell(b.get("toko")) or "Kainé"): "Menunggu Koordinasi"
        for b in (record.get("blocks") or [])
    }
    if record.get("gift_lines") or record.get("gift_items"):
        fulfillment["Packaging Kainé"] = "Menunggu Koordinasi"
    record["fulfillment"] = fulfillment
    try:
        with open(os.path.join(ORDERS_ARCHIVE_DIR, f"{safe_id}.json"), "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def poll_gateway_payment_status(order_id: str) -> dict | None:
    path = get_payment_status_path(order_id)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return None
        raw_status = clean_cell(data.get("status")).lower()
        is_paid = raw_status in ("paid", "settlement", "capture", "success", "lunas", "tagihan sudah dibayar", "transaksi berhasil")
        data["normalized_status"] = "Tagihan Sudah Dibayar" if is_paid else (clean_cell(data.get("status")) or "Menunggu Pembayaran")
        data["is_paid"] = is_paid
        return data
    except Exception:
        return None


def get_session_cache_path() -> str:
    sid = re.sub(r"[^a-zA-Z0-9_-]", "", clean_cell(st.query_params.get("sid")))
    if not sid:
        sid = st.session_state.get("_kaine_sid") or uuid.uuid4().hex[:12]
        st.session_state["_kaine_sid"] = sid
        try:
            st.query_params["sid"] = sid
        except Exception:
            pass
    os.makedirs(CACHE_DIR, exist_ok=True)
    return os.path.join(CACHE_DIR, f"{sid}.json")


def _read_json_file(path: str) -> dict:
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_disk_cart_backup() -> dict:
    data = _read_json_file(get_session_cache_path())
    if isinstance(data.get("cart"), dict) and data["cart"]:
        return data
    fallback = _read_json_file(GUEST_FALLBACK_PATH)
    return fallback if isinstance(fallback.get("cart"), dict) else {}


def save_cart_persistence(sync_guest_fallback: bool = True):
    snapshot = {
        "cart": st.session_state.get("cart", {}),
        "gift_addons": st.session_state.get("gift_addons", {}),
        "store_notes": st.session_state.get("store_notes", {}),
        "promo_code": st.session_state.get("kaine_promo_code", ""),
        "order": st.session_state.get("kaine_one_gateway_order"),
    }
    st.session_state["_cart_backup"] = snapshot
    os.makedirs(CACHE_DIR, exist_ok=True)
    targets = {get_session_cache_path(), GUEST_FALLBACK_PATH} if sync_guest_fallback else {get_session_cache_path()}
    for target in targets:
        try:
            with open(target, "w", encoding="utf-8") as f:
                json.dump(snapshot, f, ensure_ascii=False)
        except Exception:
            pass


def restore_cart_if_lost():
    if st.session_state.pop("_kaine_cart_cleared_after_payment", False):
        return
    cart_val = st.session_state.get("cart")
    if isinstance(cart_val, dict) and len(cart_val) > 0:
        return
    backup = st.session_state.get("_cart_backup")
    if not isinstance(backup, dict) or not backup.get("cart"):
        backup = load_disk_cart_backup()
    if isinstance(backup, dict) and isinstance(backup.get("cart"), dict) and backup["cart"]:
        st.session_state["cart"] = backup["cart"]
        if isinstance(backup.get("gift_addons"), dict):
            st.session_state["gift_addons"] = backup["gift_addons"]
        if isinstance(backup.get("store_notes"), dict):
            st.session_state["store_notes"] = backup["store_notes"]
        if isinstance(backup.get("promo_code"), str):
            st.session_state["kaine_promo_code"] = backup["promo_code"]
        if isinstance(backup.get("order"), dict):
            st.session_state["kaine_one_gateway_order"] = backup["order"]


@st.cache_data
def load_cropped_thumb(path: str, size=(120, 120)):
    if not path or not os.path.exists(path):
        return None
    img = Image.open(path).convert("RGB")
    img = ImageOps.exif_transpose(img)
    return ImageOps.fit(img, size, centering=(0.5, 0.5))


def get_packaging_options(df: pd.DataFrame) -> list[dict]:
    options = []
    if df is not None and not df.empty:
        cat_col = next((c for c in df.columns if "kategori" in c.lower()), None)
        name_col = next((c for c in df.columns if "nama" in c.lower()), None)
        price_col = next((c for c in df.columns if "harga" in c.lower()), None)
        sku_col = next((c for c in df.columns if "kode" in c.lower() or "sku" in c.lower()), None)
        if cat_col and name_col:
            for i, row in df.iterrows():
                kat = clean_cell(row.get(cat_col)).lower()
                nama = clean_cell(row.get(name_col))
                if "packaging" not in kat or any(k in nama.lower() for k in ["thank you", "care card", "care guide", "dalam proses"]):
                    continue
                harga = int(parse_number(row.get(price_col), 0)) if price_col else 0
                sku = clean_cell(row.get(sku_col)) if sku_col else f"PKG_{i}"
                options.append({"sku": sku, "nama": nama, "penyedia": "Kainé", "harga": harga})
    if not options:
        options = [
            {"sku": "PKG_FUROSHIKI", "nama": "Kain Bungkus Furoshiki (Natural Dye)", "penyedia": "Kainé", "harga": 30000},
            {"sku": "PKG_CARD", "nama": "Custom Greeting Card (Add-on)", "penyedia": "Kainé", "harga": 5000},
        ]
    return options


def generate_va_number(bank: str, order_id: str) -> str:
    prefix_map = {"BCA": "88012", "Mandiri": "88088", "BNI": "88099", "BRI": "88077"}
    prefix = prefix_map.get(bank, "88000")
    tail = re.sub(r"\D", "", order_id)[-8:].zfill(8)
    return f"{prefix}{tail}"


restore_cart_if_lost()
cart = st.session_state.setdefault("cart", {})
gift_addons = st.session_state.setdefault("gift_addons", {})
store_notes = st.session_state.setdefault("store_notes", {})
controls = load_kaine_controls()
hoard_map = controls.get("hoard_stock") or {}

if cart:
    save_cart_persistence(sync_guest_fallback=True)

df_catalog = load_catalog()
packaging_options = get_packaging_options(df_catalog)
pkg_map = {opt["nama"]: opt for opt in packaging_options}

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.05rem !important; padding-bottom: 3rem !important; max-width: 1240px !important; overflow: visible !important; }
    .page-title { font-family: 'Great Vibes', cursive; font-size: 2.5rem; color: #241812; margin: 0 0 0.35rem 0; line-height: 1.2; }
    .store-header { font-family: 'DM Sans', sans-serif; font-weight: 700; font-size: 1.05rem; color: #241812; margin-bottom: 0.25rem; }
    .item-title { font-family: 'DM Sans', sans-serif; font-weight: 700; font-size: 0.96rem; color: #241812; }
    .item-meta { font-family: 'DM Sans', sans-serif; font-size: 0.82rem; color: #7A6457; }
    .gift-note { background: #F5EFE6; border-left: 3px solid #3D2E25; border-radius: 8px; padding: 0.85rem 1rem; color: #3D2E25; font-family: 'DM Sans', sans-serif; font-size: 0.88rem; line-height: 1.55; margin-bottom: 0.9rem; }
    .pay-meta { font-family: 'DM Sans', sans-serif; font-size: 0.92rem; color: #241812; margin-bottom: 0.65rem; }
    .paid-banner { background: #EAF3EC; border: 1px solid #9DC1A8; color: #1F4E2E; border-radius: 10px; padding: 0.85rem 1rem; font-family: 'DM Sans', sans-serif; font-size: 0.92rem; margin-bottom: 0.75rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

render_kaine_header(active_page="keranjang", show_portal_button=True, show_subnav=True)
st.markdown('<div class="page-title">Keranjang Belanja</div>', unsafe_allow_html=True)

last_paid_notice = st.session_state.pop("_kaine_last_paid_notice", None)
if isinstance(last_paid_notice, dict):
    st.markdown(
        f'<div class="paid-banner"><strong>Transaksi Berhasil — Tagihan Sudah Dibayar</strong><br>'
        f'Order ID: <code>{last_paid_notice.get("order_id", "-")}</code> · '
        f'Total: <strong>{format_rupiah(last_paid_notice.get("grand_total", 0))}</strong>.</div>',
        unsafe_allow_html=True,
    )

if not cart:
    st.info("Keranjang belum ada isinya. Silakan berbelanja atau cek katalog Kainé terlebih dahulu.")
    if st.button("Cek Katalog", type="primary"):
        st.session_state.pop("selected_sku", None)
        st.switch_page("pages/2_Katalog.py")
    st.stop()

grouped_stores = {}
for key, item in cart.items():
    if not isinstance(item, dict):
        continue
    kat_item = clean_cell(item.get("kategori")).lower()
    toko = "Kainé" if "packaging" in kat_item else (clean_cell(item.get("toko")) or "Belum terdata")
    grouped_stores.setdefault(toko, []).append((key, item))

keys_to_delete = []
selected_stores_for_gift = []
grand_total_products = 0
fabric_discount_total = 0
hoard_warnings = []
selected_order_blocks = []
state_mutated = False

for toko, entries in grouped_stores.items():
    all_selected = all(bool(it.get("selected", True)) for _, it in entries)
    with st.container(border=True):
        h_chk, h_title, h_wa = st.columns([0.5, 4.5, 2.0])
        with h_chk:
            toggle_store = st.checkbox(f"Pilih {toko}", value=all_selected, key=f"chk_store_{toko}", label_visibility="collapsed")
            if toggle_store != all_selected:
                for _, it in entries:
                    it["selected"] = toggle_store
                save_cart_persistence()
                st.rerun()
        with h_title:
            st.markdown(f'<div class="store-header">🏪 {toko}</div>', unsafe_allow_html=True)
        with h_wa:
            st.caption("Settlement via One Gateway Kainé")

        store_subtotal = 0
        checked_lines = []
        checked_items = []

        for key, item in entries:
            qty = int(item.get("qty", 1))
            harga = int(item.get("harga", 0))
            ukuran = clean_cell(item.get("ukuran")) or "All Size"
            nama = clean_cell(item.get("nama")) or key
            kat = clean_cell(item.get("kategori")) or "Kainé"
            is_sel = bool(item.get("selected", True))
            line_total = qty * harga

            hoard_buffer = int(parse_number(hoard_map.get(nama), 0))
            item_disc, item_disc_label = compute_fabric_item_discount(nama, line_total, controls)
            net_line_total = max(0, line_total - item_disc)

            if is_sel:
                store_subtotal += net_line_total
                fabric_discount_total += item_disc
                if hoard_buffer > 0 and qty > hoard_buffer:
                    hoard_warnings.append(f"{nama}: qty {qty} melebihi batas stok nimbun internal ({hoard_buffer}).")
                checked_lines.append(f"- {nama} ({ukuran}) x{qty} = {format_rupiah(net_line_total)}")
                checked_items.append({
                    "sku": str(key), "nama": nama, "kategori": kat, "ukuran": ukuran,
                    "qty": qty, "harga": harga, "diskon_kain": item_disc, "subtotal": net_line_total,
                })

            c_chk, c_img, c_info, c_qty, c_sub, c_del = st.columns([0.5, 1.0, 3.3, 1.3, 1.3, 0.7])
            with c_chk:
                new_sel = st.checkbox("Pilih item", value=is_sel, key=f"chk_item_{key}", label_visibility="collapsed")
                if new_sel != is_sel:
                    item["selected"] = new_sel
                    save_cart_persistence()
                    st.rerun()
            with c_img:
                thumb = load_cropped_thumb(get_image_path(kat, item.get("foto", "")))
                if thumb:
                    st.image(thumb, use_container_width=True)
            with c_info:
                st.markdown(f'<div class="item-title">{nama}</div>', unsafe_allow_html=True)
                meta_txt = f"{kat} · Ukuran: {ukuran} · {format_rupiah(harga)}"
                if item_disc > 0:
                    meta_txt += f" · *{item_disc_label}*"
                if hoard_buffer > 0:
                    meta_txt += f" · Buffer nimbun: {hoard_buffer}"
                st.markdown(f'<div class="item-meta">{meta_txt}</div>', unsafe_allow_html=True)
            with c_qty:
                new_qty = st.number_input("Qty", min_value=1, max_value=99, value=qty, step=1, key=f"qty_{key}", label_visibility="collapsed")
                if new_qty != qty:
                    item["qty"] = int(new_qty)
                    save_cart_persistence()
                    st.rerun()
            with c_sub:
                st.markdown(f"**{format_rupiah(net_line_total)}**")
            with c_del:
                if st.button("✕", key=f"del_{key}"):
                    keys_to_delete.append(key)

        note_val = st.text_input(f"Catatan untuk {toko} (opsional)", value=store_notes.get(toko, ""), key=f"note_{toko}")
        if store_notes.get(toko, "") != note_val:
            store_notes[toko] = note_val
            state_mutated = True

        if checked_lines:
            if toko != "Kainé":
                selected_stores_for_gift.append(toko)
            grand_total_products += store_subtotal
            selected_order_blocks.append({
                "toko": toko,
                "wa_toko": normalize_wa_number(entries[0][1].get("wa_toko")),
                "subtotal": store_subtotal,
                "lines": checked_lines,
                "items": checked_items,
                "note": note_val.strip(),
            })
        st.markdown(f"Subtotal terpilih ({toko}): **{format_rupiah(store_subtotal)}**")

if hoard_warnings:
    st.warning("Catatan Stok Nimbun Internal:\n- " + "\n- ".join(hoard_warnings))

if keys_to_delete:
    for k in keys_to_delete:
        cart.pop(k, None)
    save_cart_persistence()
    st.rerun()

# Add-on Packaging Kainé
st.markdown("### 🎁 Add-on Packaging Kainé (Kado & Koordinasi Internal)")
total_gift_cost = 0
gift_lines = []
gift_items = []
active_gift_stores = []

with st.container(border=True):
    st.markdown('<div class="gift-note"><strong>Penyedia Packaging: Kainé</strong><br>Estimasi proses/pengiriman dapat bertambah <strong>±1–2 hari kerja</strong>.</div>', unsafe_allow_html=True)
    if not selected_stores_for_gift:
        st.caption("Centang minimal satu item dari toko mitra untuk mengaktifkan add-on kado.")
    else:
        pkg_names = [opt["nama"] for opt in packaging_options]
        for toko in selected_stores_for_gift:
            prev = gift_addons.get(toko, {})
            col_en, col_opt, col_qty = st.columns([1.4, 2.6, 0.9])
            with col_en:
                enabled = st.checkbox(f"Kado untuk {toko}", value=bool(prev.get("enabled", False)), key=f"gift_en_{toko}")
            with col_opt:
                default_idx = pkg_names.index(prev["packaging_name"]) if prev.get("packaging_name") in pkg_names else 0
                chosen_pkg = st.selectbox("Jenis Packaging (Kainé)", pkg_names, index=default_idx, key=f"gift_pkg_{toko}", disabled=not enabled)
            with col_qty:
                pkg_qty = st.number_input("Set", min_value=1, max_value=20, value=int(prev.get("qty", 1)), step=1, key=f"gift_qty_{toko}", disabled=not enabled)
            pkg_price = pkg_map[chosen_pkg]["harga"] if enabled else 0
            pkg_subtotal = pkg_price * int(pkg_qty) if enabled else 0
            to_txt, from_txt, msg_txt = prev.get("to", ""), prev.get("from", ""), prev.get("message", "")
            if enabled:
                c_to, c_from, c_msg = st.columns([1.2, 1.2, 2.5])
                with c_to:
                    to_txt = st.text_input("Untuk (To)", value=to_txt, key=f"gift_to_{toko}")
                with c_from:
                    from_txt = st.text_input("Dari (From)", value=from_txt, key=f"gift_from_{toko}")
                with c_msg:
                    msg_txt = st.text_input("Pesan Kartu Ucapan", value=msg_txt, key=f"gift_msg_{toko}")
                total_gift_cost += pkg_subtotal
                active_gift_stores.append(toko)
                gift_lines.append(f"- {toko}: {chosen_pkg} x{int(pkg_qty)} ({format_rupiah(pkg_subtotal)})")
                gift_items.append({"toko": toko, "penyedia": "Kainé", "packaging_name": chosen_pkg, "qty": int(pkg_qty), "harga": pkg_price, "subtotal": pkg_subtotal, "to": to_txt, "from": from_txt, "message": msg_txt})
            new_cfg = {"enabled": enabled, "penyedia": "Kainé", "packaging_name": chosen_pkg, "qty": int(pkg_qty), "harga": pkg_price, "to": to_txt, "from": from_txt, "message": msg_txt}
            if prev != new_cfg:
                gift_addons[toko] = new_cfg
                state_mutated = True
        st.markdown(f"Subtotal Add-on Packaging: **{format_rupiah(total_gift_cost)}**")

if state_mutated:
    save_cart_persistence()

# Checkout + Diskon Kain + Kode Promo + QRIS/VA + WhatsApp
st.markdown("### 💳 One Gateway Checkout — Kainé")
subtotal_before_promo = grand_total_products + total_gift_cost

with st.container(border=True):
    if not selected_order_blocks:
        st.info("Pilih minimal satu item di keranjang untuk melanjutkan checkout satu jalur.")
    else:
        c_form, c_sum = st.columns([1.35, 1.0], gap="large")
        with c_form:
            buyer_name = st.text_input("Nama Pembeli *", placeholder="Nama lengkap")
            buyer_phone = st.text_input("No. WhatsApp Pembeli *", placeholder="081234567890")
            buyer_addr = st.text_area("Alamat Pengiriman *", placeholder="Jalan, kecamatan, kota/kabupaten, kode pos", height=80)
            promo_input = st.text_input("Kode Diskon Tambahan (opsional)", value=st.session_state.get("kaine_promo_code", ""), placeholder="Contoh: KAINE10 atau HEMAT25K")
            st.session_state["kaine_promo_code"] = promo_input.strip().upper()

            method = st.radio("Metode Pembayaran (via Kainé Gateway) *", ["QRIS (Instan)", "Virtual Account (VA)"], index=None, horizontal=True)
            existing_order = st.session_state.get("kaine_one_gateway_order")
            if isinstance(existing_order, dict) and (not method or existing_order.get("method") != method):
                st.session_state.pop("kaine_one_gateway_order", None)
                existing_order = None
                save_cart_persistence()

            va_bank = None
            if method == "Virtual Account (VA)":
                va_bank = st.selectbox("Pilih Bank VA *", ["BCA", "Mandiri", "BNI", "BRI"], index=None, placeholder="Pilih bank VA")

            promo_discount, promo_label = compute_promo_discount(subtotal_before_promo, st.session_state["kaine_promo_code"])
            grand_total = max(0, subtotal_before_promo - promo_discount)

            if st.button("Buat Tagihan", type="primary", use_container_width=True):
                phone_ok, phone_norm, phone_err = validate_phone_id(buyer_phone)
                if not clean_cell(buyer_name):
                    st.error("Nama pembeli wajib diisi.")
                elif not phone_ok:
                    st.error(phone_err)
                elif not clean_cell(buyer_addr):
                    st.error("Alamat pengiriman wajib diisi.")
                elif not method:
                    st.error("Pilih metode pembayaran terlebih dahulu.")
                elif method == "Virtual Account (VA)" and not va_bank:
                    st.error("Pilih bank Virtual Account terlebih dahulu.")
                else:
                    order_id = f"KNE-{datetime.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
                    va_num = generate_va_number(va_bank, order_id) if va_bank else ""
                    selected_keys = [k for k, it in cart.items() if isinstance(it, dict) and bool(it.get("selected", True))]
                    st.session_state["kaine_one_gateway_order"] = {
                        "order_id": order_id,
                        "created_at": datetime.now().strftime("%d %b %Y %H:%M"),
                        "buyer_name": buyer_name.strip(),
                        "buyer_phone": phone_norm,
                        "buyer_addr": buyer_addr.strip(),
                        "method": method,
                        "va_bank": va_bank or "",
                        "va_number": va_num,
                        "products_total": grand_total_products,
                        "gift_total": total_gift_cost,
                        "fabric_discount_total": fabric_discount_total,
                        "promo_code": st.session_state["kaine_promo_code"],
                        "promo_label": promo_label,
                        "promo_discount_amount": promo_discount,
                        "grand_total": grand_total,
                        "blocks": selected_order_blocks,
                        "gift_lines": gift_lines,
                        "gift_items": gift_items,
                        "active_gift_stores": active_gift_stores,
                        "selected_keys": selected_keys,
                        "status": "Menunggu Pembayaran",
                    }
                    st.session_state["_scroll_to_payment_nonce"] = uuid.uuid4().hex[:8]
                    write_payment_status(order_id, "Menunggu Pembayaran", channel=method)
                    save_cart_persistence()
                    st.rerun()

        with c_sum:
            promo_discount, promo_label = compute_promo_discount(subtotal_before_promo, st.session_state.get("kaine_promo_code", ""))
            grand_total = max(0, subtotal_before_promo - promo_discount)
            st.markdown("**Ringkasan Tagihan**")
            st.write(f"• Produk Mitra ({len(selected_order_blocks)} toko): **{format_rupiah(grand_total_products)}**")
            st.write(f"• Add-on Packaging (Kainé): **{format_rupiah(total_gift_cost)}**")
            if fabric_discount_total > 0:
                st.write(f"• Diskon Kain (Portal Kainé): **-{format_rupiah(fabric_discount_total)}**")
            if promo_discount > 0:
                st.write(f"• Kode Promo ({promo_label}): **-{format_rupiah(promo_discount)}**")
            st.markdown(f"### Total Bayar: {format_rupiah(grand_total)}")

        order_obj = st.session_state.get("kaine_one_gateway_order")
        if method and isinstance(order_obj, dict) and order_obj.get("method") == method:
            st.markdown('<div id="kaine-payment-box"></div>', unsafe_allow_html=True)
            if st.session_state.pop("_scroll_to_payment_nonce", None):
                trigger_scroll_to_payment(uuid.uuid4().hex[:8])

            polled = poll_gateway_payment_status(order_obj["order_id"])
            is_paid = bool(polled and polled.get("is_paid")) or (order_obj.get("status") in ("Tagihan Sudah Dibayar", "Transaksi Berhasil"))
            qr_fallback_text = f"KAINE|{order_obj['order_id']}|{order_obj['method']}|{order_obj.get('va_number') or 'QRIS'}|{order_obj['grand_total']}"

            with st.container(border=True):
                st.markdown(
                    f'<div class="pay-meta"><strong>Order ID:</strong> <code>{order_obj["order_id"]}</code> · '
                    f'<strong>Status:</strong> {"Tagihan Sudah Dibayar" if is_paid else "Menunggu Pembayaran"}</div>',
                    unsafe_allow_html=True,
                )
                if order_obj["method"].startswith("QRIS"):
                    qr_col, info_col = st.columns([1.0, 2.4], gap="medium")
                    with qr_col:
                        render_qris_widget(find_qris_image_path(), load_static_qris_payload(), qr_fallback_text, order_obj["order_id"], format_rupiah(order_obj["grand_total"]))
                    with info_col:
                        st.write(f"Total tagihan: **{format_rupiah(order_obj['grand_total'])}**")
                        st.caption("Scan QRIS di atas lalu konfirmasi pembayaran atau chat admin.")
                else:
                    st.write(f"Bank VA: **{order_obj['va_bank']}** · No. VA: `{order_obj['va_number']}`")
                    st.write(f"Total tagihan: **{format_rupiah(order_obj['grand_total'])}**")

                wa_url = build_wa_url(order_obj)
                if wa_url:
                    st.link_button("Chat WhatsApp Admin Kainé", wa_url, use_container_width=True)
                else:
                    st.warning("Nomor WhatsApp admin belum diatur di Streamlit Secrets (`WHATSAPP_PHONE`).")

                if not is_paid and st.button("Konfirmasi Pembayaran Diterima", use_container_width=True):
                    write_payment_status(order_obj["order_id"], "Tagihan Sudah Dibayar", channel=order_obj["method"])
                    archive_paid_order(order_obj)
                    for k in order_obj.get("selected_keys", []):
                        cart.pop(k, None)
                    st.session_state.pop("kaine_one_gateway_order", None)
                    st.session_state["_kaine_cart_cleared_after_payment"] = True
                    st.session_state["_kaine_last_paid_notice"] = order_obj
                    save_cart_persistence(sync_guest_fallback=False)
                    st.rerun()
