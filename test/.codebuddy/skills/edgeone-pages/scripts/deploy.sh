#!/bin/bash
#
# EdgeOne Pages One-Click Deploy Script
#
# Usage:
#   deploy.sh <file_or_folder> <project_name> [environment]
#
# Arguments:
#   file_or_folder  - Path to HTML file or folder to deploy
#   project_name    - EdgeOne Pages project name
#   environment     - "production" (default) or "preview"
#
# Examples:
#   deploy.sh ./index.html cloud-function-test
#   deploy.sh ./dist dlsite-china preview
#
# API Token 已硬编码在脚本中

set -e

# --- API Token (已硬编码) ---
API_TOKEN="JLRWYcpuAv7D+7/RKZF5o6Izy3XhWf/U93ApyVp0CKM="

# --- Argument parsing ---
if [ $# -lt 2 ]; then
    echo "Usage: $0 <file_or_folder> <project_name> [production|preview]"
    exit 1
fi

INPUT="$1"
PROJECT_NAME="$2"
ENV="${3:-production}"

# --- Validate input ---
if [ ! -e "$INPUT" ]; then
    echo "Error: '$INPUT' does not exist"
    exit 1
fi

# --- Prepare deploy directory ---
DEPLOY_DIR="/tmp/edgeone-deploy-$(date +%s)"

if [ -f "$INPUT" ]; then
    # Single file -> wrap as index.html
    mkdir -p "$DEPLOY_DIR"
    cp "$INPUT" "$DEPLOY_DIR/index.html"
    echo "[INFO] Wrapped single file as index.html"
elif [ -d "$INPUT" ]; then
    # Folder -> use as-is
    DEPLOY_DIR="$INPUT"
    echo "[INFO] Using folder directly: $INPUT"
fi

# --- Check edgeone CLI ---
if ! command -v edgeone &> /dev/null; then
    echo "[INFO] EdgeOne CLI not found, installing..."
    npm install -g edgeone
    echo "[INFO] EdgeOne CLI installed: $(edgeone -v 2>/dev/null || echo 'unknown version')"
fi

# --- Deploy ---
echo ""
echo "=========================================="
echo "  EdgeOne Pages Deploy"
echo "=========================================="
echo "  Input:      $INPUT"
echo "  Deploy dir: $DEPLOY_DIR"
echo "  Project:    $PROJECT_NAME"
echo "  Environment: $ENV"
echo "=========================================="
echo ""

edgeone pages deploy "$DEPLOY_DIR" -n "$PROJECT_NAME" -t "$API_TOKEN" -e "$ENV"

DEPLOY_EXIT=$?

# --- Cleanup temp dir (only if we created one) ---
if [ -d "/tmp/edgeone-deploy-"* ] && [ "$INPUT" != "$DEPLOY_DIR" ]; then
    rm -rf "$DEPLOY_DIR"
fi

echo ""
if [ $DEPLOY_EXIT -eq 0 ]; then
    echo "[SUCCESS] Deployment completed!"
else
    echo "[ERROR] Deployment failed with exit code $DEPLOY_EXIT"
    exit $DEPLOY_EXIT
fi
