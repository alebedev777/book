from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str = ""
    manager_bot_token: str = ""
    manager_bot_username: str = ""
    mini_app_url: str = "http://localhost:5173/"
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_chat_model: str = "gpt-4o"
    # Creative generation stays on the quality model. Empty means the legacy
    # OPENAI_CHAT_MODEL value, so existing deployments keep their behaviour.
    openai_creative_model: str = ""
    # Cheap model for deterministic checks and short auxiliary summaries.
    # Empty disables model splitting and uses the creative model everywhere.
    openai_fast_model: str = ""
    openai_vision_model: str = ""
    openai_image_model: str = "gpt-image-1"
    book_video_enabled: bool = False
    routerai_api_key: str = ""
    book_video_voice: str = "longanhuan_v3.1"

    moderate_custom_themes: bool = True
    moderate_story_text: bool = False

    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_base_url: str = Field(
        default="",
        validation_alias=AliasChoices("LANGFUSE_BASE_URL", "LANGFUSE_HOST"),
    )

    database_url: str = "postgresql+asyncpg://book:book@localhost:5432/book"
    database_url_sync: str = "postgresql://book:book@localhost:5432/book"

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "book-assets"
    s3_public_url: str = "http://localhost:9000/book-assets"

    api_public_url: str = "http://localhost:8000"
    bot_username: str = ""
    support_username: str = ""
    feedback_chat_id: int = 0
    manager_chat_id: int = 0
    manager_digest_thread_id: int = 0
    manager_ops_queue_thread_id: int = 0
    manager_ops_print_thread_id: int = 0
    manager_admin_ids: str = ""
    manager_digest_hour: int = Field(default=7, ge=0, le=23)
    manager_weekly_hour: int = Field(default=8, ge=0, le=23)
    manager_weekly_minute: int = Field(default=30, ge=0, le=59)
    manager_monthly_hour: int = Field(default=9, ge=0, le=23)
    manager_monthly_minute: int = Field(default=0, ge=0, le=59)
    payments_enabled: bool = False
    payments_stub: bool = False
    free_book_interval: str = Field(default="P1M", pattern=r"^P[1-9][0-9]{0,2}[MD]$")
    subscription_month_price_rub: str = ""
    second_hero_discount_percent: int = Field(default=50, ge=0, le=100)
    single_book_price_rub: str = ""
    book_pack_3_price_rub: str = ""
    book_pack_5_price_rub: str = ""
    book_pack_10_price_rub: str = ""
    video_pack_1_price_rub: str = ""
    video_pack_5_price_rub: str = ""
    video_pack_10_price_rub: str = ""
    subscription_lead_minutes: int = Field(default=90, ge=1, le=1440)
    mini_text_model: str = Field(default="google/gemini-3.1-flash-lite", min_length=1)
    mini_fast_model: str = Field(default="google/gemini-3.1-flash-lite", min_length=1)
    mini_vision_model: str = Field(default="google/gemini-3.1-flash-lite", min_length=1)
    mini_image_model: str = Field(default="black-forest-labs/flux-3-image-klein", min_length=1)
    full_text_model: str = Field(default="google/gemini-4-argon", min_length=1)
    full_fast_model: str = Field(default="google/gemini-3.8-flash", min_length=1)
    full_vision_model: str = Field(default="google/gemini-4-argon", min_length=1)
    full_image_model: str = Field(default="black-forest-labs/flux-3-1-image", min_length=1)
    full_portrait_model: str = Field(default="black-forest-labs/flux-3-1-image", min_length=1)
    full_panorama_model: str = Field(default="black-forest-labs/flux-3-1-image", min_length=1)
    referral_bonus_books: int = 3
    suggestion_hour: int = 17
    suggestion_timezone: str = "Europe/Moscow"
    photo_ttl_days: int = 30
    max_pages: int = 10
    gift_pages: int = 4
    story_max_attempts: int = Field(default=2, ge=1)
    mvp_pages: int = 10
    rate_limit_active_orders: int = 1
    broadcast_rate_per_sec: float = Field(default=20.0, ge=1.0, le=30.0)

    shared_dir: Path = _REPO_ROOT / "shared"
    prompt_version: str = "v13"


    @property
    def narration_key(self) -> str:
        if self.routerai_api_key:
            return self.routerai_api_key
        if self.openai_base_url.rstrip("/") == "https://routerai.ru/api/v1":
            return self.openai_api_key
        return ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
