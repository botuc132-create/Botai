import os
from dataclasses import dataclass, field


def parse_ids(value: str) -> set[int]:
    result: set[int] = set()
    for part in value.split(","):
        part = part.strip()
        if part:
            result.add(int(part))
    return result


DEFAULT_ALLOWED_EXTENSIONS: frozenset[str] = frozenset({
    ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".htm",
    ".css", ".scss", ".php", ".java", ".kt", ".kts", ".xml", ".json", ".yml",
    ".yaml", ".toml", ".md", ".txt", ".sh", ".sql", ".go", ".rs", ".c", ".cpp",
    ".h", ".hpp", ".cs", ".swift", ".dart", ".gradle", ".properties", ".apk", ".aab"
})


@dataclass(frozen=True)
class Settings:
    bot_token: str = field(default_factory=lambda: os.getenv("BOT_TOKEN", "").strip())
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", "").strip())
    anthropic_base_url: str = field(default_factory=lambda: os.getenv("ANTHROPIC_BASE_URL", "").strip())
    anthropic_auth_token: str = field(default_factory=lambda: os.getenv("ANTHROPIC_AUTH_TOKEN", "").strip())
    anthropic_model: str = field(default_factory=lambda: os.getenv("ANTHROPIC_MODEL", "").strip())
    anthropic_default_haiku_model: str = field(
        default_factory=lambda: os.getenv("ANTHROPIC_DEFAULT_HAIKU_MODEL", "").strip()
    )
    anthropic_default_sonnet_model: str = field(
        default_factory=lambda: os.getenv("ANTHROPIC_DEFAULT_SONNET_MODEL", "").strip()
    )
    anthropic_default_opus_model: str = field(
        default_factory=lambda: os.getenv("ANTHROPIC_DEFAULT_OPUS_MODEL", "").strip()
    )
    admin_ids: set[int] = field(default_factory=lambda: parse_ids(os.getenv("ADMIN_IDS", "")))
    max_upload_mb: int = field(default_factory=lambda: int(os.getenv("MAX_UPLOAD_MB", "18")))
    max_parallel_jobs: int = field(default_factory=lambda: int(os.getenv("MAX_PARALLEL_JOBS", "1")))
    work_dir: str = field(default_factory=lambda: os.getenv("WORK_DIR", "/data/work"))
    output_dir: str = field(default_factory=lambda: os.getenv("OUTPUT_DIR", "/data/output"))
    cleanup_workspaces: bool = field(
        default_factory=lambda: os.getenv("CLEANUP_WORKSPACES", "true").lower() == "true"
    )
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO"))
    allowed_extensions: frozenset[str] = field(default_factory=lambda: DEFAULT_ALLOWED_EXTENSIONS)


settings = Settings()
if not settings.bot_token:
    raise RuntimeError("BOT_TOKEN is required")
if not settings.anthropic_api_key and not settings.anthropic_auth_token:
    raise RuntimeError("ANTHROPIC_API_KEY is required")
