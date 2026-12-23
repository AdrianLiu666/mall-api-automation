"""选择测试环境。远端用例仅调用登录与查询接口，使用预置买家。"""
from contextlib import contextmanager
from dataclasses import dataclass
import os
from urllib.parse import urlsplit

from .const import PROJECT_DIR

# 远端地址单独保存在 Git 忽略的本地文件中，不写入源码。
ALLOWED_BASE_FILE = PROJECT_DIR / ".allowed_base_url"
FIELDS = ("MALL_USER", "MALL_PASSWORD", "ACCOUNT_ID", "BUYER_ID")


@dataclass(frozen=True, repr=False)
class Buyer:
    """预置买家资料。关闭自动生成的对象摘要，以免显示登录凭据。"""

    account: str
    password: str
    account_id: int
    buyer_id: int


def read_id(name):
    """从环境变量读取正整数编号。校验失败时只提示配置项名称。"""
    value = os.environ[name]
    if not value.isdecimal() or int(value) < 1:
        raise ValueError(f"{name} 必须是预置买家的正整数编号")
    return int(value)


def read_base_url():
    """核对本地许可地址。接口路径从根目录开始，不能带服务路径前缀。"""
    base = os.environ["BASE_URL"].rstrip("/")
    if not ALLOWED_BASE_FILE.is_file():
        raise ValueError("远端访问未启用。使用本机模拟请清除五项远端配置")
    # 同时兼容 Windows 编辑器保存的带 BOM 的 UTF-8 文件。
    allowed = ALLOWED_BASE_FILE.read_text(encoding="utf-8-sig").strip().rstrip("/")
    if not base or base != allowed:
        raise ValueError("BASE_URL 与本地许可地址不一致")
    try:
        url = urlsplit(base)
        valid = (
            url.scheme in ("http", "https") and url.hostname and url.port != 0
            and url.username is None and base == f"{url.scheme}://{url.netloc}"
            and "\\" not in base and not any(c.isspace() for c in base)
        )
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("BASE_URL 只允许 HTTP 或 HTTPS 协议、主机和可选端口")
    return base


@contextmanager
def target():
    """提供服务地址、预置买家和环境名称。退出时只关闭本次启动的模拟服务。"""
    # 仅在完全没有提供远端配置时启用模拟。配置不完整时不能用模拟结果代替联调。
    if not any(name in os.environ for name in ("BASE_URL", *FIELDS)):
        from .. import mock_service as demo
        with demo.serve() as base:
            yield base, Buyer(demo.USER, demo.PASSWORD, demo.ACCOUNT["accountId"],
                              demo.BUYER["buyerId"]), "本机模拟"
        return

    missing = [name for name in ("BASE_URL", *FIELDS) if not os.getenv(name)]
    if missing:
        raise ValueError("远端环境缺少配置：" + ", ".join(missing))
    base = read_base_url()
    buyer = Buyer(os.environ["MALL_USER"], os.environ["MALL_PASSWORD"],
                  read_id("ACCOUNT_ID"), read_id("BUYER_ID"))
    yield base, buyer, "远端测试环境"
