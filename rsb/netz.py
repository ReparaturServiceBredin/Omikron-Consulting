"""Sichere HTTPS-Verbindungen (Update-Prüfung, Server-Verbindung) – auch in der Mac-App.

Die in die Mac-App eingebaute Python-Laufzeit findet die Zertifikatsliste von macOS nicht; jede HTTPS-Anfrage
scheiterte dort mit „CERTIFICATE_VERIFY_FAILED“. Deshalb wird zusätzlich die mitgelieferte Liste von certifi
geladen. Unter Windows/Linux bleiben die Zertifikate des Systems erhalten (z. B. Firmen-Zertifikate).
"""
import ssl
from functools import lru_cache


@lru_cache(maxsize=1)
def ssl_kontext():
    kontext = ssl.create_default_context()  # System-Zertifikate (soweit vorhanden)
    try:
        import certifi
        kontext.load_verify_locations(cafile=certifi.where())
    except (ImportError, OSError, ssl.SSLError):
        pass
    return kontext
