"""Selbst-Update der Mac-App: herunterladen, entpacken, prüfen, App austauschen (ohne echten Mac nachgestellt)."""
import shutil
import sys
import zipfile

import pytest

from rsb import update


def _app(ordner, version):
    """Minimale App-Struktur wie aus PyInstaller (…/X.app/Contents/MacOS/X)."""
    app = ordner / "Test-Buchhaltung.app"
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "MacOS" / "Test-Buchhaltung").write_text(version)
    return app


@pytest.fixture
def mac(tmp_path, monkeypatch):
    programme = tmp_path / "Programme"
    app = _app(programme, "alt")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "executable", str(app / "Contents" / "MacOS" / "Test-Buchhaltung"))
    # neue Version als ZIP (wie der Build-Ablauf sie veröffentlicht)
    bau = tmp_path / "bau"
    _app(bau, "neu")
    paket = tmp_path / "Test-Buchhaltung-macOS.zip"
    with zipfile.ZipFile(paket, "w") as z:
        for f in (bau / "Test-Buchhaltung.app").rglob("*"):
            z.write(f, f.relative_to(bau))
    monkeypatch.setattr(update, "herunterladen", lambda info, ziel: shutil.copy(paket, ziel) and ziel)
    monkeypatch.setattr(update, "_entpacken", lambda z, ziel: zipfile.ZipFile(z).extractall(ziel))
    geprueft = []
    monkeypatch.setattr(update, "_signatur_pruefen", lambda a: geprueft.append(a.name))
    return {"app": app, "geprueft": geprueft}


def test_mac_app_tauscht_sich_selbst_aus(mac):
    assert update.ist_mac_app() and update.kann_aktualisieren() and update.paket_name().endswith("-macOS.zip")
    gesichert = []
    update.installieren({"exe_url": "x", "sha_url": "y"}, vor_austausch=lambda: gesichert.append(True))
    binaer = mac["app"] / "Contents" / "MacOS" / "Test-Buchhaltung"
    assert binaer.read_text() == "neu" and gesichert == [True] and mac["geprueft"] == ["Test-Buchhaltung.app"]
    arbeit = mac["app"].parent / ".Test-Buchhaltung-update"
    assert (arbeit / "alte-version.app" / "Contents" / "MacOS" / "Test-Buchhaltung").read_text() == "alt"
    assert not (arbeit / "paket.zip").exists()
    update.alte_versionen_aufraeumen()  # beim nächsten Start
    assert not arbeit.exists()
    assert [p.name for p in mac["app"].parent.iterdir()] == ["Test-Buchhaltung.app"]


def test_mac_fehlerhafte_signatur_laesst_alte_version(mac, monkeypatch):
    def kaputt(app):
        raise update.UpdateFehler("Signaturprüfung fehlgeschlagen")
    monkeypatch.setattr(update, "_signatur_pruefen", kaputt)
    with pytest.raises(update.UpdateFehler, match="Signatur"):
        update.installieren({"exe_url": "x", "sha_url": "y"})
    assert (mac["app"] / "Contents" / "MacOS" / "Test-Buchhaltung").read_text() == "alt"


def test_mac_ohne_schreibrecht_kein_selbst_update(mac, monkeypatch):
    monkeypatch.setattr(update.os, "access", lambda p, m: False)
    assert not update.kann_aktualisieren()
    with pytest.raises(update.UpdateFehler, match="Schreibrecht"):
        update.installieren({"exe_url": "x", "sha_url": "y"})


def test_neueste_version_waehlt_mac_paket(mac, monkeypatch):
    import json
    daten = {"tag_name": "v9.9.9", "body": "", "assets": [
        {"name": "Test-Buchhaltung.exe", "browser_download_url": "https://x/exe"},
        {"name": "Test-Buchhaltung-macOS.zip", "browser_download_url": "https://x/mac"},
        {"name": "Test-Buchhaltung-macOS.zip.sha256", "browser_download_url": "https://x/mac.sha"}]}
    monkeypatch.setattr(update, "API_URL", "https://x/latest")
    monkeypatch.setattr(update, "_abrufen", lambda url, timeout=None: json.dumps(daten).encode())
    info = update.neueste_version()
    assert (info["exe_url"], info["sha_url"]) == ("https://x/mac", "https://x/mac.sha")


def test_ersatzweg_wenn_github_schnittstelle_gesperrt(monkeypatch):
    """GitHub-API meldet „rate limit exceeded“ → Version über die Weiterleitung der Download-Seite ermitteln."""
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/api/latest":
                self.send_response(403); self.end_headers(); self.wfile.write(b"rate limit exceeded")
            elif self.path == "/releases/latest":
                self.send_response(302); self.send_header("Location", "/releases/tag/v9.9.9"); self.end_headers()
            elif self.path in ("/releases/tag/v9.9.9", "/releases/download/v9.9.9/Test-Buchhaltung.exe.sha256"):
                self.send_response(200); self.end_headers(); self.wfile.write(b"ok")
            else:
                self.send_response(404); self.end_headers()

        def log_message(self, *a):
            pass
    s = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    basis = f"http://127.0.0.1:{s.server_address[1]}"
    monkeypatch.setattr(update, "API_URL", basis + "/api/latest")
    monkeypatch.setattr(update, "WEB_BASIS", basis + "/releases")
    try:
        info = update.neueste_version()
        assert info["version"] == "9.9.9"
        assert info["exe_url"] == basis + "/releases/download/v9.9.9/Test-Buchhaltung.exe"
        assert info["sha_url"].endswith("/v9.9.9/Test-Buchhaltung.exe.sha256")
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "platform", "darwin")  # Mac-Datei fehlt in dieser Version
        with pytest.raises(update.UpdateFehler, match="noch keine Mac-App"):
            update.neueste_version()
    finally:
        s.shutdown()
