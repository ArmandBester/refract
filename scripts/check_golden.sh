#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$repo_root"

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

golden_changes="$(git status --porcelain -- backend/tests/golden)"
if [[ -n "$golden_changes" ]]; then
  echo "Golden files changed:" >&2
  echo "$golden_changes" >&2
  echo "Review and commit the regenerated golden files." >&2
  exit 1
fi

echo "Running golden tests"
cd backend
if [[ -x .venv/bin/python ]]; then
  .venv/bin/python -m pytest tests/golden
else
  uv run pytest tests/golden
fi
