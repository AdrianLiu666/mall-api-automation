"""在项目根目录运行 python -m examples.demo_email，离线预览邮件。"""
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory

from config.settings import MailSettings
from utils.send_message import build_message


def demo_settings():
    """仅用随机数据和保留域名构造示例，忽略本机邮件配置。"""
    domain = f"{token_hex(4)}.invalid"

    def address():
        return f"{token_hex(4)}@{domain}"

    return MailSettings(
        host=domain, port=465, username=token_hex(4), password=token_hex(12),
        sender=address(), recipients=(address(), address()), cc=(address(),),
    )


def main():
    settings = demo_settings()
    # 用临时文件演示附件。给真实报告组装邮件时可以传入已检查过的单文件 HTML。
    with TemporaryDirectory() as folder:
        report = Path(folder) / "index.html"
        report.write_text("<html><body>Demo: 4 passed</body></html>", encoding="utf-8")
        message = build_message(settings, "商城接口测试报告", "模拟结果为 4 条用例全部通过。", files=report)
    print("离线预览，邮件未发送。")
    print("主题", message["Subject"])
    print(f"收件人 {len(settings.recipients)} 位，抄送 {len(settings.cc)} 位")
    print(message.get_body().get_content().strip())
    print("模拟附件", [part.get_filename() for part in message.iter_attachments()])


if __name__ == "__main__":
    main()
