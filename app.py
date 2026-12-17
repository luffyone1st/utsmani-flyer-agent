import io
import os
import re
import zipfile
import pandas as pd
import streamlit as st
from PIL import Image, ImageOps
from agent import parse_student_list_with_ai
from flyer_generator import DEFAULT_CONFIG, check_missing_fonts, generate_flyer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_PATH = os.path.join(BASE_DIR, "assets", "template.png")

st.set_page_config(page_title="AI Agent Flyer Utsmani", page_icon="🎓", layout="wide")
st.title("🎓 AI Agent Automasi Flyer Kenaikan Jilid Utsmani")


def safe_slider(
    label: str,
    min_val: float,
    max_val: float,
    default_val: float,
    step: float,
    help_text: str = None,
) -> float:
    """Slider aman yang otomatis menyesuaikan batas min/max agar tidak pernah error StreamlitAPIException."""
    val = float(default_val)
    lo = min(float(min_val), val)
    hi = max(float(max_val), val)
    return st.slider(label, lo, hi, val, float(step), help=help_text)


def get_default_api_key() -> str:
    try:
        return st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        return ""


@st.cache_data(show_spinner=False)
def create_thumbnail(photo_bytes: bytes, size: tuple[int, int] = (240, 240)) -> bytes:
    """Membuat thumbnail kotak rapi untuk preview foto di Mode Massal."""
    img = Image.open(io.BytesIO(photo_bytes))
    img = ImageOps.exif_transpose(img).convert("RGB")
    img = ImageOps.fit(img, size, method=Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()


# Cek kelengkapan font agar tidak jatuh ke font kecil bawaan
missing_fonts = check_missing_fonts()
if missing_fonts:
    st.warning(
        f"⚠️ File font berikut belum ditemukan di folder `assets/fonts/`: **{', '.join(missing_fonts)}**. "
        "Unggah file tersebut ke GitHub agar jenis dan ukuran huruf sesuai desain."
    )

with st.sidebar:
    st.header("⚙️ Pengaturan")
    api_key = st.text_input(
        "Gemini API Key (untuk Mode AI Agent)",
        type="password",
        value=get_default_api_key(),
    )

    with st.expander("📐 Kalibrasi Foto & Teks (Opsional)"):
        cfg = DEFAULT_CONFIG.copy()
        cfg["photo_zoom"] = safe_slider("Zoom Foto", 1.0, 2.5, cfg.get("photo_zoom", 1.0), 0.05)
        cfg["photo_offset_x"] = safe_slider(
            "Geser Horizontal Foto (- Kiri / + Kanan)",
            -0.30,
            0.30,
            cfg.get("photo_offset_x", 0.0),
            0.02,
            help_text="Geser kiri (-) atau kanan (+). Jika foto belum bergeser, naikkan sedikit Zoom Foto agar tersedia ruang geser.",
        )
        cfg["photo_offset_y"] = safe_slider("Geser Vertikal Foto", -0.30, 0.30, cfg.get("photo_offset_y", 0.0), 0.02)
        cfg["name_y"] = safe_slider("Posisi Y Nama", 0.50, 0.90, cfg.get("name_y", 0.680), 0.002)
        cfg["name_font_ratio"] = safe_slider("Ukuran Font Nama", 0.025, 0.120, cfg.get("name_font_ratio", 0.070), 0.002)
        cfg["class_y"] = safe_slider("Posisi Y Kelas", 0.50, 0.95, cfg.get("class_y", 0.772), 0.002)
        cfg["class_font_ratio"] = safe_slider("Ukuran Font Kelas", 0.015, 0.080, cfg.get("class_font_ratio", 0.036), 0.002)
        cfg["jilid_x"] = safe_slider("Posisi X Jilid", 0.150, 0.850, cfg.get("jilid_x", 0.620), 0.005)
        cfg["jilid_y"] = safe_slider("Posisi Y Jilid", 0.500, 0.950, cfg.get("jilid_y", 0.842), 0.002)
        cfg["jilid_font_ratio"] = safe_slider("Ukuran Font Jilid", 0.020, 0.120, cfg.get("jilid_font_ratio", 0.042), 0.002)
        cfg["class_italic_shear"] = safe_slider("Kemiringan Teks (Italic)", 0.00, 0.35, cfg.get("class_italic_shear", 0.14), 0.01)
        st.divider()
        cfg["name_color"] = st.color_picker("Warna Teks Nama", cfg.get("name_color", "#53361C"))
        cfg["class_color"] = st.color_picker("Warna Teks Kelas", cfg.get("class_color", "#491F07"))
        cfg["jilid_color"] = st.color_picker("Warna Angka Jilid", cfg.get("jilid_color", "#53361C"))


def safe_filename(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip())


tab_batch, tab_single = st.tabs(["🚀 Mode Massal / Batch (AI Agent)", "👤 Mode Satuan"])

# ================= TAB 1: MODE MASSAL / BATCH =================
with tab_batch:
    uploaded_photos = st.file_uploader(
        "1. Unggah Beberapa Foto Siswa Sekaligus",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
    )

    if uploaded_photos:
        photo_map = {f.name: f.getvalue() for f in uploaded_photos}
        filenames = list(photo_map.keys())
        st.success(f"{len(filenames)} foto berhasil diunggah.")

        # Preview Thumbnail Galeri Foto
        with st.expander(f"🖼️ Preview Thumbnail Foto ({len(filenames)} file)", expanded=True):
            thumb_cols = st.columns(5)
            for idx, fn in enumerate(filenames):
                with thumb_cols[idx % 5]:
                    st.image(create_thumbnail(photo_map[fn]), caption=fn, width="stretch")

        raw_wa_text = st.text_area(
            "2. Tempel (Paste) Daftar Siswa dari WhatsApp / Catatan (Opsional jika ingin diisi AI)",
            placeholder="Contoh:\n1. Arkhanza Malik Athala - 1 Makkah - Jilid 3\n2. Aisyah Putri Zahra, Kelas 2 Madinah, lulus jilid 4",
            height=130,
        )

        col_ai, col_init = st.columns([1, 1])
        with col_ai:
            if st.button("✨ Ekstrak & Cocokkan Otomatis dengan AI Agent", width="stretch"):
                if not api_key:
                    st.error("Masukkan Gemini API Key di sidebar terlebih dahulu.")
                elif not raw_wa_text.strip():
                    st.warning("Tempel teks daftar siswa terlebih dahulu.")
                else:
                    with st.spinner("AI Agent sedang membaca data & mencocokkan foto..."):
                        parsed = parse_student_list_with_ai(raw_wa_text, filenames, api_key)
                        if parsed:
                            st.session_state["batch_df"] = pd.DataFrame(parsed)
                        else:
                            st.error("AI gagal memproses teks. Coba periksa format input atau API Key.")

        with col_init:
            if st.button("📋 Buat Tabel Manual dari Nama File Foto", width="stretch"):
                rows = []
                for fn in filenames:
                    stem = fn.rsplit(".", 1)[0]
                    parts = [p.strip() for p in stem.split("_")]
                    rows.append({
                        "filename": fn,
                        "nama": parts[0] if len(parts) > 0 else "",
                        "kelas": parts[1] if len(parts) > 1 else "",
                        "jilid": parts[2] if len(parts) > 2 else "",
                    })
                st.session_state["batch_df"] = pd.DataFrame(rows)

        if "batch_df" not in st.session_state:
            st.session_state["batch_df"] = pd.DataFrame(
                [{"filename": fn, "nama": "", "kelas": "", "jilid": ""} for fn in filenames]
            )

        st.subheader("3. Periksa / Edit Data Sebelum Generate")
        edited_df = st.data_editor(
            st.session_state["batch_df"],
            num_rows="dynamic",
            width="stretch",
            column_config={
                "filename": st.column_config.SelectboxColumn("File Foto", options=filenames, required=True),
                "nama": st.column_config.TextColumn("Nama Lengkap", required=True),
                "kelas": st.column_config.TextColumn("Kelas", required=True),
                "jilid": st.column_config.TextColumn("Jilid", required=True),
            },
        )

        if st.button("🎨 Generate Semua Flyer & Siapkan ZIP", type="primary", width="stretch"):
            zip_buffer = io.BytesIO()
            results = []
            progress = st.progress(0.0)
            total = max(len(edited_df), 1)

            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for i, (_, row) in enumerate(edited_df.iterrows()):
                    fn = row["filename"]
                    if fn not in photo_map or not str(row["nama"]).strip():
                        progress.progress((i + 1) / total)
                        continue
                    flyer_bytes = generate_flyer(
                        TEMPLATE_PATH,
                        photo_map[fn],
                        str(row["nama"]),
                        str(row["kelas"]),
                        str(row["jilid"]),
                        config=cfg,
                    )
                    out_name = f"Flyer_{safe_filename(str(row['nama']))}_Jilid_{safe_filename(str(row['jilid']))}.png"
                    zf.writestr(out_name, flyer_bytes)
                    results.append((out_name, flyer_bytes))
                    progress.progress((i + 1) / total)

            if results:
                st.success(f"Selesai! {len(results)} flyer berhasil dibuat.")
                st.download_button(
                    label=f"⬇️ Download Semua Flyer ({len(results)} file .ZIP)",
                    data=zip_buffer.getvalue(),
                    file_name="Flyer_Lulus_Utsmani_Batch.zip",
                    mime="application/zip",
                    type="primary",
                    width="stretch",
                )

                cols = st.columns(3)
                for i, (fname, fbytes) in enumerate(results):
                    with cols[i % 3]:
                        st.image(fbytes, caption=fname, width="stretch")
                        st.download_button("Unduh PNG", fbytes, file_name=fname, mime="image/png", key=f"dl_{i}")

# ================= TAB 2: MODE SATUAN =================
with tab_single:
    c1, c2 = st.columns([1, 1])
    with c1:
        photo_one = st.file_uploader("Upload Foto Siswa", type=["jpg", "jpeg", "png", "webp"], key="single_photo")
        nama_one = st.text_input("Nama Siswa", placeholder="Arkhanza Malik Athala")
        kelas_one = st.text_input("Kelas", placeholder="Kelas 1 Makkah")
        jilid_one = st.text_input("Jilid", placeholder="3")
        gen_one = st.button("🎨 Buat Flyer", type="primary", width="stretch")

    with c2:
        if gen_one and photo_one and nama_one:
            flyer_out = generate_flyer(
                TEMPLATE_PATH, photo_one.getvalue(), nama_one, kelas_one, jilid_one, config=cfg
            )
            st.image(flyer_out, caption="Hasil Flyer", width="stretch")
            st.download_button(
                "⬇️ Download Flyer PNG",
                data=flyer_out,
                file_name=f"Flyer_{safe_filename(nama_one)}_Jilid_{safe_filename(jilid_one)}.png",
                mime="image/png",
                width="stretch",
            )
