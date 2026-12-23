"""集中管理项目的目录约定，按名称创建新的业务测试项目。"""
import keyword
from pathlib import Path
from shutil import copyfile

ROOT = Path(__file__).resolve().parents[1]
CASES = "cases"
DATA = "data"
REPORT = "report"


class Project:
    """管理 projects 下的一个项目。构造时只校验名称和路径，不写入磁盘。"""

    def __init__(self, name):
        if not name.isidentifier() or keyword.iskeyword(name):
            raise ValueError("项目名须为合法的 Python 模块名")
        self.path = ROOT / "projects" / name
        if self.path.resolve() != self.path:
            raise ValueError("项目目录不能是符号链接")

    def create(self):
        """创建包、数据目录和执行入口。已有项目不会被覆盖。"""
        if self.path.exists():
            raise ValueError("项目已存在，请勿重复创建")
        self.path.mkdir()
        for folder in (CASES, DATA, "public", REPORT):
            (self.path / folder).mkdir()
        for package in (self.path, self.path / CASES, self.path / "public"):
            (package / "__init__.py").touch()
        (self.path / DATA / ".gitkeep").touch()

        copyfile(ROOT / "config/run_template", self.path / "run.py")
        copyfile(ROOT / "config/const_template", self.path / "public/const.py")
