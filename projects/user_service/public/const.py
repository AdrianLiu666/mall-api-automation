"""以当前项目为基准定位用例、数据和报告，目录名称与创建和清理工具共用。"""
from pathlib import Path

from utils.project import CASES, DATA, REPORT

PROJECT_DIR = Path(__file__).resolve().parents[1]
CASE_DIR = PROJECT_DIR / CASES
DATA_DIR = PROJECT_DIR / DATA
REPORT_DIR = PROJECT_DIR / REPORT
