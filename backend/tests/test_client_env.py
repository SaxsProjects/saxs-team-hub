"""White-label step 4: the settings file for a new client's Team Hub."""

from scripts.client_env import main


def test_writes_checked_client_settings(tmp_path, capsys):
    out = tmp_path / "acme.env"
    code = main(
        [
            "--name",
            "Acme Salon",
            "--domain",
            "acme.example",
            "--owner-name",
            "Naledi Khumalo",
            "--primary",
            "#aa3366",
            "--out",
            str(out),
        ]
    )
    assert code == 0
    values = dict(line.split("=", 1) for line in out.read_text(encoding="utf-8").splitlines())
    assert values["ROLE_SET"] == "general" and values["OWNER_NAME"] == "Naledi Khumalo"
    assert values["FRONTEND_URL"] == values["CORS_ORIGINS"] == "https://hub.acme.example"
    assert values["SUPPORT_EMAIL"] == "admin@acme.example"
    assert values["FEATURE_INTEGRATIONS"] == values["FEATURE_VOLUNTEER_TASKS"] == "false"
    assert not any(k in values for k in ("DATABASE_URL", "SECRET_KEY", "FIELD_ENCRYPTION_KEY"))  # secrets come from neon_setup
    assert "VITE_API_URL=https://api.acme.example" in capsys.readouterr().out


def test_refuses_a_bad_colour(tmp_path):
    out = tmp_path / "bad.env"
    assert main(["--name", "X", "--domain", "x.example", "--owner-name", "Y", "--primary", "pink", "--out", str(out)]) == 2
    assert not out.exists()
