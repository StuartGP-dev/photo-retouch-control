from __future__ import annotations

import os
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_ANNONCES_ROOT = Path(
    os.environ.get(
        "PHOTO_RETOUCH_ANNONCES_ROOT",
        r"C:\Users\yanis\Documents\Code\Bot-Vinted\annonces",
    )
)

DEFAULT_OUTPUT_ROOT = Path(
    os.environ.get(
        "PHOTO_RETOUCH_OUTPUT_ROOT",
        str(REPO_ROOT / "local" / "photo_retouch_runs"),
    )
)


def default_annonces_root() -> Path:
    return DEFAULT_ANNONCES_ROOT


def default_output_root() -> Path:
    return DEFAULT_OUTPUT_ROOT


def resolve_listing_folder(listing: str, annonces_root: str | Path | None = None) -> Path:
    """Resolve a short listing path like 'bijoux/O18'.

    It checks:
    - annonces_root / bijoux / O18
    - annonces_root / bijoux / O / O18
    """
    root = Path(annonces_root) if annonces_root else default_annonces_root()
    normalized = listing.replace("\\", "/").strip("/")
    direct = root / Path(normalized)

    if direct.exists():
        return direct

    parts = normalized.split("/")
    checked = [str(direct)]
    if len(parts) >= 2:
        category = parts[0]
        ref = parts[-1]
        family = ref[0].upper() if ref else ""
        grouped = root / category / family / ref
        checked.append(str(grouped))
        if grouped.exists():
            return grouped

    raise FileNotFoundError(
        "Dossier annonce introuvable.\n"
        f"Listing demandé: {listing}\n"
        f"Racine annonces: {root}\n"
        f"Chemins testés:\n- " + "\n- ".join(checked)
    )


def describe_paths(annonces_root: str | Path | None = None, output_root: str | Path | None = None) -> dict[str, str]:
    return {
        "repo_root": str(REPO_ROOT),
        "annonces_root": str(Path(annonces_root) if annonces_root else default_annonces_root()),
        "output_root": str(Path(output_root) if output_root else default_output_root()),
    }
