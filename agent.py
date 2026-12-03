import json
import os
from google import genai
from google.genai import types

def parse_student_list_with_ai(raw_text: str, uploaded_filenames: list[str], api_key: str) -> list[dict]:
    """
    AI Agent untuk mengekstrak nama, kelas, jilid dari teks bebas (misal copy-paste WA)
    dan mencocokkannya dengan file foto yang diunggah.
    """
    client = genai.Client(api_key=api_key or os.getenv("GEMINI_API_KEY"))

    prompt = f"""
Kamu adalah AI Agent admin sekolah untuk automasi pembuatan flyer kelulusan Ujian Kenaikan Jilid Utsmani.
Tugasmu:
1. Ekstrak daftar siswa dari teks berikut ke format JSON array.
2. Untuk setiap siswa, rapikan format:
   - "filename": cocokkan dengan nama file paling relevan dari daftar file foto (atau cocokkan berdasarkan urutan jika nama file berupa angka/IMG_xxxx).
   - "nama": kapitalisasi rapi (Title Case), misal "Arkhanza Malik Athala".
   - "kelas": format rapi, misal "Kelas 1 Makkah".
   - "jilid": hanya angka atau tingkatan akhirnya saja (tanpa kata "Jilid"), misal "3".

Daftar file foto yang diunggah:
{json.dumps(uploaded_filenames, ensure_ascii=False)}

Teks input guru/admin:
\"\"\"
{raw_text}
\"\"\"

Kembalikan HANYA JSON array dengan skema:
[{{"filename": "...", "nama": "...", "kelas": "...", "jilid": "..."}}]
"""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )

    try:
        return json.loads(response.text)
    except json.JSONDecodeError:
        return []
