#!/bin/sh
set -e

PORT="${PORT:-8000}"
echo ">> [ApplyFlow Cloud] Launching application on PORT: ${PORT}..."
exec python run.py
