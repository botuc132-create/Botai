import os
from dataclasses import dataclass
from pathlib import Path


def parse_ids(value: str) -> set[int]:
    result = set()
    for part in value.split(","):
        part = part.strip()
        if part:
            result.add(int(part))
    return result


@dataclass(frozen=True)
class Settings:
    bot_token: str = os.getenv("BOT_TOKEN", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    admin_ids: set[int] = parse_ids(os.getenv("ADMIN_IDS", ""))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "18"))
    max_parallel_jobs: int = int(os.getenv("MAX_PARALLEL_JOBS", "1"))
    work_dir: str = os.getenv("WORK_DIR", "/data/work")
    output_dir: str = os.getenv("OUTPUT_DIR", "/data/output")
    cleanup_workspaces: bool = os.getenv("CLEANUP_WORKSPACES", "true").lower() == "true"
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    allowed_extensions: set[str] = frozenset({
        ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".htm",
        ".css", ".scss", ".php", ".java", ".kt", ".kts", ".xml", ".json", ".yml",
        ".yaml", ".toml", ".md", ".txt", ".sh", ".sql", ".go", ".rs", ".c", ".cpp",
        ".h", ".hpp", ".cs", ".swift", ".dart", ".gradle", ".properties", ".apk", ".aab"
    })


settings = Settings()
if not settings.bot_token:
    raise RuntimeError("BOT_TOKEN is required")
if not settings.anthropic_api_key:
    raise RuntimeError("ANTHROPIC_API_KEY is required")
