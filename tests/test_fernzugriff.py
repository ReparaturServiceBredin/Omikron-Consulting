"""Verbindung der lokalen App mit einem zentralen Server („Link einfügen“)."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from conftest import post
from rsb import fernzugriff


@pytest.fixture
def server():
    """Kleiner Ersatz-Server, der wie die Buchhaltung auf /version antwortet."""
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/version":
                inhalt = json.dumps({"version": "9.8.7"}).encode()
                self.send_response(200)
            else:
                inhalt = b"nein"
                self.send_response(404)
            self.send_header("Content-Length", str(len(inhalt)))
            self.end_headers()
            self.wfile.write(inhalt)

        def log_message(self, *a):
            pass
    s = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()


def test_adresse_normalisieren():
    assert fernzugriff.normalisieren(" buchhaltung.beispiel.de/ ") == "https://buchhaltung.beispiel.de"
    assert fernzugriff.normalisieren("https://x.example.com/login?a=1") == "https://x.example.com"
    assert fernzugriff.normalisieren("http://localhost:5000") == "http://localhost:5000"
    for falsch in ("", "http://beispiel.de", "ftp://x.de", "https://user:pw@x.de"):
        with pytest.raises(fernzugriff.VerbindungsFehler):
            fernzugriff.normalisieren(falsch)


def test_testen_und_speichern(server, tmp_path):
    assert fernzugriff.testen(server) == "9.8.7"
    with pytest.raises(fernzugriff.VerbindungsFehler, match="nicht erreichbar"):
        fernzugriff.testen("http://127.0.0.1:1")
    assert fernzugriff.laden(tmp_path) is None
    fernzugriff.speichern(tmp_path, server, "9.8.7")
    assert fernzugriff.laden(tmp_path) == server
    fernzugriff.trennen(tmp_path)
    assert fernzugriff.laden(tmp_path) is None


def test_einstellungsseite_verbinden_und_trennen(client, app, server):
    seite = client.get("/einstellungen/server").get_data(as_text=True)
    assert "Adresse des Servers" in seite and "Sicherung dieses Geräts herunterladen" in seite
    r = client.post("/einstellungen/server/testen", data={"csrf": "test-token", "server_url": server})
    assert r.get_json() == {"ok": True, "version": "9.8.7"}
    r = post(client, "/einstellungen/server/verbinden", server_url="https://gibt-es-nicht.invalid")
    assert r.status_code == 302 and fernzugriff.laden(app.config["DATEN"]) is None
    r = post(client, "/einstellungen/server/verbinden", server_url=server)
    assert r.status_code == 302 and fernzugriff.laden(app.config["DATEN"]) == server
    start = client.get("/").get_data(as_text=True)
    assert "lokale Archiv" in start and server in start  # Hinweis auf jeder Seite
    post(client, "/einstellungen/server/trennen")
    assert fernzugriff.laden(app.config["DATEN"]) is None
    assert "lokale Archiv" not in client.get("/").get_data(as_text=True)


def test_sicherung_fuer_umzug(client):
    r = client.get("/einstellungen/server/sicherung")
    assert r.status_code == 200 and r.data[:2] == b"PK"
    assert "Umzug-backup_" in r.headers["Content-Disposition"]


def test_im_archivmodus_keine_hintergrundaufgaben(tmp_path, monkeypatch):
    """Mit Server verbunden: lokal laufen keine automatischen Rechnungen/Mahnläufe (sonst doppelt)."""
    from rsb import __main__ as start
    monkeypatch.setenv("RSB_DATEN", str(tmp_path))
    fernzugriff.speichern(tmp_path, "https://buchhaltung.example.com")
    aufrufe = []
    monkeypatch.setattr(start, "hintergrund_starten", lambda app: aufrufe.append(1))
    monkeypatch.setattr(start, "serve", lambda *a, **k: None)
    monkeypatch.setattr(start, "log_einrichten", lambda daten: tmp_path / "test.log")  # globales Logging unberührt
    monkeypatch.setattr(start.update, "ist_exe", lambda: False)
    geoeffnet = []
    monkeypatch.setattr(start.fenster, "oeffnen", lambda adresse, modus=None: geoeffnet.append(adresse))
    monkeypatch.setattr(start.fenster, "symbol_anzeigen", lambda *a, **k: False)
    monkeypatch.setattr(start.threading, "Timer", lambda s, f: type("T", (), {"start": lambda self: f()})())
    monkeypatch.setenv("RSB_PORT", "5987")
    monkeypatch.setattr(start, "port_belegt", lambda h, p: False)

    class Thread:  # Webserver-Thread sofort „beendet“
        def __init__(self, *a, **k):
            pass

        def start(self):
            pass

        def is_alive(self):
            return False
    monkeypatch.setattr(start.threading, "Thread", Thread)
    start.main()
    assert aufrufe == [] and geoeffnet == ["https://buchhaltung.example.com"]
