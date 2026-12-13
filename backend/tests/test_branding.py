"""White-label branding: public, settings-driven, safe defaults."""

import base64

import pytest

from app.config import Settings, get_settings

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")


@pytest.fixture
def brand(monkeypatch):
    def apply(**values):
        s = get_settings().model_copy(update=values)
        monkeypatch.setattr("app.routers.branding.get_settings", lambda: s)
        return s

    return apply


def test_default_branding_is_saxsprojects_and_needs_no_sign_in(client):
    r = client.get("/api/public/branding")
    assert r.status_code == 200
    body = r.json()
    assert body["product_name"] == "Team Hub"
    assert body["colors"] == {"primary": "#0066FF", "primary_hover": "#0052CC", "navy": "#101E35"}
    assert body["logo_full"] is None and body["logo_mark"] is None  # the app's built-in logos
    assert "public" in r.headers["cache-control"]


def test_custom_logos_and_colours(client, brand, tmp_path):
    mark = tmp_path / "mark.png"
    mark.write_bytes(PNG)
    brand(
        company_name="Acme Salon",
        brand_primary="#AA3366",
        brand_logo_mark_path=str(mark),
        brand_logo_full_path=str(tmp_path / "missing.png"),
        support_email="help@acme.example",
    )
    body = client.get("/api/public/branding").json()
    assert body["company_name"] == "Acme Salon" and body["support_email"] == "help@acme.example"
    assert body["colors"]["primary"] == "#AA3366"
    assert body["logo_mark"].startswith("data:image/png;base64,")
    assert body["logo_full"] is None  # a missing file falls back to the built-in logo


def test_logo_that_is_too_big_or_not_an_image_is_ignored(client, brand, tmp_path):
    big = tmp_path / "big.png"
    big.write_bytes(PNG + b"0" * 400_000)
    text = tmp_path / "x.png"
    text.write_bytes(b"<svg onload=alert(1)>")
    brand(brand_logo_full_path=str(big), brand_logo_mark_path=str(text))
    body = client.get("/api/public/branding").json()
    assert body["logo_full"] is None and body["logo_mark"] is None


@pytest.mark.parametrize("bad", ["blue", "#12345", "#GGGGGG", "url(x)", "#0066FF;color:red"])
def test_brand_colours_must_be_hex(bad):
    with pytest.raises(ValueError):
        Settings(brand_primary=bad)


def test_colour_is_normalised():
    assert Settings(brand_navy=" #101e35 ").brand_navy == "#101E35"


def test_documents_use_the_configured_logo(tmp_path):
    s = Settings(brand_logo_full_path=str(tmp_path / "logo.png"))
    assert s.logo_full_file == tmp_path / "logo.png"
    assert Settings().logo_full_file.name == "logo-full.png" and Settings().logo_full_file.exists()
