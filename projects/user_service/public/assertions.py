"""登录与查询共用的业务断言。响应摘要附件只写入 HTTP 状态码和业务码。"""
import json
import re

import allure


def checked_data(result, expected_status, expected_code):
    """核对状态码、整数业务码及 data 键，返回 data 的原值。

    由调用方按场景校验返回内容。匿名请求需要明确断言 data 为 None。
    """
    body = result.response
    if not isinstance(body, dict):
        raise AssertionError("预期为 JSON 对象")

    # Python 中 False == 0、0.0 == 0，校验 JSON 整数要同时检查类型和值。
    code = body.get("code")
    summary = {"HTTP": result.status_code, "code": code if type(code) is int else "缺失或非整数"}
    allure.attach(json.dumps(summary, ensure_ascii=False), "响应摘要", allure.attachment_type.JSON)
    if result.status_code != expected_status:
        raise AssertionError(f"预期 HTTP {expected_status}，实际 {result.status_code}")
    if type(code) is not int or code != expected_code:
        # 只展示整数业务码。异常返回的文本或对象可能包含用户资料。
        raise AssertionError(f"预期业务码 {expected_code}，实际为 {summary['code']}")
    if "data" not in body:
        raise AssertionError("响应缺少 data 字段")
    return body["data"]


def check_owner_and_phone(data, buyer):
    """账号和档案都通过 accountId 核对归属，手机号只显示前三位和后四位。"""
    if not isinstance(data, dict):
        raise AssertionError("成功响应的 data 应为对象")
    account_id = data.get("accountId")
    if type(account_id) is not int or account_id != buyer.account_id:
        raise AssertionError("资料与预置账号不匹配")
    phone = data.get("phone")
    if not isinstance(phone, str) or not re.fullmatch(r"[0-9]{3}\*{4}[0-9]{4}", phone):
        raise AssertionError("手机号缺失或未脱敏，预期格式为 138****0000")
