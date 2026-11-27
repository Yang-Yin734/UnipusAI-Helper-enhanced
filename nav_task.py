#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Navigate a courseware page by three-level index: outline node -> main tab -> sub task.

Location.hash routing does not work inside the content page, so every jump has to
click through the tree. This script centralises that.

Usage:
  python nav_task.py --node 11 --tab 1 --sub 1         # 2-4 / Practice / Practice-2
  python nav_task.py --node 11 --tab 1 --sub 1 --play  # also play the audio to the end
"""
import argparse
import json
import sys
import time

import cdp
import demo_rec

BASE = ('https://ucontent.unipus.cn/_explorationpc_default/pc.html'
        '?cid=1849006854343581753&theme=3264FA&aitutorialId=39549'
        '&cloudCurriculaId=402160&source=cloud&courseResourceId=20001351619'
        '#/course-v2:81540eec3002d99+ngce_vl_tg1_ucloud+2023_08/'
        'courseware/u2/u2g2/u2g9/u2g337')

JS_IDX = """
var ns = document.querySelectorAll('%s');
var n = ns[%d];
if (!n) return null;
n.scrollIntoView({block: 'center'});
var r = n.getBoundingClientRect();
return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2,
                       text: (n.innerText || '').replace(/\\s+/g, ' ').slice(0, 30),
                       count: ns.length});
"""

JS_STATE = """
var auds = Array.from(document.querySelectorAll('audio')).map(function (a) {
    return {cur: Math.round((a.currentTime || 0) * 10) / 10,
            dur: Math.round((a.duration || 0) * 10) / 10,
            paused: a.paused, ended: a.ended};
});
return JSON.stringify({hash: location.hash, auds: auds});
"""


def ev(ws, expr):
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                    'awaitPromise': True, 'userGesture': True})
    if 'exceptionDetails' in r:
        raise RuntimeError(str(r['exceptionDetails'])[:200])
    return r.get('result', {}).get('value')


def tap(ws, sel, idx, label):
    raw = ev(ws, JS_IDX.replace('%s', sel).replace('%d', str(idx)))
    if not raw:
        print('  no %s[%d]' % (label, idx))
        return False
    d = json.loads(raw)
    demo_rec.click_at(ws, d['x'], d['y'])
    print('  click %s[%d] "%s" (of %d)' % (label, idx, d.get('text', ''), d['count']))
    time.sleep(6)
    demo_rec.dismiss(ws)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--node', type=int, default=-1)
    ap.add_argument('--tab', type=int, default=-1)
    ap.add_argument('--sub', type=int, default=-1)
    ap.add_argument('--play', action='store_true')
    ap.add_argument('--base', default=BASE)
    ap.add_argument('--no-nav', action='store_true')
    args = ap.parse_args()

    ws = cdp.connect()
    if not args.no_nav:
        ws.call('Page.navigate', {'url': args.base})
        time.sleep(9)
        ws = cdp.connect()
        demo_rec.dismiss(ws)

    if args.node >= 0:
        tap(ws, '.pc-slider-menu-node', args.node, 'node')
    if args.tab >= 0:
        tap(ws, '.pc-tab-view-container', args.tab, 'tab')
    if args.sub >= 0:
        tap(ws, '.pc-task', args.sub, 'sub')

    print('  current:', ev(ws, JS_STATE))

    if args.play:
        pos = ev(ws, """
        var b = document.querySelector('.btn-play') ||
                document.querySelector('.anticon-play') ||
                document.querySelector('[class*=play]');
        if (!b) return null;
        var r = b.getBoundingClientRect();
        return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2});
        """)
        if pos:
            p = json.loads(pos)
            demo_rec.click_at(ws, p['x'], p['y'])
            print('  clicked play')
        st = json.loads(ev(ws, JS_STATE))
        dur = max([a['dur'] for a in st['auds']] or [0])
        deadline = time.time() + dur + 40
        while time.time() < deadline:
            time.sleep(4)
            st = json.loads(ev(ws, JS_STATE))
            cur = max([a['cur'] for a in st['auds']] or [0])
            done = any(a['ended'] or (a['dur'] and a['cur'] >= a['dur'] - 0.5) for a in st['auds'])
            print('    %.1f/%.1f' % (cur, dur))
            if done:
                print('  played to end')
                break
    return 0


if __name__ == '__main__':
    sys.exit(main())