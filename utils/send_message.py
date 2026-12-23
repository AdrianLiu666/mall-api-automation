"""构建邮件供预览，显式调用 send_mail 时才读取配置并连接邮件服务器。"""
from email.message import EmailMessage
import mimetypes
from pathlib import Path
import smtplib
import ssl

from config.settings import MailSettings


def build_message(settings: MailSettings, subject: str, content: str, files=None) -> EmailMessage:
    """组装纯文本邮件。files 可传单个文件路径，也可传多个路径组成的列表。"""
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.sender
    message["To"] = ", ".join(settings.recipients)
    if settings.cc:
        message["Cc"] = ", ".join(settings.cc)
    message.set_content(content)

    # 字符串也是可迭代对象，先把单个路径放进列表，避免逐字符读取。
    if isinstance(files, (str, Path)):
        files = [files]
    for file in files or []:
        path = Path(file)
        try:
            data = path.read_bytes()
        except OSError as error:
            raise ValueError(f"无法读取邮件附件（{type(error).__name__}）") from None
        mime, encoding = mimetypes.guess_type(path.name)
        if not mime or encoding:
            mime = "application/octet-stream"
        main, sub = mime.split("/", 1)
        message.add_attachment(data, maintype=main, subtype=sub, filename=path.name)
    return message


def send_mail(subject, content, files=None):
    """用 SMTP_SSL 发送邮件。配置、附件或投递异常时抛出错误。"""
    settings = MailSettings.from_env()
    message = build_message(settings, subject, content, files)
    # 邮件头用于显示，实际投递名单也需要包含抄送人。
    recipients = settings.recipients + settings.cc
    try:
        with smtplib.SMTP_SSL(settings.host, settings.port, timeout=10,
                              context=ssl.create_default_context()) as smtp:
            smtp.login(settings.username, settings.password)
            rejected = smtp.send_message(message, from_addr=settings.sender, to_addrs=recipients)
    except (OSError, ValueError) as error:
        # SMTP 的原始报错可能含地址或认证信息。
        raise RuntimeError(f"邮件发送失败（{type(error).__name__}）") from None
    if rejected:
        raise RuntimeError("部分收件人被服务器拒收，请核对投递结果")
