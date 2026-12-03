# 🎓 AI Agent Automasi Flyer Kenaikan Jilid Utsmani

Aplikasi web berbasis **Python**, **Streamlit**, dan **Gemini AI** untuk mengotomatisasi pembuatan flyer kelulusan Ujian Kenaikan Jilid Metode Utsmani secara satuan maupun massal (*batch*).

Cukup unggah foto siswa, masukkan nama, kelas, dan jilid (atau *copy-paste* langsung daftar lulusan dari grup WhatsApp), lalu unduh seluruh flyer siap sebar dalam satu file `.ZIP`.

---

## ✨ Fitur Utama

- **AI Agent Parser & Auto-Matching (Gemini API):** Membaca daftar nama lulusan format bebas (misalnya salinan pesan WhatsApp guru), mengekstrak `Nama`, `Kelas`, dan `Jilid`, lalu mencocokkannya otomatis dengan file foto yang diunggah.
- **Smart Face-Cropper (OpenCV + Pillow):** Mendeteksi posisi wajah siswa secara otomatis, memperbaiki rotasi EXIF kamera HP, dan memotongnya ke dalam bingkai lingkaran tajam (*anti-aliased*).
- **Mode Massal (Batch) & Ekspor ZIP:** Memproses puluhan foto sekaligus dalam satu klik dan membungkus seluruh hasil ke dalam satu file `.ZIP`.
- **Auto-Fit Typography:** Menyesuaikan ukuran huruf secara otomatis agar nama siswa yang panjang tidak keluar dari kotak teks template.
- **Kalibrasi Presisi Real-Time:** Dilengkapi slider di sidebar untuk menyesuaikan posisi foto dan teks tanpa mengubah kode.

---

## 📁 Struktur Repository

```text
utsmani-flyer-agent/
├── assets/
│   ├── template.png          # Gambar template flyer kosong
│   └── fonts/
│       ├── Poppins-Bold.ttf
│       └── Poppins-Medium.ttf
├── agent.py                  # AI Agent ekstraksi teks WA & pencocokan foto
├── flyer_generator.py        # Deteksi wajah, masking lingkaran, & render teks
├── app.py                    # Antarmuka web Streamlit (Batch & Satuan)
├── requirements.txt          # Daftar dependensi Python
└── README.md
```

---

## 🛠️ Persiapan Aset Sebelum Menjalankan

1. Simpan gambar template kosong flyer Anda ke `assets/template.png`.
2. Unduh font **Poppins** dari [Google Fonts](https://fonts.google.com/specimen/Poppins), lalu letakkan file berikut di folder `assets/fonts/`:
   - `Poppins-Bold.ttf`
   - `Poppins-Medium.ttf`
3. *(Opsional, khusus fitur baca teks WA otomatis)* Buat API Key gratis di [Google AI Studio](https://aistudio.google.com/).

---

## 💻 Menjalankan Secara Lokal

1. **Clone repository ini:**
   ```bash
   git clone [https://github.com/FLYER_UKL_UTSMANI/utsmani-flyer-agent.git](https://github.com/FLYER_UKL_UTSMANI/utsmani-flyer-agent.git)
   cd utsmani-flyer-agent
   ```

2. **Buat virtual environment & install dependensi:**
   ```bash
   python -m venv venv
   source venv/bin/activate        # macOS/Linux
   # venv\Scripts\activate         # Windows

   pip install -r requirements.txt
   ```

3. **Setel API Key (opsional):**
   ```bash
   export GEMINI_API_KEY="MASUKKAN_API_KEY_ANDA"   # macOS/Linux
   # set GEMINI_API_KEY=MASUKKAN_API_KEY_ANDA      # Windows CMD
   ```

4. **Jalankan aplikasi:**
   ```bash
   streamlit run app.py
   ```
   Buka browser di `http://localhost:8501`.

---

## ☁️ Deploy Gratis ke Streamlit Community Cloud

1. Push seluruh kode, file `assets/template.png`, dan file font ke repository GitHub Anda.
2. Buka [share.streamlit.io](https://share.streamlit.io/) lalu login menggunakan akun GitHub.
3. Klik **Create app** → pilih repository `utsmani-flyer-agent` → pilih branch `main` dan main file `app.py`.
4. Buka **Advanced settings → Secrets** dan tambahkan:
   ```toml
   GEMINI_API_KEY = "MASUKKAN_API_KEY_ANDA"
   ```
5. Klik **Deploy**.

---

## 🚀 Cara Penggunaan

### Mode Massal / Batch (Banyak Foto Sekaligus)
1. Unggah seluruh foto siswa pada tab **Mode Massal / Batch**.
2. Pilih salah satu metode pengisian data:
   - **Dengan AI Agent:** *Copy-paste* daftar nama dari WhatsApp ke kolom teks, lalu klik **Ekstrak & Cocokkan Otomatis dengan AI Agent**.
   - **Tanpa AI (Nama File):** Beri nama file foto dengan format `Nama_Kelas_Jilid.jpg` (contoh: `Arkhanza Malik Athala_1 Makkah_3.jpg`), lalu klik **Buat Tabel Manual dari Nama File Foto**.
3. Periksa atau sunting data di tabel pratinjau jika diperlukan.
4. Klik **Generate Semua Flyer & Siapkan ZIP**, lalu unduh seluruh hasil melalui tombol **Download Semua Flyer (.ZIP)**.

### Mode Satuan
1. Buka tab **Mode Satuan**.
2. Unggah 1 foto, isi Nama, Kelas, dan Jilid.
3. Klik **Buat Flyer** dan unduh file `.PNG` yang dihasilkan.

---

## 📄 Lisensi

Proyek ini bersifat terbuka untuk digunakan dan dikembangkan kembali sesuai kebutuhan lembaga pendidikan.
