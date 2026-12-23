# Mall API Automation

基于 Python、Requests、pytest 和 Allure 的商城接口自动化测试框架。以买家登录和查询本人资料为例，展示如何封装 HTTP 请求、复用登录结果，并验证匿名访问会被拒绝。

默认使用[本机模拟服务](projects/user_service/mock_service.py)。模拟账号、密码和令牌在进程内随机生成。每条用例独立创建会话，服务仅监听 `127.0.0.1` 的临时端口，结束时自动关闭。安装依赖后即可离线运行。

## 快速开始

在包含 `pytest.ini` 和 `requirements.txt` 的项目根目录打开终端。下面以 Python 3.11 为例。后续命令都在这个目录和同一个虚拟环境中执行。使用 PyCharm 时，选择项目下的 `.venv` 作为解释器。

**macOS / Linux**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

安装依赖并执行默认测试集。第一次安装需要联网，运行本机示例无需部署商城服务。

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

仓库初始包含一个业务项目，预期显示 `4 passed`，共发送 2 次登录请求和 4 次查询请求。本机模式无需填写服务地址、账号或密码。如果终端已有远端配置，请先查看[运行环境](#运行环境)。

如需完成所有课堂练习，可直接安装 [扩展依赖](requirements-examples.txt)，再按[扩展示例](#扩展示例)运行。扩展练习不计入默认的 4 条用例。

## 测试范围

两条本人查询用例各自向 `POST /api/accounts/login` 提交 `account` 和 `password`。登录成功需要 HTTP 200、整数业务码 0、预置账号的 `accountId`、买家角色和非空令牌。后续查询通过 `Authorization` 请求头传递 Bearer 令牌。

| 场景 | 请求 | 预期结果 |
| --- | --- | --- |
| 买家登录后查看本人账号 | `GET /api/accounts/{accountId}` | HTTP 200、业务码 0，账号编号和账号名匹配，角色为 BUYER，启用状态为整数 1，手机号已脱敏 |
| 买家登录后查看本人档案 | `GET /api/buyers/{buyerId}` | HTTP 200、业务码 0，档案编号匹配，关联账号属于当前买家，手机号已脱敏 |
| 匿名查询账号详情 | `GET /api/accounts/{accountId}` | HTTP 401、业务码 401，存在 `data` 字段且值为 `null` |
| 匿名查询买家档案 | `GET /api/buyers/{buyerId}` | HTTP 401、业务码 401，存在 `data` 字段且值为 `null` |

- 账号详情使用登录返回的 `accountId`。买家档案使用独立预置的 `buyerId`，再用 `accountId` 核对归属。匿名查询使用独立会话，不携带登录凭据。
- 业务码、编号和启用状态按 JSON 整数校验。例如，`false` 和 `0.0` 均不能代替业务码 `0`。
- 本项目约定脱敏手机号由 3 位数字、4 个星号和 4 位数字组成，例如 `138****0000`。完整手机号、`abc*` 和掩码位置错误的值都应触发失败。

## 从原生请求到框架用例

1. 先看[原生 Requests 示例](projects/user_service/cases/demo_account_requests.py)。在同一个 `requests.Session` 中调用 `post()` 和 `get()`，从登录响应提取令牌和账号编号，再核对账号详情。此示例始终使用本机模拟服务。
2. 对照[框架用例](projects/user_service/cases/test_account.py)。`TestAccount.setUp()` 在每条本人查询前建立独立会话，调用 [login_buyer()](projects/user_service/public/login.py) 一次获得 `account_id` 和 `token`。`enterContext()` 登记清理操作，即使登录失败也会关闭已创建的资源。匿名用例放在类外，避免触发登录。
3. [MyRequest](utils/request.py) 在实例化时发送请求。GET 使用查询参数，POST 默认发送 JSON。`status_code` 保存 HTTP 状态码，`response` 保存解析后的 JSON 值。HTTP 401 仍交给用例核对。
4. [公共断言](projects/user_service/public/assertions.py) 负责检查 HTTP 状态、业务码和 `data` 键是否存在，返回 `data` 原值。成功用例继续检查身份和资料，匿名用例明确断言 `data is None`。

## 常用命令

在仓库根目录运行以下命令。`python -m pytest` 默认收集 `projects/*/cases` 下的标准测试文件。`python -m projects.user_service.run` 只运行该项目，支持用例路径、完整节点名和 `-k` 筛选。指定节点后只运行选中的用例。

| 操作 | 命令 | 初始预期 |
| --- | --- | --- |
| 查看默认测试集 | `python -m pytest --collect-only -q` | 收集 4 条 |
| 仅运行本人账号查询 | `python -m pytest -q projects/user_service/cases/test_account.py::TestAccount::test_account_details` | 1 条 |
| 通过框架入口运行同一条并保存 Allure 结果 | `python -m projects.user_service.run --results-only -q projects/user_service/cases/test_account.py::TestAccount::test_account_details` | 1 条 |
| 按账号详情筛选 | `python -m pytest -q -k account_details` | 2 条 |
| 按买家档案筛选 | `python -m pytest -q -k buyer_profile` | 2 条 |
| 只运行匿名查询 | `python -m projects.user_service.run --results-only -q -k anonymous` | 2 条 |
| 单独运行原生示例 | `python -m pytest -q projects/user_service/cases/demo_account_requests.py` | 1 条 |
| 运行 CSV 参数化登录练习 | `python -m pytest -v projects/user_service/cases/demo_login_data.py` | 安装扩展依赖后 5 条 |
| 只运行密码错误场景 | `python -m pytest -q projects/user_service/cases/demo_login_data.py -k "密码错误"` | 安装扩展依赖后 1 条 |
| 执行框架自检 | `python -m pytest -q tests` | 安装扩展依赖后 78 项 |

`demo_*.py` 和[框架自检](tests)均不计入默认测试集。只安装基础依赖时，自检预期为 `68 passed, 10 skipped`。安装扩展依赖后应为 `78 passed`。自检涵盖用例筛选、故障注入、报告内容、配置读取、文件解析、邮件组装、数据库资源释放和日志滚动。

### 调试与运行限制

- `-l` 和 `--showlocals` 会把局部变量写入失败堆栈，可能暴露登录凭据。项目会在执行用例前拒绝这些选项。
- 长堆栈也可能显示函数参数。`--tb=long`、`--tb=auto` 和 `--full-trace` 会自动切换为简短堆栈。
- Python 优化模式可能跳过断言。遇到启动检查错误时，请检查命令、IDE 运行配置和环境变量 `PYTEST_ADDOPTS`、`PYTHONOPTIMIZE`。

## 扩展示例

安装[扩展依赖](requirements-examples.txt)后，按下表选择练习。该文件已包含基础依赖。运行这些命令无需填写邮箱、数据库地址或密码。

```bash
python -m pip install -r requirements-examples.txt
```

| 练习 | 运行命令 | 观察结果 |
| --- | --- | --- |
| [文件参数化与 JSONPath](examples/demo_data.py) | `python -m examples.demo_data` | 对比 TXT、CSV、Excel、JSON、YAML 的读取结果，提取单个值与列表 |
| [CSV 驱动登录](projects/user_service/cases/demo_login_data.py) | `python -m pytest -v projects/user_service/cases/demo_login_data.py` | 逐条显示中文场景名，2 条登录后查询账号，3 条验证拒绝登录 |
| [MySQL 与 Redis](examples/demo_database.py) | `python -m examples.demo_database` | 用 SQLite 内存表查询商品库存，用字典模拟购物车缓存的写入、读取和清理 |
| [邮件通知](examples/demo_email.py) | `python -m examples.demo_email` | 预览正文、收件与抄送人数、模拟 HTML 附件，不发信 |
| [运行日志](examples/demo_logging.py) | `python -m examples.demo_logging --log-file logs/user_service.log` | 终端和文件各输出 3 条模拟请求摘要，省略 `--log-file` 及路径时只写终端 |

[扩展示例讲解](examples/README.md)说明每种数据源的返回格式、登录字段如何传给下游接口、数据库查询如何绑定参数，以及如何使用单文件报告作为邮件附件。只有手动调用 `send_mail()` 或进入数据库连接上下文时才需要相应配置。[空白配置模板](.env.example)仅用于这些扩展，不改变下方的商城运行环境。

**常见问题**

- 运行 `python -m pytest -q` 只看到 4 条属于预期。要执行登录练习，需像表格中那样显式指定 `demo_login_data.py`。
- 提示缺少 JSONPath、Excel 或 YAML 相关依赖时，在当前解释器下运行 `python -m pip install -r requirements-examples.txt`。可用 `python -c "import sys; print(sys.executable)"` 核对终端与 PyCharm 使用的解释器。
- 如终端提示远端环境缺少配置，请先清除[运行环境](#运行环境)中的五项变量，或换到未配置这些变量的终端。

## Allure 报告

只生成 Allure 原始结果时，安装 Python 依赖即可。

```bash
python -m projects.user_service.run -v --results-only
```

项目入口会自动加载 `pytest.ini`。如果直接用 pytest 指定报告目录，建议显式指定配置，例如 `python -m pytest -c pytest.ini -q --alluredir=allure-results`。这样即使换成项目外已有的目录，也能按配置只收集业务用例，避免把框架自检混进报告。

生成单文件 HTML 需要 Java 和支持 `--single-file` 的 Allure 2 命令行工具。下面的本地安装命令需要 Node.js 和 npm。若已安装符合要求的全局 Allure 2，可跳过 npm 安装步骤。

```bash
java -version
npm install --prefix .venv --no-save --package-lock=false allure-commandline@2.46.2
python -m projects.user_service.run -v
```

运行器为每批测试在 `projects/user_service/report/` 下创建独立目录。`allure-results/` 保存原始结果。HTML 生成成功后，打开终端输出的 `html/index.html`，在 Suites 中展开「商城 user-service」，按环境和访问身份查看请求步骤和响应摘要。摘要只包含 HTTP 状态码和业务码。

新生成的用例结果会移除 Allure 默认记录的机器名和线程标识。分享 HTML 前仍要核对用例名、参数、异常堆栈和附件。此前生成的历史报告不会随代码更新，请用当前版本重新生成。

`--collect-only`（也可写作 `--co`、`--collectonly`）只收集用例，不创建报告批次。通过 `PYTEST_ADDOPTS` 设置收集选项时行为相同。`--results-only` 会执行用例并保存原始结果，跳过 HTML 生成。默认模式下，只要有用例结果，即使用例失败也会尝试生成 HTML，并保留测试失败的退出码。测试通过但报告生成失败时，命令也会返回非零状态。

## 运行环境

[环境选择](projects/user_service/public/target.py)使用以下五个环境变量。全部未设置时启用本机模拟，配置不完整时在发送请求前报错。

| 变量 | 作用 |
| --- | --- |
| `BASE_URL` | 测试服务地址 |
| `MALL_USER`、`MALL_PASSWORD` | 专用测试买家的登录凭据 |
| `ACCOUNT_ID` | 预置账号编号 |
| `BUYER_ID` | 同一买家的档案编号 |

远端访问默认关闭。仅在有权访问测试环境时执行以下步骤。

1. 在本机创建 `projects/user_service/.allowed_base_url`，用 UTF-8 写入一行获准访问的服务地址。地址只包含 HTTP 或 HTTPS 协议、主机和可选端口，不含账号、密码、路径或查询参数。
2. 在当前终端设置上表五个环境变量。`BASE_URL` 与文件中的地址去除末尾斜杠后必须相同。文件缺失或地址不符时，用例会在发送请求前停止。
3. 运行 `python -m projects.user_service.run --results-only -q`。清除五个环境变量后即可恢复本机模拟。

[.gitignore](.gitignore) 已排除本地许可文件、环境文件、虚拟环境和测试报告。直接压缩整个工作目录不会应用这些规则。分享源码时请保留空白的 `.env.example`、`.gitignore` 和练习数据，排除 `.env`、`.allowed_base_url`、`.venv/`、`.idea/`、缓存、日志和 `report/`。详细网络日志可能包含服务地址和账号编号。

## 项目结构与扩展

| 路径 | 职责 |
| --- | --- |
| [projects/user_service/cases](projects/user_service/cases) | 本人查询、匿名访问、原生请求与参数化练习 |
| [projects/user_service/data](projects/user_service/data) | 登录场景表、模拟商品库存数据 |
| [examples](examples) | 独立的离线示例与操作说明 |
| [projects/user_service/public](projects/user_service/public) | 登录、业务断言、环境选择及路径常量 |
| [projects/user_service/run.py](projects/user_service/run.py) | 当前项目执行入口 |
| [utils/request.py](utils/request.py) | HTTP 请求封装和 JSON 响应解析 |
| [utils/data_util.py](utils/data_util.py) 和 [utils/extract.py](utils/extract.py) | 从文件或 MySQL 读取参数，从响应提取字段 |
| [utils/db_util.py](utils/db_util.py) | MySQL 查询和 Redis 连接管理 |
| [utils/send_message.py](utils/send_message.py) 和 [utils/logger.py](utils/logger.py) | 邮件组装与发送、终端与滚动文件日志 |
| [utils/runner.py](utils/runner.py) | 限定用例范围、运行 pytest、生成报告和传递退出码 |
| [utils/pytest_guard.py](utils/pytest_guard.py) | 在收集用例前检查调试和优化选项 |
| [pytest.ini](pytest.ini) 和 [conftest.py](conftest.py) | 指定默认收集范围，加载共用的启动检查 |
| [config](config) | 新项目模板及邮件、数据库的可选配置读取 |
| [manage.py](manage.py) | 创建项目或清理已过保留期的报告批次 |

运行 `python manage.py` 选择创建项目，输入合法的 Python 模块名。在 `projects/<项目名>/cases/` 下添加 `test_*.py` 文件后，可用 `python -m projects.<项目名>.run` 单独执行。仓库根目录的 `python -m pytest` 会同时收集新增项目的标准用例。
