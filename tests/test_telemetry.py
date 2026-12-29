"""Ce qui part chez Sentry, et surtout ce qui n'en part jamais.

Le dernier test fait tourner l'app entière avec le vrai SDK et un transport
qui garde tout ce qui serait envoyé : c'est lui qui fait foi, les autres
vérifient chaque filtre à part.
"""

import base64
import importlib
import io
import json
import logging
import re
import urllib.error

import anthropic
import httpx2
import pytest
import sentry_sdk
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw
from sentry_sdk.transport import Transport

from miette import claude, images, printer, telemetry

DSN = "https://0123456789abcdef0123456789abcdef@o4500000.ingest.de.sentry.io/4512237842530384"
LOU = {"prenom": "Lou", "naissance": "2024-10", "accord": "elle", "doudou": "Lapinou, un lapin gris",
       "creche": "Les Capucines", "copains": "Zoé"}
MAX = {"prenom": "Max", "naissance": "2024-12", "accord": "il"}

TITLE = "Le canard de Lou"
STORY = (f"{TITLE}\n\nLou joue avec son canard jaune. Lapinou regarde, bien au sec.\n\n"
         + " ".join(["plouf"] * 110) + "\n\nMax arrive et tout le monde rit.")
WORDS = len(STORY.split()) - len(TITLE.split())
SCENE = "a toddler holding a yellow rubber duck"
CIRCLE = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
          '<circle cx="256" cy="256" r="180" fill="none" stroke="#000" stroke-width="12"/></svg>')
REQUEST = "une histoire pour Lou sur la tétine perdue"

# Rien de tout cela ne doit se lire dans ce qui part, sous aucune forme.
FORBIDDEN = (
    r"\bLou\b", r"\bMax\b", "Lapinou", "Capucines", "Zo[ée]", "canard", "plouf", "tout le monde rit",
    "rubber duck", "tétine", "T'choupi", "Coloring page", "Demande du parent", "girafe",
    "parent@exemple.test", "jeton-acces", "cle-anthropic", "cle-openrouter", "favoris=",
)


class Capture(Transport):
    sent: list = []

    def capture_envelope(self, envelope):
        Capture.sent.append(envelope)


@pytest.fixture
def sentry(monkeypatch):
    """Le vrai SDK, avec un transport qui garde les enveloppes au lieu de les envoyer."""
    Capture.sent = []
    real_init = sentry_sdk.init
    monkeypatch.setattr(sentry_sdk, "init", lambda **options: real_init(transport=Capture, **options))
    level = logging.getLogger("miette").level
    yield Capture.sent
    sentry_sdk.get_client().close()
    sentry_sdk.get_global_scope().set_client(None)
    logging.getLogger("miette").setLevel(level)
    monkeypatch.setattr(telemetry, "_private", set)


def _payloads(envelopes):
    """Le contenu de chaque élément envoyé, rangé par type."""
    found = {}
    for envelope in envelopes:
        for item in envelope.items:
            found.setdefault(item.headers.get("type"), []).append(json.loads(item.get_bytes()))
    return found


def _dump(envelopes):
    out = io.BytesIO()
    for envelope in envelopes:
        envelope.serialize_into(out)
    # Les enveloppes échappent les accents (é) : on relit le JSON pour comparer du texte.
    text = out.getvalue().decode()
    return text + json.dumps([json.loads(line) for line in text.splitlines() if line.startswith(("{", "["))],
                             ensure_ascii=False)


def test_off_without_a_dsn(monkeypatch):
    monkeypatch.setattr(sentry_sdk, "init", lambda **options: pytest.fail("le SDK ne doit pas démarrer"))
    assert telemetry.init("", release="abc", environment="production") is False


@pytest.mark.parametrize("value", [
    "https://clef-secrete@sentry.io/pas-un-projet",
    "clef-secrete",
    DSN + " ",
    DSN + "\nclef-secrete",
    "ftp://0123456789abcdef@o1.ingest.sentry.io/1",
])
def test_malformed_dsn_never_reaches_the_sdk_nor_the_log(monkeypatch, caplog, value):
    monkeypatch.setattr(sentry_sdk, "init", lambda **options: pytest.fail("le SDK ne doit pas démarrer"))
    with caplog.at_level(logging.DEBUG):
        assert telemetry.init(value, release="abc", environment="production") is False
    assert "SENTRY_DSN mal formé" in caplog.text
    assert "clef-secrete" not in caplog.text and "0123456789abcdef" not in caplog.text


@pytest.mark.parametrize("value", [
    DSN,
    "https://abc123@sentry.exemple.fr/7",
    "http://abc123:def456@localhost:9000/sentry/2",
])
def test_well_formed_dsn_is_accepted(value):
    assert telemetry.DSN_SHAPE.fullmatch(value)


def test_polling_and_assets_are_not_traced():
    for path in ("/healthz", "/api/etat", "/api/imprimante", "/static/icon-180.png", "/fonts/Nunito.ttf"):
        assert telemetry._sample({"asgi_scope": {"path": path}}) == 0.0
    for path in ("/", "/api/histoires", "/api/dessins/abc/imprimer"):
        assert telemetry._sample({"asgi_scope": {"path": path}}) == 1.0


def _event():
    return {
        "request": {"method": "POST", "url": "http://miette/api/demande", "query_string": "favoris=1",
                    "data": {"texte": REQUEST}, "cookies": {"CF_Authorization": "jeton-acces"},
                    "headers": {"cf-access-authenticated-user-email": "parent@exemple.test"},
                    "env": {"REMOTE_ADDR": "192.168.10.20"}},
        "user": {"ip_address": "192.168.10.20"},
        "breadcrumbs": {"values": [{"message": TITLE}]},
        "extra": {"sys.argv": ["uvicorn"]},
        "exception": {"values": [
            {"type": "ValidationError", "module": "pydantic_core._pydantic_core",
             "value": f"1 validation error [input_value='{REQUEST}']",
             "stacktrace": {"frames": [{"function": "understand", "module": "miette.demande",
                                        "vars": {"text": REQUEST}}]}},
            {"type": "HTTPException", "module": "http.client", "value": f"got more than 100 headers {TITLE}"},
            {"type": "ClaudeError", "module": "miette.claude", "value": "Anthropic a répondu 529."},
            {"type": "HTTPException", "module": "fastapi.exceptions", "value": "502: Anthropic a répondu 529."},
        ]},
        "contexts": {"trace": {"data": {"http.request.header.cookie": "jeton-acces", "miette.words": 120}}},
        "spans": [{"op": "gen_ai.chat", "data": {"client.address": "192.168.10.20",
                                                 "gen_ai.request.model": "claude-opus-5-5"}}],
    }


def test_event_keeps_nothing_of_the_request_but_method_and_url():
    event = telemetry.scrub_event(_event(), {})
    assert event["request"] == {"method": "POST", "url": "http://miette/api/demande"}
    assert not {"user", "breadcrumbs", "extra"} & set(event)
    assert event["contexts"]["trace"]["data"] == {"miette.words": 120}
    assert event["spans"][0]["data"] == {"gen_ai.request.model": "claude-opus-5-5"}


def test_only_messages_written_here_are_kept():
    values = telemetry.scrub_event(_event(), {})["exception"]["values"]
    assert [v["value"] for v in values] == [
        telemetry.WITHHELD, telemetry.WITHHELD, "Anthropic a répondu 529.", "502: Anthropic a répondu 529."]
    assert [v["type"] for v in values] == ["ValidationError", "HTTPException", "ClaudeError", "HTTPException"]
    assert "vars" not in values[0]["stacktrace"]["frames"][0]


def test_log_event_of_a_library_loses_its_text():
    foreign = {"logger": "asyncio", "logentry": {"message": "%s", "formatted": TITLE, "params": [TITLE]},
               "message": TITLE}
    assert telemetry.scrub_event(foreign, {}) == {
        "logger": "asyncio", "logentry": {"message": telemetry.WITHHELD}, "message": telemetry.WITHHELD}
    own = {"logger": "miette", "logentry": {"message": "histoire %s écrite", "params": ["a1b2"]}}
    assert telemetry.scrub_event(own, {})["logentry"]["params"] == ["a1b2"]


def _log(logger, body="histoire a1b2 écrite (120 mots)", **attributes):
    return {"body": body, "attributes": {"logger.name": logger, **attributes}}


def test_only_logs_of_miette_and_uvicorn_lifecycle_pass():
    assert telemetry.scrub_log(_log("miette"), {}) is not None
    assert telemetry.scrub_log(_log("miette.app"), {}) is not None
    assert telemetry.scrub_log(_log("uvicorn.error", "Application startup complete."), {}) is not None
    for logger in ("uvicorn.access", "anthropic", "httpx2", "miettes", "", None):
        assert telemetry.scrub_log(_log(logger), {}) is None
    assert telemetry.scrub_log({"body": "sans logger"}, {}) is None


def test_private_words_are_masked_everywhere_but_in_the_stack(monkeypatch):
    monkeypatch.setattr(telemetry, "_private", lambda: {"lou", "zoe", "lapinou", "claude"})
    log = telemetry.scrub_log(_log("miette", "fiche de LOU et de Zoé relue",
                                   **{"sentry.message.parameter.0": "Lapinou"}), {})
    assert log["body"] == "fiche de [nom] et de [nom] relue"
    assert log["attributes"]["sentry.message.parameter.0"] == "[nom]"

    event = telemetry.scrub_event({
        "transaction": "/api/histoires",
        "exception": {"values": [{"type": "ClaudeError", "module": "miette.claude", "value": "Lou a répondu.",
                                  "stacktrace": {"frames": [{"module": "miette.claude", "function": "complete"}]}}]},
        "spans": [{"description": "Écrire pour Lou", "data": {"miette.words": 120, "note": ("lou", 2)}}],
    }, {})
    exception = event["exception"]["values"][0]
    assert exception["value"] == "[nom] a répondu."
    # Le nom du module reste entier, même s'il est aussi un mot des fiches.
    assert exception["stacktrace"]["frames"][0]["module"] == "miette.claude"
    assert event["spans"][0] == {"description": "Écrire pour [nom]",
                                 "data": {"miette.words": 120, "note": ("[nom]", 2)}}
    # « Louis » et « cloud » ne sont pas « Lou », et les accents du reste ne bougent pas.
    for body, masked in (("Louis lit dans le cloud", "Louis lit dans le cloud"),
                         ("Zoe\u0301 a été vue à la crèche", "[nom] a été vue à la crèche")):
        assert telemetry.scrub_log(_log("miette", body), {})["body"] == masked


def test_a_failing_filter_drops_the_event(sentry, monkeypatch):
    def broken():
        raise RuntimeError("base verrouillée")

    assert telemetry.init(DSN, release="abc", environment="test", private=broken)
    sentry.clear()
    sentry_sdk.capture_exception(ValueError(TITLE))
    logging.getLogger("miette").info("histoire écrite pour %s", "Lou")
    sentry_sdk.flush()
    assert not {"event", "log"} & set(_payloads(sentry))
    assert not re.search(r"\bLou\b|canard", _dump(sentry))


def _png():
    image = Image.new("RGB", (1024, 1024), "white")
    ImageDraw.Draw(image).ellipse((200, 300, 824, 724), outline="black", width=24)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _message(text):
    return httpx2.Response(200, json={
        "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-opus-5-5-20260601",
        "content": [{"type": "text", "text": text}], "stop_reason": "end_turn", "stop_sequence": None,
        "usage": {"input_tokens": 321, "output_tokens": 1100},
    })


@pytest.fixture
def app(sentry, tmp_path, monkeypatch):
    """L'app entière, Sentry actif, modèles et imprimante remplacés par des doublures bavardes."""
    monkeypatch.setenv("MIETTE_DONNEES", str(tmp_path))
    monkeypatch.setenv("MIETTE_IMPRIMANTE", "imprimante.test")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "cle-anthropic")
    monkeypatch.setenv("OPENROUTER_API_KEY", "cle-openrouter")
    monkeypatch.setenv("SENTRY_DSN", DSN)
    monkeypatch.setenv("SENTRY_RELEASE", "0123abcd")
    monkeypatch.delenv("SENTRY_ENVIRONMENT", raising=False)
    monkeypatch.delenv("MIETTE_LIMITE_JOUR", raising=False)
    import miette.app as app_module
    app_module = importlib.reload(app_module)

    state = {"fail": None, "moderated": False}

    def handler(request):
        if state["fail"]:
            return httpx2.Response(state["fail"], json={"type": "error", "error": {
                "type": "overloaded_error", "message": f"Overloaded while writing {TITLE}"}})
        body = json.loads(request.content)
        system = body["system"]
        if system.startswith("Tu ranges"):
            return _message(json.dumps({"genre": "histoire", "sujet": "", "theme": "la tétine perdue",
                                        "enfants": ["Lou"]}))
        if system.startswith("Tu choisis"):
            return _message(SCENE)
        if system.startswith("Tu dessines"):
            return _message(CIRCLE)
        return _message(STORY)

    def post(body, key):
        if state["moderated"]:
            refusal = json.dumps({"error": {"message": f"moderation: {body['prompt']}"}}).encode()
            raise urllib.error.HTTPError(images.URL, 400, "Bad Request", {}, io.BytesIO(refusal))
        return {"model": "microsoft/mai-image-2.6", "usage": {"cost": 0.039},
                "data": [{"b64_json": base64.b64encode(_png()).decode()}]}

    monkeypatch.setattr(claude, "client", lambda key: anthropic.Anthropic(
        api_key=key, max_retries=0, http_client=httpx2.Client(transport=httpx2.MockTransport(handler))))
    monkeypatch.setattr(images, "_post", post)
    monkeypatch.setattr(printer, "status", lambda host, port: printer.Status(True, "Prête."))
    monkeypatch.setattr(printer, "print_image", lambda host, port, image: None)

    client = TestClient(app_module.app, raise_server_exceptions=False, headers={
        "Cf-Access-Authenticated-User-Email": "parent@exemple.test"}, cookies={"CF_Authorization": "jeton-acces"})
    client.state, client.module = state, app_module
    return client


def test_articles_of_a_profile_are_not_masked_but_first_names_always_are(app):
    assert app.put("/api/enfants", json=[
        {"prenom": "Sa"}, {"prenom": "Lou", "creche": "Les Capucines", "nounou": "Chez Nadia"}]).status_code == 200
    assert app.module._private_words() == {"sa", "lou", "capucines", "nadia"}


def test_nothing_miette_writes_leaves_for_sentry(app, sentry, monkeypatch):
    assert app.put("/api/enfants", json=[LOU, MAX]).status_code == 200
    ids = [c["id"] for c in app.get("/api/enfants").json()]

    written = app.post("/api/histoires?favoris=1", json={"enfants": ids})
    assert written.status_code == 200 and written.json()["titre"] == TITLE
    story_id = written.json()["id"]
    assert app.post(f"/api/histoires/{story_id}/illustration").json()["illustration"] is True
    assert app.post(f"/api/histoires/{story_id}/imprimer").status_code == 200
    assert app.post("/api/demande", json={"texte": REQUEST}).json()["genre"] == "histoire"
    assert app.post("/api/dessins", json={"genre": "coloriage", "sujet": "la girafe"}).status_code == 200
    # Le modèle d'image refuse le sujet, Claude dessine à sa place.
    app.state["moderated"] = True
    assert app.post("/api/dessins", json={"genre": "coloriage", "sujet": "la girafe"}).status_code == 200
    app.state["moderated"] = False
    # Polling de l'accueil : jamais tracé.
    assert app.get("/api/etat").status_code == 200
    assert app.get("/api/imprimante").status_code == 200

    # Un modèle en panne, dont le message d'erreur cite le titre.
    app.state["fail"] = 529
    assert app.post("/api/histoires", json={"enfants": ids}).status_code == 502
    app.state["fail"] = None
    # Une erreur imprévue, dont le message cite l'histoire entière.
    monkeypatch.setattr(app.module.story, "parse", int)
    assert app.post("/api/histoires", json={"enfants": ids}).status_code == 500
    # Un log maladroit, comme un futur changement pourrait en écrire.
    app.module.log.info("histoire écrite pour %s, doudou %s", "Lou", "Lapinou")
    app.module.log.info("les fiches de la crèche %s sont relues", "Les Capucines")
    logging.getLogger("anthropic").warning("requête refusée : %s", STORY)

    sentry_sdk.flush()
    dump = _dump(sentry)
    for pattern in FORBIDDEN:
        found = re.search(pattern, dump)
        assert not found, (f"« {pattern} » part chez Sentry : "
                           f"…{dump[max(0, found.start() - 300):found.end() + 60]}…")

    sent = _payloads(sentry)
    transactions = {t["transaction"]: t for t in sent["transaction"]}
    assert "/api/etat" not in transactions and "/api/imprimante" not in transactions
    story_run = next(t for t in sent["transaction"]
                     if t["transaction"] == "/api/histoires" and t["contexts"]["trace"].get("status") == "ok")
    assert story_run["release"] == "0123abcd" and story_run["environment"] == "production"
    assert story_run["request"] == {"method": "POST", "url": "http://testserver/api/histoires"}
    assert "user" not in story_run

    # Les spans gen_ai partent à part des transactions, dans la même enveloppe.
    spans = [s for t in sent["transaction"] for s in t["spans"]]
    assert {"story.write", "picture.draw", "ticket.render", "printer.status", "printer.print"} <= {
        s["op"] for s in spans}
    write = next(s for s in spans if s["op"] == "story.write")
    assert write["data"]["miette.words"] == WORDS
    # L'âge vient des fiches : ni dans les spans, ni dans les logs.
    assert "miette.band" not in write["data"] and "2 ans" not in dump

    calls = [item for batch in sent["span"] for item in batch["items"]]
    values = lambda span: {key: attribute["value"] for key, attribute in span["attributes"].items()}  # noqa: E731
    chat = next(values(s) for s in calls if s["name"] == "chat claude-opus-5-5" and s["status"] == "ok")
    assert chat["gen_ai.provider.name"] == "anthropic"
    assert chat["gen_ai.response.model"] == "claude-opus-5-5-20260601"
    assert (chat["gen_ai.usage.input_tokens"], chat["gen_ai.usage.output_tokens"]) == (321, 1100)
    assert chat["gen_ai.usage.total_tokens"] == 1421
    drawn = next(values(s) for s in calls if s["name"] == "generate_content microsoft/mai-image-2.6")
    assert drawn["gen_ai.provider.name"] == "openrouter" and drawn["openrouter.cost_usd"] == 0.039
    failed = next(values(s) for s in calls if s["status"] == "error" and s["name"].startswith("chat"))
    assert failed["error.type"] == "OverloadedError" and failed["http.response.status_code"] == 529

    refused = next(values(s) for s in calls if s["status"] == "error" and "generate_content" in s["name"])
    assert refused["error.type"] == "HTTPError" and refused["http.response.status_code"] == 400
    assert any(s["op"] == "picture.draw" and s["data"]["miette.fallback"] for s in spans)

    # Le repli ouvre une issue : un modèle d'image durablement en panne doit se voir.
    fallback = next(e for e in sent["event"] if e.get("logger") == "miette")
    assert fallback["level"] == "warning"
    assert fallback["logentry"]["message"] == "coloriage par %s impossible, repli sur Claude : %s"
    assert "modération" in fallback["logentry"]["formatted"]

    errors = {tuple(v["type"] for v in e["exception"]["values"]): e for e in sent["event"] if "exception" in e}
    outage = errors[("OverloadedError", "ClaudeError", "HTTPException")]
    assert [v["value"] for v in outage["exception"]["values"]] == [
        telemetry.WITHHELD, "Anthropic a répondu 529.", "Anthropic a répondu 529."]
    bug = errors[("ValueError",)]
    assert bug["exception"]["values"][0]["value"] == telemetry.WITHHELD
    assert bug["release"] == "0123abcd"
    assert all("vars" not in frame and "context_line" not in frame for e in errors.values()
               for v in e["exception"]["values"] for frame in v["stacktrace"]["frames"])

    bodies = [entry["body"] for batch in sent["log"] for entry in batch["items"]]
    assert f"histoire {story_id} écrite ({WORDS} mots)" in bodies
    assert "histoire écrite pour [nom], doudou [nom]" in bodies
    # « Les Capucines » masque le nom de la crèche, pas l'article des messages.
    assert "les fiches de la crèche Les [nom] sont relues" in bodies
    assert "demande libre rangée : histoire" in bodies
    assert not any("requête refusée" in body for body in bodies)
