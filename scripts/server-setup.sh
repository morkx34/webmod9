#!/bin/bash
set -e

if [ -z "$1" ]; then
  echo "Usage: ./server-setup.sh <github-repo-url>"
  echo "Example: ./server-setup.sh https://github.com/you/webmod9.git"
  exit 1
fi

REPO_URL="$1"
APP_DIR="$HOME/webmod9"

sudo apt-get update
sudo apt-get install -y git docker.io docker-compose-plugin
sudo usermod -aG docker "$USER"

if [ ! -d "$APP_DIR/.git" ]; then
  git clone "$REPO_URL" "$APP_DIR"
fi

cd "$APP_DIR"
docker compose up -d --build

echo ""
echo "Deploy complete. Open: http://$(curl -s ifconfig.me):8000"
echo "Add this server IP to GitHub Secrets as SSH_HOST"