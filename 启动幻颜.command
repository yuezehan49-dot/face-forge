#!/bin/zsh
set -e
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  echo "请先按 README.md 的步骤创建 .venv 并安装依赖。"
  exit 1
fi
source .venv/bin/activate
exec python run.py "$@"
