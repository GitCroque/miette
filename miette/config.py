"""Réglages de Miette, lus dans l'environnement du conteneur."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    printer_host: str
    printer_port: int
    anthropic_key: str
    model: str
    openrouter_key: str
    coloring_model: str
    data_dir: Path
    daily_limit: int | None
    sentry_dsn: str
    release: str
    environment: str


def load() -> Settings:
    return Settings(
        printer_host=os.environ.get("MIETTE_IMPRIMANTE", ""),
        printer_port=int(os.environ.get("MIETTE_IMPRIMANTE_PORT", "9100")),
        anthropic_key=os.environ.get("ANTHROPIC_API_KEY", "").strip(),
        model=os.environ.get("MIETTE_MODELE", "claude-opus-5-5"),
        # Sans clé OpenRouter, les coloriages restent dessinés par Claude en SVG.
        openrouter_key=os.environ.get("OPENROUTER_API_KEY", "").strip(),
        coloring_model=os.environ.get("MIETTE_MODELE_COLORIAGE", "microsoft/mai-image-2.6"),
        data_dir=Path(os.environ.get("MIETTE_DONNEES", "data")),
        # Pas de plafond par défaut depuis le 2026-10-17 (décision de Julien) :
        # la variable reste là pour en poser un si la dépense s'emballe.
        daily_limit=int(limit) if (limit := os.environ.get("MIETTE_LIMITE_JOUR", "").strip()) else None,
        # Sans DSN, rien ne part chez Sentry (voir telemetry.py).
        sentry_dsn=os.environ.get("SENTRY_DSN", "").strip(),
        # Le SHA du commit, posé dans l'image à sa construction (voir Dockerfile).
        release=os.environ.get("SENTRY_RELEASE", "").strip(),
        environment=os.environ.get("SENTRY_ENVIRONMENT", "").strip() or "production",
    )
