"""发送 HTTP 请求并解析 JSON 响应。各项目自行核对状态码和业务字段。"""

import requests


class MyRequest:
    """创建实例时立即发送一次请求，解析完成后可直接读取结果。

    请求参数
        url 是完整的接口地址。method 支持 GET 和 POST，忽略大小写，默认 GET。
        GET 将 data 作为查询参数。POST 默认发送 JSON，is_json=False 时提交表单。
        headers 可传入请求头，例如登录后的 Authorization。
        session 可传入 requests.Session，由调用方关闭。timeout 默认为 10 秒。

    结果属性
        status_code 保存 HTTP 状态码。HTTP 401 本身不会触发异常。
        response 保存 JSON 解析后的 Python 值，例如包含 code 和 data 的字典。

    异常
        不支持的请求方法或无法解析的 JSON 会触发 ValueError。
        Requests 报告连接失败、超时等错误时，抛出 RuntimeError。
    """

    def __init__(self, url, method="get", data=None, headers=None, is_json=True, *,
                 session=None, timeout=10):
        method = method.upper()
        client = session if session is not None else requests
        response = _send_request(client, method, url, data, headers, is_json, timeout)
        self.status_code = response.status_code
        self.response = _parse_json(method, response)


def _send_request(client, method, url, data, headers, is_json, timeout):
    """按请求方法选择参数位置，返回接口的原始 HTTP 响应。"""
    if method == "GET":
        payload = {"params": data}
    elif method == "POST":
        payload = {"json": data} if is_json else {"data": data}
    else:
        raise ValueError("当前仅支持 GET 和 POST")

    # 保留首次响应，不跟随重定向，也不调用 raise_for_status()。
    # 例如匿名访问用例需要同时检查 HTTP 401、业务码和 data。
    try:
        return client.request(method, url, headers=headers, timeout=timeout,
                              allow_redirects=False, **payload)
    except requests.RequestException as error:
        # 原始异常可能包含带凭据的 URL，只保留请求方法和异常类型。
        raise RuntimeError(f"{method} 请求失败：{type(error).__name__}") from None


def _parse_json(method, response):
    """返回解析后的 JSON 值。解析失败时只报告方法和状态码，避免泄露响应正文。"""
    try:
        return response.json()
    except ValueError:
        raise ValueError(f"{method} 返回 HTTP {response.status_code}，响应不是 JSON") from None
