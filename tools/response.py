"""统一响应包装工具（dept 模块依赖）。"""


def fail(code: int, message: str, data=None) -> dict:
    """构造失败响应。"""
    return {'code': code, 'message': message, 'data': data}


def wrap(data) -> dict:
    """把 DAO 结果包装为统一响应；DAO 已返回带 code 的容器则原样透传。"""
    if isinstance(data, dict) and 'code' in data:
        return data
    return {'code': 2000, 'message': '操作成功', 'data': data}
