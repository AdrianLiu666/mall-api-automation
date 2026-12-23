"""只用临时目录和模拟数据检查日志，不访问商城服务。"""
import logging
from pathlib import Path
import subprocess
import sys

import pytest

from examples.demo_logging import log_request
from utils.logger import open_logger


def test_console_isolated(capsys, caplog):
    """重复使用同一名称，每次只输出一行，不改变根记录器的配置。"""
    root = logging.getLogger()
    handlers, level = root.handlers.copy(), root.level
    for _ in range(2):
        with open_logger("user_service") as logger:
            logger.info("查询完成")
        assert not logger.handlers
    assert capsys.readouterr().err.count("查询完成") == 2
    assert "查询完成" not in caplog.text
    assert root.handlers == handlers and root.level == level


def test_utf8_rotation_and_cleanup(tmp_path):
    """用很小的文件上限触发多次滚动，检查备份顺序及异常退出时的清理。"""
    path = tmp_path / "logs" / "user_service.log"
    with pytest.raises(RuntimeError, match="模拟失败"):
        with open_logger("user_service", log_file=path, max_bytes=80, backup_count=1) as logger:
            for i in range(3):
                logger.info("查询完成 %d", i)
            raise RuntimeError("模拟失败")
    assert not logger.handlers
    assert "查询完成 2" in path.read_text(encoding="utf-8")
    assert "查询完成 1" in path.with_suffix(".log.1").read_text(encoding="utf-8")
    assert not path.with_suffix(".log.2").exists()


@pytest.mark.parametrize("invalid", [
    {"method": "POST"},
    {"route": "/api/accounts/PRIVATE_MARKER"},
    {"route": "/api/accounts/{accountId}?token=PRIVATE_MARKER"},
    {"code": "PRIVATE_MARKER"},
    {"status_code": True},
    {"elapsed_ms": -1},
])
def test_reject_unsafe_summary(invalid, capsys, tmp_path):
    """拒绝错误输入时，异常和两个输出渠道都不能回显原值。"""
    fields = dict(method="GET", route="/api/accounts/{accountId}", status_code=200, code=0, elapsed_ms=7)
    path = tmp_path / "summary.log"
    with open_logger("user_service", log_file=path) as logger:
        with pytest.raises(ValueError) as error:
            log_request(logger, **(fields | invalid))
    assert "PRIVATE_MARKER" not in str(error.value)
    assert capsys.readouterr().err == ""
    assert path.read_bytes() == b""


def test_demo_offline(tmp_path):
    """仅复制两个示例所需的模块，在没有配置文件和第三方依赖的环境中运行。"""
    root = Path(__file__).resolve().parents[1]
    for relative in ("examples/demo_logging.py", "utils/logger.py"):
        target = tmp_path / relative
        target.parent.mkdir()
        target.write_bytes((root / relative).read_bytes())
    command = [sys.executable, "-B", "-E", "-S", "-X", "utf8", "-m", "examples.demo_logging"]
    for options in ([], ["--log-file", "logs/demo.log"]):
        run = subprocess.run(command + options, cwd=tmp_path, capture_output=True,
                             encoding="utf-8", check=True, timeout=10)
        lines = run.stderr.splitlines()
        assert len(lines) == 3
        assert lines[0].endswith("method=POST route=/api/accounts/login status_code=200 code=0 elapsed_ms=23")
        assert lines[1].endswith("method=GET route=/api/accounts/{accountId} status_code=200 code=0 elapsed_ms=8")
        assert lines[2].endswith("method=GET route=/api/buyers/{buyerId} status_code=401 code=401 elapsed_ms=5")
        if options:
            assert (tmp_path / "logs/demo.log").read_text(encoding="utf-8") == run.stderr
        else:
            assert not list(tmp_path.rglob("*.log"))
