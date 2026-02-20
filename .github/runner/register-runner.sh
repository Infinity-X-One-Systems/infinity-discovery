#!/usr/bin/env bash
# =============================================================================
# register-runner.sh — Register a self-hosted GitHub Actions runner
#
# Usage:
#   chmod +x .github/runner/register-runner.sh
#   RUNNER_TOKEN=<token> ./register-runner.sh
#
# Get your runner token:
#   https://github.com/Infinity-X-One-Systems/infinity-discovery/settings/actions/runners/new
#   (click "New self-hosted runner" to see the token)
#
# Required env vars:
#   RUNNER_TOKEN   — short-lived token from GitHub (required)
#
# Optional env vars:
#   RUNNER_NAME    — name for this runner (default: hostname)
#   RUNNER_LABELS  — comma-separated extra labels (default: "infinity-discovery")
#   RUNNER_GROUP   — runner group name (default: "Default")
#   RUNNER_DIR     — installation directory (default: ~/actions-runner)
#   RUNNER_VERSION — actions/runner version to install (default: latest)
#   NO_SERVICE     — set to "1" to skip registering as a systemd service
# =============================================================================

set -euo pipefail

REPO_URL="https://github.com/Infinity-X-One-Systems/infinity-discovery"
RUNNER_NAME="${RUNNER_NAME:-$(hostname)}"
RUNNER_LABELS="${RUNNER_LABELS:-infinity-discovery,self-hosted}"
RUNNER_GROUP="${RUNNER_GROUP:-Default}"
RUNNER_DIR="${RUNNER_DIR:-$HOME/actions-runner}"
NO_SERVICE="${NO_SERVICE:-0}"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
info()    { echo -e "\033[1;34m[INFO]\033[0m  $*"; }
success() { echo -e "\033[1;32m[OK]\033[0m    $*"; }
warning() { echo -e "\033[1;33m[WARN]\033[0m  $*"; }
error()   { echo -e "\033[1;31m[ERR]\033[0m   $*" >&2; exit 1; }

# ---------------------------------------------------------------------------
# Validate inputs
# ---------------------------------------------------------------------------
if [ -z "${RUNNER_TOKEN:-}" ]; then
  error "RUNNER_TOKEN is required. Get it from:\n  $REPO_URL/settings/actions/runners/new"
fi

# ---------------------------------------------------------------------------
# Detect OS and architecture
# ---------------------------------------------------------------------------
OS=$(uname -s | tr '[:upper:]' '[:lower:]')
ARCH=$(uname -m)
case "$ARCH" in
  x86_64)  ARCH="x64" ;;
  aarch64) ARCH="arm64" ;;
  armv7l)  ARCH="arm" ;;
  *)       error "Unsupported architecture: $ARCH" ;;
esac

info "OS: $OS | Arch: $ARCH"

# ---------------------------------------------------------------------------
# Determine latest runner version (if not specified)
# ---------------------------------------------------------------------------
if [ -z "${RUNNER_VERSION:-}" ]; then
  info "Fetching latest runner version..."
  RUNNER_VERSION=$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest \
    | python3 -c "import json,sys; print(json.load(sys.stdin)['tag_name'].lstrip('v'))" 2>/dev/null \
    || echo "2.323.0")  # minimum supported version — update when runners/releases advances
fi
info "Runner version: $RUNNER_VERSION"

# ---------------------------------------------------------------------------
# Download runner package
# ---------------------------------------------------------------------------
mkdir -p "$RUNNER_DIR"
cd "$RUNNER_DIR"

RUNNER_PACKAGE="actions-runner-${OS}-${ARCH}-${RUNNER_VERSION}.tar.gz"
DOWNLOAD_URL="https://github.com/actions/runner/releases/download/v${RUNNER_VERSION}/${RUNNER_PACKAGE}"

if [ ! -f "$RUNNER_PACKAGE" ]; then
  info "Downloading runner package..."
  curl -fsSL -o "$RUNNER_PACKAGE" "$DOWNLOAD_URL" || error "Failed to download runner from: $DOWNLOAD_URL"
fi

info "Extracting runner..."
tar xzf "$RUNNER_PACKAGE"
success "Runner extracted to: $RUNNER_DIR"

# ---------------------------------------------------------------------------
# Install dependencies (Linux only)
# ---------------------------------------------------------------------------
if [ "$OS" = "linux" ] && [ -f "./bin/installdependencies.sh" ]; then
  info "Installing runner dependencies..."
  sudo ./bin/installdependencies.sh >/dev/null 2>&1 || warning "Could not install runner deps (may already be installed)"
fi

# ---------------------------------------------------------------------------
# Configure the runner
# ---------------------------------------------------------------------------
info "Configuring runner '$RUNNER_NAME' with labels: $RUNNER_LABELS ..."
./config.sh \
  --url "$REPO_URL" \
  --token "$RUNNER_TOKEN" \
  --name "$RUNNER_NAME" \
  --labels "$RUNNER_LABELS" \
  --runnergroup "$RUNNER_GROUP" \
  --unattended \
  --replace

success "Runner configured successfully."

# ---------------------------------------------------------------------------
# Install as systemd service (Linux, unless NO_SERVICE=1)
# ---------------------------------------------------------------------------
if [ "$OS" = "linux" ] && [ "$NO_SERVICE" != "1" ] && command -v systemctl >/dev/null 2>&1; then
  info "Installing runner as systemd service..."
  sudo ./svc.sh install
  sudo ./svc.sh start
  success "Runner service started. Check status with: sudo ./svc.sh status"
  info "Service logs: journalctl -u $(cat .service 2>/dev/null || echo 'actions.runner.*') -f"
else
  info "To start the runner manually:"
  echo "  cd $RUNNER_DIR && ./run.sh"
  info "To run in the background:"
  echo "  nohup ./run.sh &"
fi

# ---------------------------------------------------------------------------
# Post-install: verify Docker + Ollama access
# ---------------------------------------------------------------------------
echo ""
info "Checking runner capabilities..."

if command -v docker >/dev/null 2>&1; then
  success "Docker: $(docker --version)"
else
  warning "Docker not found — install it for full CI support"
fi

if command -v ollama >/dev/null 2>&1; then
  success "Ollama: $(ollama --version)"
else
  info "Ollama not found — install from https://ollama.ai for local LLM support"
fi

if command -v node >/dev/null 2>&1; then
  success "Node.js: $(node --version)"
else
  warning "Node.js not found — required for API tests"
fi

if command -v python3 >/dev/null 2>&1; then
  success "Python: $(python3 --version)"
else
  warning "Python3 not found — required for discovery tests"
fi

# ---------------------------------------------------------------------------
# Done
# ---------------------------------------------------------------------------
echo ""
success "Self-hosted runner '$RUNNER_NAME' is ready!"
echo ""
echo "  Repo:    $REPO_URL"
echo "  Labels:  $RUNNER_LABELS"
echo "  Dir:     $RUNNER_DIR"
echo ""
echo "Set the repository variable USE_SELF_HOSTED_RUNNER=true to route CI jobs to this runner."
echo "View runners at: $REPO_URL/settings/actions/runners"
