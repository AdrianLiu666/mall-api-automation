"""读取参数化数据。按行返回测试数据，不在导入模块时打开文件或连接数据库。"""
import csv
import json
from pathlib import Path


def _table(rows, *, has_header, columns=None):
    """忽略完全空白的行，拒绝列数不一致的行，保留字段中的空格和空值。"""
    data = []
    width = None
    for number, row in enumerate(rows, start=1):
        if all(value is None or not str(value).strip() for value in row):
            continue
        if width is None:
            width = len(row)
            if has_header:
                # Excel 会按整张表最宽的行补空列，空表头通常意味着数据溢出。
                names = ["" if value is None else str(value).strip() for value in row]
                if not all(names) or len(set(names)) != width:
                    raise ValueError("表头不允许空列或重名，请核对每列数据")
                if columns is not None and names != list(columns):
                    raise ValueError("请按以下顺序设置表头：" + ", ".join(columns))
                continue
        if len(row) != width:
            raise ValueError(f"第 {number} 行列数有误，预期 {width} 列")
        data.append(list(row))
    if not data:
        raise ValueError("文件中没有可用的参数化数据")
    return data


def _read_text_table(file_name, *, delimiter=",", has_header, columns=None):
    """严格检查引号，防止一个未闭合的字段吞掉后续用例。错误中不展示原文。"""
    with open(file_name, encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, delimiter=delimiter, strict=True)
        try:
            return _table(reader, has_header=has_header, columns=columns)
        except csv.Error:
            raise ValueError(f"第 {reader.line_num} 行附近格式有误，请检查引号和分隔符") from None


def _records(rows):
    """JSON 和 YAML 用字段名标识参数，保留数字、布尔等原始类型。"""
    if not isinstance(rows, list) or not rows:
        raise ValueError("参数化数据应为非空列表")
    for number, item in enumerate(rows, start=1):
        if not isinstance(item, dict) or not item:
            raise ValueError(f"第 {number} 项应为非空对象")
    return rows


class GetTestData:
    """按数据来源选择方法。文件名可传字符串或 pathlib.Path。"""

    @staticmethod
    def data_for_txt(file_name, delimiter=","):
        """读取无表头的 UTF-8 文本。默认用逗号分隔，也可指定制表符等分隔符。"""
        return _read_text_table(file_name, delimiter=delimiter, has_header=False)

    @staticmethod
    def data_for_csv(file_name, *, columns=None):
        """按列返回字符串。若用例依赖列顺序，可传入 columns 核对表头后再读取。"""
        return _read_text_table(file_name, has_header=True, columns=columns)

    @staticmethod
    def data_for_excel(file_name, sheet_name=None):
        """读取 .xlsx，跳过表头。默认取第一张工作表，也可指定表名。"""
        from openpyxl import load_workbook

        book = load_workbook(file_name, read_only=True, data_only=True)
        try:
            sheet = book.worksheets[0] if sheet_name is None else book[sheet_name]
            return _table(sheet.iter_rows(values_only=True), has_header=True)
        finally:
            book.close()

    @staticmethod
    def data_for_json(file_name):
        """读取 JSON 对象列表，每个对象是一组参数。"""
        with open(file_name, encoding="utf-8-sig") as source:
            return _records(json.load(source))

    @staticmethod
    def data_for_yaml(file_name):
        """只加载普通 YAML 数据，避免构造任意 Python 对象。"""
        import yaml

        text = Path(file_name).read_text(encoding="utf-8-sig")
        try:
            return _records(yaml.safe_load(text))
        except yaml.YAMLError as error:
            # 直接显示解析异常可能把文件原文带进测试报告。
            mark = getattr(error, "problem_mark", None)
            where = f"（第 {mark.line + 1} 行，第 {mark.column + 1} 列）" if mark else ""
            raise ValueError(f"YAML 格式有误{where}") from None

    @staticmethod
    def data_for_mysql(sql, params=None, *, settings=None):
        """执行参数化查询，按 SELECT 的列顺序返回元组列表，查询后关闭连接。"""
        from utils.db_util import get_mysql_connect

        with get_mysql_connect(settings) as db:
            rows = db.get_list_data(sql, params)
        # 普通查询允许没有结果。作为参数化数据时，空列表会导致 pytest 跳过用例。
        if not rows:
            raise ValueError("MySQL 未查到参数化数据，请核对查询条件和测试数据")
        return rows
