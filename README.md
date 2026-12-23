# Up Next for Files (`service.upnext.files`)

Kodi-Addon: ergänzt [Up Next](https://github.com/im85288/service.upnext) um
Videos, die aus der Dateiansicht gestartet werden und nicht in der Bibliothek
sind. Up Next selbst bleibt unverändert und muss installiert sein.

Dies ist ein eigenständiges Addon, das von SlrG gepflegt wird. Es ist kein Teil von
Up Next. Probleme mit der Suche nach der nächsten Datei bitte
[hier melden](https://github.com/SlrG/service.upnext.files/issues), nicht bei Up Next.

Beim Start eines Videos wird die nächste Folge anhand der Dateinamen gesucht und
über die Signal-Schnittstelle an Up Next gemeldet.

## Erkannte Namen

- `Serie.S01E02.mkv`, `Serie 1x02.mkv`, `S01E01-E02`
- `Folge 2.mkv`, `Episode 2.mkv`, `Staffel 1 Folge 2.mkv`
- `02 - Titel.mkv` (nur wenn genau die nächste Nummer existiert)
- nächster Staffelordner: `Staffel 1` → `Staffel 2`, `Season 01`, `S01`
- ein Ordner pro Folge: `Serie.S01E01/…` → `Serie.S01E02/…`

Optional geht es ohne Folgennummer alphabetisch weiter (Einstellungen).

Bibliotheksvideos und laufende Wiedergabelisten bleiben Up Next überlassen.
Nicht unterstützt: Streams, ISO/DVD/Blu-ray-Strukturen, gestapelte Dateien.

## Tests

    python3 tests/test_addon.py

## Lizenz

GPL-3.0-or-later, siehe [LICENSE.txt](LICENSE.txt).
