#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
SKILL_NAME="lecture-maker"

install_link() {
  local target_base="$1"
  mkdir -p "$target_base"
  rm -rf "${target_base}/${SKILL_NAME}"
  ln -s "$REPO_DIR" "${target_base}/${SKILL_NAME}"
  echo "Linked -> ${target_base}/${SKILL_NAME}"
}

install_link "${HOME}/.claude/skills"
install_link "${HOME}/.agents/skills"

echo ""
echo "Installed '${SKILL_NAME}' successfully."
echo "Try opening: ${REPO_DIR}/gallery/index.html"
