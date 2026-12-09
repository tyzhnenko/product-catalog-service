# ruff: noqa: S101, D100, D101, D102, D103
"""The one-shot migrate entrypoint connects the way the app does, with escaped credentials."""

from src import migrate


def test_migrates_with_the_escaped_connection_string_of_the_app_settings(monkeypatch):
    monkeypatch.setenv("APP_DB__HOST", "mongodb")
    monkeypatch.setenv("APP_DB__PORT", "27017")
    monkeypatch.setenv("APP_DB__DATABASE", "product_catalog")
    monkeypatch.setenv("APP_DB__USER", "app:user")
    monkeypatch.setenv("APP_DB__PASSWORD", "p@ss/w%rd")
    monkeypatch.setenv("APP_DB__AUTH_SOURCE", "product_catalog")
    calls = []
    monkeypatch.setattr(migrate, "migrations", lambda args: calls.append(args))
    monkeypatch.setattr(migrate.sys, "argv", ["migrate"])

    migrate.main()

    assert calls == [
        [
            "migrate",
            "-uri",
            "mongodb://app%3Auser:p%40ss%2Fw%25rd@mongodb:27017/product_catalog?authSource=product_catalog",
            "-db",
            "product_catalog",
            "-p",
            "migrations",
            "--no-use-transaction",
        ]
    ]
