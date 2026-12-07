"""把 CDP 拉起的 Edge 窗口搬到屏幕可见位置并提到前台。

为什么需要它：脚本为了让用户不被抢焦点，启动参数里带了
`--window-position=-2200,0`（把窗口放到屏幕左侧外面）。用户想亲眼看页面时
就得先把它搬回来。搬回后仍然可以再放回去（本脚本的 --offscreen）。

用法：
    python front_page.py            # 搬到前台可见
    python front_page.py --offscreen# 放回屏幕外（不打扰前台）
"""
import argparse
import json
import subprocess
import sys
import time

import cdp


LEFT, TOP, WIDTH, HEIGHT = 120, 40, 1500, 980
OFF_LEFT = -2200


def window_id(ws):
    res = None
    # Browser.getWindowForTarget 需要 targetId，从 /json/list 拿
    try:
        import urllib.request
        with urllib.request.urlopen('http://127.0.0.1:9222/json/list', timeout=5) as r:
            tabs = json.loads(r.read().decode('utf-8'))
        page = next((t for t in tabs if t.get('type') == 'page'), None)
        if page:
            res = ws.call('Browser.getWindowForTarget',
                          {'targetId': page['id']}).get('windowId')
    except Exception as exc:
        print('取 windowId 失败: %s' % exc)
    return res


def move(ws, wids, left, top, width=WIDTH, height=HEIGHT):
    ok = 0
    for wid in wids:
        for bounds in ({'windowState': 'normal'}, {'left': left, 'top': top,
                                                   'width': width, 'height': height}):
            try:
                ws.call('Browser.setWindowBounds',
                        {'windowId': wid, 'bounds': bounds})
                ok += 1
            except Exception as exc:
                print('setWindowBounds(%s, %s) 失败: %s' % (wid, bounds, str(exc)[:70]))
    return ok


def foreground():
    """用 Win32 把 Edge 主窗口提到最前（CDP 只能改位置，不能抢焦点）。"""
    ps = (
        "$sig = '[DllImport(\"user32.dll\")] public static extern bool "
        "SetForegroundWindow(IntPtr hWnd); [DllImport(\"user32.dll\")] public static "
        "extern bool ShowWindow(IntPtr hWnd, int nCmdShow);';"
        "$t = Add-Type -MemberDefinition $sig -Name W -PassThru;"
        "Get-Process msedge -ErrorAction SilentlyContinue | "
        "Where-Object { $_.MainWindowHandle -ne 0 } | "
        "ForEach-Object { $t::ShowWindow($_.MainWindowHandle, 9) | Out-Null; "
        "$t::SetForegroundWindow($_.MainWindowHandle) | Out-Null; "
        "\"focused: $($_.Id)\" }"
    )
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-Command', ps],
                             capture_output=True, text=True, timeout=25,
                             encoding='utf-8', errors='replace')
        for line in (out.stdout or '').splitlines():
            if line.strip():
                print('   ' + line.strip())
    except Exception as exc:
        print('提前台失败: %s' % str(exc)[:80])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--offscreen', action='store_true', help='放回屏幕外')
    args = ap.parse_args()

    ws = cdp.connect()
    wid = window_id(ws)
    wids = [wid] if wid else []
    if not wids:
        # 兜底：把当前所有窗口都搬（Browser.getWindowBounds 需要 id，直接猜 1..3）
        wids = [1]
    if args.offscreen:
        n = move(ws, wids, OFF_LEFT, 0)
        print('已放回屏幕外（%d 次设置生效）' % n)
        return 0
    n = move(ws, wids, LEFT, TOP)
    print('已搬到 (%d,%d) %dx%d，生效 %d 次' % (LEFT, TOP, WIDTH, HEIGHT, n))
    time.sleep(0.4)
    foreground()
    return 0


if __name__ == '__main__':
    sys.exit(main())