from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path
from typing import Any

import yaml

from .filters import RetouchSettings, apply_retouch, open_image, output_path_for, save_image
from .local_paths import default_output_root, describe_paths, resolve_listing_folder
from .reporting import (
    delta_metrics,
    image_metrics,
    make_contact_sheet,
    save_csv_report,
    save_html_report,
    save_json_report,
)


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def parse_value(raw: str) -> Any:
    text = raw.strip()
    lowered = text.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    try:
        if any(ch in text for ch in [".", "e", "E"]):
            return float(text)
        return int(text)
    except ValueError:
        return text


def parse_set_overrides(items: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"Format invalide pour --set: {item!r}. Utilise clé=valeur.")
        key, value = item.split("=", 1)
        out[key.strip()] = parse_value(value)
    return out


def load_config(path: Path, profile_name: str | None) -> tuple[str, RetouchSettings, dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Fichier config introuvable: {path}")

    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    selected_profile = profile_name or payload.get("profile") or "gentle"
    profiles = payload.get("profiles") or {}

    if selected_profile not in profiles:
        available = ", ".join(sorted(profiles.keys())) or "(aucun)"
        raise KeyError(f"Profil introuvable: {selected_profile}. Profils disponibles: {available}")

    output_cfg = payload.get("output") or {}
    profile_cfg = profiles[selected_profile] or {}

    merged = {}
    merged.update(profile_cfg)
    if "jpeg_quality" in output_cfg:
        merged["jpeg_quality"] = output_cfg["jpeg_quality"]
    if "format" in output_cfg:
        merged["output_format"] = output_cfg["format"]
    if "keep_original_size" in output_cfg:
        merged["keep_original_size"] = output_cfg["keep_original_size"]
    if "suffix" in output_cfg:
        merged["suffix"] = output_cfg["suffix"]

    return selected_profile, RetouchSettings.from_mapping(merged), payload


def list_images(source_dir: Path, recursive: bool = False) -> list[Path]:
    iterator = source_dir.rglob("*") if recursive else source_dir.iterdir()
    return sorted(
        path
        for path in iterator
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def build_run_name(source_dir: Path, profile: str) -> str:
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_source = "_".join(part for part in source_dir.parts[-3:] if part).replace(":", "")
    return f"{stamp}_{safe_source}_{profile}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Applique des retouches photo réglables et génère un rapport qualité."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--listing", help="Chemin court d'annonce, exemple: bijoux/O18")
    group.add_argument("--input", help="Dossier source explicite")

    parser.add_argument("--annonces-root", help="Racine du dossier annonces")
    parser.add_argument("--output-root", help="Dossier racine des sorties")
    parser.add_argument("--config", default="config.example.yaml", help="Fichier YAML de réglages")
    parser.add_argument("--profile", help="Profil de retouche à utiliser")
    parser.add_argument("--set", action="append", default=[], help="Surcharge un réglage, exemple: --set brightness=1.04")
    parser.add_argument("--recursive", action="store_true", help="Inclure les sous-dossiers")
    parser.add_argument("--dry-run", action="store_true", help="Afficher sans écrire les images")
    parser.add_argument("--limit", type=int, default=0, help="Limiter le nombre d'images traitées")

    args = parser.parse_args(argv)

    if args.input:
        source_dir = Path(args.input)
        if not source_dir.exists():
            raise FileNotFoundError(f"Dossier source introuvable: {source_dir}")
    else:
        source_dir = resolve_listing_folder(args.listing, annonces_root=args.annonces_root)

    profile, settings, raw_config = load_config(Path(args.config), args.profile)
    overrides = parse_set_overrides(args.set)
    if overrides:
        merged = settings.to_dict()
        merged.update(overrides)
        settings = RetouchSettings.from_mapping(merged)

    images = list_images(source_dir, recursive=args.recursive)
    if args.limit and args.limit > 0:
        images = images[: args.limit]

    if not images:
        print(f"Aucune image trouvée dans: {source_dir}")
        return 2

    output_root = Path(args.output_root) if args.output_root else default_output_root()
    run_name = build_run_name(source_dir, profile)
    run_dir = output_root / run_name
    images_out_dir = run_dir / "images"

    print("=== Photo retouch control ===")
    print(f"Source : {source_dir}")
    print(f"Sortie : {run_dir}")
    print(f"Profil : {profile}")
    print(f"Images : {len(images)}")
    print(f"Réglages : {settings.to_dict()}")

    if args.dry_run:
        print("Mode dry-run: aucune image écrite.")
        return 0

    rows = []
    for source_path in images:
        before = open_image(source_path)
        after = apply_retouch(before, settings)

        out_path = output_path_for(source_path, images_out_dir, settings)
        save_image(after, out_path, settings)

        before_metrics = image_metrics(before)
        after_metrics = image_metrics(after)

        rows.append(
            {
                "source_file": source_path.name,
                "source_path": str(source_path),
                "output_file": out_path.name,
                "output_path": str(out_path),
                "metrics_before": before_metrics,
                "metrics_after": after_metrics,
                "metrics_delta": delta_metrics(before_metrics, after_metrics),
            }
        )

    payload = {
        "run_name": run_name,
        "source_dir": str(source_dir),
        "output_dir": str(run_dir),
        "profile": profile,
        "settings": settings.to_dict(),
        "paths": describe_paths(args.annonces_root, output_root),
        "images": rows,
    }

    save_json_report(run_dir / "report.json", payload)
    save_csv_report(run_dir / "report.csv", rows)
    save_html_report(run_dir / "report.html", payload)
    make_contact_sheet(rows, run_dir / "contact_sheet.jpg")

    print("")
    print("Terminé.")
    print(f"Images retouchées : {images_out_dir}")
    print(f"Rapport JSON     : {run_dir / 'report.json'}")
    print(f"Rapport CSV      : {run_dir / 'report.csv'}")
    print(f"Rapport HTML     : {run_dir / 'report.html'}")
    print(f"Planche contrôle : {run_dir / 'contact_sheet.jpg'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
