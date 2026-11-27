#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""点击当前内容页的「提 交」按钮，并打印提交前后的状态。

为什么要轮询而不是查一次：题目加载完到「提交」按钮渲染出来之间常有 1~20 秒延迟
（iframe 里先出题目、后出底部按钮），查一次查不到就报「没有可点的提交按钮」，
于是白做一整题。这里查得到才动手，查不到就把页面状态打出来方便定位。

为什么要扫 iframe：内容页把题目放在同源的 iframe 里，顶层 document 有时只有外壳。
"""
import json
import sys
import time

import cdp
import demo_rec

# 在所有同源 frame 里找按钮，返回坐标。\u3000（全角空格）也要去掉——
# 页面上渲染成「提 交」时中间那个空格是全角空格，只replace /\s/ 在某些浏览器里漏掉。
JS_FIND = r"""
var want = ['提交', '交卷', '提交答案', 'submit', '提交答案并交卷'];
var out = [];
function scan(doc, tag) {
    var nodes = doc.querySelectorAll('button, .btn, [role=button], .ant-btn, [class*=submit]');
    for (var i = 0; i < nodes.length; i++) {
        var b = nodes[i];
        var raw = (b.innerText || b.textContent || '');
        var t = raw.replace(/[\s\u3000\u00a0]/g, '').toLowerCase();
        if (!t) continue;
        if (want.indexOf(t) < 0) continue;
        var r = b.getBoundingClientRect();
        if (!r.width || !r.height) continue;
        if (b.disabled || (b.className || '').indexOf('disabled') > -1) continue;
        out.push({text: t, frame: tag, x: r.x + r.width / 2, y: r.y + r.height / 2});
    }
}
scan(document, 'top');
try {
    for (var i = 0; i < window.frames.length; i++) {
        var d = null;
        try { d = window.frames[i].document; } catch (e) { d = null; }
        if (d) scan(d, 'frame' + i);
    }
} catch (e) {}
return JSON.stringify(out);
"""

JS_AFTER = r"""
var body = (document.body.innerText || '');
var m = body.match(/(\d{1,3})\s*分/);
return JSON.stringify({
    score: m ? m[1] : null,
    summary: body.indexOf('答题小结') >= 0,
    hasSubmit: Array.from(document.querySelectorAll('.btn, button')).some(function (b) {
        return /提\s*交/.test(b.innerText || '') && (b.offsetWidth || b.offsetHeight);
    })
});
"""

JS_CONFIRM = r"""
var m = document.querySelector('.ant-modal-confirm, .ant-modal');
if (!m) return '';
var bs = Array.from(m.querySelectorAll('button'));
for (var i = 0; i < bs.length; i++) {
    var t = (bs[i].innerText || '').replace(/[\s\u3000]/g, '');
    if (t === '确定' || t === '确认提交' || t === '继续提交' || t === 'OK' || t === '是') {
        var r = bs[i].getBoundingClientRect();
        return JSON.stringify({t: t, x: r.x + r.width / 2, y: r.y + r.height / 2,
                               msg: (m.innerText || '').replace(/\s+/g, ' ').slice(0, 80)});
    }
}
return '';
"""

JS_DIAG = r"""
var out = {url: location.href.slice(-40), options: document.querySelectorAll('.option').length,
           blanks: document.querySelectorAll('.comp-abs-input').length,
           buttons: [], tail: (document.body.innerText || '').slice(-120)};
Array.from(document.querySelectorAll('.btn, button')).forEach(function (b) {
    if (!(b.offsetWidth || b.offsetHeight)) return;
    out.buttons.push((b.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 12));
});
return JSON.stringify(out);
"""

# 「还有 5 道题没有作答，确认要提交吗？」——点完提交一定要再点这个「确定」，
# 不然页面停在确认框上，录音分数白录，学习记录永远不会更新。
CONFIRM_TRIES = 3
WAIT_SUBMIT = 25.0


def ev(ws, expr):
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                    'awaitPromise': True, 'userGesture': True})
    if 'exceptionDetails' in r:
        raise RuntimeError(str(r['exceptionDetails'])[:200])
    return r.get('result', {}).get('value')


def click_at(ws, x, y):
    ws.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x, 'y': y})
    ws.call('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': x, 'y': y,
                                         'button': 'left', 'buttons': 1, 'clickCount': 1})
    time.sleep(0.1)
    ws.call('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': x, 'y': y,
                                         'button': 'left', 'buttons': 0, 'clickCount': 1})


def find_submit(ws, wait=WAIT_SUBMIT):
    """等到出现「提交」按钮才返回，最多等 wait 秒。"""
    deadline = time.time() + wait
    seen = []
    while time.time() < deadline:
        try:
            seen = json.loads(ev(ws, JS_FIND) or '[]')
        except Exception:
            seen = []
        if seen:
            return seen
        time.sleep(1.5)
    return seen


def main(wait=WAIT_SUBMIT):
    ws = cdp.connect()
    # 弹窗遮罩会盖住「提 交」按钮，点击直接落空 → 先清一遍，再开始等按钮
    try:
        left = demo_rec.ensure_clear(ws)
        if left:
            print('警告: 还有 %d 层遮罩没清掉，提交可能点不动' % left)
    except Exception:
        pass
    confirmed = False
    for i in range(CONFIRM_TRIES):
        btns = find_submit(ws, wait)
        print('找到提交按钮:', btns)
        if not btns:
            try:
                print('页面状态:', ev(ws, JS_DIAG))
            except Exception:
                pass
            print('等待 %.0f 秒仍没有可点的提交按钮（可能已提交，或本页不是可提交题型）' % wait)
            break
        b = btns[-1]
        click_at(ws, b['x'], b['y'])
        time.sleep(1.6)
        raw = ev(ws, JS_CONFIRM) or ''
        if raw:
            c = json.loads(raw)
            print('出现确认框: %s -> 点「%s」' % (c.get('msg', ''), c['t']))
            click_at(ws, c['x'], c['y'])
            confirmed = True
            time.sleep(2.5)
            break
        time.sleep(2)
    # 提交后小结/分数是异步渲染的，轮询一会儿再下结论
    st = {}
    for _ in range(8):
        time.sleep(2)
        try:
            st = json.loads(ev(ws, JS_AFTER) or '{}')
        except Exception:
            st = {}
        if st.get('summary') or st.get('score'):
            break
    print('提交后:', st)
    return 0 if (confirmed or (st and not st.get('hasSubmit'))) else 1


if __name__ == '__main__':
    sys.exit(main())
