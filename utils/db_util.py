"""数据库操作。只有进入连接的 with 代码块时才会读取配置、加载可选驱动。"""

from contextlib import closing, contextmanager

from config.settings import MySQLSettings, RedisSettings


class Mysql:
    """每次查询都使用独立游标。把数据通过 params 传给驱动，避免拼接 SQL。"""

    def __init__(self, connection, dict_cursor):
        self._connection = connection
        self._dict_cursor = dict_cursor

    def execute_one(self, sql, params=None):
        """查询一条记录，返回字典。没有记录时返回 None。"""
        with closing(self._connection.cursor(self._dict_cursor)) as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()

    def execute_many(self, sql, params=None):
        """执行一次查询并返回全部记录，每条记录是一个字典。"""
        with closing(self._connection.cursor(self._dict_cursor)) as cursor:
            cursor.execute(sql, params)
            return list(cursor.fetchall())

    def get_list_data(self, sql, params=None):
        """按 SELECT 字段顺序返回元组列表，可直接用于 pytest 参数化。"""
        # 默认游标返回元组。在执行 SQL 的同一个游标上取完数据再关闭。
        with closing(self._connection.cursor()) as cursor:
            cursor.execute(sql, params)
            return list(cursor.fetchall())


@contextmanager
def get_mysql_connect(settings: MySQLSettings | None = None):
    """连接测试库，退出 with 时关闭连接。建议使用只读账号。"""
    if settings is None:
        settings = MySQLSettings.from_env()
    try:
        import pymysql
    except ImportError:
        raise RuntimeError("请先安装 MySQL 驱动，运行 python -m pip install PyMySQL") from None

    try:
        connection = pymysql.connect(
            host=settings.host, port=settings.port, user=settings.username,
            password=settings.password, database=settings.database,
            charset="utf8mb4", connect_timeout=5, read_timeout=10, write_timeout=10,
        )
        with closing(connection):
            yield Mysql(connection, pymysql.cursors.DictCursor)
    except pymysql.MySQLError as error:
        # 驱动原始错误可能包含地址、用户名或查询内容。
        raise RuntimeError(f"MySQL 操作失败（{type(error).__name__}）") from None


@contextmanager
def get_redis_connect(settings: RedisSettings | None = None):
    """提供 redis-py 客户端，get() 读取文本值时返回 str，键不存在时返回 None。"""
    if settings is None:
        settings = RedisSettings.from_env()
    try:
        import redis
    except ImportError:
        raise RuntimeError("请先安装 Redis 驱动，运行 python -m pip install redis") from None

    try:
        client = redis.Redis(
            host=settings.host, port=settings.port, username=settings.username,
            password=settings.password, db=settings.db, decode_responses=True,
            socket_connect_timeout=5, socket_timeout=10,
        )
        with closing(client):
            yield client
    except redis.RedisError as error:
        raise RuntimeError(f"Redis 操作失败（{type(error).__name__}）") from None
