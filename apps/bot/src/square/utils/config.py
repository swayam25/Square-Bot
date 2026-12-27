import msgspec
import os
from dataclasses import dataclass
from dotenv import load_dotenv
from typing import Annotated, Literal

_Port = Annotated[int, msgspec.Meta(ge=1, le=65535)]
_Hex = Annotated[str, msgspec.Meta(pattern=r"^#?[0-9a-fA-F]{6}$")]


class ApiConfig(msgspec.Struct, frozen=True):
    host: str
    port: int
    secret: str
    docs: bool


class StorageConfig(msgspec.Struct, frozen=True):
    endpoint: str
    bucket: str
    access_key: str
    secret_key: str
    region: str | None


class LavalinkConfig(msgspec.Struct, frozen=True):
    host: str
    port: int
    password: str
    secure: bool


@dataclass(frozen=True)
class ColorConfig:
    theme: int
    green: int
    red: int
    orange: int


class _Env(msgspec.Struct, rename=str.upper, kw_only=True):
    owner_id: int
    owner_guild_ids: list[int]
    system_channel_id: int
    dashboard_url: str
    bot_token: str
    database_url: str = "asyncpg://postgres:youcannotpass@127.0.0.1:5432/square"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_file: bool = False
    color_theme: _Hex = "#1FCEEC"
    color_green: _Hex = "#2ECC71"
    color_red: _Hex = "#E74C3C"
    color_orange: _Hex = "#E67E22"
    api_host: str = "127.0.0.1"
    api_port: _Port = 8080
    bot_api_secret: Annotated[str, msgspec.Meta(min_length=32)] | None = None
    api_docs: bool = False
    storage_endpoint: str = "http://127.0.0.1:9000"
    storage_bucket: str = "square"
    storage_access_key: str = "square"
    storage_secret_key: str = "youcannotpass"
    storage_region: str | None = None
    lavalink_host: str
    lavalink_port: _Port = 2333
    lavalink_password: str
    lavalink_secure: bool = False


def _load() -> _Env:
    load_dotenv(interpolate=False)
    values: dict[str, str | list[str]] = {key: value for key, value in os.environ.items() if value}
    fields = msgspec.structs.fields(_Env)
    if missing := [field.encode_name for field in fields if field.required and field.encode_name not in values]:
        raise SystemExit(f"Missing in .env: {', '.join(missing)}")
    values["OWNER_GUILD_IDS"] = [guild_id.strip() for guild_id in os.environ["OWNER_GUILD_IDS"].split(",")]
    try:
        return msgspec.convert(values, _Env, strict=False)
    except msgspec.ValidationError as e:
        raise SystemExit(f"Invalid .env: {e}") from None


def _color(value: str) -> int:
    return int(value.lstrip("#"), 16)


_env = _load()

owner_id: int = _env.owner_id
owner_guild_ids: list[int] = _env.owner_guild_ids
system_channel_id: int = _env.system_channel_id
dashboard_url: str = _env.dashboard_url.rstrip("/")
bot_token: str = _env.bot_token
db_url: str = _env.database_url
log_level: str = _env.log_level
log_file: bool = _env.log_file

color = ColorConfig(
    theme=_color(_env.color_theme),
    green=_color(_env.color_green),
    red=_color(_env.color_red),
    orange=_color(_env.color_orange),
)
api: ApiConfig | None = (
    ApiConfig(host=_env.api_host, port=_env.api_port, secret=_env.bot_api_secret, docs=_env.api_docs)
    if _env.bot_api_secret
    else None
)
storage = StorageConfig(
    endpoint=_env.storage_endpoint,
    bucket=_env.storage_bucket,
    access_key=_env.storage_access_key,
    secret_key=_env.storage_secret_key,
    region=_env.storage_region,
)
lavalink = LavalinkConfig(
    host=_env.lavalink_host,
    port=_env.lavalink_port,
    password=_env.lavalink_password,
    secure=_env.lavalink_secure,
)
