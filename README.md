<p align="center"><img src="app/static/icon.svg" width="96" alt=""></p>

<h1 align="center">Plex Scares</h1>

<p align="center"><b>Jumpscare countdown subtitles for Plex and Jellyfin.</b><br>
Know a scare is coming without spoiling the movie.</p>

---

Plex Scares is a small self-hosted web app. Pick a movie from your Plex or Jellyfin library,
press a button, and it writes a subtitle file next to the movie that counts down
to every jumpscare:

<p align="center"><img src="docs/images/countdown.webp" width="720" alt="A scene from Night of the Living Dead with the subtitle MAJOR JUMPSCARE IN 5 counting down to 1, fading from orange to blood red"></p>

Your media server picks the file up automatically, so the warnings work in every Plex and Jellyfin app:
TV, phone, web.

## Features

- **Plex or Jellyfin**, switchable in the settings. Sign in to Jellyfin with Quick Connect or your password.
- **One click per movie** in a Material 3 web UI (light and dark, English and German).
- **Jumpscare times from [whenjumpscare.com](https://www.whenjumpscare.com)**, the community
  database of jumpscare timestamps. Movies are matched through the TMDB ID that your media server already knows,
  and the library view shows which of your movies have data. Movies that aren't there are looked up
  on [wheresthejump.com](https://wheresthejump.com) as a fallback (matched by title and year, verified
  through the IMDb ID). The generated subtitles look exactly the same, whichever source the times come from.
- **A real countdown** instead of a single notice, with a colour gradient from orange to blood red.
  Optionally the regular subtitles turn red for the last two seconds and go back to white after the scare.
- **Two modes**
  - *Jumpscare warnings*: only the countdown, as its own subtitle track.
  - *Warnings + subtitles*: the countdown merged with regular subtitles, so you only need one track.
    Regular subtitles come from a file next to the movie, a text track inside the movie,
    or [OpenSubtitles.com](https://www.opensubtitles.com).
- **Automatic offset detection.** Digital releases often run a few seconds off. Plex Scares listens
  to the movie's audio track for sudden, unusually striking sounds and lines them up with the known jumpscare
  times, so you don't have to get scared once to find the right offset.
- **Subtitle language** of your choice (25 languages): one fixed language for all movies, or pick it
  per movie.
- **Plex-friendly files.** ASS (exact colours, warnings at the top, dialogue at the bottom) or SRT.
  Saved as `Movie.en.forced.ass` by default, so Plex labels it *English (Forced)* and turns it on
  automatically. An existing subtitle file with the same name is backed up and restored when you remove
  the warnings.

## Screenshots

**Your library.** A bolt marks movies with jumpscare data, a check mark those that already have warnings.

<img src="docs/images/library.webp" alt="Library view with movie posters, search and filters">

**One movie.** See when it gets scary without spoilers, adjust the offset and create the subtitles.

<img src="docs/images/movie.webp" alt="Movie dialog with a jumpscare timeline, offset field and the buttons Jumpscare warnings and Warnings + subtitles">

<details>
<summary><b>More: warning style and phone view</b></summary>

Text, length and colours of the countdown, with a live preview:

<img src="docs/images/settings.webp" width="720" alt="Settings for the jumpscare warnings with a live preview">

On the phone, in the light theme:

<img src="docs/images/phone-library.webp" width="320" alt="Library view on a phone"> <img src="docs/images/phone-movie.webp" width="320" alt="Movie dialog on a phone">

</details>

<sub>Screenshots show a demo library with placeholder posters. Film scene: *Night of the Living Dead* (1968), public domain.</sub>

## Quick start

Images for `linux/amd64` and `linux/arm64` are published to the GitHub Container Registry:

| Tag | What it is |
| --- | --- |
| `latest` | latest release |
| `1.2.3`, `1.2`, `1` | a specific version |
| `edge` | current state of `main` |

1. Take [`docker-compose.yml`](docker-compose.yml) and [`.env.example`](.env.example)
   (rename it to `.env`), or paste both into Arcane, Portainer, Dockge or similar.
2. Fill in at least `MOVIES_PATH` and `PUID`/`PGID`, plus `PLEX_TOKEN` for Plex or
   `MEDIA_SERVER=jellyfin` for Jellyfin.
3. `docker compose up -d`, then open `http://<your-server>:8765`.
4. For Jellyfin: sign in under **Settings → Media server**.
5. Go to **Settings → Test connections**.

Everything can also be changed in the web UI later. Settings are stored in `/config/settings.json`.

### Movie folders and path mapping

Plex Scares writes the subtitle file next to the movie, so it needs **write access** to your
movie folders.

The easiest setup: mount your movie folders at the **same paths** your Plex or Jellyfin container uses.
If Plex has `- /mnt/media/movies:/movies`, give Plex Scares exactly the same line. Then no path
mapping is needed, and any number of folders works.

If the paths differ, add one line per folder under **Settings → Path mapping**
(or `PATH_MAPPINGS`): `<path as Plex/Jellyfin sees it>=<path in this container>`, for example
`/data/movies=/movies`. Windows paths work too (`D:\Movies=/movies`).

`PUID`/`PGID` should be the user and group that own your movie folders (`id -u` and `id -g`
on the host). The container drops to that user, so the new files belong to it.

### Plex URL and token

- Plex on the same host (also with `network_mode: host`): `http://host.docker.internal:32400`
  (the compose file already maps that name to the host).
- Plex elsewhere: `http://<ip>:32400`.
- Token: in Plex Web open any movie, **⋯ → Get Info → View XML**. The URL ends in
  `X-Plex-Token=…`. See [Plex's guide](https://support.plex.tv/articles/204059436-finding-an-authentication-token-x-plex-token/).

### Jellyfin

Under **Settings → Media server** pick *Jellyfin*, enter the URL and sign in:

- **Quick Connect:** you get a code and confirm it in a Jellyfin app where you are already signed in
  (profile picture → Quick Connect).
- **Username and password:** only used to sign in. Plex Scares stores the access token, not the password.
- Or set `JELLYFIN_API_KEY` (Jellyfin Dashboard → API Keys) and skip the sign-in.

URL on the same host: `http://host.docker.internal:8096`. With an admin account or an API key new
subtitles show up right away. With a normal account Jellyfin looks at the folder after about a minute.
Tested with Jellyfin 12.4.

Jellyfin may have the movies mounted read-only, only Plex Scares needs write access. If Plex and Jellyfin
share the same movie files, both can use the created subtitles. The other server finds them
on its next library scan.

### OpenSubtitles (optional)

Only needed for *Warnings + subtitles* when there are no English subtitles next to the movie
or inside it. Create a free account on opensubtitles.com and an API key under
**Profile → API consumers**. Without a login only a few downloads per day are allowed;
add username and password for more.

## Configuration

All settings can be changed in the web UI. Environment variables set the defaults.

| Variable | Default | Meaning |
| --- | --- | --- |
| `MEDIA_SERVER` | `plex` | `plex` or `jellyfin` |
| `JELLYFIN_URL` | `http://host.docker.internal:8096` | your Jellyfin server |
| `JELLYFIN_API_KEY` | | optional, instead of signing in through the web UI |
| `PLEX_URL` | `http://plex:32400` | your Plex server |
| `PLEX_TOKEN` | | Plex token |
| `PATH_MAPPINGS` | | `server-path=container-path`, several separated by newlines or `;` |
| `UI_LANGUAGE` | `en` | `en` or `de` |
| `OPENSUBTITLES_API_KEY` | | API key from opensubtitles.com |
| `OPENSUBTITLES_USERNAME` / `_PASSWORD` | | optional, for more downloads |
| `SUBTITLE_SOURCES` | `local,embedded,opensubtitles` | where regular subtitles come from, in order |
| `SUBTITLE_LANGUAGE` | `en` | language of the regular subtitles and the file name (ISO 639-1, e.g. `de`) |
| `LANGUAGE_MODE` | `fixed` | `fixed` (always `SUBTITLE_LANGUAGE`) or `per_movie` (choose in each movie's dialog) |
| `JUMPSCARE_SOURCES` | `whenjumpscare,wheresthejump` | where jumpscare times come from, in order |
| `OUTPUT_FORMAT` | `ass` | `ass` or `srt` |
| `SUBTITLE_FLAG` | `forced` | `forced`, `sdh` or empty; part of the file name and the track name |
| `LEAD_SECONDS` | `5` | length of the countdown |
| `WARNING_TEMPLATE` | `{SEVERITY} JUMPSCARE IN {n}` | text; placeholders `{n}`, `{SEVERITY}`, `{Severity}`, `{severity}`, `{bar}` |
| `GRADIENT` | `true` | countdown colour goes from `COLOR_START` to `COLOR_END` |
| `COLOR_START` / `COLOR_END` | `#FFA03C` / `#C8102E` | orange → blood red |
| `COLOR_MAJOR` / `COLOR_MINOR` | `#FF2D2D` | fixed colours when `GRADIENT=false` |
| `DIALOG_ALERT_SECONDS` | `2` | regular subtitles turn `COLOR_END` this many seconds before a scare (0 = off) |
| `MAJOR_ONLY` | `false` | only warn before major jumpscares |
| `POSITION_TOP` | `false` | warnings at the top, dialogue stays at the bottom |
| `AUTO_OFFSET` | `true` | detect the offset from the audio when creating |
| `MERGE_MODE` | `combined` | SRT only: `combined` (no overlapping cues) or `separate` |
| `REFRESH_PLEX` | `true` | ask Plex or Jellyfin to refresh the movie after saving |
| `PUID` / `PGID` | `1000` | user/group the app runs as |

## Good to know

- **ASS or SRT?** ASS gives exact colours and keeps warnings and dialogue apart. Most Plex apps
  show it directly; where an app can't, the Plex server burns the subtitles into the picture,
  which needs transcoding. SRT works everywhere, but some players ignore colours or the
  top position.
- **Track names:** Plex doesn't allow a custom name for external subtitles, only the language plus
  *forced* or *SDH*. That's why the default is *forced*: easy to spot and switched on automatically.
- **Offset detection** works best for movies whose scares come with a loud sting, which is most
  of them. The result shows how sure it is. If it isn't sure, your manual offset is kept and
  you can pick from the best matches. If you roughly know the offset, enter it first: the detection
  then favours values close to it. Surround audio (5.1) gives the best results.
- **whenjumpscare.com** has no official API. Plex Scares reads the public movie pages (the same data
  the site's own "Download .SRT" button uses) and caches them. Please be kind to it, consider
  [supporting the site](https://ko-fi.com/whenjumpscare), and add missing jumpscares there.
- **wheresthejump.com** is only asked when whenjumpscare.com has nothing. Plex Scares respects its
  robots.txt crawl delay (one request every 20 seconds) and caches pages for a week, so the first
  lookup of a movie can take a little while.

## Releases

A release (Docker image + GitHub release) is built by the GitHub Action when a tag like `v1.2.0`
is pushed, or by running *Actions → Test, Docker image & release → Run workflow* with a version.
Every push to `main` updates the `edge` image.

## Development

```bash
pip install -r requirements.txt pytest
CONFIG_DIR=./config uvicorn app.main:app --reload --port 8765
python -m pytest
```

Needs `ffmpeg` on the PATH for embedded subtitles and offset detection.

## Credits

- Jumpscare data: [whenjumpscare.com](https://www.whenjumpscare.com) and its contributors,
  [Where's the Jump?](https://wheresthejump.com).
- Subtitles: [OpenSubtitles.com](https://www.opensubtitles.com).
- Icons: [Material Symbols](https://fonts.google.com/icons) (Apache License 2.0).
- Font: [Roboto Flex](https://github.com/googlefonts/roboto-flex) (SIL Open Font License 1.1, see `app/static/roboto-flex-LICENSE.txt`).

Plex Scares is not affiliated with Plex, Jellyfin, whenjumpscare.com, Where's the Jump? or OpenSubtitles.

## License

[MIT](LICENSE)
