"""执行本项目的全部用例，或传入 pytest 节点路径、-k 等条件缩小范围。"""
import sys
from pathlib import Path

if __package__:
    from .public.const import CASE_DIR, REPORT_DIR
else:
    # PyCharm 直接运行文件时，需将仓库根目录加入模块搜索路径。
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from public.const import CASE_DIR, REPORT_DIR

from utils.runner import run_project


def run():
    """转发命令行参数，保留测试失败或报告生成失败的退出码。"""
    return run_project(CASE_DIR, REPORT_DIR, sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(run())
