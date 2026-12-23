"""单独运行本文件，观察一份 CSV 如何驱动多个本机登录场景。"""
import allure
import pytest
import requests

from projects.user_service import mock_service
from projects.user_service.public.assertions import checked_data
from projects.user_service.public.const import DATA_DIR
from projects.user_service.public.login_cases import LOGIN_COLUMNS, load_login_cases
from utils.extract import get_value
from utils.request import MyRequest

# pytest 和 Allure 会展示参数。文件里只写场景和数据生成方式，凭据在用例内部取用。
cases = load_login_cases(DATA_DIR / "login_cases.csv")


@allure.parent_suite("商城 user-service")
@allure.suite("本机模拟")
@allure.feature("商城登录参数化练习")
@allure.title("{name}")
@pytest.mark.parametrize(
    LOGIN_COLUMNS,
    cases,
    ids=[row[0] for row in cases],
)
def test_login(name, account_mode, password_mode, http_status, business_code):
    """逐行登录，核对失败响应或继续查询本人资料。"""
    accounts = {"valid": mock_service.USER, "padded": f"  {mock_service.USER}  ", "empty": ""}
    passwords = {"valid": mock_service.PASSWORD, "wrong": mock_service.PASSWORD + "!", "empty": ""}
    payload = {"account": accounts[account_mode], "password": passwords[password_mode]}

    with mock_service.serve() as base, requests.Session() as client:
        client.trust_env = False  # 本机练习不经过系统代理，也不读取外部认证信息。
        with allure.step("提交登录请求，检查 HTTP 状态和业务码"):
            login = MyRequest(f"{base}/api/accounts/login", "POST", data=payload, session=client)
            data = checked_data(login, http_status, business_code)
            if business_code != 0:
                if data is not None:
                    raise AssertionError("登录失败时不应返回买家资料")
                return

        with allure.step("提取账号编号和令牌，查询本人账号"):
            # 从完整响应开始取值。编号放入路径，令牌放入请求头。
            account_id = get_value(login.response, "$.data.accountId")
            token = get_value(login.response, "$.data.token")
            # 只断言比较结果，防止响应字段异常时 pytest 打印出其中的敏感内容。
            expected_buyer = type(account_id) is int and account_id == mock_service.ACCOUNT["accountId"]
            assert expected_buyer, "登录账号编号不符"
            is_buyer = get_value(data, "$.role") == "BUYER"
            assert is_buyer, "登录角色不是买家"
            has_token = isinstance(token, str) and bool(token.strip())
            assert has_token, "登录响应缺少有效令牌"

            result = MyRequest(
                f"{base}/api/accounts/{account_id}",
                headers={"Authorization": f"Bearer {token}"},
                session=client,
            )
            detail = checked_data(result, 200, 0)
            owner = get_value(detail, "$.accountId")
            same_owner = type(owner) is int and owner == account_id
            assert same_owner, "账号详情与登录身份不一致"
