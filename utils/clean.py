"""仅清理所选项目中过期的 Allure 报告批次。"""
import re
from shutil import rmtree
from time import time

from utils.project import REPORT, ROOT


def clean_report(project, days=10):
    """只删除超出保留期且包含 Allure 结果的批次，返回删除数量。"""
    folder = project / REPORT
    root = ROOT / "projects"
    if days < 1 or project.parent != root or folder.resolve() != folder:
        raise ValueError("请指定项目报告目录和至少 1 天的保留时间")
    if not project.is_dir():
        raise ValueError("项目不存在，请核对项目名")
    # Git 不保留空目录，首次生成报告前无需清理。
    if not folder.exists():
        return 0
    before = time() - days * 86400
    count = 0
    for batch in folder.iterdir():
        if not re.fullmatch(r"run-\d{8}-\d{6}-[a-z0-9_]{8}", batch.name):
            continue
        if batch.is_symlink() or not batch.is_dir() or batch.stat().st_mtime >= before:
            continue
        if not (batch / "allure-results").is_dir():
            continue
        rmtree(batch)
        count += 1
    return count
