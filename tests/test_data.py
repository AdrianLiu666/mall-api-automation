"""自检只使用公开的演示数据、临时文件和模拟连接。"""
from unittest.mock import patch

import pytest

from projects.user_service.public.const import DATA_DIR
from projects.user_service.public.login_cases import load_login_cases
from utils.data_util import GetTestData


def test_text_and_csv(tmp_path):
    assert GetTestData.data_for_txt(DATA_DIR / "stock.txt") == [["101", "3"], ["103", "5"]]
    path = tmp_path / "data.txt"
    path.write_text("101|3\n\n103|5\n", encoding="utf-8")
    assert GetTestData.data_for_txt(path, delimiter="|") == [["101", "3"], ["103", "5"]]

    path = tmp_path / "data.csv"
    path.write_text('name,value\n"中文,逗号",\n空格," a "\n', encoding="utf-8-sig")
    assert GetTestData.data_for_csv(path) == [["中文,逗号", ""], ["空格", " a "]]


@pytest.mark.parametrize("text", [
    "", "name,value\n", "name,value\n1\n", "name,value\n1,2,3\n",
    'name,value\n1,"未闭合\n2,3\n',
])
def test_invalid_table(tmp_path, text):
    path = tmp_path / "data.csv"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        GetTestData.data_for_csv(path)


def test_login_columns_must_match(tmp_path):
    path = tmp_path / "login.csv"
    # 两种空值场景的 HTTP 和业务码完全相同，列错位时接口断言无法发现问题。
    path.write_text("name,password_mode,account_mode,http_status,business_code\n"
                    "账号为空,valid,empty,400,400\n", encoding="utf-8")
    with pytest.raises(ValueError, match="表头"):
        load_login_cases(path)


@pytest.mark.parametrize("column", ["account_mode", "password_mode", "http_status", "business_code"])
def test_login_invalid_input_is_not_echoed(tmp_path, column):
    fields = ["name", "account_mode", "password_mode", "http_status", "business_code"]
    row = ["正常登录", "valid", "valid", "200", "0"]
    row[fields.index(column)] = "PRIVATE_MARKER"
    path = tmp_path / "login.csv"
    path.write_text(",".join(fields) + "\n" + ",".join(row), encoding="utf-8")
    with pytest.raises(ValueError, match=column) as error:
        load_login_cases(path)
    assert "PRIVATE_MARKER" not in str(error.value)


def test_excel_and_records():
    pytest.importorskip("openpyxl")
    pytest.importorskip("yaml")
    from examples.demo_data import read_excel_sample

    products = GetTestData.data_for_json(DATA_DIR / "stock.json")
    assert products == GetTestData.data_for_yaml(DATA_DIR / "stock.yaml")
    assert read_excel_sample(products) == [[101, 3], [103, 5]]


def test_invalid_json_records(tmp_path):
    path = tmp_path / "data.json"
    for text in ("[]", "{}", "[1]", "[{}]"):
        path.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError):
            GetTestData.data_for_json(path)


def test_mysql_data_closes_connection():
    sql = "SELECT id, stock FROM product WHERE stock > %s"
    with patch("utils.db_util.get_mysql_connect") as connect:
        db = connect.return_value.__enter__.return_value
        db.get_list_data.return_value = [(101, 3)]
        assert GetTestData.data_for_mysql(sql, (0,)) == [(101, 3)]
        db.get_list_data.assert_called_once_with(sql, (0,))
        connect.return_value.__exit__.assert_called_once()


def test_mysql_empty_data_cannot_skip_cases():
    with patch("utils.db_util.get_mysql_connect") as connect:
        connect.return_value.__enter__.return_value.get_list_data.return_value = []
        with pytest.raises(ValueError, match="未查到参数化数据"):
            GetTestData.data_for_mysql("SELECT id FROM product")
        connect.return_value.__exit__.assert_called_once()


def test_jsonpath_distinguishes_missing_null_and_multiple():
    pytest.importorskip("jsonpath_ng")
    from utils.extract import get_value, get_values

    data = {"id": 0, "enabled": False, "data": None, "items": [{"id": 1}, {"id": 2}]}
    assert get_value(data, "$.id") == 0
    assert get_value(data, "$.enabled") is False
    assert get_value(data, "$.data") is None
    assert get_values(data, "$.items[*].id") == [1, 2]
    assert get_values(data, "$.missing") == []
    with pytest.raises(KeyError):
        get_value(data, "$.missing")
    with pytest.raises(ValueError, match="多个"):
        get_value(data, "$..id")


def test_yaml_error_does_not_disclose_input(tmp_path):
    pytest.importorskip("yaml")
    import traceback

    path = tmp_path / "data.yaml"
    path.write_text("- id: [PRIVATE_MARKER, }", encoding="utf-8")
    with pytest.raises(ValueError, match="第 1 行") as error:
        GetTestData.data_for_yaml(path)
    assert "PRIVATE_MARKER" not in "".join(traceback.format_exception(error.value))


def test_excel_rejects_data_outside_header(tmp_path):
    excel = pytest.importorskip("openpyxl")
    path = tmp_path / "stock.xlsx"
    book = excel.Workbook()
    book.active.append(["id", "stock"])
    book.active.append([101, 3, 5])
    book.save(path)
    book.close()
    with pytest.raises(ValueError, match="表头"):
        GetTestData.data_for_excel(path)
