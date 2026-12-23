"""隔离邮件配置和 SMTP，所有检查都在本机完成。"""
from contextlib import contextmanager
from dataclasses import replace
from email import message_from_bytes, policy
import smtplib
import traceback
from unittest.mock import patch

import pytest

from config.settings import MailSettings
from examples import demo_email
from utils.send_message import build_message, send_mail


@contextmanager
def mock_smtp(settings):
    """只在 with 代码块中替换配置读取和 SMTP 连接。"""
    with (
        patch.object(MailSettings, "from_env", return_value=settings),
        patch("smtplib.SMTP_SSL") as factory,
    ):
        # send_mail 中的 with ... as smtp 拿到的是 __enter__ 的返回值。
        client = factory.return_value.__enter__.return_value
        # send_message 返回拒收地址字典，空字典表示全部接受。
        client.send_message.return_value = {}
        yield factory, client


def test_preview(capsys):
    with mock_smtp(demo_email.demo_settings()) as (factory, _):
        demo_email.main()
        MailSettings.from_env.assert_not_called()
        factory.assert_not_called()
    output = capsys.readouterr().out
    assert "离线预览" in output and "未发送" in output
    assert "index.html" in output


def test_plain_text_without_cc():
    settings = replace(demo_email.demo_settings(), cc=())
    message = build_message(settings, "运行结果", "测试通过")
    assert message["Subject"] == "运行结果"
    assert message.get_content().strip() == "测试通过"
    assert "Cc" not in message
    assert not list(message.iter_attachments())


def test_send_report(tmp_path):
    settings = demo_email.demo_settings()
    report = tmp_path / "index.html"
    report.write_bytes(b"<html>OK</html>")
    with mock_smtp(settings) as (factory, client):
        send_mail("商城接口报告", "请查看附件", report)

    assert factory.call_args.args == (settings.host, settings.port)
    assert factory.call_args.kwargs["context"].check_hostname
    client.login.assert_called_once_with(settings.username, settings.password)
    client.send_message.assert_called_once()
    message, = client.send_message.call_args.args
    assert message["From"] == settings.sender
    assert message["To"] == ", ".join(settings.recipients)
    assert message["Cc"] == ", ".join(settings.cc)
    assert client.send_message.call_args.kwargs["to_addrs"] == settings.recipients + settings.cc
    assert message.get_body().get_content().strip() == "请查看附件"
    attachment, = message.iter_attachments()
    assert attachment.get_filename() == report.name
    assert attachment.get_content_type() == "text/html"
    assert attachment.get_payload(decode=True) == report.read_bytes()


def test_multiple_files(tmp_path):
    settings = demo_email.demo_settings()
    files = [tmp_path / "报告.html", tmp_path / "结果.bin"]
    for file in files:
        file.write_bytes(b"data")
    message = build_message(settings, "测试报告", "结果见附件", [str(files[0]), files[1]])
    # 模拟接收方解析邮件，检查中文文件名和附件顺序。
    wire = message.as_bytes(policy=policy.SMTP)
    assert settings.password.encode() not in wire
    received = message_from_bytes(wire, policy=policy.default)
    assert [part.get_filename() for part in received.iter_attachments()] == [p.name for p in files]


def test_missing_file_before_connect(tmp_path):
    settings = demo_email.demo_settings()
    with mock_smtp(settings) as (factory, _):
        with pytest.raises(ValueError, match="附件") as error:
            send_mail("测试报告", "结果见附件", str(tmp_path / settings.username))
    assert settings.username not in "".join(traceback.format_exception(error.value))
    factory.assert_not_called()


def test_login_error_hides_credentials():
    settings = demo_email.demo_settings()
    details = f"{settings.sender} {settings.password}"
    with mock_smtp(settings) as (_, client):
        client.login.side_effect = smtplib.SMTPAuthenticationError(535, details.encode())
        with pytest.raises(RuntimeError, match="SMTPAuthenticationError") as error:
            send_mail("测试报告", "测试通过")
    output = "".join(traceback.format_exception(error.value))
    assert settings.password not in output and settings.sender not in output
    client.send_message.assert_not_called()


def test_partial_delivery():
    settings = demo_email.demo_settings()
    address = settings.cc[0]
    with mock_smtp(settings) as (_, client):
        client.send_message.return_value = {address: (550, b"refused")}
        with pytest.raises(RuntimeError, match="部分") as error:
            send_mail("测试报告", "测试通过")
    assert address not in str(error.value)
