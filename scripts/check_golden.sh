#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

python3 scripts/check_golden_shared_loaders.py
python3 scripts/check_golden_fixtures.py

if ! command -v Rscript >/dev/null 2>&1; then
  echo "Rscript is required to run golden generators." >&2
  exit 1
fi

mapfile -t generators < <(find backend/tests/golden -type f -name 'generate.R' | sort)
if ((${#generators[@]} == 0)); then
  echo "No golden generators found under backend/tests/golden." >&2
  exit 1
fi

for generator in "${generators[@]}"; do
  echo "Running $generator"
  Rscript "$generator"
done

golden_changes="$(git status --porcelain -- ':(glob)backend/tests/golden/**/expected.json')"
if [[ -n "$golden_changes" ]]; then
  echo "Golden expected.json files changed:" >&2
  echo "$golden_changes" >&2
  echo "Review and commit the regenerated expected.json files." >&2
  exit 1
fi

echo "Running golden tests"
cd backend
uv run python -m pytest tests/golden
