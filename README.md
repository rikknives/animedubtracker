<div align="center">

<img src=".github/assets/logo.svg" alt="Dub Tracker" width="420">

**See which anime have new English dub episodes today, what's coming next, and everything already dubbed.**

[![Live site](https://img.shields.io/badge/Live%20site-Open%20the%20tracker-e50914?style=for-the-badge)](https://rikknives.github.io/animedubtracker/)

[![Update job](https://github.com/rikknives/animedubtracker/actions/workflows/update.yml/badge.svg)](https://github.com/rikknives/animedubtracker/actions/workflows/update.yml)
![Updates every 6 hours](https://img.shields.io/badge/updates-every%206%20hours-2ea44f)
![Mobile friendly](https://img.shields.io/badge/mobile-friendly-blue)

[Live site](https://rikknives.github.io/animedubtracker/) · [Features](#features) · [Screenshots](#screenshots) · [How it works](#how-it-works) · [Run it yourself](#run-it-yourself) · [Credits](#credits)

</div>

## Features

| | |
| --- | --- |
| 📅 **Today first** | Opens on the current day's dubs; any other day is one tap away |
| 🖼️ **Poster grid** | Cover art, DUB tag, rating, episode number and progress bar |
| 🗂️ **Four lists** | Airing, Upcoming, Released and Finished |
| 🔎 **Search and filter** | Search titles; filter Released and Finished by studio |
| 📱 **Mobile friendly** | Two-column layout with swipeable tabs and day buttons |
| 🔄 **Automatic** | A GitHub Action checks the source every 6 hours |

## Screenshots

### Desktop

![Desktop view showing a grid of airing anime posters](.github/assets/desktop.png)

### Phone

<div align="center">
<img src=".github/assets/mobile.png" alt="Phone view showing the full week and today's list" width="640">
</div>

## How it works

```mermaid
flowchart LR
  A[MyAnimeList dub thread] --> B[update.py]
  C[AniList covers] --> B
  D[MyAnimeList pages<br>backup covers] --> B
  B --> E[docs/data.json]
  E --> F[GitHub Pages site]
```

1. [`update.yml`](.github/workflows/update.yml) runs every 6 hours.
2. [`update.py`](update.py) reads the dub thread and turns it into one entry per anime.
3. Covers come from AniList, with MyAnimeList as the backup. Titles without an exact match show a placeholder.
4. [`docs/index.html`](docs/index.html) displays the result. If a fetch fails, the previous data stays.

## Run it yourself

```bash
git clone https://github.com/rikknives/animedubtracker.git
cd animedubtracker
pip install -r requirements.txt
python update.py
python -m http.server --directory docs 8000
```

Then open http://localhost:8000.

To host your own copy, fork the repo, then in **Settings → Pages** choose the `main` branch and the `/docs` folder. Enable the workflow in the **Actions** tab.

## Project layout

```
animedubtracker/
├── .github/workflows/update.yml   # scheduled update job
├── docs/
│   ├── index.html                 # the website
│   └── data.json                  # generated list
├── update.py                      # parser and cover lookup
└── requirements.txt
```

## Credits

- Dub list: [MyAnimeList English dub thread](https://myanimelist.net/forum/?topicid=1692966)
- Covers and ratings: [AniList](https://anilist.co) and [MyAnimeList](https://myanimelist.net)

This is a fan-made project, not affiliated with MyAnimeList or AniList. Anime artwork belongs to its rights holders.
