"""Essais du socle : montants, connecteur Free, état, Paperless, Home Assistant, passage."""

import asyncio
import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from urllib.parse import urlparse

import httpx
import pytest

from openpaperless.connector import Category, Connector, Invoice, parse_amount
from openpaperless.connectors import CONNECTORS
from openpaperless.connectors.free import Free, parse_rows
from openpaperless.homeassistant import SENSORS, Status, discovery_messages, state_payload
from openpaperless.paperless import Paperless, StillProcessing, Uploaded
from openpaperless.runner import run_connector
from openpaperless.state import State, one_year_before

BASE = "https://adsl.free.fr/home.pl?id=1&idt=x"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("49,99 €", Decimal("49.99")),
        ("1 234,50 €", Decimal("1234.50")),
        ("1 234,5 €", Decimal("1234.5")),
        ("12.30", Decimal("12.30")),
        ("-3,00 €", Decimal("-3.00")),
        ("", None),
        ("gratuit", None),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == expected


def test_free_rows_take_history_from_home_and_amounts_from_list():
    links = [
        {"href": "facture_pdf.pl?id=1&idt=x&mois=202007&no_facture=1000000001"},
        {"href": "facture_pdf.pl?id=1&idt=x&mois=202612&no_facture=1000000002"},
        {"href": "facture_pdf.pl?id=1&idt=x&mois=202612&no_facture=1000000002"},  # doublon de l'accueil
        {"href": "facture_pdf.pl?id=1&idt=x&mois=2026&no_facture=1"},  # mois illisible : ignoré
        {"href": "facture_pdf.pl?id=1&idt=x&mois=202611"},  # sans numéro : ignoré
    ]
    rows = parse_rows(BASE, links, {"1000000002": "49,99 €"})
    assert [r.number for r in rows] == ["1000000002", "1000000001"]  # la plus récente d'abord
    assert rows[0].issued == date(2026, 12, 1)
    assert rows[0].amount == Decimal("49.99")
    assert rows[1].amount is None  # hors des deux ans de la page des factures
    assert rows[0].url.startswith("https://adsl.free.fr/facture_pdf.pl?")


def test_registry_declares_identity():
    assert CONNECTORS["free"] is Free
    for cls in CONNECTORS.values():
        assert cls.id and cls.name and isinstance(cls.category, Category)


def test_missing_credentials_refused():
    with pytest.raises(ValueError, match="password"):
        Free({"login": "fbx1"})


def test_state(tmp_path):
    s = State(tmp_path / "s.sqlite")
    s.remember("free", Invoice("A", date(2026, 11, 1), "u", Decimal("49.99")), 1)
    s.remember("free", Invoice("B", date(2025, 1, 1), "u", Decimal(10)), 2)
    s.remember("free", Invoice("A", date(2026, 11, 1), "u", Decimal("49.99")), 1)  # rejoué : pas de doublon
    assert s.known("free") == {"A", "B"}
    assert s.known("ovh") == set()
    assert s.last_twelve_months_total("free", datetime(2026, 12, 10, tzinfo=UTC)) == Decimal("49.99")


def test_discovery_one_device_per_connector():
    msgs = discovery_messages(Free)
    assert len(msgs) == len(SENSORS)
    payloads = [json.loads(p) for _, p in msgs]
    assert len({p["unique_id"] for p in payloads}) == len(SENSORS)
    assert {p["device"]["identifiers"][0] for p in payloads} == {"openpaperless_free"}
    assert all(t.startswith("homeassistant/sensor/") for t, _ in msgs)


def test_state_payload():
    p = json.loads(state_payload(Status.ok, Invoice("A", date(2026, 12, 1), "u", Decimal("49.99")), Decimal("599.88")))
    assert p == {"status": "ok", "last_amount": 49.99, "last_date": "2026-12-01", "last_due": None, "total_12m": 599.88}


def paperless_mock(seen: list, task_result: dict, documents: dict | None = None):
    """Faux Paperless : rien n'existe au départ, tout se crée, la tâche rend `task_result`.
    `documents` : id → champs personnalisés déjà posés sur ce document."""
    next_id = iter(range(10, 1000))

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path = request.url.path
        for doc, fields in (documents or {}).items():
            if request.method == "GET" and path == f"/api/documents/{doc}/":
                return httpx.Response(200, json={"id": doc, "custom_fields": fields})
        if path == "/api/documents/post_document/":
            return httpx.Response(200, json="task-1")
        if path == "/api/tasks/":
            return httpx.Response(200, json=[task_result])
        if request.method == "GET":
            return httpx.Response(200, json={"results": []})
        return httpx.Response(201, json={"id": next(next_id)})

    return httpx.MockTransport(handler)


def test_paperless_upload_sets_metadata():
    seen: list[httpx.Request] = []
    p = Paperless("http://p", "t", transport=paperless_mock(seen, {"status": "SUCCESS", "related_document": "42"}))
    inv = Invoice("1000000002", date(2026, 12, 1), "u", Decimal("49.99"), due=date(2026, 12, 15))
    up = asyncio.run(p.upload(Free({"login": "a", "password": "b"}), inv, b"%PDF-1.4"))
    assert up == Uploaded(document_id=42, duplicate=False)
    created = {json.loads(r.content)["name"] for r in seen if r.method == "POST" and "post_document" not in r.url.path}
    assert created == {"Free", "Facture", "Abonnements", "Numéro de facture", "Montant", "Échéance"}
    post = next(r for r in seen if r.url.path == "/api/documents/post_document/").content.decode("latin1")
    assert "EUR49.99" in post and "2026-12-15" in post and '"2026-12-01"' not in post
    assert "Free 2026-12 n" in post


def test_paperless_duplicate_is_not_an_error():
    p = Paperless(
        "http://p",
        "t",
        transport=paperless_mock([], {"status": "FAILURE", "result": "Not consuming x: It is a duplicate of y"}),
    )
    up = asyncio.run(p.upload(Free({"login": "a", "password": "b"}), Invoice("1", date(2026, 1, 1), "u"), b"%PDF"))
    assert up.duplicate


def test_paperless_is_asked_before_sending_a_file_it_already_has():
    """Paperless-ngx v3 accepte les doublons : sans cette question, un renvoi crée un second document."""
    import hashlib

    pdf = b"%PDF facture"
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if (
            request.url.path == "/api/documents/"
            and request.url.params.get("checksum__iexact") == hashlib.sha256(pdf).hexdigest()
        ):
            return httpx.Response(200, json={"results": [{"id": 179}]})
        return paperless_mock([], {"status": "SUCCESS", "related_document": "42"}).handle_request(request)

    p = Paperless("http://p", "t", transport=httpx.MockTransport(handler))
    up = asyncio.run(p.upload(Free({"login": "a", "password": "b"}), Invoice("1", date(2026, 1, 1), "u"), pdf))
    assert up == Uploaded(document_id=179, duplicate=True)
    assert not any(r.url.path == "/api/documents/post_document/" for r in seen)  # rien d'envoyé
    up = asyncio.run(
        p.upload(Free({"login": "a", "password": "b"}), Invoice("2", date(2026, 1, 1), "u"), b"%PDF autre")
    )
    assert up == Uploaded(document_id=42, duplicate=False)


def test_paperless_failure_raises():
    p = Paperless("http://p", "t", transport=paperless_mock([], {"status": "FAILURE", "result": "corrupt"}))
    with pytest.raises(RuntimeError, match="corrupt"):
        asyncio.run(p.upload(Free({"login": "a", "password": "b"}), Invoice("1", date(2026, 1, 1), "u"), b"%PDF"))


# --- Le passage complet, avec un faux navigateur et un faux fournisseur ---


class FakeContext:
    async def new_page(self):
        return object()

    async def close(self):
        pass


class FakeBrowser:
    async def new_context(self, **_):
        return FakeContext()


class FakeConnector(Connector):
    id = "fake"
    name = "Fake"
    category = Category.energy_water

    def __init__(self, invoices, fail=False):
        super().__init__({"login": "a", "password": "b"})
        self.invoices, self.fail = invoices, fail

    async def login(self, page):
        if self.fail:
            raise RuntimeError("site changé")

    async def list_invoices(self, page):
        return self.invoices

    async def download(self, page, invoice):
        return b"%PDF"


class FakeUploader:
    def __init__(self, duplicate=False, permissions_fail=False):
        self.got, self.patched, self.corrected = [], [], []
        self.duplicate, self.permissions_fail = duplicate, permissions_fail

    async def upload(self, connector, invoice, pdf):
        self.got.append(invoice.number)
        return Uploaded(document_id=len(self.got), duplicate=self.duplicate)

    async def download(self, document_id):
        stored = self.stored[document_id]
        if isinstance(stored, Exception):
            raise stored
        return stored

    async def correct(self, document_id, connector, invoice):
        if isinstance(failure := getattr(self, "correct_fails", {}).get(document_id), Exception):
            raise failure
        self.corrected.append((document_id, invoice.amount, invoice.document_type, invoice.due))

    async def set_permissions(self, document_id, connector):
        self.patched.append(document_id)
        if self.permissions_fail:
            raise RuntimeError("PATCH refusé")


class FakePublisher:
    def __init__(self):
        self.announced, self.states = [], []

    def announce(self, connector):
        self.announced.append(connector.id)

    def publish(self, connector, payload):
        self.states.append(json.loads(payload))


INVOICES = [Invoice(n, date(2026, m, 1), "u", Decimal(10)) for n, m in (("C", 3), ("B", 2), ("A", 1))]


def test_run_uploads_only_new_invoices_oldest_first(tmp_path):
    state, up, pub = State(tmp_path / "s.sqlite"), FakeUploader(), FakePublisher()
    state.remember("fake", INVOICES[2], 1)  # A déjà déposée
    r = asyncio.run(run_connector(FakeBrowser(), FakeConnector(INVOICES), state, up, pub))
    assert up.got == ["B", "C"]
    assert (r.found, r.uploaded, r.error) == (3, 2, None)
    assert state.known("fake") == {"A", "B", "C"}
    assert (
        pub.announced == ["fake"] and pub.states[-1]["status"] == "ok" and pub.states[-1]["last_date"] == "2026-03-01"
    )


def test_run_corrects_a_deposited_invoice_that_became_a_credit(tmp_path):
    state, up = State(tmp_path / "s.sqlite"), FakeUploader()
    state.remember("fake", Invoice("A", date(2026, 12, 1), "u", Decimal("10.33"), due=date(2026, 12, 15)), 7)
    state.remember("fake", Invoice("B", date(2026, 11, 1), "u", Decimal("-4.66")), 8)  # déjà un avoir
    state.remember("fake", Invoice("C", date(2026, 10, 1), "u", Decimal("20.00")), 9)  # montant du PDF
    site = [
        Invoice("A", date(2026, 12, 1), "u", Decimal("-10.33"), document_type="Avoir"),
        Invoice("B", date(2026, 11, 1), "u", Decimal("-4.66"), document_type="Avoir"),
        Invoice("C", date(2026, 10, 1), "u", Decimal("19.99")),  # écart sans changement de sens : ignoré
    ]
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(site), state, up, None))
    assert up.got == [] and up.corrected == [(7, Decimal("-10.33"), "Avoir", date(2026, 12, 15))]
    assert state.amounts("fake")["A"][1] == Decimal("-10.33") and state.amounts("fake")["C"][1] == Decimal("20.00")
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(site), state, up, None))
    assert len(up.corrected) == 1  # corrigé une fois


class ReadConnector(FakeConnector):
    reading = 2

    def enrich(self, invoice, pdf):
        return invoice if pdf.startswith(b"%PDF") else replace(invoice, amount=Decimal(pdf.decode()))


def test_run_rereads_deposited_documents_once_when_the_reading_changes(tmp_path):
    state, up = State(tmp_path / "s.sqlite"), FakeUploader()
    state.remember("fake", Invoice("A", date(2026, 11, 19), "u", Decimal(0)), 7)
    state.remember("fake", Invoice("B", date(2026, 10, 21), "u", Decimal("5.00")), 8)
    up.stored = {7: b"283.19", 8: b"5.00"}
    asyncio.run(run_connector(FakeBrowser(), ReadConnector([]), state, up, None))
    assert [(d, a) for d, a, _, _ in up.corrected] == [(7, Decimal("283.19"))]  # B n'a pas changé
    assert state.amounts("fake")["A"][1] == Decimal("283.19") and state.reading("fake") == 2
    asyncio.run(run_connector(FakeBrowser(), ReadConnector([]), state, up, None))
    assert len(up.corrected) == 1  # relu une seule fois
    fresh = State(tmp_path / "neuf.sqlite")
    up.stored[1] = b"9.99"  # si le dépôt neuf était relu, son montant changerait
    asyncio.run(run_connector(FakeBrowser(), ReadConnector([Invoice("C", date(2026, 12, 1), "u")]), fresh, up, None))
    assert fresh.reading("fake") == 2 and len(up.corrected) == 1  # une installation neuve ne relit pas ses dépôts


def test_a_document_that_cannot_be_reread_does_not_block_the_connector(tmp_path):
    """Afedim passe en lecture 3 ; un PDF illisible ne doit ni faire échouer le passage, ni
    empêcher les nouvelles factures, ni être oublié : la version n'avance qu'une fois tout relu."""
    state, up = State(tmp_path / "s.sqlite"), FakeUploader()
    state.remember("fake", Invoice("A", date(2026, 11, 19), "u", Decimal(0)), 7)
    state.remember("fake", Invoice("B", date(2026, 10, 21), "u", Decimal(0)), 8)
    up.stored = {7: RuntimeError("PDF illisible"), 8: b"5.00", 1: b"%PDF"}
    new = [Invoice("C", date(2026, 12, 1), "u", Decimal(1))]
    r = asyncio.run(run_connector(FakeBrowser(), ReadConnector(new), state, up, None))
    assert r.error is None and up.got == ["C"] and state.last_run("fake")["ok"]
    assert [d for d, *_ in up.corrected] == [8] and state.reading("fake") == 1
    up.stored[7] = b"283.19"
    asyncio.run(run_connector(FakeBrowser(), ReadConnector(new), state, up, None))
    assert [d for d, *_ in up.corrected] == [8, 7] and state.reading("fake") == 2


def test_a_document_deleted_from_paperless_has_nothing_left_to_correct(tmp_path):
    from openpaperless.paperless import DocumentGone

    state, up = State(tmp_path / "s.sqlite"), FakeUploader()
    state.remember("fake", Invoice("A", date(2026, 11, 19), "u", Decimal("10.33")), 7)
    up.stored = {7: DocumentGone(7)}
    up.correct_fails = {7: DocumentGone(7)}
    credit = [Invoice("A", date(2026, 11, 19), "u", Decimal("-10.33"), document_type="Avoir")]
    r = asyncio.run(run_connector(FakeBrowser(), ReadConnector(credit), state, up, None))
    assert r.error is None and state.reading("fake") == 2
    assert state.amounts("fake")["A"][1] == Decimal("-10.33")  # la base du service suit le site


def test_a_credit_that_cannot_be_corrected_is_retried_without_failing_the_run(tmp_path):
    state, up = State(tmp_path / "s.sqlite"), FakeUploader()
    state.remember("fake", Invoice("A", date(2026, 11, 19), "u", Decimal("10.33")), 7)
    up.correct_fails = {7: RuntimeError("403")}
    credit = [Invoice("A", date(2026, 11, 19), "u", Decimal("-10.33"), document_type="Avoir")]
    r = asyncio.run(run_connector(FakeBrowser(), FakeConnector(credit), state, up, None))
    assert r.error is None and state.amounts("fake")["A"][1] == Decimal("10.33")  # repris au passage suivant
    up.correct_fails = {}
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(credit), state, up, None))
    assert up.corrected[-1][:2] == (7, Decimal("-10.33"))


def test_paperless_reports_a_deleted_document():
    from openpaperless.paperless import DocumentGone

    async def go():
        pl = Paperless("http://p", "t", transport=httpx.MockTransport(lambda req: httpx.Response(404)))
        with pytest.raises(DocumentGone):
            await pl.download(7)
        with pytest.raises(DocumentGone):
            await pl.correct(7, FakeConnector([]), Invoice("A", date(2026, 1, 1), "u", Decimal(1)))

    asyncio.run(go())


def test_paperless_correct_sends_all_fields_and_type():
    seen: list[httpx.Request] = []
    p = Paperless("http://p", "t", transport=paperless_mock(seen, {}, {254: [{"field": 99, "value": "à garder"}]}))
    inv = Invoice("N1", date(2026, 12, 1), "u", Decimal("-10.33"), due=date(2026, 12, 15), document_type="Avoir")
    asyncio.run(p.correct(254, Free({"login": "a", "password": "b"}), inv))
    patch = next(r for r in seen if r.method == "PATCH")
    body = json.loads(patch.content)
    assert patch.url.path == "/api/documents/254/"
    # Le champ posé par l'utilisateur reste ; les nôtres sont corrigés.
    assert sorted(f["value"] for f in body["custom_fields"]) == ["2026-12-15", "EUR-10.33", "N1", "à garder"]
    assert isinstance(body["document_type"], int)


def test_run_respects_limit_and_dry_run(tmp_path):
    up = FakeUploader()
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(INVOICES), State(tmp_path / "a.sqlite"), up, None, limit=1))
    assert up.got == ["A"]
    r = asyncio.run(run_connector(FakeBrowser(), FakeConnector(INVOICES), State(tmp_path / "b.sqlite"), None, None))
    assert r.found == 3 and r.uploaded == 0


def test_run_reports_a_broken_connector(tmp_path):
    pub = FakePublisher()
    r = asyncio.run(
        run_connector(
            FakeBrowser(), FakeConnector(INVOICES, fail=True), State(tmp_path / "s.sqlite"), FakeUploader(), pub
        )
    )
    assert "site changé" in r.error
    assert pub.states[-1]["status"] == Status.error.value


# --- Lecture des PDF Free (textes réels, coordonnées retirées) ---

FREE_PDF_RECENT = """Facture Freebox
n°1000000002 du 02 Décembre 2026
Offre : Abonnement Freebox
Total 41,67€ 49,99€
Somme à payer le 04 Décembre 2026 49,99€
Besoin d'info sur votre facture ou nos tarifs ?"""

FREE_PDF_2020 = """Facture n°1000000001 du 02 Juillet 2020
 /Euro.13168.99 TTCDate limite de paiement le 04 Juillet 2020
Votre date de fin d'engagement est le 30 Juin 2021
Montant EUR TTCMontant TVAMontant EUR HT
19.992.9617.03Abonnements, forfaits et options
68.9911.1357.86Total
68.9911.1357.86Total facture
0.45TVA 10% payée sur les encaissements"""


@pytest.mark.parametrize(
    "text, expected",
    [
        (FREE_PDF_RECENT, (date(2026, 12, 2), date(2026, 12, 4), "49,99")),
        (FREE_PDF_2020, (date(2020, 7, 2), date(2020, 7, 4), "68.99")),
        ("rien d'utile", (None, None, None)),
    ],
)
def test_free_pdf_formats(text, expected):
    from openpaperless.connectors.free import parse_pdf

    issued, due, amount = parse_pdf(text)
    assert (issued, due, amount and amount.strip()) == expected


def test_free_enrich_prefers_pdf(monkeypatch):
    from openpaperless.connectors import free

    monkeypatch.setattr(free, "pdf_text", lambda pdf: FREE_PDF_2020)
    listed = Invoice("1000000001", date(2020, 7, 1), "u")  # la liste ne donne que le mois
    got = Free({"login": "a", "password": "b"}).enrich(listed, b"%PDF")
    assert (got.issued, got.due, got.amount) == (date(2020, 7, 2), date(2020, 7, 4), Decimal("68.99"))


def test_parse_french_date():
    from openpaperless.connector import parse_french_date

    assert parse_french_date("le 1 août 2025") == date(2025, 8, 1)
    assert parse_french_date("02 DÉCEMBRE 2026") == date(2026, 12, 2)
    assert parse_french_date("2026-12-02") is None


class EnrichingConnector(FakeConnector):
    def enrich(self, invoice, pdf):
        return Invoice(invoice.number, invoice.issued, invoice.url, invoice.amount, due=date(2026, 12, 31))


def test_run_uses_enriched_invoice(tmp_path):
    seen = []

    class Recorder(FakeUploader):
        async def upload(self, connector, invoice, pdf):
            seen.append(invoice.due)
            return await super().upload(connector, invoice, pdf)

    asyncio.run(
        run_connector(FakeBrowser(), EnrichingConnector(INVOICES), State(tmp_path / "s.sqlite"), Recorder(), None)
    )
    assert seen == [date(2026, 12, 31)] * 3


def test_eau_idf_rows():
    from openpaperless.connectors.eau_idf import parse_rows as eau_rows

    rows = eau_rows(
        [
            {"num": "0925000000000001", "text": "01/05/2025\n0925000000000001\n149,85\xa0€\nPayée"},
            {"num": "0925000000000002", "text": "04/05/2026\n0925000000000002\n454,07\xa0€\nPayée"},
            {"num": "", "text": "04/05/2026"},  # sans numéro : ignorée
            {"num": "0925000000000003", "text": "en cours"},  # sans date : ignorée
        ]
    )
    assert [(r.number, r.issued, r.amount) for r in rows] == [
        ("0925000000000002", date(2026, 5, 4), Decimal("454.07")),
        ("0925000000000001", date(2025, 5, 1), Decimal("149.85")),
    ]


def test_afedim_rows_and_pdf():
    from openpaperless.connectors.afedim import Afedim, parse_pdf
    from openpaperless.connectors.afedim import parse_rows as afedim_rows

    base = "https://proprietaires.afedim-gestion.fr/fr/client/doc.html?action=view_doc&guid="
    rows = afedim_rows(
        [
            {"href": base + "AAA", "text": "Compte-rendu de gérance\n19/11/2026\nTélécharger (20 Ko)"},
            {"href": base + "BBB", "text": "Compte-rendu de gérance\n21/01/2025\nTélécharger (21 Ko)"},
            {"href": base + "AAA", "text": "Compte-rendu de gérance\n19/11/2026\nTélécharger (20 Ko)"},  # page relue
            {"href": "https://x/doc.html?action=view_doc", "text": "19/10/2026"},  # sans guid : ignoré
        ]
    )
    assert [(r.number, r.issued) for r in rows] == [
        ("CRG-2026-11-19-AAA", date(2026, 11, 19)),
        ("CRG-2025-01-21-BBB", date(2025, 1, 21)),
    ]
    same_day = afedim_rows(
        [
            {"href": base + "GUID1", "text": "19/11/2026"},
            {"href": base + "GUID2", "text": "19/11/2026"},
        ]
    )
    assert len(same_day) == 2  # deux comptes rendus du même jour ne s'écrasent pas
    # Textes réels : le compte propriétaire, la phrase qui dit le sens, puis le mandat soldé.
    paid = (
        "COMPTE PROPRIETAIRE - P0029628\nSolde au 18/10/2026 0,00\n039218 Montant reporté du mandat vers"
        " compte propriétaire de la période 1 283,19\nSolde au 17/11/2026 1 283,19\nNous vous prions de trouver"
        " la situation.\nA ce titre, nous avons le plaisir de procéder au virement du solde\n"
        "COMPTE MANDAT N° 039218\nSolde au 17/11/2026 0,00\n"
    )
    assert parse_pdf(paid) == Decimal("1283.19")
    owed = (
        "COMPTE PROPRIETAIRE - P0029628\nSolde au 18/05/2026 99,60\n039218 Montant reporté du mandat vers"
        " compte propriétaire de la période 33,20\nSolde au 17/06/2026 132,80\nNous vous prions de trouver"
        " la situation.\nA ce titre, nous vous remercions de bien vouloir régulariser la situation\n"
    )
    assert parse_pdf(owed) == Decimal("-33.20")  # le mois coûte 33,20 ; 132,80 est la dette cumulée
    assert parse_pdf("Solde au 17/11/2026 0,00") is None  # hors compte propriétaire : on ne devine pas
    assert Afedim.document_type == "Compte-rendu de gérance"
    assert Afedim.reading > Connector.reading  # sa lecture a changé : les dépôts d'avant sont relus


def test_document_type_is_the_connectors():
    from openpaperless.connectors.afedim import Afedim

    seen: list[httpx.Request] = []
    p = Paperless("http://p", "t", transport=paperless_mock(seen, {"status": "SUCCESS", "related_document": "1"}))
    asyncio.run(
        p.upload(Afedim({"login": "a", "password": "b"}), Invoice("CRG-2026-11-19", date(2026, 11, 19), "u"), b"%PDF")
    )
    created = {json.loads(r.content)["name"] for r in seen if r.method == "POST" and "post_document" not in r.url.path}
    assert "Compte-rendu de gérance" in created and "Facture" not in created


class SessionPage:
    """Faux navigateur : la page de connexion redirige vers l'espace client (session gardée)."""

    def __init__(self, landing):
        self.url, self.landing, self.filled = "", landing, []

    async def goto(self, url, **_):
        self.url = self.landing

    async def fill(self, selector, value):
        self.filled.append(selector)

    def locator(self, selector):
        class NoBanner:
            async def click(self, **_):
                from playwright.async_api import TimeoutError as PlaywrightTimeout

                raise PlaywrightTimeout("pas de bannière")

        return NoBanner()


@pytest.mark.parametrize(
    "cls_path, landing",
    [
        ("openpaperless.connectors.eau_idf.EauIdf", "https://connexion.leaudiledefrance.fr/espace-particuliers/s/"),
        ("openpaperless.connectors.afedim.Afedim", "https://proprietaires.afedim-gestion.fr/fr/client/accueil.html"),
        ("openpaperless.connectors.free.Free", "https://adsl.free.fr/home.pl?id=1"),
    ],
)
def test_login_reuses_a_valid_session(cls_path, landing):
    import importlib

    module, name = cls_path.rsplit(".", 1)
    cls = getattr(importlib.import_module(module), name)
    page = SessionPage(landing)
    asyncio.run(cls({"login": "a", "password": "b"}).login(page))
    assert page.filled == []  # aucun formulaire cherché


# --- Classement choisi par l'utilisateur ---


def test_classification_validation():
    from openpaperless.connector import Classification

    c = Classification.from_dict({"tags": [3, 4], "storage_path": 2, "owner": 1, "view_groups": [5]})
    assert c.tags == (3, 4) and c.storage_path == 2 and c.has_permissions
    assert Classification.from_dict(c.to_dict()) == c
    assert Classification.from_dict({"tags": None}).tags is None  # None : étiquette par défaut
    assert Classification.from_dict({"tags": []}).tags == ()  # [] : aucune étiquette
    assert not Classification().has_permissions
    for bad in ({"couleur": 1}, {"tags": [1, "2"]}, {"owner": "1"}, {"owner": True}, {"view_users": None}):
        with pytest.raises(ValueError):
            Classification.from_dict(bad)


def test_upload_applies_the_users_classification():
    from openpaperless.connector import Classification

    seen: list[httpx.Request] = []
    p = Paperless("http://p", "t", transport=paperless_mock(seen, {"status": "SUCCESS", "related_document": "42"}))
    free = Free({"login": "a", "password": "b"})
    free.classification = Classification(
        correspondent=7, document_type=8, tags=(), storage_path=9, owner=1, view_groups=(5,)
    )
    asyncio.run(p.upload(free, Invoice("1", date(2026, 1, 1), "u", Decimal(1)), b"%PDF"))
    assert not [r for r in seen if r.method == "PATCH"]  # les droits se posent à part
    asyncio.run(p.set_permissions(42, free))
    created = {json.loads(r.content)["name"] for r in seen if r.method == "POST" and "post_document" not in r.url.path}
    assert created.isdisjoint({"Free", "Facture", "Abonnements"})  # rien d'imposé à la place du choix
    post = next(r for r in seen if r.url.path == "/api/documents/post_document/").content.decode("latin1")
    for field, value in (("correspondent", "7"), ("document_type", "8"), ("storage_path", "9")):
        assert f'name="{field}"\r\n\r\n{value}\r\n' in post
    assert 'name="tags"' not in post
    patch = next(r for r in seen if r.method == "PATCH")
    assert patch.url.path == "/api/documents/42/"
    assert json.loads(patch.content) == {
        "owner": 1,
        "set_permissions": {"view": {"users": [], "groups": [5]}, "change": {"users": [], "groups": []}},
    }


def with_permissions(connector):
    from openpaperless.connector import Classification

    connector.classification = Classification(owner=1)
    return connector


def test_run_sets_permissions_on_created_documents_only_when_configured(tmp_path):
    up = FakeUploader()
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(INVOICES), State(tmp_path / "a.sqlite"), up, None))
    assert up.patched == []  # aucun droit réglé : rien à poser
    up = FakeUploader()
    state = State(tmp_path / "b.sqlite")
    asyncio.run(run_connector(FakeBrowser(), with_permissions(FakeConnector(INVOICES)), state, up, None))
    assert up.patched == [1, 2, 3]
    assert not state.permissions_pending("fake", "A")


def test_run_leaves_a_foreign_duplicate_untouched(tmp_path):
    """Un doublon importé à la main garde son propriétaire et ses partages."""
    up = FakeUploader(duplicate=True)
    connector = with_permissions(FakeConnector(INVOICES))
    asyncio.run(run_connector(FakeBrowser(), connector, State(tmp_path / "s.sqlite"), up, None))
    assert up.got == ["A", "B", "C"] and up.patched == []


def test_a_foreign_duplicate_is_never_corrected(tmp_path):
    """Un document que Paperless avait déjà (import à la main) : ni avoir, ni relecture ne le touchent."""
    state = State(tmp_path / "s.sqlite")
    deposited = [Invoice("A", date(2026, 12, 1), "u", Decimal("10.33"))]
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(deposited), state, FakeUploader(duplicate=True), None))
    up = FakeUploader()
    up.stored = {1: b"99.99"}
    credit = [Invoice("A", date(2026, 12, 1), "u", Decimal("-10.33"), document_type="Avoir")]
    asyncio.run(run_connector(FakeBrowser(), ReadConnector(credit), state, up, None))
    assert up.corrected == [] and "A" in state.known("fake")


def test_a_document_paperless_created_after_a_timeout_stays_ours(tmp_path):
    """Délai dépassé pendant la reconnaissance de texte : Paperless crée quand même le document,
    et le passage suivant le voit en « doublon ». C'est le nôtre : il reste corrigeable."""

    class TimeoutOnce(FakeUploader):
        async def upload(self, connector, invoice, pdf):
            if not self.got:
                self.got.append(invoice.number)
                raise StillProcessing("tâche Paperless trop longue")
            return await super().upload(connector, invoice, pdf)

    state, up = State(tmp_path / "s.sqlite"), TimeoutOnce(duplicate=True)
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(INVOICES[2:]), state, up, None))
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(INVOICES[2:]), state, up, None))
    assert "A" in state.known("fake") and not state.foreign("fake", "A")


def test_a_document_paperless_finished_late_gets_its_permissions(tmp_path):
    """Remis à Paperless, fini après le délai : au passage suivant, c'est le nôtre, il reçoit
    le propriétaire et les partages choisis."""

    class TimeoutOnce(FakeUploader):
        async def upload(self, connector, invoice, pdf):
            if not self.got:
                self.got.append(invoice.number)
                raise StillProcessing("tâche Paperless trop longue")
            return await super().upload(connector, invoice, pdf)

    state, up = State(tmp_path / "s.sqlite"), TimeoutOnce(duplicate=True)
    connector = with_permissions(FakeConnector(INVOICES[2:]))
    asyncio.run(run_connector(FakeBrowser(), connector, state, up, None))
    asyncio.run(run_connector(FakeBrowser(), connector, state, up, None))
    assert up.patched == [2]


def test_a_failure_before_the_pdf_is_handed_over_proves_nothing(tmp_path):
    """Échec avant la remise (création du correspondant, réseau) : le doublon vu ensuite peut
    être un import à la main. Il reste étranger, donc jamais corrigé."""

    class FailsBeforeSubmitting(FakeUploader):
        async def upload(self, connector, invoice, pdf):
            if not self.got:
                self.got.append(invoice.number)
                raise RuntimeError("POST /api/correspondents/ : 500")
            return await super().upload(connector, invoice, pdf)

    state, up = State(tmp_path / "s.sqlite"), FailsBeforeSubmitting(duplicate=True)
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(INVOICES[2:]), state, up, None))
    asyncio.run(run_connector(FakeBrowser(), FakeConnector(INVOICES[2:]), state, up, None))
    assert "A" in state.known("fake") and state.foreign("fake", "A")


def test_paperless_says_when_it_kept_the_pdf_but_did_not_finish(monkeypatch):
    import openpaperless.paperless as pl_mod

    monkeypatch.setattr(pl_mod, "TASK_TIMEOUT_SECONDS", 0)
    pl = Paperless("http://p", "t", transport=httpx.MockTransport(lambda req: httpx.Response(200, json=[])))
    with pytest.raises(StillProcessing):
        asyncio.run(pl._wait("t1"))


def test_run_retries_permissions_that_failed(tmp_path):
    state = State(tmp_path / "s.sqlite")
    connector = with_permissions(FakeConnector(INVOICES[2:]))
    r = asyncio.run(run_connector(FakeBrowser(), connector, state, FakeUploader(permissions_fail=True), None))
    assert "PATCH refusé" in r.error
    assert state.permissions_pending("fake", "A") and "A" not in state.known("fake")
    up = FakeUploader(duplicate=True)  # au passage suivant, Paperless le connaît déjà
    asyncio.run(run_connector(FakeBrowser(), connector, state, up, None))
    assert up.patched == [1] and not state.permissions_pending("fake", "A")
    assert not state.foreign("fake", "A")  # créé par ce service : il reste corrigeable


def test_total_keeps_the_stored_date(tmp_path):
    """La date du PDF prime sur celle du site, qui met souvent le 1er du mois."""
    from openpaperless.runner import total

    today = datetime.now(UTC).date()
    exact = one_year_before(today) + timedelta(days=2)
    listed = exact - timedelta(days=5)  # avant la fenêtre des 12 mois
    state = State(tmp_path / "s.sqlite")
    state.remember("fake", Invoice("A", exact, "u", Decimal(10)), 1)
    assert total(state, "fake", [Invoice("A", listed, "u", Decimal(10))]) == Decimal(10)


def test_eau_idf_login_page_redirect_is_not_a_session():
    """La redirection vers la connexion porte « espace-particuliers » dans startURL : ce n'est pas une session."""
    from openpaperless.connectors.eau_idf import HOME

    redirected = "https://connexion.leaudiledefrance.fr/s/login/?ec=302&startURL=%2Fespace-particuliers%2Fs%2F"
    assert not HOME.search(urlparse(redirected).path)
    assert HOME.search(urlparse("https://connexion.leaudiledefrance.fr/espace-particuliers/s/factures").path)


def test_citya_documents_and_pdf():
    from openpaperless.connectors.citya import parse_pdf, to_invoice

    doc = {
        "nom": "20270101 - Appels de Fonds Budget 01",
        "nomGed": "20270101000A0100000000001",
        "dateUpload": "2026-12-08 18:44:31",
        "extension": ".pdf",
        "emplacement": "CABINET/2026/12/ABC",
        "typeDocument": "APPELS_DE_FONDS",
    }
    inv = to_invoice(doc)
    assert (inv.number, inv.issued, inv.due, inv.document_type) == (
        "20270101000A0100000000001",
        date(2026, 12, 8),
        date(2027, 1, 1),
        "Appel de fonds",
    )
    assert to_invoice({**doc, "typeDocument": "DECOMPTE_DE_CHARGES"}).document_type == "Décompte de charges"
    assert to_invoice({**doc, "typeDocument": "AUTRE"}).document_type == "Document de copropriété"
    # Comme dans un vrai appel : des « TOTAL DU LOT » par poste avant le total à payer.
    text = "VILLENEUVE le 08/12/2026\nTOTAL DU LOT 524.14 300.82\nTOTAL DU LOT 23.96 4.65\nTOTAL A PAYER 548.10\n"
    assert parse_pdf(text) == ("08/12/2026", "548.10")
    assert parse_pdf("le 01/01/2026\nMontant de l'appel de fonds 12.30 €") == ("01/01/2026", "12.30")
    assert parse_pdf("rien") == (None, None)


def test_document_type_can_come_from_the_document():
    from openpaperless.connectors.citya import Citya

    seen: list[httpx.Request] = []
    p = Paperless("http://p", "t", transport=paperless_mock(seen, {"status": "SUCCESS", "related_document": "1"}))
    inv = Invoice("X", date(2026, 1, 1), "u", document_type="Décompte de charges")
    asyncio.run(p.upload(Citya({"login": "a", "password": "b"}), inv, b"%PDF"))
    created = {json.loads(r.content)["name"] for r in seen if r.method == "POST" and "post_document" not in r.url.path}
    assert "Décompte de charges" in created and "Document de copropriété" not in created


# --- Corrections après la revue de Codex ---


def test_leap_day_year_before():
    from openpaperless.state import one_year_before, twelve_months_total

    assert one_year_before(date(2028, 2, 29)) == date(2027, 2, 28)
    assert one_year_before(date(2026, 12, 10)) == date(2025, 12, 10)
    items = [(date(2027, 3, 1), Decimal(10)), (date(2027, 2, 28), Decimal(5))]
    assert twelve_months_total(items, date(2028, 2, 29)) == Decimal(10)


class EnrichingFake(FakeConnector):
    def enrich(self, invoice, pdf):
        return Invoice(invoice.number, invoice.issued, invoice.url, invoice.amount, due=date(2026, 12, 31))


class BrokenPublisher(FakePublisher):
    def publish(self, connector, payload):
        raise ConnectionError("broker injoignable")


def test_home_assistant_failure_does_not_stop_collection(tmp_path):
    up = FakeUploader()
    r = asyncio.run(
        run_connector(FakeBrowser(), FakeConnector(INVOICES), State(tmp_path / "s.sqlite"), up, BrokenPublisher())
    )
    assert r.error is None and up.got == ["A", "B", "C"]


def test_published_state_uses_enriched_invoice_and_full_inventory(tmp_path):
    from datetime import timedelta

    today = date.today()
    recent = [Invoice(n, today - timedelta(days=d), "u", Decimal(10)) for n, d in (("C", 10), ("B", 40), ("A", 70))]
    pub = FakePublisher()
    asyncio.run(
        run_connector(FakeBrowser(), EnrichingFake(recent), State(tmp_path / "s.sqlite"), FakeUploader(), pub, limit=1)
    )
    last = pub.states[-1]
    assert last["last_date"] == recent[0].issued.isoformat()
    assert last["total_12m"] == 30.0  # un seul déposé (--limit 1), mais l'inventaire connaît les trois
    pub2 = FakePublisher()
    asyncio.run(run_connector(FakeBrowser(), EnrichingFake(recent), State(tmp_path / "t.sqlite"), FakeUploader(), pub2))
    assert pub2.states[-1]["last_due"] == "2026-12-31"  # la facture enrichie, pas la ligne du site


def test_unreadable_session_is_dropped(tmp_path):
    from openpaperless.runner import open_context

    session = tmp_path / "s.json"
    session.write_text("{tronqué")

    class Picky:
        async def new_context(self, storage_state=None, **_):
            if storage_state:
                raise ValueError("JSON invalide")
            return "contexte"

    assert asyncio.run(open_context(Picky(), session)) == "contexte"
    assert not session.exists()


def test_duplicate_returns_the_existing_id():
    seen: list[httpx.Request] = []
    p = Paperless(
        "http://p",
        "t",
        transport=paperless_mock(
            seen, {"status": "FAILURE", "result": "Not consuming x.pdf: It is a duplicate of Free 2026-12 (#42)"}
        ),
    )
    up = asyncio.run(
        p.upload(with_permissions(Free({"login": "a", "password": "b"})), Invoice("1", date(2026, 1, 1), "u"), b"%PDF")
    )
    assert up == Uploaded(document_id=42, duplicate=True)
    assert not [r for r in seen if r.method == "PATCH"]


def test_citya_prefers_total_to_pay():
    from openpaperless.connectors.citya import parse_pdf

    text = "le 08/12/2026\nMontant de l'appel de fonds 548.10 €\nTOTAL A PAYER 448.10\n"
    assert parse_pdf(text)[1] == "448.10"


def test_pdf_text_reads_every_page():
    import io

    from pypdf import PdfWriter

    from openpaperless.connector import pdf_text

    w = PdfWriter()
    w.add_blank_page(100, 100)
    w.add_blank_page(100, 100)
    buf = io.BytesIO()
    w.write(buf)
    import openpaperless.connector as conn

    calls = []
    real = conn.PdfReader

    class Spy(real):
        @property
        def pages(self):
            ps = super().pages
            calls.append(len(ps))
            return ps

    conn.PdfReader = Spy
    try:
        pdf_text(buf.getvalue())
    finally:
        conn.PdfReader = real
    assert calls == [2]


def test_published_state_remembers_pdf_details_of_deposited_invoices(tmp_path):
    state = State(tmp_path / "s.sqlite")
    listed = Invoice("A", date(2026, 12, 1), "u")  # la ligne du site : 1er du mois, ni échéance ni montant
    state.remember("fake", Invoice("A", date(2026, 12, 2), "u", Decimal("49.99"), due=date(2026, 12, 4)), 1)
    pub = FakePublisher()
    asyncio.run(run_connector(FakeBrowser(), FakeConnector([listed]), state, FakeUploader(), pub))
    last = pub.states[-1]
    assert (last["last_date"], last["last_due"], last["last_amount"]) == ("2026-12-02", "2026-12-04", 49.99)


def test_browser_does_not_announce_itself_as_headless(tmp_path):
    from openpaperless.runner import open_context

    seen = {}

    class Recorder:
        async def new_context(self, **options):
            seen.update(options)
            return "contexte"

    asyncio.run(open_context(Recorder(), None))
    assert "Headless" not in seen["user_agent"] and "Chrome/" in seen["user_agent"]


@pytest.mark.parametrize(
    "label, trusted",
    [
        ("Faire confiance à cet appareil pendant 14 jours", True),
        ("Faire confiance à cet équipement", True),
        ("Se souvenir de moi", True),
        ("Rester connecté", True),
        ("J'accepte les conditions générales", False),
        ("Recevoir les offres", False),
    ],
)
def test_trust_device_labels(label, trusted):
    from openpaperless.connector import TRUST_DEVICE

    assert bool(TRUST_DEVICE.search(label)) == trusted


def test_every_login_trusts_the_device():
    """Règle commune : chaque connexion par formulaire coche la confiance si le site la propose."""
    import inspect

    from openpaperless.connectors.ovh import Ovh

    for cls in CONNECTORS.values():
        if cls is Ovh:  # API officielle : ni formulaire ni appareil
            continue
        assert "self.trust_device(" in inspect.getsource(cls.login), cls.id


# --- Bouygues Telecom : réponse de GetInvoices (forme relevée le 2026-12-11, valeurs inventées) ---

BOUYGUES_RESPONSE = {
    "data": {
        "invoices": {
            "factures": {
                "duplicata": [],
                "comptesFacturation": [
                    {
                        "id": "1",
                        "factures": [
                            {
                                "id": "11000000001126",
                                "mntTotFacture": 20.98,
                                "dateFacturation": "2026-11-26T23:00:00.000Z",
                                "dateLimitePaieFacture": "2026-12-08T23:00:00.000Z",
                                "facturePDF": [{"href": "/comptes-facturation/1/factures/11000000001126"}],
                            },
                            {
                                "id": "11000000000726",
                                "mntTotFacture": 19.5,
                                "dateFacturation": "2026-06-26T22:00:00.000Z",
                                "dateLimitePaieFacture": None,
                                "facturePDF": [{"href": "/comptes-facturation/1/factures/11000000000726"}],
                            },
                            {"id": "sans-pdf", "dateFacturation": "2026-10-26T23:00:00.000Z", "facturePDF": []},
                        ],
                    }
                ],
            }
        }
    }
}


def test_bouygues_parse_invoices():
    from openpaperless.connectors.bouygues import parse_invoices

    got = parse_invoices(BOUYGUES_RESPONSE)
    assert [i.number for i in got] == ["11000000001126", "11000000000726"]  # récente d'abord, sans PDF ignorée
    first, summer = got
    # Minuit à Paris, écrit en UTC : 23 h en hiver, 22 h en été, le jour suivant dans les deux cas.
    assert (first.issued, first.due, first.amount) == (date(2026, 11, 27), date(2026, 12, 9), Decimal("20.98"))
    assert (summer.issued, summer.due) == (date(2026, 6, 27), None)
    assert first.url == "/comptes-facturation/1/factures/11000000001126"


def test_bouygues_graphql_errors_are_not_an_empty_list():
    from openpaperless.connectors.bouygues import parse_invoices

    with pytest.raises(RuntimeError, match="erreur"):
        parse_invoices({"errors": [{"message": "400 Bad Request"}], "data": None})
    with pytest.raises(RuntimeError, match="aucun compte"):
        parse_invoices({"data": {}})


def test_bouygues_recognises_the_sites_invoice_query():
    from openpaperless.connectors.bouygues import is_invoices_query

    assert is_invoices_query(json.dumps({"operationName": "GetInvoices", "variables": {"n": 10}}))
    assert not is_invoices_query(json.dumps({"operationName": "SearchInvoicesOrCreditNotes"}))
    assert not is_invoices_query("pas du json") and not is_invoices_query(None)


# --- Engie : réponse de situation-comptable/facture (forme relevée le 2026-12-11, valeurs inventées) ---


def engie_url(doc: str) -> str:
    return (
        "https%3A%2F%2Fassap-archivage.gdfsuez.net%3A8443%2F%2Fassap%2Farchivelink%2Fprdpagnr"
        f"%3Fget%26pVersion%3D0046%26contRep%3DP3%26docId%3D{doc}"
    )


ENGIE_RESPONSE = {
    "factureAnnuelle": {
        "statut": "FACTURE_REGUL_NEGATIF_REMBOURSEMENT_OK",
        "dateEmission": "1 Décembre 2026",
        "dateEcheance": "15 Décembre 2026",
        "montant": "10.33",
        "url": engie_url("annuelle-2026"),
    },
    "historiqueFacture": {
        "factures": {
            "2026": [
                {
                    "dateFormated": "31 Octobre 2026",
                    "type": "NEGATIVE",
                    "montant": "-50.00",
                    "url": engie_url("avoir-1"),
                }
            ],
            "2025": [
                {
                    "dateFormated": "2 Décembre 2025",
                    "type": "SOUSCRIPTION",
                    "montant": "22.74",
                    "url": engie_url("souscr"),
                },
                {"dateFormated": "date illisible", "type": None, "montant": "1.00", "url": engie_url("x")},
            ],
            "2023": [
                {"dateFormated": "2 Novembre 2023", "type": None, "montant": "77.90", "url": engie_url("annuelle-2026")}
            ],
            "2022": [
                {
                    "dateFormated": "1 Décembre 2022",
                    "type": "NEGATIVE",
                    "montant": "-30.00",
                    "url": engie_url("annuelle-2022"),
                }
            ],
        }
    },
}


def test_engie_parse_situation():
    from openpaperless.connectors.engie import parse_situation

    # La facture annuelle qui figure aussi dans l'historique comme avoir reste un avoir.
    both = {
        "factureAnnuelle": {
            **ENGIE_RESPONSE["factureAnnuelle"],
            "url": engie_url("annuelle-2022"),
            "dateEmission": "1 Décembre 2022",
        },
        "historiqueFacture": ENGIE_RESPONSE["historiqueFacture"],
    }
    credit_annual = next(i for i in parse_situation(both) if i.number == "annuelle-2022")
    assert (credit_annual.document_type, credit_annual.amount, credit_annual.due) == (
        "Avoir",
        Decimal("-30.00"),
        date(2026, 12, 15),
    )
    got = parse_situation(ENGIE_RESPONSE)
    # un docId une fois, date lisible
    assert [i.number for i in got] == ["annuelle-2026", "avoir-1", "souscr", "annuelle-2022"]
    annual, credit, subscription, _ = got
    assert (annual.issued, annual.due, annual.amount) == (date(2026, 12, 1), date(2026, 12, 15), Decimal("-10.33"))
    assert annual.document_type == "Avoir"  # remboursement : le sens est dans `statut`
    assert subscription.document_type is None
    assert (credit.amount, credit.document_type) == (Decimal("-50.00"), "Avoir")  # en faveur du client


# --- Tableau de bord : registre des documents déposés ---


def ledger_fixture():
    from openpaperless.connector import Flow
    from openpaperless.ledger import Record

    return [
        Record("free", "Free", Flow.expense, "F12", date(2026, 12, 2), date(2026, 12, 15), Decimal("49.99"), 7),
        Record("free", "Free", Flow.expense, "F11", date(2026, 11, 2), date(2026, 11, 4), Decimal("49.99"), 6),
        Record("engie", "Engie", Flow.expense, "E1", date(2026, 12, 1), date(2027, 1, 20), Decimal("10.33"), None),
        Record(
            "engie", "Engie", Flow.expense, "AV", date(2026, 12, 5), date(2026, 12, 14), Decimal("-4.66"), None
        ),  # avoir remboursé le 14
        Record("afedim", "Afedim", Flow.income, "C1", date(2026, 12, 3), None, Decimal(800), None),  # revenu
        Record("citya", "Citya", Flow.expense, "C0", date(2025, 11, 1), None, Decimal(400), None),  # plus d'un an
    ]


def test_ledger_summary():
    from openpaperless.ledger import HISTORY_MONTHS, summary

    s = summary(ledger_fixture(), date(2026, 12, 11), "http://paperless:8000/")
    # Mois en cours : Free + Engie - avoir ; le compte rendu de gérance est un revenu, compté à part.
    assert s["month_total"] == 55.66 and s["income_month"] == 800.0
    # L'avoir remboursé le 14 n'est ni « à payer » ni le prochain prélèvement.
    assert (s["next_amount"], s["next_date"], s["next_provider"]) == (49.99, "2026-12-15", "Free")
    assert s["due_30d"] == 49.99  # l'échéance Engie du 20 janvier est au-delà de 30 jours
    assert s["total_12m"] == 105.65  # Citya, vieille de plus d'un an, n'y est plus
    a = s["attributes"]
    assert [x["fournisseur"] for x in a["a_venir"]] == ["Free", "Engie"]
    assert a["a_venir"][0]["lien"] == "http://paperless:8000/documents/7/details"
    assert len(a["mois"]) == HISTORY_MONTHS and a["mois"][0]["mois"] == "2026-12"
    assert a["mois"][1] == {"mois": "2026-11", "depenses": 49.99, "revenus": 0.0, "par_fournisseur": {"Free": 49.99}}
    assert a["mois"][-1]["mois"] == "2025-12"


def test_previous_months_cross_the_year():
    from openpaperless.ledger import previous_months

    assert previous_months(date(2026, 2, 28), 3) == ["2026-02", "2026-01", "2025-12"]


def test_state_documents_prefer_the_pdf_date(tmp_path):
    s = State(tmp_path / "s.sqlite")
    s.remember("free", Invoice("A", date(2026, 12, 2), "u", Decimal("49.99"), due=date(2026, 12, 4)), 5)
    assert s.documents("free") == [("A", date(2026, 12, 2), date(2026, 12, 4), Decimal("49.99"), 5)]


def test_summary_device_discovery():
    from openpaperless.homeassistant import ATTRIBUTES_SENSOR, SUMMARY_SENSORS, summary_discovery_messages

    payloads = [json.loads(p) for _, p in summary_discovery_messages()]
    assert len(payloads) == len(SUMMARY_SENSORS)
    assert {p["device"]["identifiers"][0] for p in payloads} == {"openpaperless_factures"}
    with_attributes = [p for p in payloads if "json_attributes_topic" in p]
    assert [p["unique_id"] for p in with_attributes] == [f"openpaperless_factures_{ATTRIBUTES_SENSOR}"]


def test_runner_publishes_the_summary_of_every_connector(tmp_path):
    from openpaperless.runner import safe_publish_summary

    state = State(tmp_path / "s.sqlite")
    state.remember("fake", INVOICES[0], 1)
    got = []

    class Pub(FakePublisher):
        def publish_summary(self, summary):
            got.append(summary)

    safe_publish_summary(Pub(), state, [FakeConnector], None)
    assert [d["numero"] for d in got[0]["attributes"]["dernieres"]] == [INVOICES[0].number]
    assert got[0]["attributes"]["dernieres"][0]["fournisseur"] == FakeConnector.name


def test_afedim_is_income():
    from openpaperless.connector import Flow
    from openpaperless.connectors.afedim import Afedim

    assert Afedim.flow == Flow.income and Free.flow == Flow.expense


def test_connector_ids_have_no_underscore():
    """L'intégration Home Assistant retrouve l'appareil d'une entité en coupant son identifiant
    unique au premier « _ » : un identifiant de connecteur n'en contient donc jamais."""
    import re

    for cid in CONNECTORS:
        assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", cid), cid


def test_every_connector_declares_its_customer_portal():
    from openpaperless.connectors import CONNECTORS

    assert all(c.portal.startswith("https://") for c in CONNECTORS.values()), [
        c.id for c in CONNECTORS.values() if not c.portal.startswith("https://")
    ]
