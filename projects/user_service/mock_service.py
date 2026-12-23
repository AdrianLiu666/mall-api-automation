"""在本机模拟一个买家的登录、账号详情和档案查询。

模拟服务使用内存中的固定资料和令牌，省略数据库、令牌签发和过期处理。
这些简化规则只用于离线练习和框架自检，真实接口行为需另行验证。
"""

from contextlib import contextmanager
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import secrets
from threading import Thread

# 每个进程在内存中生成虚构凭据。统一前缀便于自检识别误写入报告的值。
MOCK_PREFIX = "mockOnly"
USER = MOCK_PREFIX + secrets.token_hex(5)
PASSWORD = MOCK_PREFIX + secrets.token_hex(6)
TOKEN = MOCK_PREFIX + secrets.token_urlsafe(24)
ACCOUNT = {
    "accountId": 42,
    "account": USER,
    "role": "BUYER",
    "status": 1,
    "name": "模拟买家",
    "phone": "138****0000",
}
BUYER = {"buyerId": 73, "accountId": ACCOUNT["accountId"], "phone": ACCOUNT["phone"]}


class Handler(BaseHTTPRequestHandler):
    """处理模拟请求。每次只修改响应副本，避免故障影响后续用例。"""

    def log_message(self, *args):
        # 关闭默认 HTTP 访问日志，避免记录带账号编号的实际路径。
        pass

    def reply(self, status, code, data=None):
        """分别指定 HTTP 状态和 JSON 业务码，未提供数据时写入 null。"""
        message = {0: "success", 401: "未登录或登录已过期"}.get(code, "模拟服务错误")
        # Python 中 False == 0，注入此故障可检查用例是否核对了业务码的类型。
        if self.server.fault == "bool-code" and code == 0:
            code = False
        body = {"code": code, "message": message, "data": data}
        content = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self):
        """校验登录参数和模拟凭据，登录成功后返回买家身份及令牌。"""
        if self.path != "/api/accounts/login":
            return self.reply(404, 404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(size))
        except ValueError:
            return self.reply(400, 400)
        if not isinstance(payload, dict):
            return self.reply(400, 400)
        account, password = payload.get("account"), payload.get("password")
        if not all(isinstance(value, str) and value.strip() for value in (account, password)):
            return self.reply(400, 400)
        # 账号去掉首尾空格，密码保留原值参与校验。
        if account.strip() != USER or password != PASSWORD:
            return self.reply(401, 1002)

        # 每次故障注入只改变一个条件。空白令牌仍然有 token 键。
        token = " " if self.server.fault == "empty-token" else TOKEN
        self.reply(200, 0, {
            # 仅在本机示例中让 userId 与 accountId 同值，查询档案仍需 buyerId。
            "accountId": ACCOUNT["accountId"], "userId": ACCOUNT["accountId"],
            "role": ACCOUNT["role"], "token": token, "name": ACCOUNT["name"],
        })

    def do_GET(self):
        """按对应编号查找资料。缺少有效令牌时默认返回 HTTP 401 和空数据。"""
        if self.path == f"/api/accounts/{ACCOUNT['accountId']}":
            data = ACCOUNT.copy()
        elif self.path == f"/api/buyers/{BUYER['buyerId']}":
            # 买家档案。路径使用 buyerId，归属使用 accountId。
            data = BUYER.copy()
        else:
            return self.reply(404, 404)

        # 已使用登录会话的请求应携带完整的 Bearer 令牌。
        if self.headers.get("Authorization") != "Bearer " + TOKEN:
            leaked = data if self.server.fault == "guest-data" else None
            return self.reply(401, 401, leaked)
        if self.server.fault == "wrong-account":
            data["accountId"] = ACCOUNT["accountId"] + 1
        elif self.server.fault == "bad-phone":
            data["phone"] = "abc*"
        self.reply(200, 0, data)


@contextmanager
def serve(fault=None):
    """进入 with 时提供本机服务地址，退出时关闭服务并等待线程结束。

    fault 默认为 None。框架自检每次可指定一种故障。
    empty-token 返回空白令牌，wrong-account 返回错误的账号归属，
    guest-data 让匿名请求获取资料，bad-phone 返回格式错误的手机号，
    bool-code 将成功响应的整数业务码 0 换成布尔值 False。
    """
    # 端口 0 表示由系统分配空闲端口，多个用例可各自启动服务。
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.fault = fault
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.03}, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()
