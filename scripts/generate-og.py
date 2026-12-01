#!/usr/bin/env python3
"""Build-time Open Graph image generation and static metadata injection."""
from __future__ import annotations

import hashlib
import html
import io
import json
import os
import re
import struct
import sys
import warnings
from pathlib import Path
from urllib.parse import urlparse

IMPORT_ERROR = None
try:
    import fitz
    from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps, ImageCms
except ImportError as error:
    IMPORT_ERROR = error
    fitz = Image = ImageColor = ImageDraw = ImageFont = ImageOps = ImageCms = None


ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
DIST = ROOT / "dist"
CONFIG_PATH = PUBLIC / "config.json"
SIZE = (1200, 630)
MAX_BYTES = 200_000
_SRGB_PROFILE: bytes | None = None


def warn(message: str) -> None:
    print(f"[open-graph] ADVERTENCIA: {message}", file=sys.stderr)


def local_file(url_path: str) -> Path | None:
    path = (PUBLIC / url_path.lstrip("/")).resolve()
    try:
        path.relative_to(PUBLIC.resolve())
    except ValueError:
        return None
    return path if path.is_file() else None


def valid_public_url(value: str) -> str | None:
    value = value.strip().rstrip("/")
    if not value:
        return None
    if not re.match(r"^https?://", value, re.I):
        value = "https://" + value
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc or parsed.hostname in {"localhost", "127.0.0.1", "::1"}:
        return None
    return value


def site_url(social: dict) -> str | None:
    for value in (social.get("siteUrl"), os.getenv("URL"), os.getenv("DEPLOY_PRIME_URL")):
        resolved = valid_public_url(str(value or ""))
        if resolved:
            return resolved
        if value:
            warn(f"URL pública no válida o no HTTPS; se ignora: {value}")
    return None


def color(value: str, fallback: str) -> tuple[int, int, int]:
    try:
        return ImageColor.getrgb(value)[:3]
    except Exception:
        warn(f"Color inválido {value!r}; se utiliza {fallback}.")
        return ImageColor.getrgb(fallback)[:3]


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = ([
        "C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ] if bold else [
        "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ])
    for candidate in candidates:
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size)
    warn("No se encontró una fuente TrueType local; se usa la fuente básica de Pillow.")
    return ImageFont.load_default()


def open_asset(path: str, preserve_alpha: bool = False) -> Image.Image:
    file = local_file(path)
    if not file:
        raise FileNotFoundError(f"No existe el recurso local {path!r} dentro de public/")
    if file.suffix.lower() == ".pdf":
        document = fitz.open(file)
        if not document.page_count:
            raise ValueError(f"El PDF {path!r} no contiene páginas")
        pix = document[0].get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
        return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")
    with Image.open(file) as source:
        source = ImageOps.exif_transpose(source)
        alpha = source.getchannel("A") if preserve_alpha and "A" in source.getbands() else None
        profile = source.info.get("icc_profile")
        if profile:
            try:
                source = ImageCms.profileToProfile(
                    source, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                    ImageCms.createProfile("sRGB"), outputMode="RGB",
                )
            except Exception as error:
                warn(f"No se pudo convertir el perfil ICC de {path!r} a sRGB: {error}")
                source = source.convert("RGB")
        else:
            source = source.convert("RGB")
        result = source.copy()
        if alpha is not None:
            result.putalpha(alpha)
        return result


def render_cover(social: dict) -> Image.Image:
    cover = str(social.get("cover") or "").strip()
    if cover:
        return open_asset(cover)
    pdf_path = str(json.loads(CONFIG_PATH.read_text(encoding="utf-8")).get("pdf", "/catalogo.pdf"))
    pdf = local_file(pdf_path)
    if not pdf:
        raise FileNotFoundError(f"No existe el PDF de portada configurado: {pdf_path}")
    with fitz.open(pdf) as document:
        if not document.page_count:
            raise ValueError("El PDF del catálogo no contiene páginas")
        page = document[0]
        scale = min(2.2, 1000 / max(page.rect.width, page.rect.height))
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        return Image.open(io.BytesIO(pix.tobytes("png"))).convert("RGB")


def generated_image(social: dict) -> Image.Image:
    width, height = SIZE
    bg = color(social.get("backgroundColor", "#151515"), "#151515")
    accent = color(social.get("accentColor", "#F8C34E"), "#F8C34E")
    image = Image.new("RGB", SIZE)
    pixels = image.load()
    for y in range(height):
        t = y / max(1, height - 1)
        shade = tuple(int(channel * (0.80 + 0.20 * t)) for channel in bg)
        for x in range(width):
            glow = max(0, 1 - (((x - 800) / 650) ** 2 + ((y - 40) / 540) ** 2) ** 0.5) * 0.11
            pixels[x, y] = tuple(min(255, int(c * (1 - glow) + a * glow)) for c, a in zip(shade, accent))

    draw = ImageDraw.Draw(image)
    cover = render_cover(social)
    cover.thumbnail((340, 455), Image.Resampling.LANCZOS)
    card = Image.new("RGB", (cover.width + 30, cover.height + 30), "#f6f3eb")
    card.paste(cover, (15, 15))
    card = card.rotate(4, resample=Image.Resampling.BICUBIC, expand=True)
    shadow = Image.new("RGBA", SIZE, (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(shadow)
    shadow_draw.rounded_rectangle((74, 82, 440, 555), radius=20, fill=(0, 0, 0, 130))
    shadow = shadow.filter(__import__("PIL.ImageFilter", fromlist=["GaussianBlur"]).GaussianBlur(24))
    image = Image.alpha_composite(image.convert("RGBA"), shadow)
    image.alpha_composite(card.convert("RGBA"), (95, max(45, (height - card.height) // 2)))
    draw = ImageDraw.Draw(image)

    left, right = 485, 1115
    draw.rounded_rectangle((left, 108, left + 115, 119), radius=5, fill=accent)
    headline = str(social.get("headline") or "¡NUEVO CATÁLOGO!")
    draw.text((left, 145), headline, font=font(48, True), fill="#ffffff", stroke_width=0)
    tagline = str(social.get("tagline") or "Más ofertas. Más ahorro.")
    draw.text((left, 220), tagline, font=font(30, True), fill=accent)
    description = str(social.get("description") or "Descubrí todas nuestras ofertas en un solo lugar.")
    # Wrap description while preserving a generous preview-safe text size.
    words, lines, line = description.split(), [], ""
    for word in words:
        candidate = f"{line} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font(24))[2] > right - left and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    for i, text in enumerate(lines[:3]):
        draw.text((left, 282 + i * 35), text, font=font(24), fill="#e5e5e5")

    cta = str(social.get("cta") or "VER CATÁLOGO")
    cta_font = font(21, True)
    box = draw.textbbox((0, 0), cta, font=cta_font)
    cta_w = box[2] - box[0] + 48
    draw.rounded_rectangle((left, 420, left + cta_w, 478), radius=12, fill=accent)
    draw.text((left + 24, 435), cta, font=cta_font, fill="#171717")

    logos = social.get("logos") or []
    valid_logos = []
    for entry in logos:
        src = entry if isinstance(entry, str) else entry.get("src", "") if isinstance(entry, dict) else ""
        if not src:
            warn(f"Se ignora logo con configuración inválida: {entry!r}")
            continue
        try:
            logo = open_asset(str(src), preserve_alpha=True)
            logo.thumbnail((120, 42), Image.Resampling.LANCZOS)
            valid_logos.append(logo)
        except Exception as error:
            warn(f"No se pudo cargar el logo {src!r}: {error}")
    if valid_logos:
        gap = 18
        total = sum(item.width for item in valid_logos) + gap * (len(valid_logos) - 1)
        scale = min(1, (right - left) / total)
        x = left
        for logo in valid_logos:
            if scale < 1:
                logo = logo.resize((max(1, int(logo.width * scale)), max(1, int(logo.height * scale))), Image.Resampling.LANCZOS)
            image.alpha_composite(logo.convert("RGBA"), (int(x), 535 + (42 - logo.height) // 2))
            x += logo.width + gap
    return image.convert("RGB")


def jpeg_bytes(image: Image.Image) -> bytes:
    image = ImageOps.fit(image.convert("RGB"), SIZE, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    global _SRGB_PROFILE
    if _SRGB_PROFILE is None:
        profile = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
        # LittleCMS stamps the current time into generated ICC profiles. Normalize
        # that stamp and profile ID so identical pixels produce identical JPEG bytes.
        profile[24:36] = struct.pack(">6H", 2024, 1, 1, 0, 0, 0)
        profile[84:100] = bytes(16)
        _SRGB_PROFILE = bytes(profile)
    for quality in (88, 84, 80, 76, 72, 68, 64, 60, 56, 52, 48, 44):
        output = io.BytesIO()
        image.save(output, format="JPEG", quality=quality, optimize=True, progressive=True, subsampling=2, icc_profile=_SRGB_PROFILE)
        data = output.getvalue()
        if len(data) <= MAX_BYTES:
            return data
    warn("La imagen excede 200 KB incluso con calidad JPEG reducida; se guarda la versión más ligera generada.")
    return data


def optimized_manual_bytes(path: Path) -> bytes | None:
    """Reuse the pre-build canonical image without encoding it a second time."""
    try:
        with Image.open(path) as image:
            image.load()
            profile = image.info.get("icc_profile")
            if image.format != "JPEG" or image.mode != "RGB" or image.size != SIZE or not profile:
                return None
            profile_name = ImageCms.getProfileDescription(ImageCms.ImageCmsProfile(io.BytesIO(profile))).lower()
            if "srgb" not in profile_name:
                return None
        data = path.read_bytes()
        return data if len(data) <= MAX_BYTES else None
    except Exception:
        return None


def inject_metadata(social: dict, image_name: str | None, base_url: str | None) -> None:
    index_path = DIST / "index.html"
    document = index_path.read_text(encoding="utf-8")
    # Strip legacy/social tags before adding the single build-resolved set.
    document = re.sub(r"<meta\b[^>]*(?:name|property)=[\"'](?:description|og:[^\"']+|twitter:[^\"']+)[\"'][^>]*>\s*", "", document, flags=re.I)
    document = re.sub(r"<link\b[^>]*rel=[\"']canonical[\"'][^>]*>\s*", "", document, flags=re.I)
    if not social.get("enabled", True):
        index_path.write_text(document, encoding="utf-8")
        print("[open-graph] Metadatos sociales deshabilitados en configuración.")
        return

    title = str(social.get("title") or "¡Nuevo catálogo de ofertas!")
    description = str(social.get("description") or "Descubrí todas nuestras ofertas en un solo lugar.")
    site_name = str(social.get("siteName") or "Catálogo de ofertas")
    alt = str(social.get("imageAlt") or "Catálogo digital de ofertas")
    locale = str(social.get("locale") or "es_UY")
    tags = [
        ("name", "description", description), ("property", "og:type", "website"),
        ("property", "og:title", title), ("property", "og:description", description),
        ("property", "og:site_name", site_name), ("property", "og:locale", locale),
        ("name", "twitter:card", "summary_large_image"), ("name", "twitter:title", title),
        ("name", "twitter:description", description), ("name", "twitter:image:alt", alt),
    ]
    if base_url:
        tags.extend([("property", "og:url", base_url + "/"), ("link", "canonical", base_url + "/")])
        if image_name:
            image_url = base_url + "/" + image_name
            tags.extend([
                ("property", "og:image", image_url), ("property", "og:image:secure_url", image_url),
                ("property", "og:image:type", "image/jpeg"), ("property", "og:image:width", "1200"),
                ("property", "og:image:height", "630"), ("property", "og:image:alt", alt),
                ("name", "twitter:image", image_url),
            ])
    else:
        warn("No hay dominio público HTTPS (social.siteUrl, URL o DEPLOY_PRIME_URL); se omiten canonical y URL de imagen para evitar URLs ficticias/locales.")
    rendered = []
    for kind, key, value in tags:
        escaped = html.escape(str(value), quote=True)
        if kind == "link":
            rendered.append(f'<link rel="canonical" href="{escaped}">')
        else:
            rendered.append(f'<meta {kind}="{html.escape(key, quote=True)}" content="{escaped}">')
    document = document.replace("</head>", "\n".join(rendered) + "\n</head>", 1)
    index_path.write_text(document, encoding="utf-8")


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    social = config.get("social", {})
    if not social.get("enabled", True):
        inject_metadata(social, None, site_url(social))
        return
    if IMPORT_ERROR:
        warn(f"No están disponibles Pillow/PyMuPDF: {IMPORT_ERROR}. Se omite la imagen y se conservarán solo metadatos que no apunten a archivos inexistentes.")
        inject_metadata(social, None, site_url(social))
        return
    mode = str(social.get("mode", "auto")).lower()
    if mode not in {"auto", "manual", "generated"}:
        warn(f"Modalidad {mode!r} desconocida; se usa auto.")
        mode = "auto"

    custom = str(social.get("image") or "/og-image.jpg")
    custom_path = local_file(custom)
    image_name: str | None = None
    final_data: bytes | None = None
    if mode == "manual":
        if not custom_path:
            warn(f"Modalidad manual: falta la imagen personalizada {custom!r}. No se publicarán etiquetas de imagen OG.")
        else:
            try:
                final_data = optimized_manual_bytes(custom_path) or jpeg_bytes(open_asset(custom))
            except Exception as error:
                warn(f"No se pudo procesar la imagen manual {custom!r}: {error}")
    elif mode == "auto" and custom_path:
        try:
            final_data = optimized_manual_bytes(custom_path) or jpeg_bytes(open_asset(custom))
        except Exception as error:
            warn(f"Imagen personalizada inválida; se intentará generar la imagen OG: {error}")
    if final_data is None and mode != "manual":
        try:
            final_data = jpeg_bytes(generated_image(social))
        except Exception as error:
            warn(f"Falló la generación automática: {error}")
            # A usable custom image can serve as a last-resort fallback.
            if custom_path:
                try:
                    final_data = optimized_manual_bytes(custom_path) or jpeg_bytes(open_asset(custom))
                    warn("Se utilizará la imagen personalizada disponible como respaldo.")
                except Exception as fallback_error:
                    warn(f"La imagen de respaldo tampoco es válida: {fallback_error}")
    if final_data:
        digest = hashlib.sha256(final_data).hexdigest()[:8]
        image_name = f"og-image-{digest}.jpg"
        (DIST / image_name).write_bytes(final_data)
        print(f"[open-graph] Imagen lista: {image_name} ({len(final_data)} bytes, 1200×630)")
        if len(final_data) > MAX_BYTES:
            warn("El tamaño supera el objetivo de 200 KB.")
    else:
        warn("No se generó imagen OG; se omiten todas las etiquetas que apuntarían a una imagen inexistente.")
    inject_metadata(social, image_name, site_url(social))


if __name__ == "__main__":
    main()
