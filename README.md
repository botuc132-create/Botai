# Telegram AI File Developer Bot

Starter project for a Telegram bot powered by Claude Agent SDK (Claude Code agent runtime).

## Railway variables

- `BOT_TOKEN`: token from Telegram BotFather.
- `ANTHROPIC_API_KEY`: Anthropic API key (API usage is billed separately; a Claude.ai subscription/login is not a substitute for API credentials).
- `ADMIN_IDS`: comma-separated numeric Telegram user IDs. The bot fails closed when this is empty.
- `MAX_UPLOAD_MB`: default 18 MB. Telegram cloud Bot API download limits apply.
- `MAX_PARALLEL_JOBS`: default 1.
- `WORK_DIR`, `OUTPUT_DIR`: set both under a Railway Volume mount, e.g. `/data/work` and `/data/output`.
- `CLEANUP_WORKSPACES`: true/false.

## Deploy

1. Upload this folder to a private GitHub repository.
2. In Railway, create a project from that repository.
3. Add a Railway Volume mounted at `/data`.
4. Add the variables above in Railway Variables. Never put tokens in source files or send them in chat.
5. Deploy and check logs.

## Current starter scope

- Telegram polling bot with `/start`, `/help`, `/status`, `/cancel` placeholder.
- Accepts text tasks and supported file uploads; ZIP/TAR extraction rejects path traversal and symlinks.
- Uses Claude Agent SDK in an isolated per-job workspace, creates a result ZIP, and returns discovered APK files.
- Restricts use to `ADMIN_IDS` by default.

## Important limitations / hardening before public use

- This is an initial owner-only starter, not yet a safe public multi-user service. Claude's Bash tool can execute commands in the worker container. Keep `ADMIN_IDS` restricted to trusted operators; before opening it to everyone, move each job into a separately isolated sandbox/container with CPU, memory, time, disk, and network limits.
- Telegram's hosted Bot API has a file download size limit; `MAX_UPLOAD_MB` is set conservatively to 18 MB. Large-file support needs a local Telegram Bot API server or separate object storage workflow.
- APK build requires Android SDK/platform/build-tools and a compatible Gradle project. The base image includes Java 17 but not the full Android SDK. A later build image/worker should install pinned Android SDK components.
- Railway ephemeral filesystem is not durable. Attach a Volume at `/data` if you want work/output files to persist across deployments.
- Add a real cancellation mechanism, durable job queue, per-user quotas, progress streaming, and antivirus/file scanning before multi-user production use.
