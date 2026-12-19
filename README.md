# Plex Scares

Eine kleine Web-App im Docker-Container, die für Filme aus deiner Plex-Bibliothek
**englische Untertitel mit eingebauten Jumpscare-Warnungen** erstellt.

* Film in der Web-UI auswählen, einen Knopf drücken, fertig.
* Die Jumpscare-Zeiten kommen von [whenjumpscare.com](https://www.whenjumpscare.com).
* Die normalen Untertitel kommen (in dieser Reihenfolge, einstellbar)
  1. aus einer vorhandenen Datei neben dem Film (`Film.en.srt`),
  2. aus einer eingebetteten Text-Untertitelspur im Film,
  3. von [OpenSubtitles.com](https://www.opensubtitles.com) (kostenloser API-Key nötig).
* Statt eines einzelnen Hinweises gibt es einen **Countdown**: 5 Sekunden vorher
  steht im Bild `MAJOR JUMPSCARE IN 5`, dann `4`, `3`, `2`, `1`, **in Rot**, während die
  normalen Untertitel weiß bleiben.
* Die fertige Datei landet neben dem Film als `Filmname.en.srt`, damit Plex sie
  automatisch zuordnet. Danach stößt die App in Plex eine Aktualisierung des Films an.

## Installation

Fertige Images liegen in der GitHub Container Registry:
`ghcr.io/analogenby/plex_scares` (für amd64 und arm64).

| Tag | Inhalt |
| --- | --- |
| `latest` | neuestes Release |
| `1.2.3`, `1.2`, `1` | bestimmte Version |
| `edge` | aktueller Stand von `main` |

### Mit Arcane oder Docker Compose

Nimm die [`docker-compose.yml`](docker-compose.yml) aus diesem Repo als Projekt und
trag die Werte aus [`.env.example`](.env.example) als Umgebungsvariablen ein
(in Arcane im Projekt unter *Environment*, sonst als `.env` daneben). Wichtig sind
`PLEX_URL`, `PLEX_TOKEN`, `MOVIES_PATH`, `PATH_MAPPINGS` und `PUID`/`PGID`.

`PUID`/`PGID` sind die Benutzer- und Gruppen-ID, der deine Film-Ordner gehören
(auf dem Host `id -u` und `id -g`). Der Container läuft mit diesen Rechten, damit er
die Untertitel neben die Filme schreiben darf.

Dann im Browser `http://<server>:8765` öffnen. Alle Einstellungen lassen sich auch
in der Web-UI unter **Einstellungen** ändern und mit **Verbindungen testen** prüfen.

Da das Repo privat ist, ist auch das Image privat. Arcane braucht dafür Zugriff auf
deine GHCR-Registry (Benutzername + Personal Access Token mit `read:packages`).

### Pfad-Zuordnung

Plex und dieser Container sehen deine Filme oft unter verschiedenen Pfaden.
Beispiel: Plex kennt `/data/movies/Alien (1979)/Alien (1979).mkv`, im Container ist
der Ordner unter `/movies` eingebunden. Dann trägst du ein:

```
/data/movies=/movies
```

Mehrere Ordner: eine Zeile pro Zuordnung. Auch Windows-Pfade gehen
(`D:\Filme=/movies`). Der Container braucht **Schreibrechte** im Film-Ordner.

### Plex-Token

So findest du ihn: in Plex Web bei einem Film auf **⋯ → Medieninfo → XML anzeigen**
klicken. In der Adresszeile steht am Ende `X-Plex-Token=…`.

### OpenSubtitles

Nur nötig, wenn neben dem Film noch keine englischen Untertitel liegen und auch
keine im Film eingebettet sind. Account auf opensubtitles.com anlegen, unter
**Profil → API Consumers** einen API-Key erstellen. Ohne Login sind nur wenige
Downloads pro Tag möglich, mit Nutzername und Passwort mehr.

## Einstellungen

| Variable | Standard | Bedeutung |
| --- | --- | --- |
| `PLEX_URL` | `http://plex:32400` | Adresse deines Plex-Servers |
| `PLEX_TOKEN` | | Plex-Token |
| `PATH_MAPPINGS` | | `Plex-Pfad=Container-Pfad`, mehrere mit Zeilenumbruch oder `;` |
| `OPENSUBTITLES_API_KEY` | | API-Key von opensubtitles.com |
| `OPENSUBTITLES_USERNAME` / `_PASSWORD` | | optional, für mehr Downloads |
| `SUBTITLE_SOURCES` | `local,embedded,opensubtitles` | Quellen und Reihenfolge |
| `SUBTITLE_LANGUAGE` | `en` | Sprache der normalen Untertitel |
| `LEAD_SECONDS` | `5` | Länge des Countdowns |
| `WARNING_TEMPLATE` | `{SEVERITY} JUMPSCARE IN {n}` | Text; Platzhalter `{n}`, `{SEVERITY}`, `{Severity}`, `{severity}`, `{bar}` |
| `GRADIENT` | `true` | Countdown-Farbe läuft von `COLOR_START` (bei 5) nach `COLOR_END` (bei 1) |
| `COLOR_START` / `COLOR_END` | `#FFA03C` / `#C8102E` | Orange → Blutrot |
| `COLOR_MAJOR` / `COLOR_MINOR` | `#FF2D2D` | feste Farben, wenn `GRADIENT=false` |
| `DIALOG_ALERT_SECONDS` | `2` | so viele Sekunden vor dem Jumpscare werden auch die normalen Untertitel rot, danach wieder weiß (0 = aus) |
| `MAJOR_ONLY` | `false` | nur vor heftigen Jumpscares warnen |
| `POSITION_TOP` | `false` | Warnungen oben im Bild, normale Untertitel bleiben unten |
| `OUTPUT_FORMAT` | `srt` | `srt` oder `ass` |
| `FILENAME_SUFFIX` | `.en` | ergibt `Film.en.srt`; `.en.sdh` erscheint in Plex als „English SDH“ |
| `MERGE_MODE` | `combined` | `combined` (keine Überlappungen) oder `separate` |
| `REFRESH_PLEX` | `true` | Plex nach dem Speichern aktualisieren |

### Gut zu wissen

* **Vorhandene Untertitel gehen nicht verloren.** Liegt schon eine `Film.en.srt` da,
  wird sie als `Film.en.srt.orig` gesichert und als Quelle benutzt. Über
  **Entfernen** in der Web-UI wird sie wiederhergestellt.
* **Rote Schrift:** SRT-Dateien bekommen `<font color>`-Tags. Plex Web, die meisten
  Smart-TV-Apps und Android zeigen die Farbe an. Falls ein Gerät die Farbe ignoriert,
  stell auf `ASS` um; dann rendert Plex die Untertitel selbst, Farbe und Position
  stimmen garantiert (dafür muss der Server dabei eventuell transkodieren).
* **Warnungen oben:** In SRT nutzt die App dafür das Kennzeichen `{\an8}`. Plex Web und viele
  Apps beachten es, einige Geräte (z. B. Roku, manche Android-TV-Apps) nicht. Dann hilft
  das Format `ASS`.
* **Spur-Name in Plex:** Einen freien Namen erlaubt Plex bei externen Untertiteln nicht.
  Mit der Endung `.en.sdh` heißt die Spur „English SDH“ und ist so leicht zu erkennen.
  Ändert sich Name oder Format, löscht die App beim nächsten Erstellen ihre alte Datei.
* **Zeitversatz:** Die Zeiten auf whenjumpscare.com passen zu einer bestimmten
  Fassung des Films. Kommen die Warnungen zu früh oder zu spät, trag im Film-Dialog
  einen Versatz in Sekunden ein und erstell die Datei neu.
* whenjumpscare.com hat keine offizielle API. Die App liest die öffentlichen
  Filmseiten (wie es auch der Download-Knopf der Seite tut) und speichert sie
  eine Stunde zwischen.

## Releases

Ein neues Release mit Docker-Image entsteht auf einem von zwei Wegen:

* **Tag pushen:** `git tag v1.2.0 && git push origin v1.2.0`
* **Von Hand:** auf GitHub unter *Actions → Test, Docker-Image & Release → Run workflow*
  die Version (z. B. `1.2.0`) eintragen.

Die Action führt die Tests aus, baut das Image für amd64 und arm64, schiebt es als
`1.2.0`, `1.2`, `1` und `latest` nach GHCR und legt ein GitHub-Release mit
automatischen Release-Notes an. Jeder Push auf `main` aktualisiert außerdem `edge`.

## Entwicklung

```bash
pip install -r requirements.txt pytest
CONFIG_DIR=./config uvicorn app.main:app --reload --port 8765
python -m pytest
```
