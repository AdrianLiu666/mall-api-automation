"""管理项目。运行已有项目请使用项目下的 run.py。"""
from utils.clean import clean_report
from utils.project import Project


def main():
    """创建项目或在用户确认保留天数后清理指定项目的旧报告。"""
    choice = input("1 创建项目  2 清理过期 Allure 报告  其他键退出\n请选择：").strip()
    if choice not in {"1", "2"}:
        return
    project = Project(input("请输入项目名：").strip())
    if choice == "1":
        project.create()
        print("已创建项目", project.path)
        return

    days = int(input("保留最近几天的报告（默认 10 天）：").strip() or 10)
    if input(f"清理 {project.path.name} 中超过 {days} 天的报告批次？输入 DELETE 确认：") == "DELETE":
        print("已清理批次数", clean_report(project.path, days))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(str(error)) from None
