"""数据库自检只使用内存数据和驱动替身，不需要数据库服务。"""

from secrets import token_hex
import sys
import traceback
from unittest.mock import Mock, call

import pytest

from config.settings import MySQLSettings, RedisSettings
from examples import demo_database
from utils.db_util import get_mysql_connect, get_redis_connect


class DriverError(Exception):
    """模拟数据库驱动可能携带敏感信息的异常。"""


def test_demo_is_offline(monkeypatch, capsys):
    def refuse_config():
        pytest.fail("离线演示不应读取数据库配置")

    for settings in (MySQLSettings, RedisSettings):
        monkeypatch.setattr(settings, "from_env", refuse_config)
    for driver in ("pymysql", "redis"):
        monkeypatch.setitem(sys.modules, driver, None)

    demo_database.main()
    output = capsys.readouterr().out
    assert "单条记录 {'id': 101, 'stock': 3}" in output
    assert "有库存的商品 [{'id': 101, 'stock': 3}, {'id': 103, 'stock': 5}]" in output
    assert "[(101, 3), (103, 5)]" in output
    assert "购物车数量为 2" in output


def test_mysql_queries(monkeypatch):
    # 配置内容仅供核对传参，整个测试不会创建网络连接。
    settings = MySQLSettings(token_hex(), 3306, token_hex(), token_hex(), token_hex())
    monkeypatch.setattr(MySQLSettings, "from_env", lambda: settings)
    driver = Mock(MySQLError=DriverError)
    monkeypatch.setitem(sys.modules, "pymysql", driver)
    connection = driver.connect.return_value
    one, many, tuples, missing = Mock(), Mock(), Mock(), Mock()
    connection.cursor.side_effect = [one, many, tuples, missing]
    one.fetchone.return_value = {"stock": 3}
    many.fetchall.return_value = ({"stock": 3}, {"stock": 5})
    tuples.fetchall.return_value = ((3,), (5,))
    missing.fetchone.return_value = None

    sql = "SELECT stock FROM product WHERE stock > %s"
    with get_mysql_connect() as db:
        assert db.execute_one(sql, (0,)) == {"stock": 3}
        assert db.execute_many(sql, (0,)) == [{"stock": 3}, {"stock": 5}]
        assert db.get_list_data(sql, (0,)) == [(3,), (5,)]
        assert db.execute_one(sql, (9,)) is None
        connection.close.assert_not_called()

    options = driver.connect.call_args.kwargs
    assert options["host"] == settings.host and options["port"] == settings.port
    assert options["user"] == settings.username and options["password"] == settings.password
    assert options["database"] == settings.database
    dict_cursor = driver.cursors.DictCursor
    assert connection.cursor.call_args_list == [
        call(dict_cursor), call(dict_cursor), call(), call(dict_cursor),
    ]
    for cursor in (one, many, tuples):
        cursor.execute.assert_called_once_with(sql, (0,))
        cursor.close.assert_called_once_with()
    missing.execute.assert_called_once_with(sql, (9,))
    missing.close.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_mysql_error_closes_cursor_and_connection(monkeypatch):
    settings = MySQLSettings(token_hex(), 3306, token_hex(), token_hex(), token_hex())
    driver = Mock(MySQLError=DriverError)
    monkeypatch.setitem(sys.modules, "pymysql", driver)
    connection = driver.connect.return_value
    cursor = connection.cursor.return_value
    cursor.execute.side_effect = DriverError(settings.password)

    with pytest.raises(RuntimeError, match="MySQL") as error:
        with get_mysql_connect(settings) as db:
            db.get_list_data("SELECT stock FROM product")
    assert settings.password not in "".join(traceback.format_exception(error.value))
    cursor.close.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_redis_demo_cleans_up_on_failure(monkeypatch):
    settings = RedisSettings(token_hex(), 6379, token_hex(), token_hex(), 1)
    monkeypatch.setattr(RedisSettings, "from_env", lambda: settings)
    driver = Mock(RedisError=DriverError)
    monkeypatch.setitem(sys.modules, "redis", driver)
    client = driver.Redis.return_value
    client.get.side_effect = DriverError(settings.password)

    with pytest.raises(RuntimeError, match="Redis") as error:
        with get_redis_connect() as redis:
            demo_database.demo_redis(redis)
    assert settings.password not in "".join(traceback.format_exception(error.value))
    options = driver.Redis.call_args.kwargs
    assert options["host"] == settings.host and options["port"] == settings.port
    assert options["username"] == settings.username and options["password"] == settings.password
    assert options["db"] == settings.db and options["decode_responses"] is True
    key = client.get.call_args.args[0]
    client.set.assert_called_once_with(key, "2", nx=True, ex=60)
    client.delete.assert_called_once_with(key)
    client.close.assert_called_once_with()


def test_redis_does_not_delete_existing_key():
    client = Mock()
    client.set.return_value = None
    with pytest.raises(RuntimeError, match="临时键"):
        demo_database.demo_redis(client)
    client.get.assert_not_called()
    client.delete.assert_not_called()


@pytest.mark.parametrize("driver,factory", [
    ("pymysql", get_mysql_connect),
    ("redis", get_redis_connect),
])
def test_missing_optional_dependency(monkeypatch, driver, factory):
    monkeypatch.setitem(sys.modules, driver, None)
    with pytest.raises(RuntimeError, match=f"(?i){driver}"):
        with factory(Mock()):
            pytest.fail("缺少驱动时应在连接前提示安装对应依赖")
