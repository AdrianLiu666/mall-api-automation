"""调用方覆盖 pytest.ini 的 addopts 时，仍启用共用的启动检查。"""


def pytest_configure(config):
    """从 IDE 或仓库外启动时，已由运行器加载的插件无需重复注册。"""
    if not config.pluginmanager.hasplugin("utils.pytest_guard"):
        config.pluginmanager.import_plugin("utils.pytest_guard")
