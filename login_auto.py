"""用 config.json 里的账号登录 U 校园（给 CDP 脚本用）。

用法：
    python login_auto.py             # 读 config.json → 填表 → 提交
    python login_auto.py --dry-run   # 只打印要用哪个账号，不动浏览器

为什么单独一个脚本：`_js/login.js` 里不能写死账号（发布版会随包泄漏），
所以账号密码由本脚本读 config.json 后拼进 JS 字符串，login.js 只留结构。
"""
import json
import os
import sys

import cdp

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, 'config.json')


def load_creds(path=CONFIG):
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding='utf-8') as f:
            cfg = json.load(f)
    except Exception as exc:
        print(f'config.json 读不了: {exc}')
        return None
    return str(cfg.get('username') or ''), str(cfg.get('password') or '')


def build_js(username, password):
    """账号密码走 json.dumps 转义，避免引号/反斜杠把 JS 拼坏。"""
    u = json.dumps(username, ensure_ascii=False)
    p = json.dumps(password, ensure_ascii=False)
    return f"""
function setVal(el, v) {{
    var d = Object.getOwnPropertyDescriptor(el.__proto__, 'value');
    d.set.call(el, v);
    el.dispatchEvent(new Event('input', {{bubbles: true}}));
    el.dispatchEvent(new Event('change', {{bubbles: true}}));
}}
var u = document.querySelector('input[name=username]');
var p = document.querySelector('input[name=password]');
if (!u || !p) return 'no form: ' + location.href;
setVal(u, {u});
setVal(p, {p});
Array.from(document.querySelectorAll('input[type=checkbox]')).filter(function (c) {{
    return c.offsetWidth || c.offsetHeight;
}}).forEach(function (c) {{ if (!c.checked) c.click(); }});
var btn = document.getElementById('login');
if (!btn) return 'no login button';
btn.click();
return 'submitted';
"""


def login(quiet=False):
    """登录并返回结果字符串。失败返回以 'no' 开头的提示。"""
    creds = load_creds()
    if not creds:
        return 'no config.json'
    username, password = creds
    if not username or not password:
        return 'no credentials in config.json'
    if not quiet:
        print(f'登录中：{username[:3]}***')
    return cdp.cmd_eval(build_js(username, password))


def main():
    creds = load_creds()
    if not creds:
        print('没有 config.json，先跑 1-首次配置.bat')
        return 1
    username, password = creds
    if not username or not password:
        print('config.json 里的 username / password 是空的')
        return 1
    if '--dry-run' in sys.argv:
        print(f'将用账号 {username[:3]}*** 登录（密码 {len(password)} 位）')
        return 0
    result = login()
    print(result)
    return 0 if 'submitted' in str(result) else 1


if __name__ == '__main__':
    sys.exit(main())
