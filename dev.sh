#!/bin/bash
# Install/sync dependencies and run RetroBBS using uv
uv sync
uv run retrobbs.py "$@"
