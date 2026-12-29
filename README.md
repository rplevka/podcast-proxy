# Podcast RSS Proxy

[![CI/CD](https://github.com/rplevka/podcast-proxy/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/rplevka/podcast-proxy/actions/workflows/ci.yml)

A Python-based web server that acts as a podcast RSS proxy. It allows you to add multiple podcast RSS feeds, automatically syncs episodes, downloads them on-demand (acting as a cache), and regenerates new RSS feeds pointing to the cached files.

## Features

- **Feed Management**: Add and manage multiple podcast RSS feeds
- **Automatic Syncing**: Background sync every hour to fetch new episodes
- **Protected Feeds**: Optional HTTP Basic auth for upstream feeds and episode downloads
- **On-Demand Caching**: Episodes are downloaded automatically when accessed
- **RSS Regeneration**: Generates new RSS feeds pointing to cached episodes
- **Modern Web UI**: Beautiful interface to manage feeds and episodes
- **RESTful API**: Full API for programmatic access

### Option 1: Docker (Recommended)

1. **Using Docker Compose**:
   ```bash
   ./docker-compose up -d
   ```

2. **Or build and run manually**:
   ```bash
   docker build -t podcast-rss-proxy .
   docker run -d -p 3000:3000 \
     -e DB_PATH=/app/data/podcasts.db \
     -v $(pwd)/downloads:/app/downloads \
     -v $(pwd)/data:/app/data \
     podcast-rss-proxy
   ```

3. **Access the web interface**:
   Open your browser to `http://localhost:3000`

### Option 2: Local Python Installation

1. **Clone or navigate to the project directory**:
   ```bash
   cd <path/to>/podcast-rss-proxy
   ```

2. **Install dependencies with uv** (the lockfile pins exact versions):
   ```bash
   uv sync --frozen
   ```

3. **Start the server**:
   ```bash
   uv run --frozen python app.py
   ```

4. **Access the web interface**:
   Open your browser to `http://localhost:3000`

3. **Add a podcast feed**:
   - Enter the original RSS feed URL in the input field
   - For protected feeds, enter the HTTP Basic auth username and password (or use a URL with embedded userinfo; credentials are stored separately and stripped from the saved URL)
   - Click "Add Feed"
   - The server will automatically sync the feed and fetch episode metadata. Credentials are only sent to the feed's own origin, never to third-party episode hosts.

4. **Get your proxied RSS feed**:
   - Click "Copy RSS URL" for any feed
   - Use this URL in your podcast app: `http://localhost:3000/feed/{feed_id}/rss.xml`

## Configuration

### Environment Variables

The application can be configured using environment variables:

```bash
PORT=3000                              # Server port (default: 3000)
BASE_URL=http://localhost:3000         # Base URL for RSS feeds and episode links
DOWNLOADS_DIR=./downloads              # Directory for cached episodes
DB_PATH=./podcasts.db                  # Database file path
SYNC_INTERVAL=3600                     # Background sync interval in seconds
DOWNLOAD_ON_DEMAND=True                # Enable on-demand downloading
```

### Reverse Proxy Setup

When running behind a reverse proxy (nginx, Traefik, etc.), set `BASE_URL` to your public URL:

```bash
# In docker-compose.yml
environment:
  - BASE_URL=https://podcasts.example.com

# Or when running manually
export BASE_URL=https://podcasts.example.com
python app.py
```

This ensures all RSS feed URLs and episode links use your public domain instead of localhost.

### Local Configuration

Edit `config.py` to customize default settings:

```python
PORT = 3000                    # Server port
BASE_URL = 'http://localhost:3000'  # Base URL for generated feeds
DOWNLOADS_DIR = './downloads'  # Where to store cached episodes
DB_PATH = './podcasts.db'      # SQLite database path
SYNC_INTERVAL = 3600           # Sync interval in seconds (1 hour)
DOWNLOAD_ON_DEMAND = True      # Download episodes when accessed
```

You can also use environment variables:
```bash
export PORT=8080
export BASE_URL=http://your-domain.com:8080
python app.py
```

## Security & Validation

The proxy includes multi-layer audio file validation to protect against malicious content:

### Validation Layers

1. **Content-Type Validation** (before download)
   - Checks HTTP Content-Type header against allowed audio MIME types
   - Allowed types: `audio/mpeg`, `audio/mp3`, `audio/mp4`, `audio/m4a`, `audio/aac`, `audio/ogg`, `audio/opus`, `audio/wav`, `audio/flac`, `audio/webm`

2. **File Size Validation**
   - Enforces maximum file size limit (default: 500MB)
   - Prevents downloading excessively large files

3. **Magic Bytes Validation** (first chunk)
   - Validates audio file format by checking magic bytes in file header
   - Detects: MP3 (ID3, MPEG frames), MP4/M4A, OGG, WAV, FLAC
   - Runs during streaming and downloading

4. **Post-Download Validation** (uses puremagic)
   - Pure Python file type detection with deep scanning
   - Validates complete downloaded files before marking as cached
   - Content-aware analysis for accurate format identification

### Configuration

The validator is automatically enabled for both:
- **Streaming**: Validates on-the-fly when proxying episodes
- **Downloads**: Validates before savinratog
├── audio_valid tor.py  # Audio file secu ity validationdisk

To customize validation limits, modify `audio_validator.py`:
```python
MAX_FILE_SIZE = 500 * 1024 * 1024  # 500MB default
```


Thevaldatr uses `puremgic` f:
-PureP iplementton (no C dependenee)per file inspection, install `python-magic-bin`:
-bCosent-warefrt deteto
- Supportlajor udo formt
-Automtc eep scnngnifia

gacefully falls bacn if puremagic is ot available
This enables libmagic-based validation for more accurate file type detection. The system works without it using basic magic bytes validation.

## API Endpoints

### Feeds
- `GET /api/feeds` - List all feeds
- `POST /api/feeds` - Add a new feed (body: `{"url": "..."}`)
- `GET /api/feeds/{id}` - Get feed details with episodes
- `DELETE /api/feeds/{id}` - Delete a feed
- `POST /api/feeds/{id}/sync` - Sync a specific feed
- `POST /api/sync-all` - Sync all feeds

### Episodes
- `POST /api/episodes/{id}/download` - Download an episode
- `GET /episode/{id}/download` - Stream/download episode file

### RSSdict
- watchog
- python-magic-bin (optonal, for enhaned validaion)
- `GET /feed/{id}/rss.xml` - Get regenerated RSS feed

## Project Structure

```
podcast-rss-proxy/
├── app.py              # Main Flask application
├── config.py           # Configuration settings
├── database.py         # SQLite database layer
├── rss_sync.py         # RSS feed syncing logic
├── downloader.py       # Episode download manager
├── rss_generator.py    # RSS feed generator
├── pyproject.toml      # Python dependencies
├── uv.lock             # Locked dependency versions and hashes
├── static/
│   └── index.html      # Web UI
├── downloads/          # Cached episode files (created automatically)
└── podcasts.db         # SQLite database (created automatically)
```

## How It Works

1. **Add Feed**: When you add a podcast RSS feed URL, the server fetches and parses it
2. **Sync**: Episode metadata is stored in SQLite database
3. **Cache**: When an episode is accessed, it's downloaded on-demand and cached locally
4. **Serve**: The regenerated RSS feed points to your local server for episode files
5. **Background Sync**: Every hour, all feeds are synced to check for new episodes

## Use Cases

- **Privacy**: Keep your podcast listening habits private
- **Offline Access**: Cache episodes for offline listening
- **Bandwidth Control**: Download episodes on your schedule
- **Archive**: Keep a local archive of podcast episodes
- **Custom Processing**: Modify or process episodes before serving

## Requirements

- Python 3.11+
- uv (dependency management and frozen lockfile installs)
- Dependencies are declared in `pyproject.toml` and pinned in `uv.lock`

## CI/CD

The project uses GitHub Actions for continuous integration, container publishing, and deployment.

The pipeline is defined in `.github/workflows/ci.yml` and runs on pull requests, pushes to `main`, version tags, a daily schedule, and manual dispatch. Required checks cover:

- Lint (`ruff`) and typecheck (`mypy`)
- Lockfile verification, dependency hygiene (`deptry`), and the 7-day release-age gate
- Tests on Python 3.11 and 3.13
- Secret scanning (`gitleaks`), filesystem scanning (`trivy`), OSV dependency scanning, and CodeQL
- Container build and image scanning before tags are promoted

Images are published to `ghcr.io/rplevka/podcast-rss-proxy` only after all checks pass. Pushes to `main` then trigger the Portainer updater for the `podcast-proxy` stack and verify the public health URL.

Dependabot updates Python, GitHub Actions, and Docker dependencies daily with a 7-day cooldown. See `docs/SUPPLY_CHAIN.md` for the full control matrix and exception policy.

## Testing

The project includes a comprehensive test suite for the audio validator.

### Run Tests

```bash
# Install dependencies including development tools
uv sync --frozen

# Run all tests
uv run --frozen pytest

# Run with verbose output
uv run --frozen pytest -v

# Run with coverage
uv run --frozen pytest --cov=audio_validator --cov-report=html
```

See [TESTING.md](TESTING.md) for detailed testing documentation.

### Test Coverage

- **60+ test cases** covering all validation scenarios
- Content-Type validation (12 MIME types)
- Magic bytes validation (8 audio formats)
- File size limits and boundaries
- Edge cases and error conditions
- Integration tests with real files

## License

MIT
