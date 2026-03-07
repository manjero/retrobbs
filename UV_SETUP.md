# RetroBBS with UV Package Manager

This project has been converted to use [uv](https://docs.astral.sh/uv/), a fast, reliable Astral Python package manager.

## What is uv?

`uv` is a single-file Python package installer and resolver written in Rust. It provides:

- **Fast dependency resolution** - orders of magnitude faster than pip
- **Lock file support** - `uv.lock` for reproducible builds
- **Project management** - simplified Python project configuration
- **No virtual environment needed** - everything is isolated by design

## Getting Started

### Prerequisites

- **uv**: Install from https://github.com/astral-sh/uv/releases or `curl -LsSf https://astral.sh/uv/install.sh | sh`
- **Python 3.12+**: Required by the project

### Local Development

1. **Install dependencies and run the BBS:**
   ```bash
   ./dev.sh
   ```
   This will sync all dependencies and start the server.

2. **Or, sync dependencies separately, then run:**
   ```bash
   uv sync
   uv run retrobbs.py
   ```

3. **With custom arguments:**
   ```bash
   uv run retrobbs.py -v 3 -c config.ini
   ```

### Project Structure

```
pyproject.toml      # Project metadata and dependencies
uv.lock             # Locked versions of all dependencies (reproduce builds)
Dockerfile          # Container with uv pre-installed
dev.sh              # Sync dependencies + run BBS
run.sh              # Run BBS directly (dependencies already synced)
```

## Docker

The Dockerfile has been updated to use uv for faster, more reproducible builds:

```bash
# Build the image
docker build -t retrobbs:latest .

# Run the container
docker run -p 6400:6400 retrobbs:latest
```

### Docker Compose

Run with docker-compose:

```bash
# Use the standard compose file
docker-compose -f compose.yaml up

# Or with debug support
docker-compose -f compose.debug.yaml up
```

The debug compose file now uses `uv run` to execute the app with debugpy enabled.

## File Changes

The following files were added or modified to support uv:

### Modified Files
- **pyproject.toml**: Added build system config and uv sources for git dependencies
- **Dockerfile**: Replaced pip with uv, added build dependencies (gcc, git)
- **compose.debug.yaml**: Updated to use `uv run`

### New Files
- **uv.lock**: Lock file for reproducible builds
- **dev.sh**: Dev script that syncs dependencies and runs the app
- **run.sh**: Script to run the app (assumes dependencies are synced)

## Dependency Management

### Adding Dependencies

```bash
uv add package_name
```

This updates `pyproject.toml` and `uv.lock` atomically.

### Updating Dependencies

```bash
uv lock --upgrade
```

### Viewing Locked Versions

```bash
uv lock --list
```

## Benefits of This Conversion

1. **Faster installs**: `uv` is 10-100x faster than pip
2. **Reproducible builds**: `uv.lock` ensures exact same versions everywhere
3. **Simpler scripts**: No need for venv activation in non-interactive scripts
4. **Docker optimization**: Smaller, faster container builds
5. **Python management**: Optional: uv can download and manage Python versions too

## Migration Notes

- The old `requirements.txt` is no longer used; all configuration is in `pyproject.toml`
- All dependencies are locked in `uv.lock` for consistency
- Git dependencies (like `hitherdither`) are properly handled via `[tool.uv.sources]`
- The project is configured in editable mode for local development

## Troubleshooting

### Git dependency errors in Docker
If you see "Git executable not found", ensure the Dockerfile installs `git` and build tools (which it does now).

### Python version mismatch
Ensure you have Python 3.12+ installed, or let uv manage it: `uv python install`

### Clearing cache
```bash
uv cache prune
```

## More Information

- **uv Documentation**: https://docs.astral.sh/uv/
- **pyproject.toml Reference**: https://packaging.python.org/en/latest/specifications/pyproject-toml/
