"""在临时副本中运行本地服务，核对执行范围、失败原因和 Allure 原始结果。"""
import json
import os
from pathlib import Path
from shutil import copyfile, copytree, ignore_patterns
import subprocess
import sys
from tempfile import TemporaryDirectory

import pytest

from projects.user_service.mock_service import MOCK_PREFIX
from projects.user_service.public import target
from utils import clean

ROOT = Path(__file__).resolve().parents[1]
CASES = "projects/user_service/cases"
ACCOUNT_NODE = f"{CASES}/test_account.py::TestAccount::test_account_details"
DEMO = f"{CASES}/demo_account_requests.py"
DATA_DEMO = f"{CASES}/demo_login_data.py"


def test_allowed_base_file_with_bom(tmp_path, monkeypatch):
    """只核对本地配置文件的编码，不向该地址发送请求。"""
    path = tmp_path / ".allowed_base_url"
    base = "http://127.0.0.1"
    path.write_text(base + "/\n", encoding="utf-8-sig")
    monkeypatch.setattr(target, "ALLOWED_BASE_FILE", path)
    monkeypatch.setenv("BASE_URL", base)
    assert target.read_base_url() == base


def test_cleanup_distinguishes_missing_project_from_no_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(clean, "ROOT", tmp_path.resolve())
    project = clean.ROOT / "projects" / "sample"
    with pytest.raises(ValueError, match="项目不存在"):
        clean.clean_report(project)
    project.mkdir(parents=True)
    assert clean.clean_report(project) == 0


def run_local(*options, fault=None, direct=False, python_args=(), addopts="", expect_no_batch=False):
    """以隔离的配置运行一次，返回子进程结果和本批次的 Allure 用例记录。"""
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        project = root / "projects/user_service"
        # 不复制本地许可文件、其他业务项目、历史报告和真实测试数据。
        copytree(ROOT / "projects/user_service", project,
                 ignore=ignore_patterns(".*", "report", "data", "__pycache__"))
        if DATA_DEMO in options:
            # 仅参数化练习使用仓库自带的场景表，其余数据文件不进入临时副本。
            (project / "data").mkdir()
            copyfile(ROOT / "projects/user_service/data/login_cases.csv", project / "data/login_cases.csv")
        (project.parent / "__init__.py").touch()
        copytree(ROOT / "utils", root / "utils", ignore=ignore_patterns("__pycache__"))
        for name in ("pytest.ini", "conftest.py"):
            copyfile(ROOT / name, root / name)

        if fault:
            # 故障只作用于副本里的本机服务，正常运行无需故障开关。
            (project / "conftest.py").write_text(
                "from functools import partial\nfrom . import mock_service\n"
                f"mock_service.serve = partial(mock_service.serve, fault={fault!r})\n",
                encoding="utf-8",
            )

        env = {key: os.environ[key] for key in ("PATH", "HOME", "SYSTEMROOT", "TEMP", "TMP")
               if key in os.environ}
        env.update(PYTHONUTF8="1", PYTEST_ADDOPTS=addopts)
        entry = ["pytest"] if direct else ["projects.user_service.run", "--results-only"]
        run = subprocess.run(
            [sys.executable, *python_args, "-m", *entry, "-q", *options],
            cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
        )

        # 只检测随机模拟凭据的统一前缀，失败时不把命中的值写入自检日志。
        output_clean = MOCK_PREFIX not in run.stdout + run.stderr
        assert output_clean, "控制台出现模拟凭据"
        cases = []
        for file in (project / "report").rglob("*"):
            if not file.is_file():
                continue
            report_clean = MOCK_PREFIX.encode() not in file.read_bytes()
            assert report_clean, f"报告文件 {file.name} 出现模拟凭据"
            if file.name.endswith("-result.json"):
                case = json.loads(file.read_text(encoding="utf-8"))
                labels = {label["name"] for label in case["labels"]}
                assert not labels.intersection({"host", "thread"}), "报告仍含运行机器标识"
                cases.append(case)
        if expect_no_batch:
            assert not list((project / "report").glob("run-*")), "仅收集用例时不应创建报告批次"
        return run, cases


@pytest.mark.parametrize("fault,failed,reason", [
    (None, 0, ""),
    ("empty-token", 2, "登录响应缺少有效令牌"),
    ("wrong-account", 2, "资料与预置账号不匹配"),
    ("guest-data", 2, "匿名响应的 data 应为 null"),
    ("bad-phone", 2, "手机号缺失或未脱敏"),
    ("bool-code", 2, "预期业务码 0"),
])
def test_user_service_results(fault, failed, reason):
    """故障必须被对应的断言拦住，其他场景仍需通过。"""
    run, cases = run_local(fault=fault)
    assert run.returncode == (1 if failed else 0), run.stdout + run.stderr
    assert len(cases) == 4
    assert sum(case["status"] == "passed" for case in cases) == 4 - failed
    errors = [case["statusDetails"]["message"] for case in cases if case["status"] == "failed"]
    assert len(errors) == failed and all(reason in message for message in errors)


@pytest.mark.parametrize("fault,reason", [
    (None, ""),
    ("wrong-account", "详情中的账号 ID 与登录结果不一致"),
    ("bad-phone", "手机号缺失或未脱敏"),
    ("bool-code", "登录失败"),
])
def test_native_example(fault, reason):
    """原生示例按文件运行，只产生一条结果，也要拒绝错误业务码、归属和掩码。"""
    run, cases = run_local(DEMO, fault=fault)
    assert run.returncode == (1 if fault else 0), run.stdout + run.stderr
    case, = cases
    assert "demo_account_requests" in case["fullName"]
    assert case["status"] == ("failed" if fault else "passed")
    if fault:
        assert reason in case["statusDetails"]["message"]


def test_single_node():
    """传入完整节点名时，不能额外执行同目录下的其他用例。"""
    run, cases = run_local(ACCOUNT_NODE)
    assert run.returncode == 0, run.stdout + run.stderr
    case, = cases
    assert case["name"] == "买家登录后查看本人账号"
    assert case["status"] == "passed"


def test_keyword_selection():
    """-k 后面的值是筛选表达式，不能当作用例路径。"""
    run, cases = run_local("-k", "anonymous and buyer_profile")
    assert run.returncode == 0, run.stdout + run.stderr
    case, = cases
    assert "匿名查询买家档案" in case["name"]


@pytest.mark.parametrize("direct", [False, True], ids=["runner", "pytest"])
@pytest.mark.parametrize("options,python_args,addopts,reason", [
    (("--showlocals",), (), "", "--showlocals"),
    ((), (), "-l", "--showlocals"),
    ((), ("-O",), "", "优化模式"),
    (("--noconftest", "-l"), (), "", "--showlocals"),
    (("--confcutdir=projects", "--assert=plain"), ("-O",), "", "优化模式"),
])
def test_unsafe_options(direct, options, python_args, addopts, reason):
    """不安全配置必须在测试运行前停止，不能生成通过结果或泄露局部变量。"""
    run, cases = run_local(*options, direct=direct, python_args=python_args, addopts=addopts,
                           fault="empty-token")
    assert run.returncode == pytest.ExitCode.USAGE_ERROR
    assert reason in run.stderr
    assert not cases


@pytest.mark.parametrize("option", ["--tb=long", "--tb=auto", "--full-trace"])
def test_traceback_hides_arguments(option):
    """资料校验失败时保留断言原因，run_local 同时检查输出中没有模拟账号。"""
    run, cases = run_local(ACCOUNT_NODE, option, fault="bad-phone")
    assert run.returncode == pytest.ExitCode.TESTS_FAILED
    case, = cases
    assert case["status"] == "failed"
    assert "手机号缺失或未脱敏" in case["statusDetails"]["message"]


@pytest.mark.parametrize("options,addopts", [
    (("--collectonly",), ""),
    ((), "--collect-only"),
])
def test_collect_only(options, addopts):
    """收集参数可来自命令行或环境变量，两种入口都应保留 pytest 的退出码。"""
    run, cases = run_local(*options, addopts=addopts, expect_no_batch=True)
    assert run.returncode == pytest.ExitCode.OK
    assert "4 tests collected" in run.stdout
    assert not cases


@pytest.mark.parametrize("fault", [None, "empty-token", "wrong-account"])
def test_data_driven_login(fault):
    """两条成功用例必须真正执行下游查询，三条失败用例应在登录后停止。"""
    pytest.importorskip("jsonpath_ng")
    run, cases = run_local(DATA_DEMO, fault=fault)
    assert run.returncode == (1 if fault else 0), run.stdout + run.stderr
    assert len(cases) == 5
    positive = {"正常登录", "账号首尾有空格"}
    assert {case["name"] for case in cases} == positive | {"账号为空", "密码为空", "密码错误"}
    for case in cases:
        success_path = case["name"] in positive
        assert len(case["steps"]) == (2 if success_path else 1)
        assert case["status"] == ("failed" if fault and success_path else "passed")


def test_select_login_by_chinese_name():
    pytest.importorskip("jsonpath_ng")
    run, cases = run_local(DATA_DEMO, "-k", "密码错误")
    assert run.returncode == 0, run.stdout + run.stderr
    assert [case["name"] for case in cases] == ["密码错误"]
