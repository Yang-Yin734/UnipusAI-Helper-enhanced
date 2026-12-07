#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""极简 CDP 客户端：直接控制 Edge（不走 webdriver，端口自己定，参数不会被覆盖）。

用法:
  python cdp.py start [url]     启动 Edge（edge_profile + 假麦克风 + 9222）
  python cdp.py stop            关闭本次启动的 Edge
  python cdp.py tabs            列出标签页
  python cdp.py nav <url>       当前标签导航
  python cdp.py eval "<js>"     在当前标签执行 JS（返回 JSON）
  python cdp.py shot <path>     当前标签截图
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = os.path.dirname(os.path.abspath(__file__))
PROFILE = os.path.join(BASE, 'logs', 'edge_profile')
WAV = os.path.join(BASE, 'logs', 'oral_input.wav')
PORT = 9222
BASE_URL = 'http://127.0.0.1:%d' % PORT


# ---------------------------------------------------------------- CDP 基础
def http_json(path):
    with urllib.request.urlopen(BASE_URL + path, timeout=5) as resp:
        return json.loads(resp.read().decode('utf-8'))


def page_targets():
    return [t for t in http_json('/json/list') if t.get('type') == 'page']


def current_target():
    tabs = page_targets()
    if not tabs:
        raise SystemExit('没有可用的页面标签，先 cdp.py start')
    return tabs[0]


class WS:
    """最小 WebSocket 客户端，只够 CDP 用。"""

    def __init__(self, url):
        import socket
        import base64
        import struct
        from urllib.parse import urlparse
        u = urlparse(url)
        self.sock = socket.create_connection((u.hostname, u.port), timeout=20)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            'GET %s HTTP/1.1\r\nHost: %s:%d\r\nUpgrade: websocket\r\n'
            'Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\n'
            'Sec-WebSocket-Version: 13\r\n\r\n' % (u.path, u.hostname, u.port, key)
        )
        self.sock.sendall(req.encode())
        buf = b''
        while b'\r\n\r\n' not in buf:
            buf += self.sock.recv(4096)
        self.buf = buf.split(b'\r\n\r\n', 1)[1]
        self._msgid = 0

    def _recv_exact(self, n):
        data = self.buf
        while len(data) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise IOError('socket closed')
            data += chunk
        self.buf = data[n:]
        return data[:n]

    def send(self, payload):
        import base64
        import struct
        data = json.dumps(payload).encode('utf-8')
        header = b'\x81'
        n = len(data)
        mask = os.urandom(4)
        if n < 126:
            header += bytes([0x80 | n])
        elif n < 65536:
            header += bytes([0x80 | 126]) + struct.pack('>H', n)
        else:
            header += bytes([0x80 | 127]) + struct.pack('>Q', n)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(header + mask + masked)

    def recv(self):
        import struct
        b1, b2 = self._recv_exact(2)
        n = b2 & 0x7F
        if n == 126:
            n = struct.unpack('>H', self._recv_exact(2))[0]
        elif n == 127:
            n = struct.unpack('>Q', self._recv_exact(8))[0]
        payload = self._recv_exact(n)
        try:
            return json.loads(payload.decode('utf-8'))
        except Exception:
            return {}

    def call(self, method, params=None, timeout=60):
        self._msgid += 1
        mid = self._msgid
        self.send({'id': mid, 'method': method, 'params': params or {}})
        end = time.time() + timeout
        while time.time() < end:
            msg = self.recv()
            if msg.get('id') == mid:
                if 'error' in msg:
                    raise RuntimeError('%s -> %s' % (method, msg['error']))
                return msg.get('result', {})
        raise TimeoutError(method)


def connect():
    return WS(current_target()['webSocketDebuggerUrl'])


# ---------------------------------------------------------------- 命令
def cmd_start(url=None):
    url = url or 'https://ucloud.unipus.cn/home'
    cmd_stop(quiet=True)
    args = [
        EDGE,
        '--user-data-dir=%s' % PROFILE,
        '--remote-debugging-port=%d' % PORT,
        '--remote-allow-origins=*',
        '--disable-blink-features=AutomationControlled',
        '--no-first-run', '--no-default-browser-check',
        '--window-size=1500,1000',
        # 把窗口挪到主屏之外：脚本要自己跑一两个小时，不能一直压在用户前台。
        # 屏幕坐标允许负值，Chromium 会照常渲染（不是最小化，所以页面不会被节流）。
        # 注意：离屏窗口默认拿不到录音权限的采集——实测把窗口挪到 -2200 之后
        # `navigator.mediaDevices.getUserMedia` 完全不会被调用，点录音键毫无反应、
        # 回放 0 秒。只关 CalculateNativeWinOcclusion 不够，必须同时关掉
        # 浏览器级后台/遮挡节流，Chromium 才允许离屏窗口继续做媒体采集。
        '--window-position=-2200,0',
        '--disable-features=CalculateNativeWinOcclusion,IntensiveWakeUpThrottling',
        '--disable-backgrounding-occluded-windows',
        '--disable-renderer-backgrounding',
        '--disable-background-timer-throttling',
        '--use-fake-device-for-media-stream',
        '--use-fake-ui-for-media-stream',
    ]
    if os.path.exists(WAV):
        args.append('--use-file-for-fake-audio-capture=%s' % WAV)
    args.append(url)
    subprocess.Popen(args, close_fds=True)
    for _ in range(40):
        time.sleep(0.5)
        try:
            v = http_json('/json/version')
            print('Edge ready:', v['Browser'])
            time.sleep(3)
            for t in page_targets():
                print('  tab:', t['title'][:40], '|', t['url'][:90])
            return 0
        except Exception:
            continue
    print('Edge 未能开启调试端口')
    return 1


def cmd_stop(quiet=False):
    import subprocess as sp
    out = sp.run(['powershell', '-NoProfile', '-Command',
                  "(Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" |"
                  " Where-Object { $_.CommandLine -match 'edge_profile' }).ProcessId"],
                 capture_output=True, text=True).stdout
    pids = [p.strip() for p in out.split() if p.strip().isdigit()]
    for pid in pids:
        sp.run(['taskkill', '/F', '/PID', pid], capture_output=True)
    if not quiet:
        print('killed', pids)
    return 0


def cmd_tabs():
    for t in page_targets():
        print(t['id'][:8], '|', t['title'][:50], '|', t['url'][:120])
    return 0


def cmd_nav(url):
    ws = connect()
    ws.call('Page.navigate', {'url': url})
    time.sleep(4)
    ws2 = connect()
    r = ws2.call('Runtime.evaluate', {
        'expression': 'JSON.stringify({u:location.href,t:document.title})',
        'returnByValue': True})
    print(r['result']['value'])
    return 0


def eval_js(ws, expr, timeout=120):
    """执行 JS 并把结果值返回给调用方（不打印）。

    给其它脚本当 API 用 —— 比 selenium 连调试端口稳，不会出现
    NoSuchWindowException（attach 到已关闭的 target）。
    """
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {
        'expression': expr,
        'returnByValue': True,
        'awaitPromise': True,
        'userGesture': True,
    }, timeout=timeout)
    if 'exceptionDetails' in r:
        raise RuntimeError(str(r['exceptionDetails'])[:300])
    return r.get('result', {}).get('value')


def cmd_eval(expr):
    ws = connect()
    # 允许直接写带 return 的语句块，自动包成 IIFE
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {
        'expression': expr,
        'returnByValue': True,
        'awaitPromise': True,
        'userGesture': True,
    }, timeout=120)
    if 'exceptionDetails' in r:
        print('JS 异常:', json.dumps(r['exceptionDetails'], ensure_ascii=False)[:800])
        return 1
    val = r.get('result', {}).get('value')
    print(val if isinstance(val, str) else json.dumps(val, ensure_ascii=False, indent=2))
    return 0


def cmd_shot(path):
    import base64
    ws = connect()
    r = ws.call('Page.captureScreenshot', {'format': 'png',
                                           'captureBeyondViewport': False})
    with open(path, 'wb') as f:
        f.write(base64.b64decode(r['data']))
    print('saved', path)
    return 0


def cmd_click(x, y):
    """在视口坐标 (x, y) 派发真实鼠标事件（比 element.click() 更能触发录音器）。"""
    ws = connect()
    x, y = float(x), float(y)
    ws.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x, 'y': y})
    ws.call('Input.dispatchMouseEvent', {
        'type': 'mousePressed', 'x': x, 'y': y,
        'button': 'left', 'buttons': 1, 'clickCount': 1})
    time.sleep(0.08)
    ws.call('Input.dispatchMouseEvent', {
        'type': 'mouseReleased', 'x': x, 'y': y,
        'button': 'left', 'buttons': 0, 'clickCount': 1})
    print('clicked at', x, y)
    return 0


def cmd_tap(selector):
    """滚动到选择器元素并派发真实鼠标点击。"""
    ws = connect()
    expr = ('(function(){var e=document.querySelector(%s);'
            'if(!e) return null;'
            'e.scrollIntoView({block:"center"});'
            'var r=e.getBoundingClientRect();'
            'return {x:r.x+r.width/2, y:r.y+r.height/2};})()'
            % json.dumps(selector))
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True})
    pos = r.get('result', {}).get('value')
    if not pos:
        print('未找到元素:', selector)
        return 1
    time.sleep(0.4)
    # scrollIntoView 后重新取一次位置
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True})
    pos = r.get('result', {}).get('value') or pos
    ws.call('Input.dispatchMouseEvent', {'type': 'mouseMoved',
                                         'x': pos['x'], 'y': pos['y']})
    ws.call('Input.dispatchMouseEvent', {
        'type': 'mousePressed', 'x': pos['x'], 'y': pos['y'],
        'button': 'left', 'buttons': 1, 'clickCount': 1})
    time.sleep(0.1)
    ws.call('Input.dispatchMouseEvent', {
        'type': 'mouseReleased', 'x': pos['x'], 'y': pos['y'],
        'button': 'left', 'buttons': 0, 'clickCount': 1})
    print('tapped %s at (%.0f, %.0f)' % (selector, pos['x'], pos['y']))
    return 0


def cmd_idxclick(selector, index):
    """按选择器 + 下标派发真实鼠标点击（React 组件常忽略合成 click()）。"""
    ws = connect()
    expr = ('(function(){var ns=document.querySelectorAll(%s);'
            'var e=ns[%d];if(!e) return null;'
            'e.scrollIntoView({block:"center"});'
            'var r=e.getBoundingClientRect();'
            'return {x:r.x+r.width/2, y:r.y+r.height/2};})()'
            % (json.dumps(selector), int(index)))
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True})
    if 'exceptionDetails' in r:
        print('JS 异常:', json.dumps(r['exceptionDetails'], ensure_ascii=False)[:400])
        return 1
    pos = r.get('result', {}).get('value')
    if not pos:
        print('未找到元素:', selector, index)
        return 1
    time.sleep(0.4)
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True})
    pos = r.get('result', {}).get('value') or pos
    ws.call('Input.dispatchMouseEvent', {'type': 'mouseMoved',
                                         'x': pos['x'], 'y': pos['y']})
    ws.call('Input.dispatchMouseEvent', {
        'type': 'mousePressed', 'x': pos['x'], 'y': pos['y'],
        'button': 'left', 'buttons': 1, 'clickCount': 1})
    time.sleep(0.1)
    ws.call('Input.dispatchMouseEvent', {
        'type': 'mouseReleased', 'x': pos['x'], 'y': pos['y'],
        'button': 'left', 'buttons': 0, 'clickCount': 1})
    print('idxclick %s[%s] at (%.0f, %.0f)' % (selector, index, pos['x'], pos['y']))
    return 0


def cmd_evalf(path):
    """从文件读 JS 再 eval —— 绕开 Windows 命令行引号转义地狱。"""
    with open(path, 'r', encoding='utf-8') as f:
        return cmd_eval(f.read())


def main(argv):
    cmd = argv[1] if len(argv) > 1 else 'tabs'
    if cmd == 'start':
        return cmd_start(argv[2] if len(argv) > 2 else None)
    if cmd == 'stop':
        return cmd_stop()
    if cmd == 'tabs':
        return cmd_tabs()
    if cmd == 'nav':
        return cmd_nav(argv[2])
    if cmd == 'eval':
        return cmd_eval(argv[2])
    if cmd == 'evalf':
        return cmd_evalf(argv[2])
    if cmd == 'shot':
        return cmd_shot(argv[2])
    if cmd == 'click':
        return cmd_click(argv[2], argv[3])
    if cmd == 'tap':
        return cmd_tap(argv[2])
    if cmd == 'idxclick':
        return cmd_idxclick(argv[2], argv[3])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))