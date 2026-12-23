"""原生 Requests 示例。用 pytest 指定本文件单独运行。"""
import re

import requests

from projects.user_service import mock_service


def test_account_details():
    """验证买家登录后能查到本人账号。"""
    # 模拟服务只监听本机，退出 with 时自动关闭。两次请求都直接使用 Requests。
    with mock_service.serve() as base_url, requests.Session() as client:
        # 本机请求不经过环境代理，也不读取本机保存的认证信息。
        client.trust_env = False

        # 第一步：使用本机模拟服务提供的虚构买家登录。
        account = mock_service.USER
        password = mock_service.PASSWORD
        login_url = base_url + "/api/accounts/login"
        login_data = {"account": account, "password": password}

        # json 参数会把字典转成 JSON 请求体，并设置 Content-Type。
        # 设置超时时间并关闭自动跳转，便于检查接口本身返回的状态码。
        login_response = client.post(
            url=login_url,
            json=login_data,
            timeout=10,
            allow_redirects=False,
        )

        # 先检查 HTTP 状态，再解析 JSON。对响应内容先比较再断言，避免失败时展示凭据。
        assert login_response.status_code == 200, "登录接口 HTTP 状态码错误"
        login_result = login_response.json()
        login_is_object = isinstance(login_result, dict)
        assert login_is_object, "登录响应应为 JSON 对象"
        # 先检查整数类型，避免 False 和 0.0 被当作业务码 0。
        login_code = login_result.get("code")
        login_ok = type(login_code) is int and login_code == 0
        assert login_ok, "登录失败"
        user = login_result.get("data")
        user_is_object = isinstance(user, dict)
        assert user_is_object, "登录响应的 data 应为对象"
        is_buyer = user.get("role") == "BUYER"
        assert is_buyer, "登录用户不是买家"

        # 第二步：核对登录结果和预置账号，避免登录与查询都返回同一个错误编号时误判成功。
        token = user.get("token")
        account_id = user.get("accountId")
        valid_token = isinstance(token, str) and bool(token.strip())
        assert valid_token, "登录接口未返回有效令牌"
        valid_id = type(account_id) is int and account_id == mock_service.ACCOUNT["accountId"]
        assert valid_id, "登录接口返回的账号 ID 无效"

        # 第三步：把 accountId 放入请求路径，把 token 放入请求头。
        account_url = f"{base_url}/api/accounts/{account_id}"
        headers = {"Authorization": f"Bearer {token}"}
        account_response = client.get(
            url=account_url,
            headers=headers,
            timeout=10,
            allow_redirects=False,
        )

        # 第四步：查询成功后，还要确认返回的资料属于刚才登录的买家。
        assert account_response.status_code == 200, "账号详情接口 HTTP 状态码错误"
        account_result = account_response.json()
        account_is_object = isinstance(account_result, dict)
        assert account_is_object, "账号详情响应应为 JSON 对象"
        account_code = account_result.get("code")
        query_ok = type(account_code) is int and account_code == 0
        assert query_ok, "查询账号详情失败"
        data = account_result.get("data")
        data_is_object = isinstance(data, dict)
        assert data_is_object, "账号详情响应的 data 应为对象"

        detail_id = data.get("accountId")
        same_id = type(detail_id) is int and detail_id == account_id
        assert same_id, "详情中的账号 ID 与登录结果不一致"
        same_account = data.get("account") == account
        assert same_account, "详情中的账号名与登录账号不一致"
        buyer_role = data.get("role") == "BUYER"
        assert buyer_role, "账号角色不是买家"
        status = data.get("status")
        enabled = type(status) is int and status == 1
        assert enabled, "账号未启用"

        # fullmatch 要求整个字段恰好是 3 位数字、4 个星号和 4 位数字。
        phone = data.get("phone")
        masked = isinstance(phone, str) and re.fullmatch(r"[0-9]{3}\*{4}[0-9]{4}", phone) is not None
        assert masked, "手机号缺失或未脱敏，预期格式为 138****0000"
