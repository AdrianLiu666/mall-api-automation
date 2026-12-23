"""从接口返回的 JSON 对象中提取字段，供后续请求和断言使用。"""
try:
    from jsonpath_ng import parse
except ModuleNotFoundError:
    # 在收集用例时提示缺少依赖，避免登录成功后才发现无法提取字段。
    raise ImportError("缺少 JSONPath 扩展，请运行 python -m pip install -r requirements-examples.txt") from None


def get_values(data, path):
    """按 JSONPath 提取所有匹配值，如 $.items[*].id，未匹配时返回空列表。"""
    return [match.value for match in parse(path).find(data)]


def get_value(data, path):
    """提取唯一值。字段不存在、命中多个字段和字段值为 null 是三种不同情况。"""
    values = get_values(data, path)
    if not values:
        raise KeyError(f"响应中未找到字段 {path}")
    if len(values) > 1:
        raise ValueError(f"{path} 匹配到多个值，请指定完整路径或使用 get_values")
    return values[0]
