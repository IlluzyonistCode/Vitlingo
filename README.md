# Vitlingo

🌍🎵 *Learn Turkish through the music you love.*

![Flask](https://img.shields.io/badge/Flask-000000.svg?style=flat-square&logo=Flask&logoColor=white)  ![React](https://img.shields.io/badge/React-61DAFB.svg?style=flat-square&logo=React&logoColor=black)  ![Python](https://img.shields.io/badge/Python-3776AB.svg?style=flat-square&logo=Python&logoColor=white)  ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E.svg?style=flat-square&logo=JavaScript&logoColor=black)  ![Docker](https://img.shields.io/badge/Docker-2496ED.svg?style=flat-square&logo=Docker&logoColor=white)

## Overview

Vitlingo is a full-stack language learning platform built around Turkish music. Users build a personal library of Turkish tracks, fetch and translate lyrics line-by-line via OpenRouter AI, then study the vocabulary extracted from those lyrics through six exercise modes — flashcard, translation, cloze, dictation, sentence construction, and word building — with a spaced repetition system (SM-2) scheduling reviews. A statistics dashboard tracks listening streaks, accuracy, XP activity, and vocabulary growth over time.

The frontend is a Next.js 14 application with Zustand state management. The backend is a Flask REST API with JWT authentication, a MySQL database, and Gunicorn as the production server.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Contributing](#contributing)
- [License](#license)

---

## Features

|      | Component          | Details |
| :--- | :----------------- | :------ |
| ⚙️  | **Architecture**   | Next.js 14 client + Flask backend, communicating via Axios REST calls; MySQL via PyMySQL; production-served with Gunicorn |
| 🎵  | **Music Library**  | Personal track collection with playlist support, YouTube video linking, bulk import, and automatic YouTube search |
| 📖  | **Lyrics Engine**  | Multi-source lyrics fetching (Musixmatch, Genius, LyricsTranslate) with AI-powered line-by-line translation into RU/EN/DE/FR/ES |
| 🧠  | **Vocabulary SRS** | Automatic Turkish vocabulary extraction from listened tracks; SM-2 spaced repetition scheduling with AI-assisted answer evaluation |
| 🏋️  | **Training**       | Six exercise modes — flashcard, translation, cloze, dictation, sentence construction, word building — with session scoring and daily tracking |
| 📊  | **Statistics**     | Listening streaks, track history, accuracy rates, top artists, rating distributions, and a year-long XP activity heatmap |
| 🔐  | **Auth**           | JWT-based authentication with bcrypt password hashing; protected routes enforced client-side via Zustand auth state |

---

## Project Structure

```
└── Vitlingo/
    ├── client/
    │   ├── src/
    │   │   ├── pages/          # library, player, train, vocab, stats, settings
    │   │   ├── components/     # layout shell, library modals, playlist sidebar
    │   │   ├── store/          # Zustand global state (auth, playback, UI)
    │   │   ├── utils/          # Axios client, YouTube URL parser
    │   │   └── styles/         # CSS modules per page
    │   └── package.json
    └── server/
        ├── routes/             # auth, tracks, lyrics, train, vocab, stats
        ├── services/           # AI translator, AI checker, SRS, lyrics fetcher, vocab extractor
        ├── db/                 # MySQL connection, schema, migrations
        └── app.py
```

---

## Getting Started

### Prerequisites

- Node.js 18+
- Python 3.10+
- MySQL

### Installation

```sh
git clone https://github.com/IlluzyonistCode/Vitlingo
cd Vitlingo

# Frontend
cd client
npm install

# Backend
cd ../server
pip install -r requirements.txt
```

### Usage

```sh
# Frontend
cd client && npm run dev

# Backend
cd server && python app.py
```

---

## Contributing

- [Report Issues](https://github.com/IlluzyonistCode/Vitlingo/issues)
- [Submit Pull Requests](https://github.com/IlluzyonistCode/Vitlingo/pulls)
- [Discussions](https://github.com/IlluzyonistCode/Vitlingo/discussions)

---

## License

Distributed under the [AGPL-3.0](LICENSE) license.
