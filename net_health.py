"""浏览器健康检查：连接「假死」时自动重启 Edge。

真实碰到过的坑（2026-11-06）：Edge 跑久了以后，浏览器到 ucloud.unipus.cn 的
连接会被卡死 —— 页面能渲染、教程目录能看，但所有 XHR/fetch 永远 pending，
于是「学习记录」面板一直转「加载中」，一行表格都不出来。软刷新、硬刷新都救不了，
只有把 Edge 进程杀掉重开才行。

判断方法：在页面里发一个带超时的 fetch（打 courseList，POST 会立刻返回 500，
正好当探针：有响应就说明连接是活的）。探针不回来 = 连接假死 → 重启浏览器。

用法：
    import net_health
    net_health.ensure_healthy()            # 不健康就自动重启 + 登录
    net_health.probe()                     # 只探测，返回 True/False
"""
import json
import time

import cdp

HOME_URL = 'https://ucloud.unipus.cn/home'
COURSE_URL = 'https://ucloud.unipus.cn/app/cmgt/resource-detail/20001351619'

# courseList 是 GET；故意用 POST 触发 HttpRequestMethodNotSupportedException，
# 服务端立刻回 500 —— 只需要「有响应」，不关心内容，也不会污染业务数据。
PROBE_START = """window.__hc = 'pending';
(function () {
    var ctl = new AbortController();
    var timer = setTimeout(function () { ctl.abort(); }, __MS__);
    fetch('/api/tla/courseStudy/courseList', {
        method: 'POST', credentials: 'include', signal: ctl.signal
    }).then(function (r) {
        return r.text().then(function () { clearTimeout(timer); window.__hc = 'ok:' + r.status; });
    }).catch(function (e) {
        clearTimeout(timer);
        window.__hc = 'fail:' + String(e).slice(0, 60);
    });
})(); 1"""


def _eval(ws, expr, timeout=30):
    return cdp.eval_js(ws, expr, timeout=timeout)


def probe(ws=None, timeout=8, quiet=True):
    """在页面里打一发探针，返回 True 表示浏览器网络是活的。"""
    close = False
    if ws is None:
        try:
            ws = cdp.connect()
            close = True
        except Exception:
            return False
    try:
        url = _eval(ws, 'return location.href') or ''
        if 'ucloud.unipus.cn' not in url:
            # 停在不相关页面上时探针没意义，先回首页
            cdp.cmd_nav(HOME_URL)
            time.sleep(6)
        _eval(ws, PROBE_START.replace('__MS__', str(int(timeout * 1000))))
        for _ in range(int(timeout) + 4):
            time.sleep(1)
            val = _eval(ws, 'return window.__hc') or ''
            if val.startswith('ok:'):
                if not quiet:
                    print(f'  浏览器网络正常（探针 {val}）')
                return True
            if val.startswith('fail:'):
                if not quiet:
                    print(f'  浏览器网络探针失败：{val}')
                return False
        if not quiet:
            print(f'  浏览器网络探针 {timeout} 秒没响应（连接假死）')
        return False
    except Exception as exc:
        if not quiet:
            print(f'  浏览器网络探针异常：{str(exc)[:80]}')
        return False
    finally:
        if close:
            try:
                ws.sock.close()
            except Exception:
                pass


def restart(browser_restart=True, quiet=False):
    """重启 Edge 并重新登录，返回新的 ws。"""
    if browser_restart:
        if not quiet:
            print('  重启浏览器（连接假死，软刷新救不回来）...')
        try:
            cdp.cmd_stop(quiet=True)
        except Exception:
            pass
        time.sleep(4)
        cdp.cmd_start(COURSE_URL)
        time.sleep(18)
    ws = cdp.connect()
    try:
        import login_auto
        res = login_auto.login(quiet=True)
        if res and 'submitted' in str(res):
            time.sleep(12)
    except Exception as exc:
        if not quiet:
            print(f'  自动登录失败：{str(exc)[:70]}')
    return ws


def ensure_healthy(auto_restart=True, quiet=False):
    """确保浏览器可用；连接假死时自动重启。返回 True 表示可以继续跑。"""
    # 1) 连不上就先开浏览器
    try:
        ws = cdp.connect()
    except Exception:
        if not auto_restart:
            return False
        if not quiet:
            print('  浏览器没开，尝试启动...')
        try:
            cdp.cmd_start(COURSE_URL)
            time.sleep(16)
            ws = cdp.connect()
        except Exception as exc:
            if not quiet:
                print(f'  启动浏览器失败：{str(exc)[:80]}')
            return False
    ok = probe(ws, quiet=quiet)
    try:
        ws.sock.close()
    except Exception:
        pass
    if ok:
        return True
    if not auto_restart:
        return False
    restart(quiet=quiet)
    ws = cdp.connect()
    ok = probe(ws, quiet=quiet)
    try:
        ws.sock.close()
    except Exception:
        pass
    if not quiet:
        print('  重启后' + ('恢复正常' if ok else '仍然异常，请手动检查浏览器/网络'))
    return ok


def main(argv):
    if '--probe' in argv:
        ok = probe(quiet=False)
        print('healthy' if ok else 'wedged')
        return 0 if ok else 1
    ok = ensure_healthy(quiet=False)
    return 0 if ok else 1


if __name__ == '__main__':
    import sys
    raise SystemExit(main(sys.argv))
