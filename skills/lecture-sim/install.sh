#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILL_NAME="lecture-simulator"

for target in "${HOME}/.claude/skills" "${HOME}/.agents/skills"; do
  mkdir -p "$target"
  rm -rf "${target}/${SKILL_NAME}"
  ln -s "$REPO_DIR" "${target}/${SKILL_NAME}"
  echo "Linked -> ${target}/${SKILL_NAME}"
done

echo "Installed '${SKILL_NAME}' successfully."
echo "Open gallery: ${REPO_DIR}/index.html"
