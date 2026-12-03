import io
import os
import re
import zipfile
import pandas as pd
import streamlit as st
from agent import parse_student_list_with_ai
from flyer_generator import DEFAULT_CONFIG, check_missing_fonts, generate_flyer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_PATH = os.path.join(BASE_DIR, "assets", "template.png")

st.set_page_config(page_title="AI Agent Flyer Utsmani", page_icon="🎓", layout="wide")
st.title("🎓 AI Agent Automasi Flyer Kenaikan Jilid Utsmani")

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
        value=st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else "",
    )

    with st.expander("📐 Kalibrasi Foto & Teks (Opsional)"):
        cfg = DEFAULT_CONFIG.copy()
        cfg["photo_zoom"] = st.slider("Zoom Foto", 1.0, 2.5, cfg["photo_zoom"], 0.05)
        cfg["photo_offset_y"] = st.slider("Geser Vertikal Foto", -0.25, 0.25, cfg["photo_offset_y"], 0.02)
        cfg["name_y"] = st.slider("Posisi Y Nama", 0.67, 0.75, cfg["name_y"], 0.002)
        cfg["name_font_ratio"] = st.slider("Ukuran Font Nama", 0.045, 0.095, cfg["name_font_ratio"], 0.002)
        cfg["class_y"] = st.slider("Posisi Y Kelas", 0.72, 0.78, cfg["class_y"], 0.002)
        cfg["class_font_ratio"] = st.slider("Ukuran Font Kelas", 0.022, 0.055, cfg["class_font_ratio"], 0.002)
        cfg["jilid_x"] = st.slider("Posisi X Angka Jilid", 0.54, 0.68, cfg["jilid_x"], 0.005)
        cfg["jilid_y"] = st.slider("Posisi Y Angka Jilid", 0.78, 0.86, cfg["jilid_y"], 0.002)
        cfg["jilid_font_ratio"] = st.slider("Ukuran Font Jilid", 0.045, 0.095, cfg["jilid_font_ratio"], 0.002)
        cfg["jilid_font_ratio"] = st.slider("Ukuran Font Jilid", 0.045, 0.095, cfg["jilid_font_ratio"], 0.002)
        st.divider()
        cfg["jilid_font_ratio"] = st.slider("Ukuran Font Jilid", 0.045, 0.095, cfg["jilid_font_ratio"], 0.002)
        st.divider()
        cfg["name_color"] = st.color_picker("Warna Teks Nama", cfg.get("name_color", "#FFDE59"))
        cfg["class_color"] = st.color_picker("Warna Teks Kelas", cfg.get("class_color", "#FFFFFF"))
        cfg["jilid_color"] = st.color_picker("Warna Angka Jilid", cfg.get("jilid_color", "#FFFFFF"))
        
     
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

        raw_wa_text = st.text_area(
            "2. Tempel (Paste) Daftar Siswa dari WhatsApp / Catatan (Opsional jika ingin diisi AI)",
            placeholder="Contoh:\n1. Arkhanza Malik Athala - 1 Makkah - Jilid 3\n2. Aisyah Putri Zahra, Kelas 2 Madinah, lulus jilid 4",
            height=130,
        )

        col_ai, col_init = st.columns([1, 1])
        with col_ai:
            if st.button("✨ Ekstrak & Cocokkan Otomatis dengan AI Agent", use_container_width=True):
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
            if st.button("📋 Buat Tabel Manual dari Nama File Foto", use_container_width=True):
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
            use_container_width=True,
            column_config={
                "filename": st.column_config.SelectboxColumn("File Foto", options=filenames, required=True),
                "nama": st.column_config.TextColumn("Nama Lengkap", required=True),
                "kelas": st.column_config.TextColumn("Kelas", required=True),
                "jilid": st.column_config.TextColumn("Jilid", required=True),
            },
        )

        if st.button("🎨 Generate Semua Flyer & Siapkan ZIP", type="primary", use_container_width=True):
            zip_buffer = io.BytesIO()
            results = []
            progress = st.progress(0)
            total = len(edited_df)

            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for idx, row in edited_df.iterrows():
                    fn = row["filename"]
                    if fn not in photo_map or not str(row["nama"]).strip():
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
                    progress.progress((idx + 1) / max(total, 1))

            if results:
                st.success(f"Selesai! {len(results)} flyer berhasil dibuat.")
                st.download_button(
                    label=f"⬇️ Download Semua Flyer ({len(results)} file .ZIP)",
                    data=zip_buffer.getvalue(),
                    file_name="Flyer_Lulus_Utsmani_Batch.zip",
                    mime="application/zip",
                    type="primary",
                    use_container_width=True,
                )

                cols = st.columns(3)
                for i, (fname, fbytes) in enumerate(results):
                    with cols[i % 3]:
                        st.image(fbytes, caption=fname, use_container_width=True)
                        st.download_button("Unduh PNG", fbytes, file_name=fname, mime="image/png", key=f"dl_{i}")

# ================= TAB 2: MODE SATUAN =================
with tab_single:
    c1, c2 = st.columns([1, 1])
    with c1:
        photo_one = st.file_uploader("Upload Foto Siswa", type=["jpg", "jpeg", "png", "webp"], key="single_photo")
        nama_one = st.text_input("Nama Siswa", placeholder="Arkhanza Malik Athala")
        kelas_one = st.text_input("Kelas", placeholder="Kelas 1 Makkah")
        jilid_one = st.text_input("Jilid", placeholder="3")
        gen_one = st.button("🎨 Buat Flyer", type="primary", use_container_width=True)

    with c2:
        if gen_one and photo_one and nama_one:
            flyer_out = generate_flyer(
                TEMPLATE_PATH, photo_one.getvalue(), nama_one, kelas_one, jilid_one, config=cfg
            )
            st.image(flyer_out, caption="Hasil Flyer", use_container_width=True)
            st.download_button(
                "⬇️ Download Flyer PNG",
                data=flyer_out,
                file_name=f"Flyer_{safe_filename(nama_one)}_Jilid_{safe_filename(jilid_one)}.png",
                mime="image/png",
                use_container_width=True,
            )
