"""按需读取各工具自己的配置。系统环境变量优先于项目根目录的 .env。"""
from dataclasses import dataclass
import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def _values():
    """不向进程写回配置，避免影响其他示例和商城测试的运行环境。"""
    if not ENV_FILE.is_file():
        return os.environ
    from dotenv import dotenv_values

    return {**dotenv_values(ENV_FILE, interpolate=False), **os.environ}


def _required(values, key):
    value = values.get(key)
    if not value or not value.strip():
        raise ValueError(f"请设置 {key}")
    # 密码可能包含空格，保留原值。报错只说明配置项的名称。
    return value


def _number(values, key, default):
    try:
        number = int(values.get(key) or default)
    except ValueError:
        raise ValueError(f"{key} 必须为整数") from None
    if key.endswith("_PORT") and not 1 <= number <= 65535:
        raise ValueError(f"{key} 必须在 1 到 65535 之间")
    if number < 0:
        raise ValueError(f"{key} 不能为负数")
    return number


def _addresses(value):
    return tuple(item.strip() for item in value.split(",") if item.strip())


# repr=False 避免打印配置对象时显示账号、密码或地址。
@dataclass(frozen=True, repr=False)
class MailSettings:
    host: str
    port: int
    username: str
    password: str
    sender: str
    recipients: tuple[str, ...]
    cc: tuple[str, ...] = ()

    @classmethod
    def from_env(cls):
        values = _values()
        recipients = _addresses(_required(values, "SMTP_TO"))
        if not recipients:
            raise ValueError("SMTP_TO 至少需要一位收件人")
        return cls(
            host=_required(values, "SMTP_HOST"),
            port=_number(values, "SMTP_PORT", 465),
            username=_required(values, "SMTP_USERNAME"),
            password=_required(values, "SMTP_PASSWORD"),
            sender=_required(values, "SMTP_SENDER"),
            recipients=recipients,
            cc=_addresses(values.get("SMTP_CC") or ""),
        )


@dataclass(frozen=True, repr=False)
class MySQLSettings:
    host: str
    port: int
    username: str
    password: str
    database: str

    @classmethod
    def from_env(cls):
        values = _values()
        return cls(
            host=_required(values, "MYSQL_HOST"),
            port=_number(values, "MYSQL_PORT", 3306),
            username=_required(values, "MYSQL_USERNAME"),
            password=_required(values, "MYSQL_PASSWORD"),
            database=_required(values, "MYSQL_DATABASE"),
        )


@dataclass(frozen=True, repr=False)
class RedisSettings:
    host: str
    port: int
    username: str | None
    password: str | None
    db: int

    @classmethod
    def from_env(cls):
        values = _values()
        return cls(
            host=_required(values, "REDIS_HOST"),
            port=_number(values, "REDIS_PORT", 6379),
            username=values.get("REDIS_USERNAME") or None,
            password=values.get("REDIS_PASSWORD") or None,
            db=_number(values, "REDIS_DB", 0),
        )
