"""Test description endpoint"""

import logging

import pytest
from fastapi.testclient import TestClient

LOGGER = logging.getLogger(__name__)


@pytest.mark.parametrize("lang", ["en", "fi"])
def test_get_description(mtlsclient: TestClient, lang: str) -> None:
    """Check getting the description"""
    resp = mtlsclient.get(f"/api/v1/description/{lang}")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["shortname"] == "matrix"
    assert payload["language"] == lang


@pytest.mark.parametrize("lang", ["en", "fi", "sv"])
def test_description_links_the_guide(mtlsclient: TestClient, lang: str) -> None:
    """The guide link points at the public docs site, in the language asked for"""
    resp = mtlsclient.get(f"/api/v2/description/{lang}")
    assert resp.status_code == 200
    assert (
        resp.json()["docs"] == f"https://docs.opendefence.fi/{lang}/guides/matrix-guide"
    )


def test_description_follows_docs_base_url(
    mtlsclient: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A deployment with its own copy of the docs gets a link to that copy"""
    monkeypatch.setattr(
        "matrixrmapi.config.DOCS_BASE_URL", "https://docs.island.example"
    )
    resp = mtlsclient.get("/api/v2/description/sv")
    assert resp.json()["docs"] == "https://docs.island.example/sv/guides/matrix-guide"
