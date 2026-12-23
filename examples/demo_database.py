"""运行 python -m examples.demo_database，只在内存里练习查询和缓存操作。

准备好测试库配置、驱动和与本例同结构的 product 表后，可以单独调用以下代码。
Redis 示例会写入临时键，请仅在允许写入的测试库使用。

    from utils.db_util import get_mysql_connect, get_redis_connect
    from examples.demo_database import demo_mysql, demo_redis

    with get_mysql_connect() as db:
        item, available, cases = demo_mysql(db)

    with get_redis_connect() as client:
        quantity = demo_redis(client)
"""

from contextlib import closing
import sqlite3
from uuid import uuid4

from utils.db_util import Mysql


def demo_mysql(db):
    """查询一件商品、全部有库存的商品，以及用于参数化测试的商品编号和库存。"""
    # SQL 和参数分开传。只有一个参数时，(101,) 末尾的逗号不能省略。
    item = db.execute_one("SELECT id, stock FROM product WHERE id = %s", (101,))
    sql = "SELECT id, stock FROM product WHERE stock > %s ORDER BY id"
    available = db.execute_many(sql, (0,))
    # 每个元组对应一条用例，可传给 @pytest.mark.parametrize("product_id, stock", cases)。
    cases = db.get_list_data(sql, (0,))
    return item, available, cases


def demo_redis(client):
    """演示写入、读取和删除购物车商品数量。"""
    key = f"demo:cart:{uuid4().hex}"
    # nx=True 只允许新增，ex=60 让键在进程意外退出后也能自动过期。
    if not client.set(key, "2", nx=True, ex=60):
        raise RuntimeError("临时键已存在，停止演示")
    try:
        return client.get(key)
    finally:
        client.delete(key)


# 以下代码只为离线练习准备数据，业务用例无需复制。
class _DemoCursor(sqlite3.Cursor):
    def execute(self, sql, params=None):
        # 仅适配本例固定 SQL 中的占位符，具体参数仍由 SQLite 绑定。
        return super().execute(sql.replace("%s", "?"), params or ())


class _DemoConnection(sqlite3.Connection):
    def cursor(self, row_factory=None):
        cursor = super().cursor(_DemoCursor)
        cursor.row_factory = row_factory
        return cursor


def _dict_row(cursor, row):
    return {column[0]: value for column, value in zip(cursor.description, row)}


class _DemoRedis:
    """字典只模拟本次练习的读写和删除，不模拟 Redis 后台过期计时。"""

    def __init__(self):
        self.data = {}

    def set(self, key, value, *, nx, ex):
        if nx and key in self.data:
            return None
        self.data[key] = value
        return True

    def get(self, key):
        return self.data.get(key)

    def delete(self, key):
        self.data.pop(key, None)


def main():
    with closing(sqlite3.connect(":memory:", factory=_DemoConnection)) as connection:
        connection.execute("CREATE TABLE product (id INTEGER PRIMARY KEY, stock INTEGER)")
        connection.executemany("INSERT INTO product VALUES (?, ?)", [(101, 3), (102, 0), (103, 5)])
        item, available, cases = demo_mysql(Mysql(connection, _dict_row))

    print("MySQL 离线练习（SQLite 内存表）")
    print("单条记录", item)
    print("有库存的商品", available)
    print("参数化数据", cases)
    print("Redis 离线练习（内存字典）")
    print("购物车数量为", demo_redis(_DemoRedis()))


if __name__ == "__main__":
    main()
