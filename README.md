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

```yaml
# docker-compose.yml
services:
  plex-scares:
    build: https://github.com/AnalogEnby/plex_scares.git
    container_name: plex-scares
    restart: unless-stopped
    ports:
      - "8765:8765"
    user: "1000:1000"          # dieselbe Benutzer-ID, der deine Film-Ordner gehören
    environment:
      PLEX_URL: "http://192.168.1.10:32400"
      PLEX_TOKEN: "dein-plex-token"
      PATH_MAPPINGS: "/data/movies=/movies"
      OPENSUBTITLES_API_KEY: ""
    volumes:
      - ./config:/config
      - /pfad/zu/deinen/filmen:/movies
```

```bash
docker compose up -d --build
```

Dann im Browser `http://<server>:8765` öffnen. Alle Einstellungen lassen sich auch
in der Web-UI unter **Einstellungen** ändern und mit **Verbindungen testen** prüfen.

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
| `COLOR_MAJOR` / `COLOR_MINOR` | `#FF2D2D` | Farbe für heftige / leichte Jumpscares |
| `MAJOR_ONLY` | `false` | nur vor heftigen Jumpscares warnen |
| `POSITION_TOP` | `false` | Warnungen oben im Bild |
| `OUTPUT_FORMAT` | `srt` | `srt` oder `ass` |
| `FILENAME_SUFFIX` | `.en` | ergibt `Film.en.srt` |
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
* **Zeitversatz:** Die Zeiten auf whenjumpscare.com passen zu einer bestimmten
  Fassung des Films. Kommen die Warnungen zu früh oder zu spät, trag im Film-Dialog
  einen Versatz in Sekunden ein und erstell die Datei neu.
* whenjumpscare.com hat keine offizielle API. Die App liest die öffentlichen
  Filmseiten (wie es auch der Download-Knopf der Seite tut) und speichert sie
  eine Stunde zwischen.

## Entwicklung

```bash
pip install -r requirements.txt pytest
CONFIG_DIR=./config uvicorn app.main:app --reload --port 8765
python -m pytest
```
