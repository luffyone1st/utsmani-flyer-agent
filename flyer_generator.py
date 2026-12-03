import io
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

# Koordinat proporsional (0.0 - 1.0) sesuai layout template
DEFAULT_CONFIG = {
    "circle_cx": 0.500,      # Pusat X lingkaran foto
    "circle_cy": 0.460,      # Pusat Y lingkaran foto
    "circle_diam": 0.485,    # Diameter lingkaran relatif terhadap lebar template
    "name_y": 0.716,         # Posisi Y teks Nama
    "class_y": 0.752,        # Posisi Y teks Kelas
    "max_text_w": 0.60,      # Lebar maksimal teks di dalam kotak biru
    "jilid_x": 0.585,        # Posisi X angka Jilid (di sebelah kanan teks "JILID")
    "jilid_y": 0.815,        # Posisi Y angka Jilid
    "name_font_ratio": 0.036,
    "class_font_ratio": 0.025,
    "jilid_font_ratio": 0.048,
}

def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if os.path.exists(path):
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def smart_face_crop_circle(photo_bytes: bytes, target_size: int) -> Image.Image:
    """Memperbaiki orientasi EXIF, mendeteksi wajah, lalu crop lingkaran anti-aliased."""
    img = Image.open(io.BytesIO(photo_bytes))
    img = ImageOps.exif_transpose(img).convert("RGB")
    w, h = img.size

    # Konversi ke array OpenCV untuk deteksi wajah
    try:
        cv_img = np.array(img)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_RGB2GRAY)
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        face_cascade = cv2.CascadeClassifier(cascade_path)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
    except Exception:
        faces = ()
        
    crop_size = min(w, h)
    if len(faces) > 0:
        # Ambil wajah terbesar (subjek utama)
        x, y, fw, fh = max(faces, key=lambda b: b[2] * b[3])
        face_cx = x + fw // 2
        face_cy = y + int(fh * 0.55)  # Sedikit turun agar bahu/seragam tetap masuk

        # Perkecil area crop jika foto terlalu lebar/jauh dari wajah
        ideal_crop = int(max(fw, fh) * 2.4)
        crop_size = max(min(ideal_crop, w, h), int(min(w, h) * 0.5))

        left = max(0, min(face_cx - crop_size // 2, w - crop_size))
        top = max(0, min(face_cy - crop_size // 2, h - crop_size))
    else:
        # Fallback: pusatkan horizontal dan sedikit ke atas secara vertikal
        left = (w - crop_size) // 2
        top = max(0, int((h - crop_size) * 0.25))

    cropped = img.crop((left, top, left + crop_size, top + crop_size))
    cropped = cropped.resize((target_size, target_size), Image.Resampling.LANCZOS).convert("RGBA")

    # Masking lingkaran resolusi 4x lalu diperkecil agar tepi mulus (anti-aliased)
    scale = 4
    mask = Image.new("L", (target_size * scale, target_size * scale), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.ellipse((0, 0, target_size * scale - 1, target_size * scale - 1), fill=255)
    mask = mask.resize((target_size, target_size), Image.Resampling.LANCZOS)

    result = Image.new("RGBA", (target_size, target_size), (0, 0, 0, 0))
    result.paste(cropped, (0, 0), mask)
    return result

def get_autofit_font(draw: ImageDraw.ImageDraw, text: str, font_path: str, initial_size: int, max_width: int):
    """Mengecilkan ukuran font otomatis jika teks melebihi lebar kotak biru."""
    size = initial_size
    font = load_font(font_path, size)
    while size > 14:
        bbox = draw.textbbox((0, 0), text, font=font)
        text_w = bbox[2] - bbox[0]
        if text_w <= max_width:
            break
        size -= 2
        font = load_font(font_path, size)
    return font

def generate_flyer(
    template_path: str,
    photo_bytes: bytes,
    nama: str,
    kelas: str,
    jilid: str,
    config: dict = None,
    bold_font_path: str = "assets/fonts/Poppins-Bold.ttf",
    med_font_path: str = "assets/fonts/Poppins-Medium.ttf",
) -> bytes:
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    base = Image.open(template_path).convert("RGBA")
    W, H = base.size

    # 1. Tempel foto lingkaran
    diam = int(W * cfg["circle_diam"])
    circle_photo = smart_face_crop_circle(photo_bytes, diam)
    paste_x = int(W * cfg["circle_cx"] - diam / 2)
    paste_y = int(H * cfg["circle_cy"] - diam / 2)
    base.paste(circle_photo, (paste_x, paste_y), circle_photo)

    # 2. Tulis Nama, Kelas, dan Angka Jilid
    draw = ImageDraw.Draw(base)
    max_w = int(W * cfg["max_text_w"])

    # Nama Siswa
    name_font = get_autofit_font(draw, nama.strip(), bold_font_path, int(W * cfg["name_font_ratio"]), max_w)
    draw.text((W * 0.5, H * cfg["name_y"]), nama.strip(), font=name_font, fill="#FFFFFF", anchor="mm")

    # Kelas Siswa (otomatis tambahkan kata "Kelas " jika belum ada)
    kelas_text = kelas.strip()
    if kelas_text and not kelas_text.lower().startswith("kelas"):
        kelas_text = f"Kelas {kelas_text}"
    class_font = get_autofit_font(draw, kelas_text, med_font_path, int(W * cfg["class_font_ratio"]), max_w)
    draw.text((W * 0.5, H * cfg["class_y"]), kelas_text, font=class_font, fill="#FFFFFF", anchor="mm")

    # Angka / Keterangan Jilid
    jilid_clean = str(jilid).strip().upper().replace("JILID", "").strip()
    jilid_font = load_font(bold_font_path, int(W * cfg["jilid_font_ratio"]))
    draw.text((W * cfg["jilid_x"], H * cfg["jilid_y"]), jilid_clean, font=jilid_font, fill="#FFFFFF", anchor="mm")

    # Ekspor ke PNG bytes
    out = io.BytesIO()
    base.convert("RGB").save(out, format="PNG", quality=95)
    return out.getvalue()
