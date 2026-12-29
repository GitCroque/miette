"""Sentry : erreurs, traces et logs de Miette, sans rien de ce qu'elle écrit.

Coupé tant que SENTRY_DSN n'est pas posé : sans la variable, `init` s'arrête
à sa première ligne et les spans ouverts plus bas ne partent nulle part.

Ce qui part : le type d'une erreur et sa pile (fichier, fonction, ligne), les
messages que ce dépôt écrit lui-même, la durée de chaque étape (écriture,
dessin, mise en page, impression), le modèle appelé avec ses jetons et son
code d'échec, les logs du logger « miette », la version de l'image.

Ce qui ne part jamais : le titre ou le texte d'une histoire, une consigne
envoyée à un modèle, la description d'une illustration, le sujet d'un
coloriage, une demande libre, les fiches des enfants ni l'âge qui en est tiré,
ni qui a ouvert la page (adresse, en-têtes de Cloudflare Access, cookies).
Trois verrous :

- le SDK ne collecte ni corps de requête, ni en-têtes, ni variables locales,
  ni lignes de source, ni fil d'Ariane, et aucune intégration ne lit les
  échanges avec les modèles : les spans `gen_ai` sont posés à la main, avec
  des nombres et des noms de modèle ;
- tout ce qui sort repasse par les filtres de ce fichier : la requête est
  réduite à sa méthode et à son adresse, le message d'une exception ou d'un
  log venu d'une bibliothèque est retiré (il peut citer la valeur qui l'a
  fait échouer), seuls les logs de Miette et d'uvicorn passent ;
- les mots propres des fiches (prénoms, doudou, crèche, copains) sont masqués
  dans toute chaîne restante, pour le jour où un log en glisserait un.

Un filtre qui échoue fait perdre l'événement, jamais fuir son contenu : le
SDK écarte ce que `before_send` n'a pas rendu.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.atexit import AtexitIntegration
from sentry_sdk.integrations.dedupe import DedupeIntegration
from sentry_sdk.integrations.excepthook import ExcepthookIntegration
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.modules import ModulesIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration

log = logging.getLogger("miette")

# Vérifié avant tout appel au SDK : une valeur mal formée finirait dans un
# message d'erreur, clé comprise. Schéma, clé publique, hôte, numéro de projet.
DSN_SHAPE = re.compile(r"https?://[0-9a-f]+(?::[0-9a-f]+)?@[A-Za-z0-9.-]+(?::\d+)?/(?:[\w.-]+/)*\d+")

WITHHELD = "[message retiré]"
MASK = "[nom]"

# Chaque page ouverte interroge l'état et l'imprimante toutes les 30 secondes, Docker
# la santé toutes les 30 secondes : des milliers de traces par jour sans rien dedans.
QUIET_PATHS = ("/healthz", "/api/etat", "/api/imprimante", "/static/", "/fonts/")

# Ce que la requête entrante a le droit de laisser dans un événement.
REQUEST_KEPT = ("method", "url")
# Attributs qu'une version future du SDK pourrait poser sur un span à partir de la requête.
SPAN_DATA_DROPPED = ("http.request.header.", "http.query", "url.full", "client.address", "user.")
# La pile et la liste des paquets ne portent que du code public : on n'y masque rien,
# un prénom qui serait aussi un nom de module y casserait le regroupement des erreurs.
UNMASKED = ("stacktrace", "modules", "sdk")
# Petits mots qu'une fiche écrit avec une majuscule (« Les Capucines », « Chez Nadia ») :
# les masquer rendrait les messages illisibles sans rien protéger. Un prénom, lui, est
# toujours masqué, même s'il s'écrit comme l'un d'eux (voir app.py).
SMALL_WORDS = frozenset({"le", "la", "les", "un", "une", "des", "du", "de", "et", "au", "aux",
                         "chez", "mon", "ma", "mes", "son", "sa", "ses"})

# Aucune identité, aucun en-tête, cookie, paramètre d'URL ni corps de requête, aucun
# échange avec un modèle, aucune variable locale. Les lignes de source ne partent pas
# non plus : le dépôt est public et la version est un SHA, elles se retrouvent sur GitHub.
NOTHING_COLLECTED = {
    "user_info": False,
    "cookies": {"mode": "off"},
    "http_headers": {"request": {"mode": "off"}},
    "http_bodies": [],
    "url_query_params": {"mode": "off"},
    "graphql": {"document": False, "variables": False},
    "gen_ai": {"inputs": False, "outputs": False},
    "database_query_data": False,
    "queues": False,
    "stack_frame_variables": False,
    "frame_context_lines": 0,
}

_private: Callable[[], set[str]] = set


def init(dsn: str, *, release: str, environment: str,
         private: Callable[[], set[str]] = set) -> bool:
    """Active Sentry si un DSN bien formé est posé. Rend vrai quand le SDK tourne.

    `private` rend les mots des fiches à masquer, en minuscules et sans
    accents : il est rappelé à chaque envoi, les fiches changent sans
    redémarrage.
    """
    global _private
    if not dsn:
        return False
    if not DSN_SHAPE.fullmatch(dsn):
        # Jamais la valeur, ni ici ni dans le SDK : elle porte une clé.
        log.warning("SENTRY_DSN mal formé : Sentry reste coupé.")
        return False
    _private = private
    sentry_sdk.init(
        dsn=dsn,
        release=release or None,
        environment=environment,
        # Liste fermée : une intégration ajoutée par une version future du SDK
        # ne s'active pas toute seule. Celle d'Anthropic reste dehors, elle ne
        # voit de toute façon pas `beta.messages` ; les appels sortants ne sont
        # pas instrumentés, donc aucun en-tête de trace ne part chez les modèles.
        default_integrations=False,
        integrations=[
            StarletteIntegration(transaction_style="url"),
            FastApiIntegration(transaction_style="url"),
            # Un avertissement de Miette est un repli (le modèle d'image a échoué, Claude
            # dessine à sa place) : il ouvre une issue, sans quoi une panne durable
            # du modèle d'image passerait inaperçue derrière son repli.
            LoggingIntegration(event_level=logging.WARNING),
            ExcepthookIntegration(),
            DedupeIntegration(),
            ModulesIntegration(),
            AtexitIntegration(),
        ],
        # Tout ce que le SDK sait collecter seul est coupé, catégorie par catégorie.
        # `data_collection` remplace `send_default_pii`, déprécié et resté à son défaut (faux).
        data_collection=NOTHING_COLLECTED,
        include_local_variables=False,
        include_source_context=False,
        max_request_body_size="never",
        max_breadcrumbs=0,
        trace_propagation_targets=[],
        traces_sampler=_sample,
        # Figé : en mode « stream », before_send_transaction ne filtrerait plus les spans.
        trace_lifecycle="static",
        enable_logs=True,
        before_send=scrub_event,
        before_send_transaction=scrub_event,
        before_send_log=scrub_log,
    )
    # Sans cela, les lignes INFO de Miette ne sont émises nulle part.
    log.setLevel(logging.INFO)
    log.info("Sentry actif (version %s, environnement %s)", release or "inconnue", environment)
    return True


def _sample(context: dict) -> float:
    path = (context.get("asgi_scope") or {}).get("path", "")
    return 0.0 if path.startswith(QUIET_PATHS) else 1.0


@contextmanager
def step(op: str, name: str, **data: Any) -> Iterator[Any]:
    """Une étape de Miette dans la trace de la requête : sa durée, et ce qu'on choisit d'en dire.

    `name` est un libellé fixe et `data` des nombres ou des valeurs prises dans
    une liste du code (genre, tranche d'âge, modèle), jamais un texte libre.
    Chaque donnée est rangée sous `miette.<clé>`.
    """
    with sentry_sdk.start_span(op=op, name=name) as span:
        for key, value in data.items():
            span.set_data(f"miette.{key}", value)
        yield span


@contextmanager
def model_call(provider: str, model: str, operation: str = "chat") -> Iterator[Any]:
    """Le span `gen_ai` d'un appel à un modèle : lequel, combien de temps, et s'il a échoué.

    Rien de ce qui est envoyé ou reçu n'y entre. En cas d'échec, le type de
    l'erreur d'origine et son code HTTP, pas son message.
    """
    with sentry_sdk.start_span(op=f"gen_ai.{operation}", name=f"{operation} {model}") as span:
        span.set_data("gen_ai.operation.name", operation)
        span.set_data("gen_ai.provider.name", provider)
        span.set_data("gen_ai.request.model", model)
        try:
            yield span
        except Exception as exc:
            cause = exc.__cause__ or exc
            span.set_data("error.type", type(cause).__name__)
            status = getattr(cause, "status_code", None) or getattr(cause, "code", None)
            if isinstance(status, int):
                span.set_data("http.response.status_code", status)
            raise


def usage(span: Any, *, model: Any = None, finish: Any = None,
          input_tokens: Any = None, output_tokens: Any = None) -> None:
    """Note ce que le fournisseur dit de sa réponse : modèle servi, raison d'arrêt, jetons."""
    if isinstance(model, str) and model:
        span.set_data("gen_ai.response.model", model)
    if isinstance(finish, str) and finish:
        span.set_data("gen_ai.response.finish_reasons", [finish])
    counts = {"input": input_tokens, "output": output_tokens}
    for side, count in counts.items():
        if isinstance(count, int):
            span.set_data(f"gen_ai.usage.{side}_tokens", count)
    if all(isinstance(count, int) for count in counts.values()):
        span.set_data("gen_ai.usage.total_tokens", input_tokens + output_tokens)


def _own(name: Any) -> bool:
    """Vrai pour un logger ou un module de ce dépôt, dont les messages sont écrits ici."""
    return isinstance(name, str) and (name == "miette" or name.startswith("miette."))


def _written_here(exception: dict) -> bool:
    """Vrai si le message de l'exception vient de ce dépôt : les siennes, et les
    HTTPException, qui ne portent que des messages écrits dans app.py."""
    return _own(exception.get("module")) or (
        exception.get("type") == "HTTPException"
        and exception.get("module") in ("fastapi.exceptions", "starlette.exceptions"))


def _plain(text: str) -> str:
    """Sans accents, pour reconnaître « Chloé » dans « Chloe »."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


@lru_cache(maxsize=8)
def _pattern(words: frozenset[str]) -> re.Pattern[str] | None:
    if not words:
        return None
    longest_first = sorted((re.escape(_plain(w)) for w in words), key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(longest_first) + r")\b", re.IGNORECASE)


def _mask_text(text: str, pattern: re.Pattern[str]) -> str:
    """Masque les mots des fiches, cherchés sans accents, et laisse le reste du texte intact."""
    if text.isascii():
        return pattern.sub(MASK, text)
    plain, origin = [], []
    for position, char in enumerate(text):
        for piece in unicodedata.normalize("NFKD", char):
            if not unicodedata.combining(piece):
                plain.append(piece)
                origin.append(position)
    spans = [(origin[m.start()], origin[m.end() - 1] + 1) for m in pattern.finditer("".join(plain))]
    for start, end in reversed(spans):
        # Un accent écrit à part (forme décomposée) part avec la lettre qu'il coiffe.
        while end < len(text) and unicodedata.combining(text[end]):
            end += 1
        text = text[:start] + MASK + text[end:]
    return text


def _mask(value: Any, pattern: re.Pattern[str]) -> Any:
    """Masque les mots des fiches dans toutes les chaînes d'une structure."""
    if isinstance(value, str):
        return _mask_text(value, pattern)
    if isinstance(value, dict):
        for key, item in value.items():
            if key not in UNMASKED:
                value[key] = _mask(item, pattern)
    elif isinstance(value, list):
        value[:] = [_mask(item, pattern) for item in value]
    elif isinstance(value, tuple):
        return tuple(_mask(item, pattern) for item in value)
    return value


def _mask_private(payload: dict) -> dict:
    pattern = _pattern(frozenset(_private()))
    return _mask(payload, pattern) if pattern else payload


def _scrub_span_data(data: Any) -> None:
    if isinstance(data, dict):
        for key in [k for k in data if isinstance(k, str) and k.startswith(SPAN_DATA_DROPPED)]:
            del data[key]


def scrub_event(event: dict, hint: dict) -> dict | None:
    """Filtre d'une erreur comme d'une transaction, appliqué juste avant l'envoi."""
    request = event.get("request")
    if isinstance(request, dict):
        event["request"] = {key: request[key] for key in REQUEST_KEPT if key in request}
    for key in ("user", "breadcrumbs", "extra"):
        event.pop(key, None)

    for exception in (event.get("exception") or {}).get("values") or []:
        if not _written_here(exception):
            exception["value"] = WITHHELD
        for frame in (exception.get("stacktrace") or {}).get("frames") or []:
            frame.pop("vars", None)
    for thread in (event.get("threads") or {}).get("values") or []:
        for frame in (thread.get("stacktrace") or {}).get("frames") or []:
            frame.pop("vars", None)

    if not _own(event.get("logger")):
        if "logentry" in event:
            event["logentry"] = {"message": WITHHELD}
        if "message" in event:
            event["message"] = WITHHELD

    _scrub_span_data(((event.get("contexts") or {}).get("trace") or {}).get("data"))
    for span in event.get("spans") or []:
        if isinstance(span, dict):
            _scrub_span_data(span.get("data"))
    return _mask_private(event)


def scrub_log(record: dict, hint: dict) -> dict | None:
    """Filtre d'un log : ceux de Miette et le cycle de vie d'uvicorn, rien d'autre.

    Les accès d'uvicorn doublonnent les traces, et une bibliothèque peut
    écrire dans un log la valeur qu'elle n'a pas su traiter.
    """
    name = (record.get("attributes") or {}).get("logger.name")
    if not (_own(name) or name == "uvicorn.error"):
        return None
    return _mask_private(record)
