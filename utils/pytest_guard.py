"""默认用例、指定节点和框架自检共用的 pytest 启动检查。"""
import sys

import allure_commons
import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    """在收集用例前检查最终参数，包括来自 PYTEST_ADDOPTS 的选项。"""
    if sys.flags.optimize:
        raise pytest.UsageError("请关闭 Python 优化模式（-O、-OO 或 PYTHONOPTIMIZE），以免跳过断言")
    if config.getoption("showlocals"):
        # 局部变量可能含登录请求体，pytest 和 Allure 都可能保存失败堆栈。
        raise pytest.UsageError("请移除 -l 或 --showlocals，避免在失败堆栈中暴露凭据")
    # 即使没有打开局部变量，长堆栈也会展示函数入参（如账号资料和请求体）。
    # 保留错误位置和原因，不把这些参数写入控制台或 Allure 的失败详情。
    if config.getoption("fulltrace") or config.getoption("tbstyle") in ("long", "auto"):
        config.option.fulltrace = False
        config.option.tbstyle = "short"


class _ReportPrivacy:
    """Allure 默认会记录运行机器名和线程标识，分享教学报告时不需要这些信息。"""

    @allure_commons.hookimpl(tryfirst=True)
    def report_result(self, result):
        # 在写入 JSON 前移除，避免生成单文件 HTML 时再次带入。
        result.labels[:] = [label for label in result.labels if label.name not in {"host", "thread"}]


def pytest_sessionstart(session):
    """项目入口和直接使用 pytest --alluredir 的方式都应用同一规则。"""
    if session.config.getoption("allure_report_dir", default=None):
        privacy = _ReportPrivacy()
        manager = allure_commons.plugin_manager
        manager.register(privacy)
        session.config.add_cleanup(lambda: manager.unregister(privacy))
