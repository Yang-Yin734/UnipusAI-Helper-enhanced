#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Review the whole course: read 学习记录, find tasks below the threshold, redo them.

This is the one-command entry point. It glues together the pieces that were verified by
hand one by one:

  fetch_scores.py   抓学习记录里每题的分数
  nav_task.py       目录节点 -> 主 tab -> 子任务 三级导航
  review.py         探测当前页题型并分派到对应策略

  python review_all.py --dry-run        # 只列出低于阈值的任务并检查能否定位到页面
  python review_all.py                  # 真的重做
  python review_all.py --threshold 95   # 换阈值
  python review_all.py --unit 2         # 只处理第 2 单元

低于阈值但仍被平台锁定的任务会被跳过并记入报告：
  * 已提交且页面进入「答案解析」只读模式的题（如 2-8 Unit test / Conversation）
  * 学习截止时间已过、重做不计入成绩的单元（如 Unit 1）
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

import cdp
import demo_rec
import review

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
CONTENT_URL = ('https://ucontent.unipus.cn/_explorationpc_default/pc.html'
               '?cid=1849006854343581753&theme=3264FA&aitutorialId=39549'
               '&cloudCurriculaId=402160&source=cloud&courseResourceId=20001351619'
               '#/course-v2:81540eec3002d99+ngce_vl_tg1_ucloud+2023_08'
               '/courseware/u2/u2g2/u2g9/u2g337')

# 内容页的「起点」以前写死成上面那个 2-2 的 URL，于是每次导航失败、每次退回重试
# 页面都会跳回 Unit 2 —— 用户看到的就是「脚本老是跳到 2.2」。改成记住最近一次
# 成功打开过的题目页，退回时回到那里；没有记录才用默认入口。
LAST_PAGE_FILE = os.path.join(HERE, 'logs', 'last_page.json')


def content_url():
    """退回内容页时优先用最近一次成功打开过的题目页。"""
    try:
        with open(LAST_PAGE_FILE, encoding='utf-8') as f:
            url = (json.load(f) or {}).get('url') or ''
        if 'ucontent.unipus.cn' in url and 'pc.html' in url:
            return url
    except Exception:
        pass
    return CONTENT_URL


def remember_page(ws):
    """记下当前内容页 URL，供下次导航失败退回时使用。"""
    try:
        url = ev(ws, 'return location.href') or ''
        if 'ucontent.unipus.cn' in url and 'pc.html' in url:
            os.makedirs(os.path.dirname(LAST_PAGE_FILE), exist_ok=True)
            with open(LAST_PAGE_FILE, 'w', encoding='utf-8') as f:
                json.dump({'url': url, 'at': time.time()}, f)
    except Exception:
        pass

JS_CLICK_NODE = """
var ns = document.querySelectorAll('.pc-slider-menu-node');
var n = ns[%d];
if (!n) return JSON.stringify({err: 'no node', count: ns.length});
var locked = (n.className || '').indexOf('micro-lock') > -1 || !!n.querySelector('.pc-menu-micro-lock');
n.scrollIntoView({block: 'center'});
var r = n.getBoundingClientRect();
return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2, locked: locked,
                       text: (n.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 40)});
"""

JS_FIND_SECTION = """
var want = __WANT__;
var ns = document.querySelectorAll('.pc-slider-menu-node');
for (var i = 0; i < ns.length; i++) {
    var t = (ns[i].innerText || '').replace(/\\s+/g, ' ').trim();
    if (t.indexOf(want) !== 0) continue;
    ns[i].scrollIntoView({block: 'center'});
    var r = ns[i].getBoundingClientRect();
    var locked = (ns[i].className || '').indexOf('micro-lock') > -1
                 || !!ns[i].querySelector('.pc-menu-micro-lock');
    return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2,
                           locked: locked, text: t.slice(0, 40), idx: i,
                           count: ns.length});
}
return JSON.stringify({err: 'section not found', want: want, count: ns.length});
"""

JS_TAB = """
var ts = document.querySelectorAll('.pc-tab-view-container');
var n = ts[%d];
if (!n) return null;
var r = n.getBoundingClientRect();
return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2,
                       text: (n.innerText || '').replace(/\\s+/g, ' ').trim(),
                       count: ts.length});
"""

JS_TASK = """
var ts = document.querySelectorAll('.pc-task');
var n = ts[%d];
if (!n) return null;
n.scrollIntoView({block: 'center'});
var r = n.getBoundingClientRect();
return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2,
                       text: (n.innerText || '').replace(/\\s+/g, ' ').trim(),
                       count: ts.length});
"""

JS_COUNTS = """
return JSON.stringify({tabs: document.querySelectorAll('.pc-tab-view-container').length,
                       tasks: document.querySelectorAll('.pc-task').length,
                       nodes: document.querySelectorAll('.pc-slider-menu-node').length});
"""

# 主 tab 与子任务也必须直接调 React 的 props.onClick。
# 页面把事件委托挂在 root 容器上，CDP 坐标点击一旦遇到滚动/重排/遮罩就会打空，
# 结果就是「切不到 tab → 找不到子任务 → 整道必修被跳过」（用户报的「漏必修题」）。
JS_TAB_CLICK = """
var ts = document.querySelectorAll('.pc-tab-view-container');
var node = ts[%d];
if (!node) return JSON.stringify({ok: 0, why: 'no node'});
function propsOf(el) {
  var k = Object.keys(el).find(function (k) { return k.indexOf('__reactProps$') === 0; });
  return k ? el[k] : null;
}
function fire(el, tag) {
  var p = propsOf(el);
  if (p && typeof p.onClick === 'function') {
    p.onClick({preventDefault: function () {}, stopPropagation: function () {}, nativeEvent: {}});
    return tag;
  }
  return null;
}
var hit = fire(node, 'self');
if (!hit) {
  var up = node.parentElement, lv = 0;
  while (up && lv < 6 && !hit) { hit = fire(up, 'parent' + (lv + 1)); up = up.parentElement; lv++; }
}
return JSON.stringify({ok: hit ? 1 : 0, via: hit || 'none',
                       text: (node.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 24)});
"""

JS_TASK_CLICK = """
var ts = document.querySelectorAll('.pc-task');
var node = ts[%d];
if (!node) return JSON.stringify({ok: 0, why: 'no node'});
function propsOf(el) {
  var k = Object.keys(el).find(function (k) { return k.indexOf('__reactProps$') === 0; });
  return k ? el[k] : null;
}
function fire(el, tag) {
  var p = propsOf(el);
  if (p && typeof p.onClick === 'function') {
    p.onClick({preventDefault: function () {}, stopPropagation: function () {}, nativeEvent: {}});
    return tag;
  }
  return null;
}
var hit = fire(node, 'self');
if (!hit) {
  var up = node.parentElement, lv = 0;
  while (up && lv < 6 && !hit) { hit = fire(up, 'parent' + (lv + 1)); up = up.parentElement; lv++; }
}
return JSON.stringify({ok: hit ? 1 : 0, via: hit || 'none',
                       text: (node.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 24)});
"""


def ev(ws, expr):
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                    'awaitPromise': True, 'userGesture': True})
    if 'exceptionDetails' in r:
        raise RuntimeError(str(r['exceptionDetails'])[:200])
    return r.get('result', {}).get('value')


def tap(ws, x, y):
    demo_rec.click_at(ws, x, y)


def node_index(section):
    """'2-6' -> 13（目录树每单元固定 8 节，Unit2 从索引 8 开始）"""
    m = re.match(r'^(\d+)-(\d+)', section or '')
    if not m:
        return None
    return (int(m.group(1)) - 1) * 8 + (int(m.group(2)) - 1)


def load_low(threshold, only_unit=None):
    path = os.path.join(HERE, 'scores.json')
    if not os.path.exists(path):
        print('  没有 scores.json，先跑 fetch_scores.py')
        return []
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    low = []
    for t in data.get('tasks', []):
        raw = str(t.get('score') or '').strip()
        if not raw or raw in ('-', 'None'):
            continue
        try:
            val = float(raw)
        except ValueError:
            continue
        if val >= threshold:
            continue
        sec = t.get('section', '') or ''
        if only_unit and not sec.startswith('%d-' % only_unit):
            continue
        # 任务名后面带「 必修 / 选修」标记，页面上的 .pc-task 文本没有这个后缀
        name = re.sub(r'\s*(必修|选修)\s*$', '', str(t.get('task') or '')).strip()
        sec_short = re.match(r'^(\d+-\d+)', sec)
        low.append({'section': sec_short.group(1) if sec_short else sec,
                    'section_full': sec, 'name': name,
                    'unit': t.get('unit', ''), 'score': val})
    return low


def wait_counts(ws, key, timeout=40, minimum=1):
    """轮询 tab / 子任务计数，直到页面渲染出来。

    题目正文和 tab 栏都在异步渲染的 iframe 里，点完立刻读往往是 0，
    于是误报「未找到子任务」。这是之前频繁失败的主因。
    """
    deadline = time.time() + timeout
    data = {'tabs': 0, 'tasks': 0}
    while time.time() < deadline:
        try:
            data = json.loads(ev(ws, JS_COUNTS))
        except Exception:
            data = {'tabs': 0, 'tasks': 0}
        if data.get(key, 0) >= minimum:
            return data
        time.sleep(2)
    return data


JS_CLICK_SECTION = """
var want = __WANT__;
var nodes = document.querySelectorAll('.pc-slider-menu-node');
var hit = null, all = [];
for (var i = 0; i < nodes.length; i++) {
  var t = (nodes[i].innerText || '').replace(/\\s+/g, ' ').trim();
  if (t.indexOf(want) >= 0) all.push(t.slice(0, 34));
  if (!hit && t.indexOf(want) === 0) hit = nodes[i];
}
if (!hit) return JSON.stringify({err: 'not found', all: all});
if (hit.querySelector('.pc-menu-micro-lock')) return JSON.stringify({err: 'locked', all: all});
var key = Object.keys(hit).find(function (k) { return k.indexOf('__reactProps$') === 0; });
var props = key ? hit[key] : null;
if (props && typeof props.onClick === 'function') {
  props.onClick({preventDefault: function(){}, stopPropagation: function(){},
                 currentTarget: hit, target: hit,
                 nativeEvent: {stopPropagation: function(){}}});
  return JSON.stringify({ok: true, via: 'react'});
}
hit.scrollIntoView({block: 'center'});
var r = hit.getBoundingClientRect();
return JSON.stringify({ok: false, via: 'rect',
                       x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2)});
"""


JS_SECTION_SCROLL = """
var want = __WANT__;
var nodes = document.querySelectorAll('.pc-slider-menu-node');
for (var i = 0; i < nodes.length; i++) {
  var t = (nodes[i].innerText || '').replace(/\\s+/g, ' ').trim();
  if (t.indexOf(want) === 0) { nodes[i].scrollIntoView({block: 'center'}); return 1; }
}
return 0;
"""

JS_SECTION_RECT = """
var want = __WANT__;
var nodes = document.querySelectorAll('.pc-slider-menu-node');
var hit = null;
for (var i = 0; i < nodes.length; i++) {
  var t = (nodes[i].innerText || '').replace(/\\s+/g, ' ').trim();
  if (t.indexOf(want) === 0) { hit = nodes[i]; break; }
}
if (!hit) return JSON.stringify({err: 'not found'});
if (hit.querySelector('.pc-menu-micro-lock')) return JSON.stringify({err: 'locked'});
hit.scrollIntoView({block: 'center'});
var r = hit.getBoundingClientRect();
return JSON.stringify({ok: 1, x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
                       text: (hit.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 26)});
"""


def hash_unit(h):
    """取 hash 里的单元号：`.../courseware/u2/u2g2/u2g9/u2g337` -> 2"""
    m = re.search(r'/courseware/u(\d+)/', h or '')
    return int(m.group(1)) if m else None


def goto(ws, section, name, retry=True):
    """目录节点 -> 遍历主 tab -> 匹配子任务名。返回 (ok, reason)

    2026-10-29 补导航校验：点完目录节点必须真的换到目标单元，否则算失败。
    以前只按节点序号点击就 return True，点空也当成功 —— 结果 `open_task('3-2', ...)`
    报「定位 OK」却停在 2-2，刷分全落在错的题目上。
    """
    idx = node_index(section)
    if idx is None:
        return False, '节号无法解析'
    try:
        want_unit = int(str(section).split('-')[0])
    except Exception:
        want_unit = None

    # 内容页停在很深的 courseware 路由上时，左侧目录树是折叠不渲染的，
    # 直接点节点会拿到 no node；先退回内容页起点把目录树拉出来。
    try:
        nodes = ev(ws, "return document.querySelectorAll('.pc-slider-menu-node').length")
    except Exception:
        nodes = 0
    if not nodes:
        back = content_url()
        print('   目录树未渲染，退回最近的内容页（%s）' % back.split('/courseware/')[-1][:24])
        try:
            ev(ws, "location.href = %r; return 1" % back)
        except Exception:
            pass
        time.sleep(12)
        demo_rec.dismiss(ws)

    # 弹窗（「学习截止时间」说明框）是全屏遮罩，会把这一下点击整口吃掉，
    # 于是页面停在原单元 —— 实测「想要 Unit 3 却停在 Unit 2」就是它干的。
    demo_rec.dismiss(ws)
    # 目录节点必须直接调 React 的 props.onClick：页面把事件委托挂在 root 容器上，
    # CDP 合成点击和 element.click() 都点不动（实测连点 6 次 hash 一动不动，
    # 脚本就永远卡在「想要 Unit 3 却停在 Unit 2」）。
    def _click_node():
        """先滚动+坐标点击，不行再走 React onClick。

        2026-11-25：只用 React onClick 时，遇到懒渲染 / 虚拟列表节点会点不动
        （实测「想要 Unit 5 却停在 Unit 2」连点三次）。坐标点击也不是万能，
        两者都试一遍才稳。
        """
        try:
            # 滚动是平滑动画：滚完再取坐标，否则拿到的是动画中途的位置，
            # 点下去必然打空（「想要 Unit 5 却停在 Unit 2」的另一半原因）。
            ev(ws, JS_SECTION_SCROLL.replace('__WANT__', json.dumps(str(section).strip())))
            time.sleep(0.8)
            rect = json.loads(ev(ws, JS_SECTION_RECT.replace(
                '__WANT__', json.dumps(str(section).strip()))) or '{}')
        except Exception as exc:
            rect = {'err': 'js error %s' % str(exc)[:60]}
        if rect.get('err') == 'locked':
            return {'err': 'locked'}
        if rect.get('err'):
            return {'err': rect['err']}
        before = ev(ws, 'return location.hash')
        tap(ws, rect['x'], rect['y'])
        time.sleep(4)
        if ev(ws, 'return location.hash') != before:
            return {'ok': True, 'via': 'tap'}
        js = JS_CLICK_SECTION.replace('__WANT__', json.dumps(str(section).strip()))
        try:
            res = json.loads(ev(ws, js) or '{}')
        except Exception as exc:
            return {'err': 'js error %s' % str(exc)[:60]}
        time.sleep(3)
        if ev(ws, 'return location.hash') != before:
            res['ok'] = True
            res['via'] = 'react'
            return res
        res['ok'] = False
        res['via'] = 'nochange'
        return res

    info = _click_node()
    if not info.get('ok') and info.get('via') == 'rect' and 'x' in info:
        tap(ws, info['x'], info['y'])
    if info.get('err') == 'locked':
        return False, '单元已锁定'
    if info.get('err'):
        return False, '目录节点不存在（%s）' % str(info.get('all'))[:70]
    time.sleep(7)
    demo_rec.dismiss(ws)

    if want_unit is not None:
        cur = hash_unit(ev(ws, 'return location.hash'))
        tries = 1 if not retry else 3
        n = 0
        while cur != want_unit and n < tries:
            n += 1
            print('   导航到 Unit %d 没生效（现在 Unit %s），第 %d 次重试'
                  % (want_unit, cur, n))
            demo_rec.dismiss(ws)
            if n >= 2:
                try:
                    ev(ws, "location.href = %r; return 1" % content_url())
                except Exception:
                    pass
                time.sleep(11)
                demo_rec.dismiss(ws)
            _click_node()
            time.sleep(7)
            demo_rec.dismiss(ws)
            cur = hash_unit(ev(ws, 'return location.hash'))
        if cur != want_unit:
            return False, '点目录节点没跳到 Unit %d（现在 Unit %s）' % (want_unit, cur)

    counts = wait_counts(ws, 'tabs', timeout=30)
    target = (name or '').strip().lower()
    # 整段硬上限：以前 5 个 tab × 2 轮 × (4 秒点击 + 25 秒等渲染) 能干到四五分钟，
    # 用户看到的就是「脚本卡死」。现在每个 tab 最多等 10 秒，总量再兜一道 150 秒。
    deadline = time.time() + 150
    tabs_all = []
    for ti in range(max(1, counts['tabs'])):
        try:
            t = json.loads(ev(ws, JS_TAB % ti) or 'null')
        except Exception:
            t = None
        if t:
            t['idx'] = ti
            tabs_all.append(t)
    # 先试「tab 名与任务名完全一致」的那个：否则 5-8 的「Passage」会先命中
    # 排在前面的「Passage speaking」，跑到错的题上。
    order = [t['idx'] for t in tabs_all
             if t['text'].strip().lower() == target]
    order += [t['idx'] for t in tabs_all if t['idx'] not in order]
    tab_map = {t['idx']: t for t in tabs_all}
    for ti in order:
        if time.time() > deadline:
            print('   子任务搜索超时（150 秒），放弃本题')
            break
        tab = tab_map.get(ti)
        if not tab:
            continue
        clicked = False
        try:
            res = json.loads(ev(ws, JS_TAB_CLICK % ti) or 'null')
            clicked = bool(res and res.get('ok'))
            if clicked:
                print('    切主 tab[%d] %s（React onClick）' % (ti, res.get('text', '')[:18]))
        except Exception:
            clicked = False
        if not clicked:
            tap(ws, tab['x'], tab['y'])
        time.sleep(2)
        demo_rec.dismiss(ws)
        tasks = wait_counts(ws, 'tasks', timeout=10)
        items = []
        for si in range(tasks['tasks']):
            try:
                item = json.loads(ev(ws, JS_TASK % si) or 'null')
            except Exception:
                item = None
            if item and item.get('text'):
                item['idx'] = si
                items.append(item)
        pick = None
        for item in items:
            if item['text'].strip().lower() == target:
                pick = item
                break
        if pick is None:
            # 「Passage」是「Passage speaking」的前缀，精确匹配不到才退回包含匹配。
            for item in items:
                if target and target in item['text'].strip().lower():
                    pick = item
                    break
        if pick is None:
            # 页面上的子任务名常带多余空格/全角空格（「News report2」「News　report 2」），
            # 去掉所有空白再比一次，避免明明有这一项却报「未找到子任务」。
            tgt = ''.join(target.split())
            for item in items:
                if tgt and ''.join(item['text'].split()).lower() == tgt:
                    pick = item
                    break
            if pick is None:
                for item in items:
                    if tgt and tgt in ''.join(item['text'].split()).lower():
                        pick = item
                        break
        if pick is None:
            # 4-5 iProduce / Unit project 这类只有主 tab、没有二级子任务：
            # 点 tab 本身就已经进了题目，之前一律报「未找到子任务」。
            if not items and target and target in tab['text'].strip().lower():
                cur = hash_unit(ev(ws, 'return location.hash'))
                if want_unit is None or cur == want_unit:
                    remember_page(ws)
                    return True, 'tab=%s（无子任务）' % tab['text'][:24]
            continue
        sub_clicked = False
        try:
            res = json.loads(ev(ws, JS_TASK_CLICK % pick.get('idx', 0)) or 'null')
            sub_clicked = bool(res and res.get('ok'))
            if sub_clicked:
                print('    切子任务 %s（React onClick）' % res.get('text', '')[:18])
        except Exception:
            sub_clicked = False
        if not sub_clicked:
            tap(ws, pick['x'], pick['y'])
        time.sleep(5)
        demo_rec.dismiss(ws)
        cur = hash_unit(ev(ws, 'return location.hash'))
        if want_unit is not None and cur != want_unit:
            return False, ('点开子任务后跑出 Unit %d（现在 Unit %s）'
                           % (want_unit, cur))
        remember_page(ws)
        return True, 'tab=%s sub=%s' % (tab['text'][:20], pick['text'][:24])
    return False, '未找到子任务「%s」' % target


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--threshold', type=float, default=90.0)
    ap.add_argument('--unit', type=int, default=0)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--no-fetch', action='store_true')
    args = ap.parse_args()

    if not args.no_fetch:
        print('[1/4] 抓学习记录')
        subprocess.run([PY, os.path.join(HERE, 'fetch_scores.py'), '--json', 'scores.json',
                        '--no-tab', '--no-expand'], check=False,
                       cwd=HERE, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=300)

    low = load_low(args.threshold, args.unit or None)
    print('[2/4] 低于 %.0f 分的任务: %d 条' % (args.threshold, len(low)))
    for t in low:
        print('   %-10s %-28s %s' % (t['section'], t['name'], t['score']))
    if not low:
        return 0
    if args.limit:
        low = low[:args.limit]

    ws = cdp.connect()
    demo_rec.dismiss(ws)

    done, skipped = [], []
    for t in low:
        print('\n[3/4] %s / %s（%.1f 分）' % (t['section'], t['name'], t['score']))
        ok, reason = goto(ws, t['section'], t['name'])
        print('   定位: %s %s' % ('OK' if ok else 'FAIL', reason))
        if not ok:
            skipped.append((t, reason))
            continue

        info = review.detect(ws)
        print('   题型: %s（options=%d blanks=%d records=%d sents=%d）'
              % (info['kind'], info['options'], info['blanks'], info['records'],
                 info['sents']))
        if info['kind'] == 'unknown':
            skipped.append((t, '题型无法判定'))
            continue
        if args.dry_run:
            done.append((t, info['kind']))
            continue

        rc = subprocess.run([PY, os.path.join(HERE, 'review.py')], cwd=HERE,
                            capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=1800)
        tail = [ln for ln in (rc.stdout or '').splitlines() if ln.strip()][-3:]
        for ln in tail:
            print('   ' + ln)
        if rc.returncode == 0:
            done.append((t, info['kind']))
        else:
            skipped.append((t, '策略执行失败'))

    print('\n[4/4] 汇总')
    print('   已处理 %d 条' % len(done))
    for t, kind in done:
        print('     %s / %s -> %s' % (t['section'], t['name'], kind))
    if skipped:
        print('   跳过 %d 条' % len(skipped))
        for t, why in skipped:
            print('     %s / %s：%s' % (t['section'], t['name'], why))
    return 0


if __name__ == '__main__':
    sys.exit(main())