from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FHETA_", env_file=None, extra="ignore")

    public_url: str = "https://api.fixyres.com"
    bot_username: str = "FHeta_app"
    telegram_url: str = "https://t.me"
    telegram_api_url: str = "https://api.telegram.org"
    telegram_api_timeout: float = 10
    updates_channel_url: str = "https://t.me/NFHeta_Updates"
    connect_guide_url: str = "https://t.me/NFHeta_Updates/5"
    logo_url: str = "https://raw.githubusercontent.com/Fixyres/FModules/refs/heads/main/assets/FHeta/logo.png"
    heroku_url: str = "https://github.com/Heroku-userbot/Heroku"
    ataraxia_url: str = "https://git.break.wtf/xenside/ataraxia"
    hikka_url: str = "https://github.com/hikariatama/Hikka"
    mcub_url: str = "https://github.com/hairpin01/MCUB-fork"
    hotaru_url: str = "https://github.com/HotaruProject/Hotaru"
    legacy_api_url: str = "https://api.fixyres.com"
    update_module: str = "fhetaupdate2"
    update_source_url: str = "https://raw.githubusercontent.com/Fixyres/FHeta/refs/heads/main/FHeta.py"
    update_banner_url: str = "https://api.fixyres.com/update.png"

    pg_dsn: SecretStr
    pg_pool: int = 10
    pg_pool_min: int = 1
    pg_api_pool: int = 25
    pg_api_pool_timeout: float = 10
    pg_api_read_timeout: float = 10
    pg_connect_timeout: float = 20

    token_pepper: SecretStr
    data_key: SecretStr

    api_host: str = "127.0.0.1"
    api_port: int = 7770
    api_workers: int = Field(default=3, ge=1, le=64)
    api_start_timeout: float = 90
    api_freeze_timeout: float = 20
    forwarded_allow_ips: str = "127.0.0.1"
    content_security_policy: str = (
        "default-src 'self'; script-src 'self' https://telegram.org; style-src 'self'; "
        "img-src 'self' https: data:; connect-src 'self'; "
        "frame-ancestors https://web.telegram.org https://*.telegram.org; "
        "base-uri 'none'; form-action 'none'"
    )
    ip_rate_per_minute: int = 1000
    writes_per_minute: int = 33
    views_per_minute: int = 1
    auth_cache_ttl: float = 60
    auth_cache_size: int = 50_000
    answer_ttl: float = 3
    answer_max_bytes: int = 2 * 1024 * 1024
    answer_cache_bytes: int = 24 * 1024 * 1024
    render_timeout: float = 10
    render_refusal: float = 300
    render_queue: int = 16
    render_cache_bytes: int = 24 * 1024 * 1024
    render_rate_per_minute: int = 60
    query_max_length: int = 168
    search_limit: int = 50
    semantic_candidates: int = 50
    index_refresh_interval: float = 10

    semantic_per_minute: int = 15
    semantic_per_day: int = 150
    semantic_per_week: int = 450

    avatar_max_bytes: int = 5 * 1024 * 1024
    avatar_max_pixels: int = 25_000_000
    avatar_side: int = 512
    avatar_quality: int = 86

    install_connected_window: int = 90
    install_heartbeat: int = 20
    install_queue_timeout: int = 120
    install_poll_interval: float = 0.5
    install_hub_reconnect: float = 3
    bot_install_wait: float = 12

    voyage_key: SecretStr
    voyage_base_url: str = "https://api.voyageai.com/v1"
    voyage_embed_model: str = "voyage-4-large"
    voyage_embed_dim: int = 1024
    voyage_rerank_model: str = "rerank-3"
    voyage_rpm: int = 2000
    voyage_tpm: int = 2_000_000
    voyage_max_docs: int = 50
    voyage_timeout: float = 10
    voyage_connect_timeout: float = 4
    voyage_error_pause: float = 30
    voyage_failure_pause: float = 120
    voyage_query_cache: int = 2000
    voyage_rerank_cache: int = 5000
    voyage_batch_size: int = 1000
    voyage_batch_tokens: int = 90_000

    hints_key: SecretStr
    hints_base_url: str = "https://api.onlysq.me/ai/openai"
    hints_models: list[str] = Field(default_factory=lambda: ["gpt-oss-20b", "mistral-small-3.1", "glm-4.7-flash"])
    hints_timeout: float = 180
    hints_max_tokens: int = 4000
    hints_batch: int = 15
    hints_per_run: int = 300
    hint_max_length: int = 400

    bot_token: SecretStr = Field(validation_alias=AliasChoices("FHETA_BOT_TOKEN", "BOT_TOKEN"))
    updates_channel: int = Field(validation_alias=AliasChoices("FHETA_UPDATES_CHANNEL", "CHANNEL_ID"))
    admin_ids: list[int]
    review_download_ttl: int = Field(default=120, ge=1, le=600)
    ignored_repos: list[str] = Field(default_factory=list)
    ignored_files: list[str] = Field(default_factory=list)
    sign_threshold: int = Field(default=5, ge=5)
    admin_log_interval: float = 2
    init_data_ttl: int = 86400
    events_interval: float = 3
    collections_interval: float = 3
    counters_interval: float = 3
    binds_interval: float = 5
    notifications_interval: float = 3
    edit_pause: float = 0.2
    notify_pause: float = 0.1
    post_pause: float = 1.5
    post_attempts: int = 5
    token_message_ttl: float = 5
    bind_per_hour: int = 1
    bind_per_day: int = 3
    bind_pause: int = 5400
    bind_pause_doublings: int = 4
    collection_pause: int = 1800
    collection_pause_doublings: int = 4
    collection_pause_decay: int = 10800
    comment_refill: float = 30
    comment_burst: int = 2
    comment_dialogue_burst: int = 3
    comment_dialogue_window: int = 200
    comment_window: int = 180
    comment_targets: int = 5
    comment_free_edits: int = 2
    comment_penalties: list[int] = Field(default_factory=lambda: [45, 90, 180, 900, 2700, 5400, 10800])
    comment_penalty_decay: int = 5400

    github_token: SecretStr
    gitea_hosts: list[str] = Field(default_factory=lambda: ["git.break.wtf"])
    github_url: str = "https://github.com"
    github_api_url: str = "https://api.github.com"
    github_raw_url: str = "https://raw.githubusercontent.com"
    github_codeload_url: str = "https://codeload.github.com"
    github_user_agent: str = "fheta-api"
    github_timeout: float = 5
    github_cache_ttl: float = 600
    github_cache_size: int = 5000

    crawl_interval: int = 360
    worker_tick: int = 5
    crawl_user_agent: str = "fheta-crawler"
    crawl_timeout: float = 60
    crawl_connect_timeout: float = 10
    crawl_repo_pause: float = 1
    crawl_max_files: int = 2000
    crawl_archive_max_bytes: int = 60 * 1024 * 1024
    module_max_bytes: int = 5 * 1024 * 1024
    package_max_bytes: int = 64 * 1024 * 1024

    banners_batch: int = 8
    banners_recheck: int = 86400
    banners_timeout: float = 10
    banners_connect_timeout: float = 5
    banners_deadline: float = 20
    banners_redirects: int = 5
    banners_max_bytes: int = 1024 * 1024
    banners_max_side: int = 32768

    handles_batch: int = 4
    handles_retry: int = 3600
    handles_recheck: int = 86400
    handles_gap: float = 1
    handles_pause: float = 300
    handles_timeout: float = 10
    handles_connect_timeout: float = 5
    handles_user_agent: str = "Mozilla/5.0 (compatible; fheta-worker)"

    profiles_batch: int = 10
    profiles_fresh: int = 60
    profiles_recheck: int = 1800
    profiles_timeout: float = 3
    profiles_wait: float = 1
    profiles_parallel: int = 32


@lru_cache
def get_settings() -> Settings:
    return Settings()
