"""HTTPS-Prüfung: Zertifikatsliste von certifi wird zusätzlich geladen (Mac-App), Netztest-Schalter."""
import ssl

from rsb import netz, update


def test_ssl_kontext_prueft_zertifikate_und_nutzt_certifi(monkeypatch):
    import certifi
    netz.ssl_kontext.cache_clear()
    geladen = []
    echt = ssl.SSLContext.load_verify_locations
    monkeypatch.setattr(ssl.SSLContext, "load_verify_locations",
                        lambda self, cafile=None, **k: (geladen.append(cafile), echt(self, cafile=cafile, **k))[1])
    k = netz.ssl_kontext()
    assert k.verify_mode == ssl.CERT_REQUIRED and k.check_hostname
    assert certifi.where() in geladen
    netz.ssl_kontext.cache_clear()


def test_netztest_meldet_ergebnis(monkeypatch, capsys):
    from rsb import __main__ as start
    monkeypatch.setattr(update, "verbindung_pruefen", lambda: "https://github.com/x/releases/tag/v9.9.9")
    assert start.netztest() == 0 and "NETZTEST OK" in capsys.readouterr().out

    def fehler():
        raise update.UpdateFehler("Update-Server nicht erreichbar: CERTIFICATE_VERIFY_FAILED")
    monkeypatch.setattr(update, "verbindung_pruefen", fehler)
    assert start.netztest() == 1 and "CERTIFICATE_VERIFY_FAILED" in capsys.readouterr().out
