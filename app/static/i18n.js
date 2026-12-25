"use strict";
// UI texts. English is the default; German can be picked in the settings.
const I18N = {
  en: {
    "nav.main": "Main navigation", "nav.movies": "Movies", "nav.settings": "Settings",
    "lib.search": "Search movies", "lib.filter_available": "Only with jumpscare data", "lib.filter_todo": "No warnings yet",
    "lib.count_one": "{n} movie", "lib.count": "{n} movies",
    "lib.no_plex": "Can't connect to {server}", "lib.open_settings": "Open settings",
    "lib.no_library": "No movie library found", "lib.none": "No movies found",
    "flag.done": "Warning subtitles created", "flag.ok": "Jumpscare data available",
    "set.title": "Settings", "set.general": "General", "set.ui_language": "Language",
    "set.server": "Media server", "jf.url": "Jellyfin URL", "jf.url_help": "Address of your Jellyfin server, as this container reaches it.",
    "jf.signed_in": "Signed in as {user}", "jf.api_key": "Connected with an API key", "jf.sign_out": "Sign out", "jf.signed_out": "Signed out of Jellyfin",
    "jf.quick": "Sign in with Quick Connect", "jf.quick_help": "No password needed: you confirm a code in a Jellyfin app where you are already signed in.",
    "jf.or": "Or with username and password", "jf.user": "Username", "jf.password": "Password", "jf.password_help": "Only used to sign in, never stored.", "jf.sign_in": "Sign in",
    "jf.code": "Enter this code in Jellyfin under your profile picture → Quick Connect:", "jf.waiting": "Waiting for your confirmation …", "jf.cancel": "Cancel",
    "set.plex_url": "Plex URL", "set.plex_token": "Plex token", "set.path_mappings": "Path mapping",
    "set.path_help": "One line per folder: <code>path in {server}=path in this container</code>, e.g. <code>/data/movies=/movies</code>. Leave empty if both are the same.",
    "set.subs": "Regular subtitles", "set.language": "Subtitle language",
    "set.lang_mode": "Language per movie", "set.lang_fixed": "Same language for all movies", "set.lang_per_movie": "Choose for each movie",
    "det.language": "Subtitle language", "set.sources": "Sources in order",
    "set.sources_help": "Sources: <code>local</code> (file next to the movie), <code>embedded</code> (track inside the movie), <code>opensubtitles</code>.",
    "set.os_key": "OpenSubtitles API key", "set.os_key_help": "Free at opensubtitles.com → Profile → API consumers.",
    "set.os_user": "OpenSubtitles username (optional)", "set.os_pass": "Password (optional)",
    "set.warnings": "Jumpscare warnings", "set.lead": "Countdown (seconds)", "set.template": "Text",
    "set.template_help": "Placeholders: <code>{n}</code> seconds, <code>{SEVERITY}</code>/<code>{Severity}</code> MAJOR/MINOR, <code>{bar}</code> ●●●○○",
    "set.gradient": "Colour gradient in the countdown", "set.color_start": "Colour at the start (5)", "set.color_end": "Colour at the end (1)",
    "set.color_major": "Colour for major jumpscares", "set.color_minor": "Colour for minor jumpscares",
    "set.dialog_alert": "Tint regular subtitles (seconds before)",
    "set.dialog_alert_help": "This many seconds before a jumpscare the regular subtitles turn the end colour, then white again. 0 turns it off.",
    "set.major_only": "Only warn before major jumpscares", "set.top": "Show warnings at the top of the screen",
    "set.auto_offset": "Detect the offset automatically",
    "set.auto_offset_help": "Analyses the movie's audio for sudden loudness jumps and lines them up with the jumpscare times. No need to watch anything.",
    "set.preview_dialog": "I think there's something in the basement.",
    "set.output": "Output file", "set.format": "Format",
    "set.format_srt": "SRT (works everywhere, fewer styles)", "set.format_ass": "ASS (exact colours and position)",
    "set.flag": "Track type",
    "set.flag_forced": "Forced: “English (Forced)”, switched on automatically",
    "set.flag_forced@jellyfin": "Forced: “English - Forced”, can be switched on automatically",
    "set.flag_sdh": "SDH: “English SDH”", "set.flag_sdh@jellyfin": "SDH: “English - Hearing Impaired”", "set.flag_none": "Normal: “English”",
    "set.merge": "Merging", "set.merge_combined": "Combined (one cue at a time, most compatible)", "set.merge_separate": "Separate (overlapping cues)",
    "set.output_help": "Example: <code>The Movie (2020).mkv</code> → <code id=\"filename-example\"></code>. An existing file with that name is backed up as <code>.orig</code>. Plex doesn't allow a custom name for external subtitles, so the track type above is the way to spot it.",
    "set.output_help@jellyfin": "Example: <code>The Movie (2020).mkv</code> → <code id=\"filename-example\"></code>. An existing file with that name is backed up as <code>.orig</code>. The track type above is part of the track name in Jellyfin. Whether forced tracks are switched on automatically depends on your Jellyfin profile (Settings → Subtitles).",
    "set.refresh": "Refresh {server} after saving",
    "set.test": "Test connections", "set.save": "Save", "set.saved": "Settings saved",
    "test.wjs": "whenjumpscare.com", "test.os": "OpenSubtitles",
    "det.close": "Close", "det.loading": "Loading jumpscare data …",
    "det.major": "{n} major", "det.minor": "{n} minor", "det.created": "Created",
    "det.no_data": "If {server} matched the wrong movie, you can enter the TMDB ID from whenjumpscare.com yourself.",
    "det.when": "When it hits", "det.show_all": "Show all timestamps (spoilers!)", "det.sev_major": "MAJOR", "det.sev_minor": "minor",
    "det.offset": "Offset (seconds)", "det.offset_help": "Positive if your version runs later. If you roughly know it, enter it before detecting.",
    "det.tmdb": "TMDB ID", "det.tmdb_help": "Only change this if {server} matched the wrong movie.",
    "det.detect": "Detect", "det.detecting": "Listening …",
    "det.auto": "Detect offset automatically while creating",
    "det.folder": "The movie folder isn't writable inside the container:", "det.folder_help": "Check the volume and the path mapping in the settings.",
    "det.saved_as": "Will be saved as", "det.no_file": "no file",
    "det.btn_warnings": "Jumpscare warnings", "det.btn_both": "Warnings + subtitles",
    "det.btn_warnings_help": "Only the countdown, as its own subtitle track.",
    "det.btn_both_help": "Countdown merged with regular subtitles.",
    "det.remove": "Remove", "det.removed": "Warning subtitles removed", "det.removed_restored": "Removed, original subtitles restored",
    "det.done": "Done!", "det.done_text": "{n} warnings built in.", "det.done_offset": "Offset used: {offset} s.",
    "det.snack_done": "“{title}”: jumpscare subtitles saved",
    "det.only_warnings": "Create warnings only",
    "det.detected": "Detected offset: {offset} s ({confidence}, {matched} of {total} jumpscares match).",
    "det.detect_unsure": "The detection isn't sure. Check the offset before you rely on it.",
    "det.candidates": "Best matches. Pick one to use it:",
    "conf.high": "high confidence", "conf.medium": "medium confidence", "conf.low": "low confidence",
    "dur": "{h} h {m} min",
  },
  de: {
    "nav.main": "Hauptnavigation", "nav.movies": "Filme", "nav.settings": "Einstellungen",
    "lib.search": "Film suchen", "lib.filter_available": "Nur mit Jumpscare-Daten", "lib.filter_todo": "Noch ohne Warnungen",
    "lib.count_one": "{n} Film", "lib.count": "{n} Filme",
    "lib.no_plex": "Keine Verbindung zu {server}", "lib.open_settings": "Einstellungen öffnen",
    "lib.no_library": "Keine Film-Bibliothek gefunden", "lib.none": "Keine Filme gefunden",
    "flag.done": "Warnungs-Untertitel erstellt", "flag.ok": "Jumpscare-Daten verfügbar",
    "set.title": "Einstellungen", "set.general": "Allgemein", "set.ui_language": "Sprache",
    "set.server": "Medienserver", "jf.url": "Jellyfin-URL", "jf.url_help": "Adresse deines Jellyfin-Servers, so wie dieser Container ihn erreicht.",
    "jf.signed_in": "Angemeldet als {user}", "jf.api_key": "Mit API-Key verbunden", "jf.sign_out": "Abmelden", "jf.signed_out": "Von Jellyfin abgemeldet",
    "jf.quick": "Mit Quick Connect anmelden", "jf.quick_help": "Ohne Passwort: Du bestätigst einen Code in einer Jellyfin-App, in der du schon angemeldet bist.",
    "jf.or": "Oder mit Nutzername und Passwort", "jf.user": "Nutzername", "jf.password": "Passwort", "jf.password_help": "Wird nur zum Anmelden benutzt und nie gespeichert.", "jf.sign_in": "Anmelden",
    "jf.code": "Gib diesen Code in Jellyfin unter deinem Profilbild → Quick Connect ein:", "jf.waiting": "Warte auf deine Bestätigung …", "jf.cancel": "Abbrechen",
    "set.plex_url": "Plex-URL", "set.plex_token": "Plex-Token", "set.path_mappings": "Pfad-Zuordnung",
    "set.path_help": "Eine Zeile pro Ordner: <code>Pfad in {server}=Pfad im Container</code>, z.&nbsp;B. <code>/data/movies=/movies</code>. Leer lassen, wenn beide gleich sind.",
    "set.subs": "Normale Untertitel", "set.language": "Untertitel-Sprache",
    "set.lang_mode": "Sprache pro Film", "set.lang_fixed": "Eine Sprache für alle Filme", "set.lang_per_movie": "Für jeden Film wählen",
    "det.language": "Untertitel-Sprache", "set.sources": "Quellen in Reihenfolge",
    "set.sources_help": "Quellen: <code>local</code> (Datei neben dem Film), <code>embedded</code> (Spur im Film), <code>opensubtitles</code>.",
    "set.os_key": "OpenSubtitles API-Key", "set.os_key_help": "Kostenlos unter opensubtitles.com → Profil → API Consumers.",
    "set.os_user": "OpenSubtitles Nutzername (optional)", "set.os_pass": "Passwort (optional)",
    "set.warnings": "Jumpscare-Warnungen", "set.lead": "Countdown (Sekunden)", "set.template": "Text",
    "set.template_help": "Platzhalter: <code>{n}</code> Sekunden, <code>{SEVERITY}</code>/<code>{Severity}</code> MAJOR/MINOR, <code>{bar}</code> ●●●○○",
    "set.gradient": "Farbverlauf im Countdown", "set.color_start": "Farbe am Anfang (5)", "set.color_end": "Farbe am Ende (1)",
    "set.color_major": "Farbe heftige Jumpscares", "set.color_minor": "Farbe leichte Jumpscares",
    "set.dialog_alert": "Normale Untertitel einfärben (Sekunden vorher)",
    "set.dialog_alert_help": "So viele Sekunden vor dem Jumpscare werden auch die normalen Untertitel in der Endfarbe angezeigt, danach wieder weiß. 0 schaltet das aus.",
    "set.major_only": "Nur vor heftigen Jumpscares warnen", "set.top": "Warnungen oben im Bild anzeigen",
    "set.auto_offset": "Versatz automatisch erkennen",
    "set.auto_offset_help": "Sucht in der Tonspur nach plötzlichen Lautstärkesprüngen und gleicht sie mit den Jumpscare-Zeiten ab. Du musst dafür nichts anschauen.",
    "set.preview_dialog": "I think there's something in the basement.",
    "set.output": "Ausgabe-Datei", "set.format": "Format",
    "set.format_srt": "SRT (läuft überall, weniger Stil)", "set.format_ass": "ASS (genaue Farben und Position)",
    "set.flag": "Art der Spur",
    "set.flag_forced": "Forced: „English (Forced)“, wird automatisch eingeschaltet",
    "set.flag_forced@jellyfin": "Forced: „English - Forced“, kann automatisch angehen",
    "set.flag_sdh": "SDH: „English SDH“", "set.flag_sdh@jellyfin": "SDH: „English - Hearing Impaired“", "set.flag_none": "Normal: „English“",
    "set.merge": "Zusammenführen", "set.merge_combined": "Zusammengefasst (eine Zeile pro Moment, am kompatibelsten)", "set.merge_separate": "Getrennt (überlappende Untertitel)",
    "set.output_help": "Beispiel: <code>Der Film (2020).mkv</code> → <code id=\"filename-example\"></code>. Eine vorhandene Datei mit diesem Namen wird als <code>.orig</code> gesichert. Einen freien Namen für die Spur erlaubt Plex bei externen Untertiteln nicht, deshalb erkennst du sie an der Art der Spur.",
    "set.output_help@jellyfin": "Beispiel: <code>Der Film (2020).mkv</code> → <code id=\"filename-example\"></code>. Eine vorhandene Datei mit diesem Namen wird als <code>.orig</code> gesichert. Die Art der Spur steht in Jellyfin im Namen der Spur. Ob Forced-Spuren automatisch angehen, hängt von deinem Jellyfin-Profil ab (Einstellungen → Untertitel).",
    "set.refresh": "{server} nach dem Speichern aktualisieren",
    "set.test": "Verbindungen testen", "set.save": "Speichern", "set.saved": "Einstellungen gespeichert",
    "test.wjs": "whenjumpscare.com", "test.os": "OpenSubtitles",
    "det.close": "Schließen", "det.loading": "Lade Jumpscare-Daten …",
    "det.major": "{n} heftig", "det.minor": "{n} leicht", "det.created": "Erstellt",
    "det.no_data": "Falls {server} den falschen Film erkannt hat, kannst du die TMDB-ID von whenjumpscare.com selbst eintragen.",
    "det.when": "Wann es knallt", "det.show_all": "Alle Zeitpunkte anzeigen (Spoiler!)", "det.sev_major": "HEFTIG", "det.sev_minor": "leicht",
    "det.offset": "Zeitversatz (Sekunden)", "det.offset_help": "Positiv, wenn deine Fassung später dran ist. Falls du ihn ungefähr kennst, trag ihn vor dem Erkennen ein.",
    "det.tmdb": "TMDB-ID", "det.tmdb_help": "Nur ändern, wenn {server} den Film falsch zugeordnet hat.",
    "det.detect": "Erkennen", "det.detecting": "Höre hin …",
    "det.auto": "Versatz beim Erstellen automatisch erkennen",
    "det.folder": "Der Film-Ordner ist im Container nicht beschreibbar:", "det.folder_help": "Prüfe Volume und Pfad-Zuordnung in den Einstellungen.",
    "det.saved_as": "Wird gespeichert als", "det.no_file": "keine Datei",
    "det.btn_warnings": "Jumpscare-Warnungen", "det.btn_both": "Warnungen + Untertitel",
    "det.btn_warnings_help": "Nur der Countdown, als eigene Untertitelspur.",
    "det.btn_both_help": "Countdown zusammen mit den normalen Untertiteln.",
    "det.remove": "Entfernen", "det.removed": "Warnungs-Untertitel entfernt", "det.removed_restored": "Entfernt, ursprüngliche Untertitel wiederhergestellt",
    "det.done": "Fertig!", "det.done_text": "{n} Warnungen eingebaut.", "det.done_offset": "Verwendeter Versatz: {offset} s.",
    "det.snack_done": "„{title}“: Jumpscare-Untertitel gespeichert",
    "det.only_warnings": "Nur Warnungen erstellen",
    "det.detected": "Erkannter Versatz: {offset} s ({confidence}, {matched} von {total} Jumpscares passen).",
    "det.detect_unsure": "Die Erkennung ist sich nicht sicher. Prüf den Versatz, bevor du dich darauf verlässt.",
    "det.candidates": "Beste Treffer. Tippe einen an, um ihn zu übernehmen:",
    "conf.high": "sehr sicher", "conf.medium": "ziemlich sicher", "conf.low": "unsicher",
    "dur": "{h} Std. {m} Min.",
  },
};

const SUB_LANGS = ["en", "de", "fr", "es", "it", "nl", "pt", "pl", "sv", "da", "no", "fi", "cs", "hu", "ro", "el",
  "tr", "ru", "uk", "ja", "ko", "zh", "ar", "he", "hi"];

function langName(code) {
  try { return new Intl.DisplayNames([LANG], { type: "language" }).of(code); } catch { return code; }
}

function langOptions(selected) {
  const codes = SUB_LANGS.includes(selected) || !selected ? SUB_LANGS : [selected, ...SUB_LANGS];
  return codes.map((c) => ({ c, n: langName(c) }))
    .sort((a, b) => a.n.localeCompare(b.n, LANG))
    .map(({ c, n }) => `<option value="${c}" ${c === selected ? "selected" : ""}>${n}</option>`).join("");
}

let SERVER = "plex"; // media server the texts talk about: plex | jellyfin
let LANG = localStorage.getItem("ui_language") || "en";

function t(key, vars = {}) {
  // "key@jellyfin" replaces "key" where Jellyfin works differently
  const find = (k) => (I18N[LANG] && I18N[LANG][k]) ?? I18N.en[k];
  let s = find(`${key}@${SERVER}`) ?? find(key) ?? key;
  for (const [k, v] of Object.entries({ server: SERVER === "jellyfin" ? "Jellyfin" : "Plex", ...vars })) s = s.replaceAll(`{${k}}`, v);
  return s;
}

function applyI18n(root = document) {
  document.documentElement.lang = LANG;
  for (const el of root.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);
  for (const el of root.querySelectorAll("[data-i18n-html]")) el.innerHTML = t(el.dataset.i18nHtml);
  for (const el of root.querySelectorAll("[data-i18n-ph]")) el.placeholder = t(el.dataset.i18nPh);
  for (const el of root.querySelectorAll("[data-i18n-aria]")) el.setAttribute("aria-label", t(el.dataset.i18nAria));
}

function setServer(server) {
  SERVER = server === "jellyfin" ? "jellyfin" : "plex";
  applyI18n();
}

function setLang(lang) {
  LANG = I18N[lang] ? lang : "en";
  localStorage.setItem("ui_language", LANG);
  applyI18n();
}
