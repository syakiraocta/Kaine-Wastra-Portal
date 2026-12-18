# Kainé Portal

> **Etalase Digital, Katalog Kurasi, & Portal Mitra Wastra Nusantara**

**Kainé Portal** adalah aplikasi web berbasis Streamlit yang dirancang untuk mendukung operasional *commerce* dan pengelolaan katalog **Kainé** — sebuah inisiatif kurasi wastra Nusantara, tekstil, busana, aksesori, dekorasi rumah, dan kemasan. Portal ini menjembatani pengalaman eksplorasi produk bagi pembeli sekaligus alur kerja administrasi dan pengelolaan mitra/penjual dalam satu ruang kerja yang konsisten.

---

## Tentang Kainé

Kainé lahir dari gagasan untuk menghadirkan wastra dan karya kriya tekstil Indonesia agar lebih mudah diakses, dipahami ceritanya, dan dikelola secara terstruktur di ranah digital. Tidak sekadar menampilkan daftar barang, portal ini disusun untuk menjaga identitas visual yang hangat dan berwibawa — memadukan nuansa merah marun profesional (`.streamlit/config.toml`) dengan tata letak katalog yang rapi.

---

## Fitur & Alur Utama Proyek

- **Beranda (`pages/1_Beranda.py`):** Ringkasan etalase, sorotan kurasi, dan pintu masuk navigasi portal.
- **Katalog (`pages/2_katalog.py`):** Penelusuran produk lintas kategori berdasarkan data katalog (`Kaine_katalog.xlsx`).
- **Detail Produk (`pages/3_Detail_Produk.py`):** Tampilan spesifikasi dan visual kurasi tiap item.
- **Keranjang (`pages/4_keranjang.py`):** Pengelolaan item terpilih sebelum proses pemesanan.
- **Portal Penjual / Mitra (`pages/5_Penjual.py`):** Ruang pengelolaan sisi mitra/admin yang terhubung dengan utilitas dan penyimpanan pesanan (`order_store.py`, `utils.py`).

---

## Cakupan Kategori & Aset Visual

- **Wastra & Tekstil:** `Fabric/`
- **Busana & Gaya:** `Women/`, `Man/`, `Accessories/`
- **Ruang & Presentasi:** `Home Decor/`, `Packaging/`
- **Data & Konfigurasi:** `Kaine_katalog.xlsx`, `requirements.txt`, `.gitignore`, `.streamlit/config.toml`

---

## Struktur Direktori

<pre><code>├── app.py
├── utils.py
├── order_store.py
├── Kaine_katalog.xlsx
├── requirements.txt
├── .gitignore
├── .streamlit/
│   └── config.toml
├── pages/
│   ├── 1_Beranda.py
│   ├── 2_katalog.py
│   ├── 3_Detail_Produk.py
│   ├── 4_keranjang.py
│   └── 5_Penjual.py
├── Accessories/
├── Fabric/
├── Home Decor/
├── Man/
├── Packaging/
└── Women/</code></pre>

---

## Menjalankan Secara Lokal

<pre><code>pip install -r requirements.txt
streamlit run app.py</code></pre>

---

## Deployment & Keamanan Data

- **Deployment:** Dijalankan secara permanen melalui **Streamlit Community Cloud** (`share.streamlit.io`) dengan *entry point* `app.py`.
- **Sanitasi Kontak & Kredensial:** Nomor telepon pribadi dan data sensitif dibersihkan dari kode sumber maupun file katalog publik (`Kaine_katalog.xlsx`). Untuk integrasi WhatsApp API di lingkungan produksi, gunakan **Streamlit Secrets** (`App settings → Secrets`).

---

## Tim Peneliti & Pengembang

- **Farrel Izdihar Ahmad** — Fakultas Teknologi Cerdas, Universitas Dian Nuswantoro
- **Syakira Octa Fitria** — Fakultas Teknologi Cerdas, Universitas Dian Nuswantoro
- **Azyumarda Azra** — Fakultas Teknologi Cerdas, Universitas Dian Nuswantoro
