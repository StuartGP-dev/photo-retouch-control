from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from .filters import as_rgb


def image_metrics(image: Image.Image) -> dict[str, float | int]:
    rgb = as_rgb(image)
    gray = np.asarray(rgb.convert("L")).astype(np.float32)
    arr = np.asarray(rgb).astype(np.float32)

    if gray.size == 0:
        sharpness = 0.0
    else:
        dx = np.diff(gray, axis=1)
        dy = np.diff(gray, axis=0)
        sharpness = float(dx.var() + dy.var())

    channels_std = arr.std(axis=(0, 1))
    colorfulness = float(np.mean(channels_std))

    return {
        "width": int(rgb.width),
        "height": int(rgb.height),
        "brightness_mean": round(float(gray.mean()), 3),
        "brightness_std": round(float(gray.std()), 3),
        "sharpness_index": round(sharpness, 3),
        "colorfulness_index": round(colorfulness, 3),
    }


def delta_metrics(before: dict[str, Any], after: dict[str, Any]) -> dict[str, float]:
    fields = ["brightness_mean", "brightness_std", "sharpness_index", "colorfulness_index"]
    return {
        field: round(float(after[field]) - float(before[field]), 3)
        for field in fields
        if field in before and field in after
    }


def save_json_report(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def save_csv_report(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "source_file",
        "output_file",
        "width_before",
        "height_before",
        "width_after",
        "height_after",
        "brightness_before",
        "brightness_after",
        "sharpness_before",
        "sharpness_after",
        "colorfulness_before",
        "colorfulness_after",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in rows:
            before = item["metrics_before"]
            after = item["metrics_after"]
            writer.writerow(
                {
                    "source_file": item["source_file"],
                    "output_file": item["output_file"],
                    "width_before": before["width"],
                    "height_before": before["height"],
                    "width_after": after["width"],
                    "height_after": after["height"],
                    "brightness_before": before["brightness_mean"],
                    "brightness_after": after["brightness_mean"],
                    "sharpness_before": before["sharpness_index"],
                    "sharpness_after": after["sharpness_index"],
                    "colorfulness_before": before["colorfulness_index"],
                    "colorfulness_after": after["colorfulness_index"],
                }
            )


def _thumb(path: Path, size: tuple[int, int] = (240, 240)) -> Image.Image:
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    im = as_rgb(im)
    im.thumbnail(size, Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", size, "white")
    x = (size[0] - im.width) // 2
    y = (size[1] - im.height) // 2
    canvas.paste(im, (x, y))
    return canvas


def make_contact_sheet(rows: list[dict[str, Any]], output_path: Path, max_items: int = 80) -> None:
    if not rows:
        return

    cell_w, cell_h = 260, 310
    cols = 2
    shown = rows[:max_items]
    sheet = Image.new("RGB", (cell_w * cols, cell_h * len(shown)), "white")
    draw = ImageDraw.Draw(sheet)

    for idx, item in enumerate(shown):
        y = idx * cell_h
        before = _thumb(Path(item["source_path"]))
        after = _thumb(Path(item["output_path"]))
        sheet.paste(before, (10, y + 10))
        sheet.paste(after, (cell_w + 10, y + 10))

        name = Path(item["source_file"]).name[:34]
        draw.text((10, y + 255), f"Avant: {name}", fill=(0, 0, 0))
        draw.text((cell_w + 10, y + 255), "Après retouche", fill=(0, 0, 0))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output_path, format="JPEG", quality=92, optimize=True)


def save_html_report(path: Path, payload: dict[str, Any]) -> None:
    rows = payload.get("images", [])
    title = html.escape(payload.get("run_name", "photo retouch run"))
    body_rows = []

    for item in rows:
        output_rel = html.escape(str(Path(item["output_path"]).relative_to(path.parent)))
        before = item["metrics_before"]
        after = item["metrics_after"]
        delta = item["metrics_delta"]
        body_rows.append(
            f"""
            <tr>
              <td>{html.escape(item["source_file"])}</td>
              <td><img src="{output_rel}" alt="retouched"></td>
              <td>
                <b>Avant</b><br>
                {before["width"]}x{before["height"]}<br>
                Luminosité: {before["brightness_mean"]}<br>
                Netteté: {before["sharpness_index"]}<br>
                Couleur: {before["colorfulness_index"]}
              </td>
              <td>
                <b>Après</b><br>
                {after["width"]}x{after["height"]}<br>
                Luminosité: {after["brightness_mean"]}<br>
                Netteté: {after["sharpness_index"]}<br>
                Couleur: {after["colorfulness_index"]}
              </td>
              <td>
                Δ luminosité: {delta.get("brightness_mean", 0)}<br>
                Δ netteté: {delta.get("sharpness_index", 0)}<br>
                Δ couleur: {delta.get("colorfulness_index", 0)}
              </td>
            </tr>
            """
        )

    html_doc = f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
body {{ font-family: Arial, sans-serif; margin: 24px; color: #222; }}
h1 {{ margin-bottom: 4px; }}
.meta {{ color: #555; margin-bottom: 24px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 10px; vertical-align: top; }}
th {{ background: #f6f6f6; }}
img {{ max-width: 220px; max-height: 220px; border: 1px solid #eee; }}
code {{ background: #f3f3f3; padding: 2px 4px; }}
</style>
</head>
<body>
<h1>{title}</h1>
<div class="meta">
Dossier source: <code>{html.escape(payload.get("source_dir", ""))}</code><br>
Profil: <code>{html.escape(payload.get("profile", ""))}</code><br>
Nombre d'images: {len(rows)}
</div>
<table>
<thead>
<tr>
  <th>Fichier</th>
  <th>Retouche</th>
  <th>Mesures avant</th>
  <th>Mesures après</th>
  <th>Écart qualité</th>
</tr>
</thead>
<tbody>
{''.join(body_rows)}
</tbody>
</table>
</body>
</html>"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html_doc, encoding="utf-8")
