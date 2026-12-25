"""Backend messages in English (default) and German."""
from __future__ import annotations

MESSAGES: dict[str, dict[str, str]] = {
    # Plex
    "plex.not_configured": {
        "en": "Plex URL and Plex token must be set in the settings.",
        "de": "Plex-URL und Plex-Token müssen in den Einstellungen gesetzt sein."},
    "plex.unauthorized": {"en": "Plex rejected the token (401).", "de": "Plex lehnt den Token ab (401)."},
    # Jellyfin
    "jf.not_configured": {
        "en": "Sign in to Jellyfin in the settings first.",
        "de": "Melde dich zuerst in den Einstellungen bei Jellyfin an."},
    "jf.unauthorized": {
        "en": "Jellyfin no longer accepts the sign-in (401). Sign in again in the settings.",
        "de": "Jellyfin akzeptiert die Anmeldung nicht mehr (401). Melde dich in den Einstellungen neu an."},
    "jf.login_failed": {"en": "Wrong username or password, or the account is locked.",
                        "de": "Nutzername oder Passwort falsch, oder das Konto ist gesperrt."},
    "jf.no_url": {"en": "Enter the Jellyfin URL first.", "de": "Trag zuerst die Jellyfin-URL ein."},
    "jf.no_server": {"en": "There is no Jellyfin server at this URL.",
                     "de": "Unter dieser URL antwortet kein Jellyfin-Server."},
    "jf.redirect": {"en": "The Jellyfin URL redirects to {url}. Enter that address instead.",
                    "de": "Die Jellyfin-URL leitet auf {url} weiter. Trag stattdessen diese Adresse ein."},
    "jf.quick_disabled": {"en": "Quick Connect is turned off on this Jellyfin server.",
                          "de": "Quick Connect ist auf diesem Jellyfin-Server ausgeschaltet."},
    "jf.quick_expired": {"en": "The code has expired. Start again.",
                         "de": "Der Code ist abgelaufen. Starte noch einmal."},
    # both servers
    "server.unreachable": {"en": "Cannot reach {server}: {error}", "de": "{server} nicht erreichbar: {error}"},
    "server.movie_not_found": {"en": "Movie not found", "de": "Film nicht gefunden"},
    "server.sections_found": {"en": "{n} movie library(s) found", "de": "{n} Film-Bibliothek(en) gefunden"},
    # whenjumpscare
    "wjs.not_found": {
        "en": "whenjumpscare.com has no entry for TMDB ID {tmdb_id}",
        "de": "Kein Eintrag auf whenjumpscare.com für TMDB-ID {tmdb_id}"},
    "wjs.unreachable": {"en": "Cannot reach whenjumpscare.com: {error}",
                        "de": "whenjumpscare.com nicht erreichbar: {error}"},
    "wjs.available": {"en": "{n} movies with jumpscare data", "de": "{n} Filme mit Jumpscare-Daten"},
    "wjs.no_tmdb": {"en": "The media server has no TMDB ID for this movie.", "de": "Der Medienserver liefert keine TMDB-ID für diesen Film."},
    "wtj.not_found": {"en": "wheresthejump.com has no entry for “{title}”",
                      "de": "Kein Eintrag auf wheresthejump.com für „{title}“"},
    "wtj.unreachable": {"en": "Cannot reach wheresthejump.com: {error}",
                        "de": "wheresthejump.com nicht erreichbar: {error}"},
    "wtj.wait": {"en": "wheresthejump.com asks for a pause between requests, waiting {seconds} s …",
                 "de": "wheresthejump.com möchte Pausen zwischen Anfragen, warte {seconds} s …"},
    "wtj.available": {"en": "{n} movies with jumpscare data", "de": "{n} Filme mit Jumpscare-Daten"},
    "wtj.pending": {"en": "Movie list is being loaded in the background", "de": "Filmliste wird im Hintergrund geladen"},
    "scares.none_anywhere": {"en": "None of the jumpscare sources knows this movie.",
                             "de": "Keine der Jumpscare-Quellen kennt diesen Film."},
    "job.load_scares_from": {"en": "Loading jumpscare times from {source} …",
                             "de": "Lade Jumpscare-Zeiten von {source} …"},
    "job.scares_source": {"en": "Jumpscare times from {source}", "de": "Jumpscare-Zeiten von {source}"},
    # OpenSubtitles
    "os.no_key": {"en": "No OpenSubtitles API key set (settings).",
                  "de": "Kein OpenSubtitles-API-Key eingetragen (Einstellungen)."},
    "os.key_ok": {"en": "API key works", "de": "API-Key funktioniert"},
    "os.key_missing": {"en": "No API key set", "de": "Kein API-Key eingetragen"},
    "os.login_failed": {"en": "OpenSubtitles login failed ({status}), continuing anonymously",
                        "de": "OpenSubtitles-Login fehlgeschlagen ({status}), versuche anonym weiter"},
    "os.search_failed": {"en": "OpenSubtitles search failed: HTTP {status} {body}",
                         "de": "OpenSubtitles-Suche fehlgeschlagen: HTTP {status} {body}"},
    "os.picked": {"en": "OpenSubtitles: “{name}”", "de": "OpenSubtitles: „{name}“"},
    "os.picked_exact": {"en": "OpenSubtitles: “{name}” (exact match for your file)",
                        "de": "OpenSubtitles: „{name}“ (passt exakt zur Datei)"},
    "os.download_refused": {"en": "OpenSubtitles refused the download: HTTP {status} {body}",
                            "de": "OpenSubtitles-Download abgelehnt: HTTP {status} {body}"},
    "os.remaining": {"en": "OpenSubtitles: {n} downloads left today",
                     "de": "OpenSubtitles: noch {n} Downloads heute übrig"},
    "os.no_link": {"en": "OpenSubtitles returned no download link",
                   "de": "OpenSubtitles hat keinen Download-Link geliefert"},
    # Sources
    "src.local": {"en": "Existing file {name}", "de": "Vorhandene Datei {name}"},
    "src.local_none": {"en": "No matching subtitle file next to the movie",
                       "de": "Keine passende Untertiteldatei neben dem Film gefunden"},
    "src.embedded_search": {"en": "Looking for an embedded text subtitle track …",
                            "de": "Suche eingebettete Text-Untertitelspur im Film …"},
    "src.embedded": {"en": "Embedded subtitle track", "de": "Eingebettete Untertitelspur"},
    "src.embedded_none": {"en": "No embedded text subtitle track found",
                          "de": "Keine eingebettete Text-Untertitelspur gefunden"},
    "src.os_search": {"en": "Searching OpenSubtitles …", "de": "Suche auf OpenSubtitles …"},
    "src.os_none": {"en": "Nothing found on OpenSubtitles", "de": "Auf OpenSubtitles nichts gefunden"},
    "src.warnings_only": {"en": "none (warnings only)", "de": "keine (nur Warnungen)"},
    # Job
    "job.load_movie": {"en": "Loading movie from {server} …", "de": "Lade Film aus {server} …"},
    "job.no_file": {"en": "{server} knows no file for this movie.", "de": "{server} kennt keine Datei zu diesem Film."},
    "job.folder": {
        "en": "Folder {folder} is not reachable or not writable inside the container. "
              "Check the volume and the path mapping in the settings.",
        "de": "Ordner {folder} ist im Container nicht erreichbar oder nicht beschreibbar. "
              "Prüfe das Volume und die Pfad-Zuordnung in den Einstellungen."},
    "job.no_tmdb": {"en": "The media server has no TMDB ID for this movie. Enter it manually.",
                    "de": "Der Medienserver liefert keine TMDB-ID für diesen Film. Trage sie manuell ein."},
    "job.load_scares": {"en": "Loading jumpscare times from whenjumpscare.com …",
                        "de": "Lade Jumpscare-Zeiten von whenjumpscare.com …"},
    "job.no_scares": {"en": "whenjumpscare.com has no timestamped jumpscares for this movie.",
                      "de": "whenjumpscare.com hat für diesen Film keine Jumpscares mit Zeitstempel."},
    "job.scares_found": {"en": "{n} jumpscares found ({major} major, {minor} minor)",
                         "de": "{n} Jumpscares gefunden ({major} heftige, {minor} leichte)"},
    "job.backup": {"en": "Existing file backed up as {name}", "de": "Vorhandene Datei gesichert als {name}"},
    "job.no_subs": {
        "en": "No matching subtitles found. You can still create the file with jumpscare warnings only.",
        "de": "Keine passenden Untertitel gefunden. Du kannst die Datei auch nur mit den "
              "Jumpscare-Warnungen erstellen."},
    "job.subs": {"en": "Subtitles: {source} ({n} lines)", "de": "Untertitel: {source} ({n} Zeilen)"},
    "job.merge": {"en": "Merging subtitles and countdown warnings …",
                  "de": "Füge Untertitel und Countdown-Warnungen zusammen …"},
    "job.warnings": {"en": "Building countdown warnings …", "de": "Erstelle Countdown-Warnungen …"},
    "job.saved": {"en": "Saved: {path}", "de": "Gespeichert: {path}"},
    "job.refresh": {"en": "{server} is refreshing the movie, the subtitles will show up in a moment",
                    "de": "{server} aktualisiert den Film, die Untertitel erscheinen gleich"},
    "job.refresh_failed": {"en": "{server} refresh failed: {error}", "de": "{server}-Aktualisierung fehlgeschlagen: {error}"},
    "job.error": {"en": "Error: {error}", "de": "Fehler: {error}"},
    "job.old_removed": {"en": "Removed old file: {name}", "de": "Alte Datei entfernt: {name}"},
    "job.restored": {"en": "Restored original file: {name}", "de": "Ursprüngliche Datei wiederhergestellt: {name}"},
    "job.not_found": {"en": "Job not found", "de": "Job nicht gefunden"},
    # Offset detection
    "off.start": {"en": "Analysing the audio track to find the offset (this can take a minute) …",
                  "de": "Analysiere die Tonspur, um den Versatz zu finden (kann eine Minute dauern) …"},
    "off.result": {"en": "Detected offset: {offset} s (confidence: {confidence}, {matched} of {total} jumpscares match)",
                   "de": "Erkannter Versatz: {offset} s (Sicherheit: {confidence}, {matched} von {total} Jumpscares passen)"},
    "off.used": {"en": "Using detected offset {offset} s", "de": "Verwende erkannten Versatz {offset} s"},
    "off.unsure": {"en": "Detection is unsure, keeping manual offset {offset} s",
                   "de": "Erkennung ist unsicher, behalte manuellen Versatz {offset} s"},
    "off.failed": {"en": "Offset detection failed: {error}", "de": "Versatz-Erkennung fehlgeschlagen: {error}"},
    "conf.high": {"en": "high", "de": "hoch"},
    "conf.medium": {"en": "medium", "de": "mittel"},
    "conf.low": {"en": "low", "de": "niedrig"},
    "net.error": {"en": "Connection error: {error}", "de": "Verbindungsfehler: {error}"},
}


def tr(lang: str, key: str, **kw) -> str:
    entry = MESSAGES.get(key)
    if not entry:
        return key
    text = entry.get(lang) or entry["en"]
    try:
        return text.format(**kw)
    except (KeyError, IndexError):
        return text


class AppError(Exception):
    """An error with a translatable message."""

    def __init__(self, key: str, **kw):
        super().__init__(tr("en", key, **kw))
        self.key = key
        self.kw = kw

    def text(self, lang: str) -> str:
        return tr(lang, self.key, **self.kw)


def error_text(e: Exception, lang: str) -> str:
    return e.text(lang) if isinstance(e, AppError) else str(e)
