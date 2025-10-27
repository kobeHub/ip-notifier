# Quick Start Guide

## Setup

1. Install UV package manager:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

2. Install dependencies:
```bash
uv sync
```

3. Configure your email settings:
```bash
cp .env.example .env
nano .env
```

Edit the `.env` file with your actual email credentials:
- For Gmail, use an App Password: https://support.google.com/accounts/answer/185833
- Update SMTP_USER, SMTP_PASSWORD, and EMAIL_TO

## Run

```bash
# Run in foreground
uv run main.py

```

## Run in Background

```bash
# Using nohup
nohup uv run ip-notifier > /dev/null 2>&1 &

# Using screen
screen -S ip-notifier
uv run ip-notifier
# Press Ctrl+A then D to detach

# Using tmux
tmux new -s ip-notifier
uv run ip-notifier
# Press Ctrl+B then D to detach
```

## Auto-start on Reboot

Add to crontab:
```bash
crontab -e
```

Add this line (update paths as needed):
```
@reboot cd /path/to/ip-notifier && /home/your-user/.cargo/bin/uv run ip-notifier >> /tmp/ip-notifier.log 2>&1
```

## Stop

```bash
# If running in foreground
Ctrl+C

# If running in background
ps aux | grep ip-notifier
kill <PID>
```

## View Logs

```bash
tail -f ip-notifier.log
```
