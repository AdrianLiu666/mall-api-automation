"""用临时配置检查读取优先级和错误消息，不使用开发机上的真实配置。"""
import os
from secrets import token_hex
from unittest.mock import patch

import pytest

from config import settings
from config.settings import MailSettings, MySQLSettings, RedisSettings


def test_blank_template_cannot_enable_services():
    template = settings.ENV_FILE.with_name(".env.example")
    defaults = {"SMTP_PORT": "465", "MYSQL_PORT": "3306", "REDIS_PORT": "6379", "REDIS_DB": "0"}
    lines = template.read_text(encoding="utf-8").splitlines()
    for line in lines:
        if line and not line.startswith("#"):
            name, separator, value = line.partition("=")
            # pytest 会展开普通断言的实际值。模板误填时只报告规则，不显示内容。
            if not separator or value != defaults.get(name, ""):
                raise AssertionError("模板中只可预填默认端口号和 Redis 库编号")

    with patch.object(settings, "ENV_FILE", template), patch.dict(os.environ, clear=True):
        pytest.importorskip("dotenv")
        for config in (MailSettings, MySQLSettings, RedisSettings):
            with pytest.raises(ValueError, match="请设置"):
                config.from_env()


def test_local_file_and_environment(tmp_path):
    pytest.importorskip("dotenv")
    path = tmp_path / ".env"
    host, username, secret = token_hex(), token_hex(), token_hex()
    path.write_text(
        f"MYSQL_HOST={token_hex()}\nMYSQL_PORT=3307\nMYSQL_USERNAME={username}\n"
        f"MYSQL_PASSWORD='{secret}'\nMYSQL_DATABASE={token_hex()}\n", encoding="utf-8"
    )
    with patch.object(settings, "ENV_FILE", path), patch.dict(os.environ, MYSQL_HOST=host, clear=True):
        mysql = MySQLSettings.from_env()
        assert mysql.host == host and mysql.port == 3307
        assert mysql.username == username and mysql.password == secret
        assert all(value not in repr(mysql) for value in (host, username, secret))
        assert "MYSQL_PASSWORD" not in os.environ


def test_mail_recipients_and_privacy(tmp_path):
    one, two, cc = token_hex(), token_hex(), token_hex()
    values = {
        "SMTP_HOST": token_hex(), "SMTP_USERNAME": token_hex(), "SMTP_PASSWORD": token_hex(),
        "SMTP_SENDER": token_hex(), "SMTP_TO": f"{one}, {two}, ", "SMTP_CC": cc,
    }
    with patch.object(settings, "ENV_FILE", tmp_path / ".env"), patch.dict(os.environ, values, clear=True):
        mail = MailSettings.from_env()
        assert mail.port == 465 and mail.recipients == (one, two) and mail.cc == (cc,)
        assert all(value not in repr(mail) for value in (*values.values(), one, two))
        os.environ["SMTP_TO"] = ", ,"
        with pytest.raises(ValueError, match="SMTP_TO"):
            MailSettings.from_env()


def test_redis_defaults_and_invalid_numbers(tmp_path):
    host = token_hex()
    with patch.object(settings, "ENV_FILE", tmp_path / ".env"), patch.dict(os.environ, REDIS_HOST=host, clear=True):
        config = RedisSettings.from_env()
        assert config.port == 6379 and config.db == 0 and host not in repr(config)
        assert config.username is None and config.password is None
        for name, value in [("REDIS_PORT", "0"), ("REDIS_PORT", "65536"),
                            ("REDIS_DB", "-1"), ("REDIS_DB", token_hex())]:
            with patch.dict(os.environ, {name: value}), pytest.raises(ValueError, match=name) as error:
                RedisSettings.from_env()
            assert host not in str(error.value)
