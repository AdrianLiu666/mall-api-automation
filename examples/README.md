# 接口自动化框架扩展示例

先按[快速开始](../README.md#快速开始)创建并激活虚拟环境。在项目根目录安装依赖，随后可以断网练习。下列演示只使用本机模拟服务、内存数据和演示文件，已配置外部服务时也不会发信或访问真实数据库。

```bash
python -m pip install -r requirements-examples.txt
python -m examples.demo_data
python -m pytest -v projects/user_service/cases/demo_login_data.py
python -m examples.demo_database
python -m examples.demo_email
python -m examples.demo_logging
```

## 1. 把一行数据变成一条登录用例

打开 [login_cases.csv](../projects/user_service/data/login_cases.csv)，再对照 [demo_login_data.py](../projects/user_service/cases/demo_login_data.py)。例如“密码错误”这一行中，`valid` 取本机随机生成的买家账号，`wrong` 在随机密码末尾追加一个字符。pytest 把这一行交给 `test_login`，用例提交 JSON 请求体，预期收到 HTTP 401、业务码 1002，且 `data` 为 `null`。

| 登录场景 | HTTP | 业务码 | 后续步骤 |
| --- | --- | --- | --- |
| 正常登录、账号首尾有空格 | 200 | 0 | 提取身份和令牌，再查本人账号 |
| 账号为空、密码为空 | 400 | 400 | 检查 `data` 为空，结束用例 |
| 密码错误 | 401 | 1002 | 检查 `data` 为空，结束用例 |

先看[场景表读取代码](../projects/user_service/public/login_cases.py)。`load_login_cases` 校验表头、名称、模式和预期值，把数字文本转成整数。随后 `pytest.mark.parametrize` 按顺序将每行数据传给 `test_login`。场景名和参数会公开显示，请勿在任何列填写账号、密码或令牌。

| 列名（按文件顺序） | 填写规则 |
| --- | --- |
| `name` | 唯一的公开场景名，便于在终端和报告中查找 |
| `account_mode` | `valid` 取模拟账号，`padded` 添加首尾空格，`empty` 传空字符串 |
| `password_mode` | `valid` 取模拟密码，`wrong` 追加一个字符，`empty` 传空字符串 |
| `http_status` | 预期 HTTP 状态码，取 100 到 599 的整数 |
| `business_code` | 预期业务码，本练习使用非负整数 |

**课堂练习**

1. 在项目根目录执行 `python -m pytest -v projects/user_service/cases/demo_login_data.py`，确认 5 条通过。
2. 把 CSV 中“密码错误”这一行最后一列的 `1002` 临时改为 `0` 并保存。执行 `python -m pytest -q projects/user_service/cases/demo_login_data.py -k "密码错误"`，观察断言提示“预期业务码 0，实际为 1002”。HTTP 401 仍符合预期。
3. 将该值恢复为 `1002`，重新执行第 1 步。若已安装 [Allure 命令行工具](../README.md#allure-报告)，用下面的命令生成这 5 条用例的独立报告。

```bash
python -m projects.user_service.run -q projects/user_service/cases/demo_login_data.py
```

## 2. 在接口之间传递字段

[JSONPath 工具](../utils/extract.py)从已经解析好的 JSON 对象取值。`$` 表示传入对象的根节点。登录成功后，以下两个字段分别放进查询路径和请求头。

```python
from utils.extract import get_value

account_id = get_value(login.response, "$.data.accountId")
token = get_value(login.response, "$.data.token")
url = f"{base}/api/accounts/{account_id}"
headers = {"Authorization": f"Bearer {token}"}
```

上面是登录用例中的取值片段。若已拿到 `data` 对象，则直接用 `get_value(data, "$.accountId")`。`get_value` 要求恰好匹配一次，字段缺失抛出 `KeyError`，多处命中抛出 `ValueError`，字段值为 JSON `null` 时返回 `None`。取多件商品的编号可用 `get_values(response, "$.data.items[*].id")`，没有匹配项时返回空列表。令牌只传给下游请求，不写入报告和日志。

## 3. 选择参数化数据来源

[读取工具](../utils/data_util.py)与[可运行示例](demo_data.py)使用同一组公开模拟数据。按列传参时需要保持列顺序，按字段名取值时可以直接访问 `row["stock"]`。

| `GetTestData` 方法 | 输入 | 返回 |
| --- | --- | --- |
| `data_for_txt(path, delimiter=",")` | UTF-8 文本，无表头，默认逗号分隔 | 字符串行列表，如 `[["101", "3"]]` |
| `data_for_csv(path)` | UTF-8 CSV，首行是表头，可传 `columns` 核对列名及顺序 | 跳过表头的字符串行列表 |
| `data_for_excel(path, sheet_name)` | 带表头的 `.xlsx`，省略表名时取第一张表 | 行列表，保留数值类型，如 `[[101, 3]]` |
| `data_for_json(path)`、`data_for_yaml(path)` | 非空对象列表 | 字典列表，如 `[{"id": 101, "stock": 3}]` |
| `data_for_mysql(sql, params)` | SELECT 语句和绑定参数，需配置 MySQL | 按查询列顺序返回元组列表，如 `[(101, 3)]`。没有数据时抛出 `ValueError`，避免 pytest 跳过练习 |

Excel 示例会在临时目录生成“商品库存”工作表，读取后自动清理。使用自己的文件时，表头需完整、列名唯一，公式单元格读取工作簿中已保存的计算结果。

## 4. 查询库存与清理缓存

[数据库练习](demo_database.py)用内存表准备三件商品。`demo_mysql(db)` 先按编号查一件，再筛选库存大于 0 的商品，最后取出 `[(101, 3), (103, 5)]`，可传给 `pytest.mark.parametrize("product_id,stock", cases)`。模拟连接只适配示例中的简单查询。

在 [db_util.py](../utils/db_util.py) 中，`execute_one` 返回单条字典或 `None`，`execute_many` 返回一次查询得到的全部字典，`get_list_data` 返回元组列表。SQL 和数据分开传递。单个参数要写成 `(101,)`。下面是 `demo_mysql` 内的查询写法，`db` 由调用方提供。

```python
item = db.execute_one("SELECT id, stock FROM product WHERE id = %s", (101,))
```

`demo_redis(client)` 使用随机购物车键。`nx=True` 避免覆盖已有值，`ex=60` 设置 60 秒过期，读取结束后在 `finally` 中删除本次创建的键。默认字典只演示读写和清理，不模拟过期计时。

## 5. 预览邮件与记录日志

- [邮件示例](demo_email.py)使用随机生成的无效域名地址。`build_message` 组装主题、正文、收件人、抄送人和模拟 HTML 附件。`files` 可传单个路径或多个路径的列表。运行预览不会触发 `send_mail`。
- [日志示例](demo_logging.py)只允许已登记的方法、路由模板、HTTP 状态码、业务码和耗时进入请求摘要。`python -m examples.demo_logging --log-file logs/user_service.log` 同时写入终端和文件。默认单个文件上限为 1 MiB，保留 3 份备份。直接调用 `logger.info()` 输出任意文本时不会自动脱敏。

## 6. 可选的外部服务配置

需要在获准的测试环境练习时，可把根目录的 [.env.example](../.env.example) 复制为 `.env`，仅填写需要的部分。也可以直接设置同名系统环境变量，系统变量优先。[配置读取代码](../config/settings.py)只在调用对应工具时读取配置。不要提交本地 `.env`，不要把密码写进源码、SQL、参数表或日志。

| 工具 | 配置 | 实际调用的效果 |
| --- | --- | --- |
| SMTP_SSL | `SMTP_HOST`、`SMTP_PORT`、`SMTP_USERNAME`、`SMTP_PASSWORD`、`SMTP_SENDER`、`SMTP_TO`，可选 `SMTP_CC` | `send_mail` 会真实投递。多个地址用英文逗号分隔 |
| MySQL | `MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_USERNAME`、`MYSQL_PASSWORD`、`MYSQL_DATABASE` | `with get_mysql_connect() as db` 进入时连接，退出时关闭。练习需有 `product(id, stock)` 表，建议使用只读账号 |
| Redis | `REDIS_HOST`、`REDIS_PORT`、`REDIS_DB`，按需填 `REDIS_USERNAME` 和 `REDIS_PASSWORD` | `with get_redis_connect() as client` 管理客户端，调用 `demo_redis(client)` 会读写一个临时键 |

[数据库示例顶部](demo_database.py)给出了接入代码。若需要将已核对收件人和内容的 Allure 单文件报告作为附件，可参考下面的调用方式。`report_path` 指向某一次运行生成的 `html/index.html`。示例保留注释，避免误发。

```python
from utils.send_message import send_mail

# send_mail("商城接口测试报告", "本次执行结果见附件。", files=report_path)
```
