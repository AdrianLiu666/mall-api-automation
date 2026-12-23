"""离线演示商城 user_service 的请求摘要。用 python -m examples.demo_logging 运行。"""
import argparse

from utils.logger import open_logger


# 只允许预先定义的方法和路由模板。实际 URL 可能包含账号编号、查询参数或令牌。
ROUTES = {
    ("POST", "/api/accounts/login"),
    ("GET", "/api/accounts/{accountId}"),
    ("GET", "/api/buyers/{buyerId}"),
}


def log_request(logger, method, route, *, status_code, code, elapsed_ms):
    """只记录五个指定字段。直接调用 logger.info 写自由文本时不会自动脱敏。"""
    if (method, route) not in ROUTES:
        raise ValueError("请使用已登记的请求方法和路由模板")
    # 拒绝字符串和布尔值，避免把错误正文或其他原始响应内容当作业务码写出。
    if not all(type(value) is int for value in (status_code, code, elapsed_ms)):
        raise ValueError("状态码、业务码和毫秒耗时必须为整数")
    if not 100 <= status_code <= 599 or elapsed_ms < 0:
        raise ValueError("HTTP 状态码或毫秒耗时超出范围")
    logger.info(
        "请求完成 method=%s route=%s status_code=%d code=%d elapsed_ms=%d",
        method, route, status_code, code, elapsed_ms,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-file", help="可选的滚动日志文件路径，默认只写终端")
    args = parser.parse_args()
    # 以下是模拟数据，不发送请求。账号、密码、令牌、联系方式和数据库连接均不传入日志。
    with open_logger("user_service", log_file=args.log_file) as logger:
        log_request(logger, "POST", "/api/accounts/login", status_code=200, code=0, elapsed_ms=23)
        log_request(logger, "GET", "/api/accounts/{accountId}", status_code=200, code=0, elapsed_ms=8)
        # 匿名查询被拒绝符合场景预期，仍然记录为 INFO。
        log_request(logger, "GET", "/api/buyers/{buyerId}", status_code=401, code=401, elapsed_ms=5)


if __name__ == "__main__":
    main()
