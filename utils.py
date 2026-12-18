import os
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
WA_NUMBER = "000000000000"  # Nomor WhatsApp admin/toko Kainé

# Mapping nama kategori di Excel ke nama folder foto lokal
CATEGORY_FOLDER_MAP = {
    "Aksesori Fashion": "Accessories",
    "Kain & Fabric": "Fabric",
    "Home Decor": "Home Decor",
    "Pria (Men)": "Man",
    "Packaging": "Packaging",
    "Wanita (Women)": "Women",
}


# ==========================================
# STYLING GLOBAL (CSS)
# ==========================================
def inject_global_css():
    """Menyuntikkan CSS global bernuansa Warm Ivory & serif editorial Kainé."""
    st.markdown("""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;0,700;1,400&family=Great+Vibes&family=DM+Sans:wght@400;500;600&display=swap');

        html, body, [class*="css"] {
            font-family: 'DM Sans', sans-serif;
            color: #2B2623;
            background-color: #FAF7F2;
        }
        .stApp {
            background-color: #FAF7F2;
            padding-top: 0.5rem !important;
            overflow-x: hidden !important;
        }
        h1, h2, h3, .kaine-serif {
            font-family: 'Cormorant Garamond', serif !important;
            color: #4A3B32;
        }
        /* Sembunyikan elemen bawaan Streamlit & sidebar multipage */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header, header[data-testid="stHeader"] {
            visibility: hidden;
            height: 0px !important;
            min-height: 0px !important;
        }
        header [data-testid="stToolbar"] {visibility: hidden;}
        [data-testid="stSidebarNav"] {display: none !important;}

        /* Header 2-Bar Kainé */
        .kaine-header-wrap {
            width: 100%;
            padding: 0.35rem 0 0.25rem 0;
            overflow: visible !important;
        }
        .kaine-brand-full {
            font-family: 'Great Vibes', cursive !important;
            font-size: 3.1rem !important;
            color: #241812 !important;
            line-height: 1.35 !important;
            text-align: center !important;
            padding: 0.2rem 1.2rem !important;
            margin: 0 auto !important;
            white-space: nowrap !important;
            overflow: visible !important;
        }

        /* Tombol default (aksi konten seperti + Keranjang, Detail, dll.) */
        .stButton > button {
            background-color: #4A3B32;
            color: #FAF7F2;
            border: 1px solid #4A3B32;
            border-radius: 6px;
            padding: 0.55rem 1.4rem;
            font-family: 'DM Sans', sans-serif;
            font-weight: 500;
            transition: none !important;
        }
        .stButton > button:not(:disabled):hover {
            background-color: #241812;
            border-color: #241812;
            color: #FAF7F2;
        }

        /* Navigasi halaman: TIDAK AKTIF = warna krem/taupe utuh (tanpa animasi cokelat tua) */
        button[data-kaine-nav="idle"],
        button[data-kaine-nav="idle"]:hover,
        button[data-kaine-nav="idle"]:focus,
        button[data-kaine-nav="idle"]:focus-visible,
        button[data-kaine-nav="idle"]:active {
            background-color: #C9B59E !important;
            color: #241812 !important;
            border: 1px solid #A89178 !important;
            font-weight: 600 !important;
            opacity: 1 !important;
            box-shadow: 0 1px 2px rgba(36, 24, 18, 0.08) !important;
            transition: none !important;
            outline: none !important;
        }
        button[data-kaine-nav="idle"]:hover {
            background-color: #B79F84 !important;
            color: #1B120D !important;
            border-color: #947C62 !important;
        }

        /* Navigasi halaman: HANYA halaman aktif yang cokelat tua pekat */
        button[data-kaine-nav="active"],
        button[data-kaine-nav="active"]:hover,
        button[data-kaine-nav="active"]:focus,
        button[data-kaine-nav="active"]:focus-visible,
        button[data-kaine-nav="active"]:active {
            background-color: #241812 !important;
            color: #FAF7F2 !important;
            border: 1px solid #241812 !important;
            font-weight: 600 !important;
            opacity: 1 !important;
            box-shadow: 0 2px 6px rgba(36, 24, 18, 0.24) !important;
            cursor: default !important;
            transition: none !important;
            outline: none !important;
        }

        /* Tombol Portal: agak gelap dari background, lebih muda dari nav idle, tanpa animasi cokelat tua */
        button[data-kaine-portal="true"],
        button[data-kaine-portal="true"]:focus,
        button[data-kaine-portal="true"]:focus-visible,
        button[data-kaine-portal="true"]:active {
            background-color: #DFD2C2 !important;
            color: #4A3B32 !important;
            border: 1px solid #C4B099 !important;
            font-size: 0.78rem !important;
            font-weight: 600 !important;
            padding: 0.24rem 0.72rem !important;
            min-height: 32px !important;
            box-shadow: 0 1px 2px rgba(36, 24, 18, 0.05) !important;
            transition: none !important;
            outline: none !important;
        }
        button[data-kaine-portal="true"]:hover {
            background-color: #D2C2AE !important;
            color: #241812 !important;
            border-color: #B09A80 !important;
        }
        </style>
    """, unsafe_allow_html=True)


def _sync_nav_attributes_js(active_page: str):
    """Sinkronkan atribut nav & Portal di DOM parent secara instan tanpa sisa efek klik."""
    active_map = {
        "beranda": "beranda",
        "katalog": "katalog",
        "keranjang": "keranjang",
    }
    target = active_map.get(active_page, "")
    components.html(
        f"""
        <script>
        (function() {{
            const win = window.parent || window;
            const doc = win.document;
            let currentTarget = "{target}";

            const classifyButton = (btn) => {{
                const txt = (btn.innerText || btn.textContent || '').trim().toLowerCase();
                if (txt === 'portal') return {{ role: 'portal', key: '' }};
                if (txt === 'beranda') return {{ role: 'nav', key: 'beranda' }};
                if (txt === 'katalog') return {{ role: 'nav', key: 'katalog' }};
                if (txt.startsWith('keranjang')) return {{ role: 'nav', key: 'keranjang' }};
                return null;
            }};

            const applyAttrs = () => {{
                doc.querySelectorAll('button').forEach((btn) => {{
                    const info = classifyButton(btn);
                    if (!info) return;
                    if (info.role === 'portal') {{
                        btn.setAttribute('data-kaine-portal', 'true');
                        btn.removeAttribute('data-kaine-nav');
                        return;
                    }}
                    btn.removeAttribute('data-kaine-portal');
                    btn.setAttribute('data-kaine-nav', info.key === currentTarget ? 'active' : 'idle');
                }});
            }};

            if (!win.__kaineNavBound) {{
                win.__kaineNavBound = true;
                const onPress = (ev) => {{
                    const btn = ev.target && ev.target.closest ? ev.target.closest('button') : null;
                    if (!btn) return;
                    const info = classifyButton(btn);
                    if (!info || info.role !== 'nav') return;
                    win.__kaineNavTarget = info.key;
                    doc.querySelectorAll('button').forEach((b) => {{
                        const bInfo = classifyButton(b);
                        if (bInfo && bInfo.role === 'nav') {{
                            b.setAttribute('data-kaine-nav', bInfo.key === info.key ? 'active' : 'idle');
                        }}
                    }});
                }};
                doc.addEventListener('pointerdown', onPress, true);
                doc.addEventListener('click', onPress, true);
            }}

            win.__kaineNavTarget = currentTarget;
            applyAttrs();
            if (win.requestAnimationFrame) {{
                win.requestAnimationFrame(applyAttrs);
            }}

            const root = doc.body || doc.documentElement;
            if (root && win.MutationObserver) {{
                if (win.__kaineNavObs) win.__kaineNavObs.disconnect();
                const obs = new MutationObserver(() => {{
                    currentTarget = win.__kaineNavTarget || "{target}";
                    applyAttrs();
                }});
                win.__kaineNavObs = obs;
                obs.observe(root, {{ childList: true, subtree: true }});
                setTimeout(() => obs.disconnect(), 800);
            }}
        }})();
        </script>
        """,
        height=0,
    )


def get_cart_total_items() -> int:
    cart = st.session_state.get("cart", {})
    if not isinstance(cart, dict):
        return 0
    total = 0
    for v in cart.values():
        if isinstance(v, dict):
            total += int(v.get("qty", 1) or 0)
        else:
            try:
                total += int(v)
            except (TypeError, ValueError):
                pass
    return total


def render_page_nav(active_page: str = "beranda", key_prefix: str = "nav"):
    """Render 3 tombol navigasi (Beranda, Katalog, Keranjang) dengan highlight hanya di halaman aktif."""
    total_items = get_cart_total_items()
    n1, n2, n3 = st.columns([1, 1, 1], gap="small")

    with n1:
        is_active = active_page == "beranda"
        if st.button("Beranda", key=f"{key_prefix}_home_{active_page}", use_container_width=True, disabled=is_active):
            st.switch_page("pages/1_Beranda.py")
    with n2:
        is_active = active_page == "katalog"
        if st.button("Katalog", key=f"{key_prefix}_cat_{active_page}", use_container_width=True, disabled=is_active):
            st.session_state.pop("selected_sku", None)
            st.switch_page("pages/2_Katalog.py")
    with n3:
        is_active = active_page == "keranjang"
        lbl = f"Keranjang ({total_items})" if total_items > 0 else "Keranjang"
        if st.button(lbl, key=f"{key_prefix}_cart_{active_page}", use_container_width=True, disabled=is_active):
            st.switch_page("pages/4_Keranjang.py")

    _sync_nav_attributes_js(active_page)


def render_kaine_header(active_page: str = "beranda", show_portal_button: bool = True, show_subnav: bool = False):
    """Baris atas: Kainé full-width (anti-clip) + Portal low-profile. Subnav opsional."""
    st.markdown('<div class="kaine-header-wrap">', unsafe_allow_html=True)
    _, h_brand, h_right = st.columns([1.0, 6.8, 1.2], vertical_alignment="center")
    with h_brand:
        st.markdown('<div class="kaine-brand-full">Kainé</div>', unsafe_allow_html=True)
    with h_right:
        if show_portal_button:
            if st.button("Portal", key=f"kaine_portal_{active_page}", use_container_width=True):
                st.session_state["portal_entry_mode"] = "apply"
                st.switch_page("pages/5_Penjual.py")
    st.markdown("</div>", unsafe_allow_html=True)

    if show_subnav:
        render_page_nav(active_page=active_page, key_prefix="subnav")
    else:
        _sync_nav_attributes_js(active_page)

    st.markdown("<hr style='margin: 0.35rem 0 0.85rem 0; border-color: #E5D9CC;'>", unsafe_allow_html=True)


# ==========================================
# LOAD DATA KATALOG
# ==========================================
@st.cache_data
def load_catalog() -> pd.DataFrame:
    """Membaca katalog Excel dan menyimpannya di cache agar cepat."""
    if not os.path.exists(EXCEL_FILE):
        st.error(f"File `{EXCEL_FILE}` tidak ditemukan. Pastikan nama file sudah tanpa spasi.")
        return pd.DataFrame()
    df = pd.read_excel(EXCEL_FILE, sheet_name=SHEET_NAME)
    df["Harga (Rp)"] = pd.to_numeric(df["Harga (Rp)"], errors="coerce").fillna(0).astype(int)
    df["Foto Detail"] = df["Foto Detail"].fillna("")
    return df


# ==========================================
# PENGOLAHAN GAMBAR (AUTO-PAD 4:5)
# ==========================================
def get_image_path(kategori: str, filename: str) -> str:
    """Mencari path file foto sesuai mapping kategori ke folder lokal."""
    if not filename or pd.isna(filename):
        return ""
    filename = str(filename).strip()
    folder = CATEGORY_FOLDER_MAP.get(str(kategori).strip(), "")
    if folder:
        path = os.path.join(folder, filename)
        if os.path.exists(path):
            return path
    for f in CATEGORY_FOLDER_MAP.values():
        candidate = os.path.join(f, filename)
        if os.path.exists(candidate):
            return candidate
    return ""


@st.cache_data
def load_uniform_image(path: str, bg_color: str = "#FAF7F2", size: tuple = (800, 1000)):
    """Menyamakan rasio foto jadi 4:5 tanpa memotong subjek, dengan latar Warm Ivory."""
    if not path or not os.path.exists(path):
        return None
    img = Image.open(path).convert("RGB")
    img = ImageOps.exif_transpose(img)
    return ImageOps.pad(img, size, color=bg_color, centering=(0.5, 0.5))


# ==========================================
# FORMAT & SESSION STATE (KERANJANG)
# ==========================================
def format_rupiah(value: int) -> str:
    """Format angka ke Rupiah (contoh: Rp 145.000)."""
    return f"Rp {int(value):,}".replace(",", ".")


def init_session_state():
    """Inisialisasi state keranjang dan produk terpilih."""
    if "cart" not in st.session_state:
        st.session_state.cart = {}
    if "selected_sku" not in st.session_state:
        st.session_state.selected_sku = None
    if "selected_packaging" not in st.session_state:
        st.session_state.selected_packaging = []


def add_to_cart(sku: str, qty: int = 1):
    init_session_state()
    current = st.session_state.cart.get(sku)
    if isinstance(current, dict):
        current["qty"] = int(current.get("qty", 0)) + int(qty)
    else:
        st.session_state.cart[sku] = int(current or 0) + int(qty)


def build_whatsapp_link(items_summary: str, total_harga: int) -> str:
    """Membuat link checkout WhatsApp otomatis."""
    pesan = (
        f"Halo *Kainé*, saya ingin memesan produk berikut:\n\n"
        f"{items_summary}\n"
        f"*Total Estimasi:* {format_rupiah(total_harga)}\n"
        f"*(Sudah termasuk gratis Thank You & Care Card - PACK_04)*\n\n"
        f"Mohon info ketersediaan stok dan ongkos kirim. Terima kasih!"
    )
    return f"https://wa.me/{WA_NUMBER}?text={urllib.parse.quote(pesan)}"