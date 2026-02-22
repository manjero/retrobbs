#!/bin/bash
if [ ! -f /data/config.ini ]; then
    cp config.ini /data/config.ini
fi
uv run python retrobbs.py -b /data/