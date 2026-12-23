"""按需开启终端日志和滚动文件日志。调用方负责选择可以公开的内容。"""
from contextlib import contextmanager
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


@contextmanager
def open_logger(name, *, log_file=None, max_bytes=1024 * 1024, backup_count=3):
    """默认只写终端。指定 log_file 后，单个文件默认上限为 1 MiB，保留 3 份备份。"""
    # 每个 with 块独立使用自己的记录器，同名调用也不会在共享记录器上叠加处理器。
    logger = logging.Logger(name, level=logging.INFO)
    logger.propagate = False
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )

    try:
        logger.addHandler(logging.StreamHandler())
        if log_file is not None:
            # 两个参数中的任一个为 0 都可能让文件持续增长。
            if max_bytes <= 0 or backup_count <= 0:
                raise ValueError("文件大小和备份数量都必须为正数")
            path = Path(log_file)
            path.parent.mkdir(parents=True, exist_ok=True)
            logger.addHandler(RotatingFileHandler(
                path, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8"
            ))

        for handler in logger.handlers:
            handler.setFormatter(formatter)
        yield logger
    finally:
        # 用例中途失败时也要释放文件，尤其是在 Windows 上。
        for handler in logger.handlers.copy():
            logger.removeHandler(handler)
            handler.close()
