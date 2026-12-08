#!/bin/sh
# One command: every end-to-end scenario against a fake model and phone.
cd "$(dirname "$0")/.." || exit 1
exec python3 -m evals "$@"
