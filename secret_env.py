"""密钥从环境变量读，config.json 保持干净。

为什么有这个文件
----------------
2026-10-31 体检发现 `config.json` 里 `username` / `password` / `api_key` 是明文，
而这个目录曾经被打包成发布版（`UnipusAI-Helper-发布版.zip`）。只要配置随包发出去
一次，账号和 API key 就等于公开了 —— 所以改成「环境变量优先、文件可留空」：

    setx UNIPUS_USERNAME     "手机号"
    setx UNIPUS_PASSWORD     "密码"
    setx UNIPUS_API_KEY      "sk-..."

设好之后 `config.json` 里这几个字段留空也能正常工作。想临时只对当前窗口生效，
用 `set` 而不是 `setx`。

兼容性
------
调用处都用 try/except 包着：这个文件缺了、或者跑在 PyInstaller 打包环境里没被打进去，
代码会退回「只读 config.json」的老行为，不会崩。
"""

from __future__ import annotations

import os

# 字段名 -> 环境变量名。程序读配置时，环境变量存在就覆盖文件里的值。
ENV_KEYS = {
    "username": "UNIPUS_USERNAME",
    "password": "UNIPUS_PASSWORD",
    "api_key": "UNIPUS_API_KEY",
    "vision_api_key": "UNIPUS_VISION_API_KEY",
    "base_url": "UNIPUS_BASE_URL",
}

# 写盘时要抹掉的字段：这些若等于环境变量里的值，说明是环境变量带进来的，
# 不该再落回 config.json（否则 GUI 保存一次又把密钥写回磁盘）。
SECRET_KEYS = ("username", "password", "api_key", "vision_api_key")


def apply_env_overrides(data):
    """返回一份新 dict：环境变量里有的字段覆盖掉传进来的值。"""
    if not isinstance(data, dict):
        return data
    out = dict(data)
    for field, env in ENV_KEYS.items():
        value = os.environ.get(env)
        if value:
            out[field] = value.strip()
    return out


def scrub_env_duplicates(data):
    """写盘前调用：把「其实来自环境变量」的敏感值清空，避免密钥回写。"""
    if not isinstance(data, dict):
        return data
    out = dict(data)
    for field in SECRET_KEYS:
        env = ENV_KEYS.get(field)
        value = os.environ.get(env) if env else None
        if value and str(out.get(field, "")) == value.strip():
            out[field] = ""
    return out


def env_state():
    """给诊断用的只读快照：哪些变量已设置、值有多长（不返回值本身）。"""
    return {
        env: (len(os.environ.get(env, "")) or 0)
        for env in ENV_KEYS.values()
    }