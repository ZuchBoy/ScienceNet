# ScienceNet

ScienceNet is a web application for exploring NASA media and managing custom
articles. Its FastAPI backend retrieves NASA Image and Video Library results,
stores search and translation data in MongoDB, and can translate media text into
Polish using Groq. A Next.js frontend provides the NASA explorer and article
management interface.

## Table of contents

- [Overview](#overview)
- [Features](#features)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Prerequisites](#prerequisites)
- [Installation and configuration](#installation-and-configuration)
- [Running the application](#running-the-application)
- [API overview](#api-overview)
- [Architecture](#architecture)
- [Tests and quality checks](#tests-and-quality-checks)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Overview

ScienceNet combines a searchable NASA media browser with a separate area for
creating and maintaining user-authored articles. It is intended for people
interested in NASA media as well as developers exploring a small, layered
FastAPI and Next.js application.

NASA media is fetched through the NASA Image and Video Library API. Search
results and their Polish translations are cached in MongoDB. The frontend
communicates with the backend over HTTP and presents the results in a
Polish-language interface.

## Features

- Search NASA media with pagination and filter results by article or picture.
- Display NASA media metadata and open article or picture details.
- Translate NASA titles and descriptions from English to Polish in batches
  through the Groq chat-completions API.
- Cache NASA search results and translation data in MongoDB; show the original
  English text when a translation is unavailable.
- Stream search metadata and items from the backend as newline-delimited JSON
  (NDJSON).
- Create, list, view, update, and delete custom articles stored separately
  from NASA media.
- Use the Technologies page to view the frontend's listed technologies.

## Technology stack

| Area | Technologies |
| --- | --- |
| Backend | Python, FastAPI, Pydantic Settings, HTTPX, PyMongo |
| Data store | MongoDB |
| External services | NASA Image and Video Library API; Groq chat-completions API |
| Frontend | Next.js 16.4.6, React 19.3.0, TypeScript, Tailwind CSS 4.3.3 |
| Frontend checks | Vitest, Testing Library, Playwright, ESLint, Stryker |
| Backend checks | pytest, Black, Flake8; mutmut configuration is present |

## Repository structure

```text
backend/
  controllers/       Search and article request handling
  models/            Settings, database access, repositories, and API services
  tests/             Backend unit and API tests
  main.py            FastAPI application and HTTP routes
  config.py          Environment-backed application settings
  pyproject.toml     Black, pytest, and mutmut configuration
frontend/
  app/               Next.js routes and shared layout
  controllers/       Frontend orchestration and validation
  models/            API clients and NASA media models
  views/             NASA explorer, article manager, and shared components
  __tests__/         Vitest unit and integration tests
  e2e/               Playwright browser tests
  package.json       Frontend scripts and dependencies
```

## Prerequisites

- Python 3.11 or newer. The backend uses `enum.StrEnum`; the repository does
  not declare a Python version in package metadata.
- Node.js and npm compatible with the frontend dependencies. `package.json`
  does not specify a Node.js engine range.
- A MongoDB instance reachable by the backend, either a local Community
  Edition server or a MongoDB Atlas deployment.
- A Groq API key for Polish translations. The rest of the application can be
  started without one, but translations will fall back to the original English
  text.

The backend's `pyproject.toml` contains tool configuration but does not declare
or pin its Python dependencies. The commands below install the packages used
by the application and its checks.

## Installation and configuration

### Backend

From the repository root, create a virtual environment and install the backend
dependencies:

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install fastapi uvicorn pymongo httpx pydantic-settings pytest black flake8
```

For macOS or Linux, activate the environment with:

```bash
source .venv/bin/activate
```

Create `backend/.env` with the settings used by `backend/config.py`:

```dotenv
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB_NAME=sciencenet
MONGODB_SERVER_SELECTION_TIMEOUT_MS=5000

GROQ_API_KEY=
GROQ_API_URL=https://api.groq.com/openai/v1
GROQ_MODEL=openai/gpt-oss-20b
GROQ_BATCH_SIZE=5
GROQ_TIMEOUT_SECONDS=30
GROQ_MAX_RETRIES=3
```

Set `GROQ_API_KEY` to a valid key to enable translations. Do not commit `.env`
or place credentials in source control. The checked-in `backend/.env.example`
currently contains legacy MyMemory variable names that do not match the
backend's current Groq settings; use the configuration above until that
template is synchronized.

The backend connects to MongoDB during application startup and creates its
required indexes. Ensure the configured database is reachable before starting
the server.

### Frontend

In a separate terminal, from the repository root:

```powershell
cd frontend
npm ci
```

The frontend defaults to `http://127.0.0.1:8000` for the backend. To use a
different backend URL, set `NEXT_PUBLIC_API_URL` before starting Next.js:

```powershell
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:8000"
```

On macOS or Linux, use:

```bash
export NEXT_PUBLIC_API_URL="http://127.0.0.1:8000"
```

## Running the application

Start the backend from the `backend` directory with its virtual environment
activated:

```powershell
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend from the `frontend` directory in another terminal:

```powershell
npm run dev
```

Open <http://localhost:3000>. The backend must be running and connected to
MongoDB for NASA searches and article operations.

To build and run the frontend in production mode, from `frontend`:

```powershell
npm run build
npm start
```

## API overview

The FastAPI application exposes these routes:

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Return the backend welcome message |
| `GET` | `/search?q=...` | Search NASA media; accepts optional `page` and `page_size` query parameters |
| `GET` | `/search/stream?q=...` | Stream search metadata and media items as NDJSON |
| `GET` | `/articles` | List custom articles |
| `GET` | `/articles/{article_id}` | Retrieve one article |
| `POST` | `/articles` | Create an article |
| `PUT` | `/articles/{article_id}` | Replace an article |
| `DELETE` | `/articles/{article_id}` | Delete an article |

## Architecture

The frontend uses Next.js App Router pages as route entry points. Controllers
coordinate view behavior and validation, models contain API clients and media
data types, and views render the interface.

FastAPI routes delegate search and article work to controllers. The search
controller uses the NASA client, translation service, and MongoDB repository;
the article controller uses an article repository backed by MongoDB. The
database manager initializes the MongoDB connection and indexes during the
FastAPI lifespan.

For a NASA search, the backend normalizes the query, checks the MongoDB cache,
and fetches results from NASA when needed. It stores media metadata and
translation status, then returns translated text where available. The streaming
route emits `metadata`, `item`, and `done` events as newline-delimited JSON.
The frontend uses the regular paginated search route.

## Tests and quality checks

Run backend tests from `backend` with the virtual environment activated:

```powershell
python -m pytest
```

Backend formatting and lint checks are configured in `pyproject.toml` and
`.flake8`:

```powershell
python -m black --check .
python -m flake8 .
```

Run frontend checks from `frontend`:

```powershell
npm test
npm run lint
npm run build
```

Playwright tests run in headed mode and are configured for both Chromium and
Firefox. Install the browser binaries if they are not already available:

```powershell
npx playwright install chromium firefox
npm run test:e2e
```

Run a single browser project with `npm run test:e2e:chromium` or
`npm run test:e2e:firefox`. Stryker mutation tests are available through
`npm run test:mutation`; the configuration sets all mutation score thresholds
to 100%.
