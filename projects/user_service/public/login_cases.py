"""登录练习的输入约定。先检查公开场景表，再把参数交给 pytest 和 Allure。"""
from utils.data_util import GetTestData

LOGIN_COLUMNS = ("name", "account_mode", "password_mode", "http_status", "business_code")


def load_login_cases(path):
    """核对表头和数据类型。模式列只允许约定的标记，错误中不回显原值。"""
    rows = GetTestData.data_for_csv(path, columns=LOGIN_COLUMNS)
    cases = []
    names = set()
    for index, (name, account_mode, password_mode, status, code) in enumerate(rows, start=1):
        location = f"登录场景表第 {index} 条数据"
        if not name.strip() or name in names:
            raise ValueError(f"{location}的 name 为空或重复")
        names.add(name)
        if account_mode not in ("valid", "padded", "empty"):
            raise ValueError(f"{location}的 account_mode 只允许 valid、padded 或 empty")
        if password_mode not in ("valid", "wrong", "empty"):
            raise ValueError(f"{location}的 password_mode 只允许 valid、wrong 或 empty")
        if not status.isdecimal() or len(status) != 3 or not 100 <= int(status) <= 599:
            raise ValueError(f"{location}的 http_status 应为 100 到 599 的整数")
        if not code.isdecimal():
            raise ValueError(f"{location}的 business_code 应为非负整数")
        # CSV 返回字符串，业务断言需要整数。场景名会公开显示在终端和报告中。
        cases.append((name, account_mode, password_mode, int(status), int(code)))
    return cases
