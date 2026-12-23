"""限定当前项目的用例范围，执行 pytest，并按需生成 Allure 单文件报告。"""
from datetime import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import mkdtemp

import pytest


class _ProjectRun:
    """等 pytest 解析完命令行和环境变量后，再确定用例范围和报告目录。"""

    def __init__(self, cases, reports):
        self.cases = cases
        self.reports = reports
        self.results = None

    @pytest.hookimpl(tryfirst=True)
    def pytest_configure(self, config):
        """先于 Allure 初始化结果目录，收集用例和查看帮助时不落盘。"""
        if config.args_source != pytest.Config.ArgsSource.ARGS:
            config.args[:] = [str(self.cases)]
        else:
            for node in config.args:
                # 节点包含文件名、类名和方法名，范围检查只需要文件路径。
                path = Path(node.split("::", 1)[0]).resolve()
                if not path.is_relative_to(self.cases):
                    raise pytest.UsageError("项目入口只接受本项目 cases 目录内的路径或用例节点")

        if config.option.collectonly or config.option.help:
            config.option.allure_report_dir = None
            return

        self.reports.mkdir(exist_ok=True)
        prefix = datetime.now().strftime("run-%Y%m%d-%H%M%S-")
        batch = Path(mkdtemp(prefix=prefix, dir=self.reports))
        self.results = batch / "allure-results"
        config.option.allure_report_dir = str(self.results)


def allure_cli():
    """优先选择当前 Python 环境中的 Allure，再查找系统 PATH。"""
    name = "allure.cmd" if os.name == "nt" else "allure"
    local = Path(sys.prefix) / "node_modules" / ".bin" / name
    return str(local) if local.is_file() else shutil.which("allure")


def generate_report(results):
    """用 Allure 2 生成可离线打开的 HTML，返回生成是否成功。"""
    cli = allure_cli()
    if not cli:
        print("未找到 Allure 2 命令行工具。请安装后生成报告，或使用 --results-only。", file=sys.stderr)
        return False
    output = results.parent / "html"
    try:
        subprocess.run(
            [cli, "generate", str(results), "--single-file", "-o", str(output)],
            check=True, env={**os.environ, "ALLURE_NO_ANALYTICS": "true"},
        )
        report = output / "index.html"
        if not report.is_file():
            raise FileNotFoundError("未生成 index.html")
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Allure 生成失败，请检查 Java 和 Allure 2。{error}", file=sys.stderr)
        return False
    print(f"离线报告：{report.as_uri()}")
    return True


def run_project(cases, reports, args):
    """在项目指定的用例和报告目录中运行，返回可供命令行使用的退出码。

    args 支持 pytest 参数和 --results-only。只收集时不生成报告，
    用例失败时仍可查看结果，报告生成失败不会覆盖 pytest 的失败码。
    """
    if cases.is_symlink() or not cases.is_dir() or reports.is_symlink():
        raise ValueError("请检查本项目的 cases、report 目录，不允许符号链接")

    # 从 IDE 或其他目录启动时也加载仓库内的 pytest 配置。
    options = ["-c", str(cases.parents[2] / "pytest.ini")]
    options.extend(arg for arg in args if arg != "--results-only")
    run = _ProjectRun(cases, reports)
    status = pytest.main(options, plugins=[run, "utils.pytest_guard"])
    results = run.results
    if results is None:
        return status
    if not any(results.glob("*-result.json")):
        print("本次没有用例执行结果，请检查收集信息和筛选条件。", file=sys.stderr)
        return status or pytest.ExitCode.NO_TESTS_COLLECTED

    print(f"Allure 结果目录：{results}", flush=True)
    if "--results-only" in args:
        return status
    generated = generate_report(results)
    if not generated and not status:
        return 1
    return status
