import io
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

FONT_BARLOW = os.path.join(BASE_DIR, "assets", "fonts", "BarlowCondensed-Bold.ttf")
FONT_OLEO = os.path.join(BASE_DIR, "assets", "fonts", "OleoScript-Regular.ttf")

DEFAULT_CONFIG = {
    "photo_zoom": 1.0,
    "photo_offset_x": 0.0,
    "photo_offset_y": 0.0,
    "seed_x": 0.50,
    "seed_y": 0.44,
    "mask_tolerance": 30,
    "name_y": 0.680,
    "class_y": 0.772,
    "max_text_w": 0.62,
    "jilid_x": 0.620,
    "jilid_y": 0.842,
    "name_font_ratio": 0.070,
    "class_font_ratio": 0.036,
    "jilid_font_ratio": 0.042,
    "class_italic_shear": 0.14,
    "name_color": "#53361C",
    "class_color": "#491F07",
    "jilid_color": "#53361C",
}


def check_missing_fonts() -> list[str]:
    """Mengembalikan daftar file font yang belum ada di folder assets/fonts/."""
    missing = []
    for path in (FONT_BARLOW, FONT_OLEO):
        if not os.path.exists(path):
            missing.append(os.path.basename(path))
    return missing


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if os.path.exists(path):
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _is_mask_leaked(mask: np.ndarray, W: int, H: int) -> bool:
    """Mengecek apakah mask hasil deteksi bocor keluar bingkai atau terlalu kecil."""
    ys, xs = np.where(mask > 127)
    if len(xs) == 0:
        return True

    area_ratio = len(xs) / float(W * H)
    if area_ratio > 0.65 or area_ratio < 0.03:
        return True

    touches_top = ys.min() <= 2
    touches_bottom = ys.max() >= H - 3
    touches_left = xs.min() <= 2
    touches_right = xs.max() >= W - 3

    if touches_top and touches_bottom:
        return True
    if (int(touches_top) + int(touches_bottom) + int(touches_left) + int(touches_right)) >= 3:
        return True

    return False


def _build_fallback_mask(W: int, H: int, seed_x_ratio: float, seed_y_ratio: float) -> np.ndarray:
    """Bingkai membulat aman di tengah jika template tidak memiliki garis batas tertutup."""
    bw = int(W * 0.66)
    bh = int(H * 0.44)
    cx = int(W * seed_x_ratio)
    cy = int(H * seed_y_ratio)

    x1 = max(int(W * 0.10), min(cx - bw // 2, W - bw - int(W * 0.10)))
    y1 = max(int(H * 0.18), min(cy - bh // 2, int(H * 0.66) - bh))
    x2 = x1 + bw
    y2 = y1 + bh

    mask_img = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(mask_img)
    radius = int(min(bw, bh) * 0.08)
    draw.rounded_rectangle((x1, y1, x2, y2), radius=radius, fill=255)
    return np.array(mask_img, dtype=np.uint8)


def extract_wavy_mask(
    template_rgba: Image.Image,
    seed_x_ratio: float,
    seed_y_ratio: float,
    tolerance: int = 30,
) -> tuple[np.ndarray, bool]:
    """
    Mendeteksi area foto pada template secara otomatis.
    - Mode 1: Jika bagian tengah template transparan (PNG berlubang), gunakan kanal alpha.
    - Mode 2: Jika bagian tengah solid, gunakan floodFill FIXED_RANGE dengan pengaman anti-bocor.
    - Fallback: Jika tetap bocor (tanpa batas tertutup), gunakan bingkai membulat aman di tengah.
    """
    W, H = template_rgba.size
    sx = max(0, min(W - 1, int(W * seed_x_ratio)))
    sy = max(0, min(H - 1, int(H * seed_y_ratio)))

    arr_rgba = np.array(template_rgba)
    alpha = arr_rgba[:, :, 3]

    # Mode 1: Template PNG sudah memiliki lubang transparan di tengah
    if alpha[sy, sx] < 128:
        raw_mask = (alpha < 128).astype(np.uint8) * 255
        _, labels = cv2.connectedComponents(raw_mask)
        center_label = labels[sy, sx]
        hole_mask = (labels == center_label).astype(np.uint8) * 255
        if not _is_mask_leaked(hole_mask, W, H):
            return hole_mask, True

    # Mode 2: Template solid — pakai FLOODFILL_FIXED_RANGE agar tidak bocor lewat gradasi
    rgb = arr_rgba[:, :, :3].copy()
    flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)

    # Coba dari toleransi pilihan, lalu perkecil otomatis jika masih bocor
    base_tol = max(4, int(tolerance))
    candidate_tolerances = []
    for t in (base_tol, 20, 12, 8, 5):
        if t <= base_tol and t not in candidate_tolerances:
            candidate_tolerances.append(t)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

    for tol in candidate_tolerances:
        flood_mask = np.zeros((H + 2, W + 2), np.uint8)
        cv2.floodFill(
            rgb.copy(),
            flood_mask,
            seedPoint=(sx, sy),
            newVal=(0, 0, 0),
            loDiff=(tol, tol, tol),
            upDiff=(tol, tol, tol),
            flags=flags,
        )
        hole_mask = flood_mask[1:-1, 1:-1]

        if not _is_mask_leaked(hole_mask, W, H):
            hole_mask = cv2.morphologyEx(hole_mask, cv2.MORPH_CLOSE, kernel)
            hole_mask = cv2.dilate(hole_mask, kernel, iterations=1)
            hole_mask = cv2.GaussianBlur(hole_mask, (3, 3), 0)
            return hole_mask, False

    # Fallback aman: tidak pernah menutupi seluruh kanvas
    return _build_fallback_mask(W, H, seed_x_ratio, seed_y_ratio), False


def smart_face_crop_rect(
    photo_bytes: bytes,
    target_w: int,
    target_h: int,
    zoom: float = 1.0,
    offset_x: float = 0.0,
    offset_y: float = 0.0,
) -> Image.Image:
    """Memperbaiki orientasi EXIF, mendeteksi wajah, lalu memotong foto sesuai rasio bingkai."""
    img = Image.open(io.BytesIO(photo_bytes))
    img = ImageOps.exif_transpose(img).convert("RGB")
    w, h = img.size

    target_aspect = target_w / max(target_h, 1)
    if (w / h) > target_aspect:
        max_ch = float(h)
        max_cw = max_ch * target_aspect
    else:
        max_cw = float(w)
        max_ch = max_cw / target_aspect

    zoom = max(zoom, 1.0)

    # Deteksi wajah dengan OpenCV
    try:
        cv_img = np.array(img)
        gray = cv2.cvtColor(cv_img, cv2.COLOR_RGB2GRAY)
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        face_cascade = cv2.CascadeClassifier(cascade_path)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
    except Exception:
        faces = ()

    if len(faces) > 0:
        fx, fy, fw, fh = max(faces, key=lambda b: b[2] * b[3])
        face_cx = fx + fw / 2.0
        face_cy = fy + fh * 0.55

        # Jika foto terlalu jauh (full body), otomatis zoom mendekat secukupnya
        ideal_ch = min(max_ch, max(fh * 3.0, max_ch * 0.60))
        crop_h = ideal_ch / zoom
        crop_w = crop_h * target_aspect
        if crop_w > max_cw:
            crop_w = max_cw / zoom
            crop_h = crop_w / target_aspect

        # Posisikan wajah sekitar 42% dari atas; offset_x (+) geser objek ke kanan, (-) ke kiri
        left = face_cx - crop_w / 2.0 - (offset_x * crop_w)
        top = face_cy - crop_h * 0.42 + (offset_y * crop_h)
    else:
        crop_w = max_cw / zoom
        crop_h = max_ch / zoom
        left = (w - crop_w) / 2.0 - (offset_x * crop_w)
        top = (h - crop_h) * 0.25 + (offset_y * crop_h)

    left = max(0.0, min(left, w - crop_w))
    top = max(0.0, min(top, h - crop_h))

    cropped = img.crop((int(left), int(top), int(left + crop_w), int(top + crop_h)))
    return cropped.resize((target_w, target_h), Image.Resampling.LANCZOS).convert("RGBA")


def get_autofit_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_path: str,
    initial_size: int,
    max_width: int,
):
    """Mengecilkan ukuran font otomatis jika teks terlalu panjang."""
    size = initial_size
    font = load_font(font_path, size)
    while size > 16:
        bbox = draw.textbbox((0, 0), text, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            break
        size -= 2
        font = load_font(font_path, size)
    return font


def wrap_name_two_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    max_width: int,
) -> list[str]:
    """
    Jika lebar teks nama melebihi max_width, pecah menjadi 2 baris paling seimbang
    tanpa mengecilkan ukuran font.
    """
    bbox = draw.textbbox((0, 0), text, font=font)
    if (bbox[2] - bbox[0]) <= max_width:
        return [text]

    words = text.split()
    if len(words) <= 1:
        return [text]

    best_pair = None
    best_score = float("inf")
    for i in range(1, len(words)):
        line1 = " ".join(words[:i])
        line2 = " ".join(words[i:])
        b1 = draw.textbbox((0, 0), line1, font=font)
        b2 = draw.textbbox((0, 0), line2, font=font)
        w1 = b1[2] - b1[0]
        w2 = b2[2] - b2[0]

        overflow = max(0, w1 - max_width) + max(0, w2 - max_width)
        score = overflow * 1000 + abs(w1 - w2)
        if score < best_score:
            best_score = score
            best_pair = [line1, line2]

    return best_pair or [text]


def draw_italic_centered_text(
    base_rgba: Image.Image,
    center_xy: tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: str = "#FFFFFF",
    shear: float = 0.14,
):
    """Menggambar teks dengan efek miring (Italic) halus dan tetap terpusat."""
    dummy = ImageDraw.Draw(base_rgba)
    bbox = dummy.textbbox((0, 0), text, font=font)
    tw = max(bbox[2] - bbox[0], 1)
    th = max(bbox[3] - bbox[1], 1)

    pad_x = int(th * abs(shear)) + 24
    pad_y = 24
    cw = tw + 2 * pad_x
    ch = th + 2 * pad_y

    layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    layer_draw = ImageDraw.Draw(layer)
    layer_draw.text((cw / 2.0, ch / 2.0), text, font=font, fill=fill, anchor="mm")

    if abs(shear) > 0.001:
        layer = layer.transform(
            (cw, ch),
            Image.Transform.AFFINE,
            (1.0, shear, -shear * (ch / 2.0), 0.0, 1.0, 0.0),
            resample=Image.Resampling.BICUBIC,
        )

    px = int(center_xy[0] - cw / 2.0)
    py = int(center_xy[1] - ch / 2.0)
    base_rgba.paste(layer, (px, py), layer)


def generate_flyer(
    template_path: str,
    photo_bytes: bytes,
    nama: str,
    kelas: str,
    jilid: str,
    config: dict = None,
    barlow_font_path: str = FONT_BARLOW,
    oleo_font_path: str = FONT_OLEO,
) -> bytes:
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    template_rgba = Image.open(template_path).convert("RGBA")
    W, H = template_rgba.size

    # 1. Deteksi bentuk area foto pada template
    hole_mask, is_transparent_cutout = extract_wavy_mask(
        template_rgba,
        cfg.get("seed_x", 0.50),
        cfg.get("seed_y", 0.44),
        int(cfg.get("mask_tolerance", 30)),
    )

    ys, xs = np.where(hole_mask > 10)
    if len(xs) > 0 and len(ys) > 0:
        x1, x2 = int(xs.min()), int(xs.max()) + 1
        y1, y2 = int(ys.min()), int(ys.max()) + 1
    else:
        x1, y1, x2, y2 = int(W * 0.17), int(H * 0.22), int(W * 0.83), int(H * 0.66)

    target_w = x2 - x1
    target_h = y2 - y1

    # 2. Potong foto siswa sesuai rasio area foto (termasuk geser horizontal & vertikal)
    photo_fitted = smart_face_crop_rect(
        photo_bytes,
        target_w,
        target_h,
        zoom=cfg.get("photo_zoom", 1.0),
        offset_x=cfg.get("photo_offset_x", 0.0),
        offset_y=cfg.get("photo_offset_y", 0.0),
    )

    # 3. Gabungkan foto ke dalam bingkai template
    if is_transparent_cutout:
        canvas = Image.new("RGBA", (W, H), (255, 255, 255, 255))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        padded_mask = cv2.dilate(hole_mask[y1:y2, x1:x2], kernel, iterations=1)
        mask_crop = Image.fromarray(padded_mask, mode="L")
        canvas.paste(photo_fitted, (x1, y1), mask_crop)
        base = Image.alpha_composite(canvas, template_rgba)
    else:
        base = template_rgba.copy()
        mask_crop = Image.fromarray(hole_mask[y1:y2, x1:x2], mode="L")
        base.paste(photo_fitted, (x1, y1), mask_crop)

    # 4. Tulis teks Nama, Kelas, dan Jilid
    draw = ImageDraw.Draw(base)
    max_w = int(W * cfg.get("max_text_w", 0.62))

    # Nama Siswa - Barlow Condensed Bold (otomatis 2 baris jika melebihi bingkai, ukuran font tetap)
    nama_clean = nama.strip()
    name_font_size = int(W * cfg.get("name_font_ratio", 0.070))
    name_font = load_font(barlow_font_path, name_font_size)
    name_lines = wrap_name_two_lines(draw, nama_clean, name_font, max_w)
    name_cy = H * cfg.get("name_y", 0.680)
    name_fill = cfg.get("name_color", "#53361C")

    if len(name_lines) == 1:
        draw.text(
            (W * 0.5, name_cy),
            name_lines[0],
            font=name_font,
            fill=name_fill,
            anchor="mm",
        )
    else:
        line_step = int(name_font_size * 0.88)
        draw.text(
            (W * 0.5, name_cy - line_step / 2.0),
            name_lines[0],
            font=name_font,
            fill=name_fill,
            anchor="mm",
        )
        draw.text(
            (W * 0.5, name_cy + line_step / 2.0),
            name_lines[1],
            font=name_font,
            fill=name_fill,
            anchor="mm",
        )

    # Kelas Siswa - Oleo Script Italic
    kelas_text = kelas.strip()
    if kelas_text and not kelas_text.lower().startswith("kelas"):
        kelas_text = f"Kelas {kelas_text}"
    class_font = get_autofit_font(
        draw, kelas_text, oleo_font_path, int(W * cfg.get("class_font_ratio", 0.036)), max_w
    )
    draw_italic_centered_text(
        base,
        (W * 0.5, H * cfg.get("class_y", 0.772)),
        kelas_text,
        font=class_font,
        fill=cfg.get("class_color", "#491F07"),
        shear=cfg.get("class_italic_shear", 0.14),
    )

    # Angka Jilid - Barlow Condensed Bold Italic
    jilid_clean = str(jilid).strip().upper().replace("JILID", "").strip()
    jilid_font = load_font(barlow_font_path, int(W * cfg.get("jilid_font_ratio", 0.042)))
    draw_italic_centered_text(
        base,
        (W * cfg.get("jilid_x", 0.620), H * cfg.get("jilid_y", 0.842)),
        jilid_clean,
        font=jilid_font,
        fill=cfg.get("jilid_color", "#53361C"),
        shear=cfg.get("class_italic_shear", 0.14),
    )

    # 5. Ekspor hasil akhir menjadi bytes PNG
    output_buffer = io.BytesIO()
    base.convert("RGB").save(output_buffer, format="PNG")
    return output_buffer.getvalue()
