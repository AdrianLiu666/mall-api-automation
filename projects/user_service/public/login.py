"""买家登录。核对身份后，把查询所需的账号编号和令牌一起返回。"""
from dataclasses import dataclass
from urllib.parse import urljoin

import allure

from projects.user_service.public.assertions import checked_data
from utils.request import MyRequest


@dataclass(frozen=True, repr=False)
class LoginResult:
    """登录后的身份与凭据。禁用自动生成的 repr，避免打印时带出敏感值。"""

    account_id: int
    token: str


def login_buyer(host, buyer, client) -> LoginResult:
    """用当前会话登录预置买家，返回下游请求所需的账号编号和令牌。

    角色、账号归属或令牌校验失败时抛出 AssertionError，不继续查询。
    """
    url = urljoin(host, "/api/accounts/login")
    payload = {"account": buyer.account, "password": buyer.password}
    with allure.step("POST /api/accounts/login · 核对买家身份并提取令牌"):
        req = MyRequest(url, "post", data=payload, session=client)
        user = checked_data(req, 200, 0)
        if not isinstance(user, dict):
            raise AssertionError("登录响应的 data 应为对象")

        account_id = user.get("accountId")
        if type(account_id) is not int or account_id != buyer.account_id:
            raise AssertionError("登录账号编号不符")
        if user.get("role") != "BUYER":
            raise AssertionError("登录角色不是买家")
        token = user.get("token")
        if not isinstance(token, str) or not token.strip():
            raise AssertionError("登录响应缺少有效令牌")
        return LoginResult(account_id=account_id, token=token)
