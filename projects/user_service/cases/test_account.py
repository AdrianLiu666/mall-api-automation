"""商城 user-service。买家可以查看自己的账号和档案，匿名访问应被拒绝。"""
import unittest
from urllib.parse import urljoin

import allure
import pytest
import requests

from projects.user_service.public.assertions import checked_data, check_owner_and_phone
from projects.user_service.public.login import login_buyer
from projects.user_service.public.target import target
from utils.request import MyRequest

# Suites 按服务、环境和访问身份分组，Behaviors 按账号与档案功能分组。
pytestmark = [allure.parent_suite("商城 user-service"), allure.epic("商城 user-service")]


@allure.sub_suite("买家登录后查询")
class TestAccount(unittest.TestCase):
    """每条本人查询独立登录，再发送请求、核对结果。"""

    def setUp(self):
        # unittest 在本类每条用例前调用 setUp，账号查询和档案查询各登录一次。
        # enterContext 登记清理动作。即使后续登录失败，也会先关闭会话，再退出测试环境。
        self.host, self.buyer, environment = self.enterContext(target())
        self.client = self.enterContext(requests.Session())
        self.client.trust_env = False
        allure.dynamic.suite(environment)

        result = login_buyer(self.host, self.buyer, self.client)
        self.account_id = result.account_id
        self.header = {"Authorization": "Bearer " + result.token}

    @allure.feature("账号详情")
    @allure.title("买家登录后查看本人账号")
    def test_account_details(self):
        """用登录返回的 accountId 查询账号详情。"""
        url = urljoin(self.host, f"/api/accounts/{self.account_id}")
        with allure.step("GET /api/accounts/{accountId} · 使用买家凭证"):
            req = MyRequest(url, "get", headers=self.header, session=self.client)

        with allure.step("核对账号归属、角色、启用状态和手机号脱敏"):
            data = checked_data(req, 200, 0)
            check_owner_and_phone(data, self.buyer)
            # 用布尔值断言，避免失败报告展示真实账号。
            self.assertTrue(data.get("account") == self.buyer.account, "账号名与预置买家不一致")
            self.assertTrue(data.get("role") == "BUYER", "账号角色不是买家")
            self.assertIs(type(data.get("status")), int, "账号状态应为整数")
            self.assertEqual(1, data["status"], "账号未启用")

    @allure.feature("买家档案")
    @allure.title("买家登录后查看本人档案")
    def test_buyer_profile(self):
        """用预置的 buyerId 查询档案，用 accountId 核对归属。"""
        url = urljoin(self.host, f"/api/buyers/{self.buyer.buyer_id}")
        with allure.step("GET /api/buyers/{buyerId} · 使用买家凭证"):
            req = MyRequest(url, "get", headers=self.header, session=self.client)

        with allure.step("同时核对买家编号、关联账号和手机号脱敏"):
            data = checked_data(req, 200, 0)
            check_owner_and_phone(data, self.buyer)
            self.assertIs(type(data.get("buyerId")), int, "档案编号应为整数")
            self.assertTrue(data["buyerId"] == self.buyer.buyer_id, "档案编号与预置买家不一致")


# 匿名用例单独放在登录测试类外，避免执行 setUp()。每个接口各跑一次。
@pytest.mark.parametrize("path,label", [
    pytest.param("/api/accounts/{accountId}", "账号详情", id="account_details"),
    pytest.param("/api/buyers/{buyerId}", "买家档案", id="buyer_profile"),
])
@allure.sub_suite("匿名查询")
@allure.title("匿名查询{label}被拒绝且不返回资料")
def test_anonymous_access_denied(path, label):
    """对同一买家的两个查询接口分别验证未登录时的访问限制。"""
    with target() as (host, buyer, environment), requests.Session() as client:
        client.trust_env = False
        allure.dynamic.suite(environment)
        allure.dynamic.feature(label)

        url = urljoin(host, path.format(accountId=buyer.account_id, buyerId=buyer.buyer_id))
        with allure.step("GET " + path + " · 匿名访问"):
            req = MyRequest(url, "get", session=client)

        with allure.step("确认 HTTP 401、业务码 401，且 data 存在并为 null"):
            data = checked_data(req, 401, 401)
            # 显式失败，避免异常资料进入断言展开信息。
            if data is not None:
                raise AssertionError("匿名响应的 data 应为 null")
