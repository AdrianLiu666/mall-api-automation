"""运行 python -m examples.demo_data，对照五种文件格式和 JSONPath 取值方法。"""
from pathlib import Path
from tempfile import TemporaryDirectory

from projects.user_service.public.const import DATA_DIR
from projects.user_service.public.login_cases import load_login_cases
from utils.data_util import GetTestData


def read_excel_sample(products):
    """临时生成带表头的工作簿，演示如何指定工作表。退出时自动删除文件。"""
    from openpyxl import Workbook

    with TemporaryDirectory() as folder:
        path = Path(folder) / "stock.xlsx"
        book = Workbook()
        sheet = book.active
        sheet.title = "商品库存"
        sheet.append(["id", "stock"])
        for product in products:
            sheet.append([product["id"], product["stock"]])
        book.save(path)
        book.close()
        return GetTestData.data_for_excel(path, "商品库存")


def main():
    from utils.extract import get_value, get_values

    # 和 pytest 练习共用表头、模式校验，只展示公开的场景名。
    cases = load_login_cases(DATA_DIR / "login_cases.csv")
    print("CSV 登录场景", [row[0] for row in cases])
    print("TXT 按列读取", GetTestData.data_for_txt(DATA_DIR / "stock.txt"))
    products = GetTestData.data_for_json(DATA_DIR / "stock.json")
    print("JSON 按字段名读取", products)
    print("YAML 按字段名读取", GetTestData.data_for_yaml(DATA_DIR / "stock.yaml"))
    print("Excel 跳过表头", read_excel_sample(products))

    # 使用模拟响应比较提取单个值和列表的区别。
    response = {"data": {"items": products}}
    print("第一件商品的库存", get_value(response, "$.data.items[0].stock"))
    print("全部商品的编号", get_values(response, "$.data.items[*].id"))


if __name__ == "__main__":
    try:
        main()
    except ImportError:
        raise SystemExit("请先安装扩展依赖：python -m pip install -r requirements-examples.txt") from None
