#!/usr/bin/env python3
"""Validate temp-og input and safely replace public/og-image.jpg."""
from __future__ import annotations

import io
import os
import struct
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageCms, ImageOps


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "temp-og"
PUBLIC_DIR = ROOT / "public"
TARGET = PUBLIC_DIR / "og-image.jpg"
SUPPORTED = {".jpg", ".jpeg", ".png", ".webp"}
SIZE = (1200, 630)
MAX_BYTES = 200_000


def warn(message: str) -> None:
    print(f"[og-optimizer] ERROR: {message}", file=sys.stderr)


def select_source() -> Path:
    if not SOURCE_DIR.is_dir():
        raise FileNotFoundError(f"No existe la carpeta de imagen fuente: {SOURCE_DIR}")
    candidates = sorted(
        path for path in SOURCE_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED and not path.name.startswith(".")
    )
    if not candidates:
        raise FileNotFoundError(f"No hay imágenes PNG, JPEG o WebP dentro de {SOURCE_DIR}")
    if len(candidates) != 1:
        names = ", ".join(path.name for path in candidates)
        raise ValueError(f"Se esperaba exactamente una imagen en {SOURCE_DIR}; encontré {len(candidates)}: {names}")
    return candidates[0]


def sRGB_profile() -> bytes:
    profile = bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    # Remove LittleCMS's build-time timestamp so identical source pixels stay stable.
    profile[24:36] = struct.pack(">6H", 2024, 1, 1, 0, 0, 0)
    profile[84:100] = bytes(16)
    return bytes(profile)


def to_srgb(source: Image.Image) -> Image.Image:
    source = ImageOps.exif_transpose(source)
    alpha = source.getchannel("A") if "A" in source.getbands() else None
    icc = source.info.get("icc_profile")
    rgb = source.convert("RGB")
    if icc:
        try:
            rgb = ImageCms.profileToProfile(
                rgb,
                ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                ImageCms.createProfile("sRGB"),
                outputMode="RGB",
            )
        except Exception as error:
            raise ValueError(f"No pude convertir el perfil de color de la imagen a sRGB: {error}") from error
    if alpha is not None:
        background = Image.new("RGBA", source.size, (255, 255, 255, 255))
        background.putalpha(255)
        foreground = rgb.convert("RGBA")
        foreground.putalpha(alpha)
        rgb = Image.alpha_composite(background, foreground).convert("RGB")
    return rgb


def encode(image: Image.Image) -> bytes:
    fitted = ImageOps.fit(image, SIZE, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    icc_profile = sRGB_profile()
    last = b""
    for quality in (90, 88, 86, 84, 82, 80, 78, 76, 74, 72, 70, 68, 65, 62, 59, 56, 53, 50, 46, 42, 38):
        output = io.BytesIO()
        fitted.save(
            output, format="JPEG", quality=quality, optimize=True,
            progressive=True, subsampling=2, icc_profile=icc_profile,
        )
        last = output.getvalue()
        if len(last) <= MAX_BYTES:
            return last
    raise ValueError(
        f"No se pudo reducir la imagen por debajo de {MAX_BYTES} bytes; "
        f"el mejor resultado pesa {len(last)} bytes. Se conservó el archivo anterior."
    )


def prepare() -> tuple[Path, int, int, int]:
    source_path = select_source()
    with Image.open(source_path) as source:
        source.load()
        source_size = source.size
        optimized = encode(to_srgb(source))

    # Stage beside the destination, then replace atomically only after all checks pass.
    fd, temp_name = tempfile.mkstemp(prefix=".og-image-", suffix=".jpg", dir=PUBLIC_DIR)
    try:
        with os.fdopen(fd, "wb") as staged:
            staged.write(optimized)
            staged.flush()
            os.fsync(staged.fileno())
        with Image.open(temp_name) as check:
            check.load()
            if check.format != "JPEG" or check.mode != "RGB" or check.size != SIZE:
                raise ValueError("La imagen optimizada no pasó la verificación JPEG/RGB/1200×630")
            if not check.info.get("icc_profile"):
                raise ValueError("La imagen optimizada no contiene un perfil sRGB")
        if Path(temp_name).stat().st_size > MAX_BYTES:
            raise ValueError("La imagen optimizada excede el límite de 200 KB")
        os.replace(temp_name, TARGET)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise
    return source_path, source_size[0], source_size[1], len(optimized)


def main() -> None:
    source_path, source_width, source_height, output_size = prepare()
    source_label = source_path.relative_to(ROOT).as_posix().encode("ascii", "backslashreplace").decode("ascii")
    print(
        f"[og-optimizer] {source_label} ({source_width}x{source_height}) "
        f"-> public/og-image.jpg (1200x630, JPEG sRGB, {output_size} bytes)"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        warn(str(error))
        raise SystemExit(1) from error
