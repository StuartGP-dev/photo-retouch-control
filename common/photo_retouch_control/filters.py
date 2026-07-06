from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps


@dataclass
class RetouchSettings:
    brightness: float = 1.0
    contrast: float = 1.0
    saturation: float = 1.0
    sharpness: float = 1.0
    warmth: float = 0.0
    gamma: float = 1.0
    rotate_deg: float = 0.0
    crop_pct: float = 0.0
    blur_radius: float = 0.0
    autocontrast_cutoff: float = 0.0
    jpeg_quality: int = 92
    output_format: str = "jpg"
    keep_original_size: bool = True
    suffix: str = "_retouched"

    @classmethod
    def from_mapping(cls, values: dict[str, Any]) -> "RetouchSettings":
        allowed = set(cls.__dataclass_fields__.keys())
        clean = {k: v for k, v in values.items() if k in allowed}
        return cls(**clean)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def open_image(path: Path) -> Image.Image:
    image = Image.open(path)
    image = ImageOps.exif_transpose(image)
    return as_rgb(image)


def as_rgb(image: Image.Image, background: str = "white") -> Image.Image:
    if image.mode in {"RGBA", "LA"}:
        canvas = Image.new("RGB", image.size, background)
        canvas.paste(image, mask=image.getchannel("A"))
        return canvas
    if image.mode != "RGB":
        return image.convert("RGB")
    return image.copy()


def rotate_keep_size(image: Image.Image, angle: float, fill: str = "white") -> Image.Image:
    if abs(angle) < 0.0001:
        return image
    original_size = image.size
    rotated = image.rotate(
        angle,
        resample=Image.Resampling.BICUBIC,
        expand=True,
        fillcolor=fill,
    )
    if rotated.size == original_size:
        return rotated
    return ImageOps.fit(rotated, original_size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def crop_border_keep_size(image: Image.Image, pct: float) -> Image.Image:
    if pct <= 0:
        return image
    width, height = image.size
    dx = max(0, int(width * pct))
    dy = max(0, int(height * pct))
    if dx == 0 and dy == 0:
        return image
    if dx * 2 >= width or dy * 2 >= height:
        raise ValueError(f"crop_pct trop élevé pour l'image {width}x{height}: {pct}")
    cropped = image.crop((dx, dy, width - dx, height - dy))
    return cropped.resize((width, height), Image.Resampling.LANCZOS)


def apply_warmth(image: Image.Image, warmth: float) -> Image.Image:
    """Warmth in roughly [-0.25, 0.25]. Positive warms, negative cools."""
    if abs(warmth) < 0.0001:
        return image
    warmth = max(-0.25, min(0.25, float(warmth)))
    arr = np.asarray(as_rgb(image)).astype(np.float32)
    arr[:, :, 0] *= 1.0 + warmth
    arr[:, :, 2] *= 1.0 - warmth
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB")


def apply_gamma(image: Image.Image, gamma: float) -> Image.Image:
    if abs(gamma - 1.0) < 0.0001:
        return image
    gamma = max(0.25, min(4.0, float(gamma)))
    inv = 1.0 / gamma
    table = [round(((i / 255.0) ** inv) * 255) for i in range(256)]
    return image.point(table * 3)


def apply_retouch(image: Image.Image, settings: RetouchSettings) -> Image.Image:
    out = as_rgb(image)

    out = crop_border_keep_size(out, float(settings.crop_pct))
    out = rotate_keep_size(out, float(settings.rotate_deg))

    if settings.autocontrast_cutoff > 0:
        out = ImageOps.autocontrast(out, cutoff=float(settings.autocontrast_cutoff))

    out = ImageEnhance.Brightness(out).enhance(float(settings.brightness))
    out = ImageEnhance.Contrast(out).enhance(float(settings.contrast))
    out = ImageEnhance.Color(out).enhance(float(settings.saturation))
    out = apply_warmth(out, float(settings.warmth))
    out = apply_gamma(out, float(settings.gamma))

    if settings.blur_radius > 0:
        out = out.filter(ImageFilter.GaussianBlur(radius=float(settings.blur_radius)))

    out = ImageEnhance.Sharpness(out).enhance(float(settings.sharpness))
    return as_rgb(out)


def output_path_for(source: Path, output_dir: Path, settings: RetouchSettings) -> Path:
    ext = ".jpg" if settings.output_format.lower() in {"jpg", "jpeg"} else ".png"
    return output_dir / f"{source.stem}{settings.suffix}{ext}"


def save_image(image: Image.Image, path: Path, settings: RetouchSettings) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt = settings.output_format.lower()
    if fmt in {"jpg", "jpeg"}:
        as_rgb(image).save(path, format="JPEG", quality=int(settings.jpeg_quality), optimize=True)
    elif fmt == "png":
        as_rgb(image).save(path, format="PNG", optimize=True)
    else:
        raise ValueError(f"Format de sortie non supporté: {settings.output_format}")
