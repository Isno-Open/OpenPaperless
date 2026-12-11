"""Chaque connecteur a sa documentation, et le README le liste."""

import re
from pathlib import Path

import pytest

from openpaperless.connectors import CONNECTORS

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("connector_id", sorted(CONNECTORS))
def test_connector_is_documented(connector_id):
    page = ROOT / "docs" / "connectors" / f"{connector_id}.md"
    assert page.is_file(), f"docs/connectors/{connector_id}.md manque"
    assert f"`{connector_id}`" in page.read_text(encoding="utf-8"), "la page doit nommer l'identifiant du connecteur"
    assert f"docs/connectors/{connector_id}.md" in (ROOT / "README.md").read_text(encoding="utf-8"), (
        "le tableau du README doit lister le connecteur"
    )


def test_doc_images_exist():
    """Une image citée dans une page de connecteur doit exister dans le dépôt."""
    for page in (ROOT / "docs" / "connectors").glob("*.md"):
        for img in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
            assert (page.parent / img).is_file(), f"{page.name} cite {img}, absente"
