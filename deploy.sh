#!/bin/bash
# Deploy old-books-pipeline to production server
# Run as root on 82.25.119.86:
#   curl -sL https://raw.githubusercontent.com/sh00r00p/old-books-pipeline/main/deploy.sh | bash
# Or copy this script and run: bash deploy.sh

set -euo pipefail

APP_DIR="/opt/old-books-pipeline"
REPO="https://github.com/sh00r00p/old-books-pipeline.git"
SERVICE="old-books-pipeline"

echo "=== Old Books Pipeline — Deploy ==="

# 1. System dependencies
echo "[1/7] Installing system packages..."
apt-get update -qq
apt-get install -y -qq python3.11 python3.11-venv python3-pip \
    libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 \
    libffi-dev libcairo2 libglib2.0-0 fonts-dejavu-core \
    git nginx

# 2. Clone or update repo
echo "[2/7] Cloning repository..."
if [ -d "$APP_DIR/.git" ]; then
    cd "$APP_DIR"
    git pull origin main
else
    git clone "$REPO" "$APP_DIR"
    cd "$APP_DIR"
fi

# 3. Python venv
echo "[3/7] Setting up Python environment..."
python3.11 -m venv .venv
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r requirements.txt -q

# 4. Create directories
echo "[4/7] Creating runtime directories..."
mkdir -p jobs models fonts

# 5. .env file
if [ ! -f .env ]; then
    echo "[5/7] Creating .env from template..."
    cp .env.example .env
    echo ""
    echo "============================================"
    echo "  IMPORTANT: Edit /opt/old-books-pipeline/.env"
    echo "  Add your ANTHROPIC_API_KEY and/or OPENAI_API_KEY"
    echo "============================================"
    echo ""
else
    echo "[5/7] .env already exists, keeping it."
fi

# 6. systemd service
echo "[6/7] Installing systemd service..."
cp systemd/old-books-pipeline.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable "$SERVICE"
systemctl restart "$SERVICE"

# 7. nginx config
echo "[7/7] Configuring nginx..."
cat > /etc/nginx/sites-available/old-books-pipeline <<'NGINX'
server {
    listen 80;
    server_name _;

    client_max_body_size 500M;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
    }
}
NGINX

ln -sf /etc/nginx/sites-available/old-books-pipeline /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx

echo ""
echo "=== Deploy complete ==="
echo "Service: systemctl status $SERVICE"
echo "Logs:    journalctl -u $SERVICE -f"
echo "URL:     http://82.25.119.86/"
echo ""
echo "Don't forget to edit .env with your API keys:"
echo "  nano /opt/old-books-pipeline/.env"
echo "  systemctl restart $SERVICE"
