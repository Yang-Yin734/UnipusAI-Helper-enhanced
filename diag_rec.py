# -*- coding: utf-8 -*-
"""诊断：为什么某个口语页点了录音键却不录（0 分 / 回放 0）。

不是猜——按顺序把「有没有录音键 / 点击有没有到元素 / getUserMedia 有没有被调用 /
进度环有没有动 / 有没有弹出遮罩」全打印出来，一眼定位是哪一环断的。
"""
import sys
import time

import cdp
import demo_rec
import review
import sentence_loop as SL

DASH = "var c = document.querySelector('circle[stroke-dashoffset]'); return c ? c.getAttribute('stroke-dashoffset') : 'no-circle';"
GUM = "return window.__gum ? JSON.stringify(window.__gum) : 'no-hook';"


def main(idx=0):
    ws = cdp.connect()
    demo_rec.dismiss(ws)
    info = review.detect(ws, timeout=20)
    print('kind=%s sents=%d records=%d' % (info['kind'], info['sents'], info['records']))
    print('masks:', cdp.eval_js(ws, "return document.querySelectorAll('.ant-modal-wrap').length"))
    print('gum before:', cdp.eval_js(ws, GUM))

    sents = SL.ev(ws, SL.JS_SENTS)
    if not sents:
        print('这个页面没有 .oral-study-sentence')
        return 1
    s = sents[idx]
    print('sent%d: text=%r dur=%s score=%r' % (idx, (s.get('text') or '')[:40], s.get('dur'), s.get('score')))

    pos = SL.pos_settled(ws, idx)
    print('pos:', pos)
    print('hit:', cdp.eval_js(ws, "var e = document.elementFromPoint(%d, %d); return e ? (e.tagName + '.' + (e.getAttribute('class') || '')) : 'none';" % (pos[0], pos[1])))

    SL.click_at(ws, pos[0], pos[1])
    for wait in (1.5, 1.5, 2.0):
        time.sleep(wait)
        print('  +%.1fs dash=%s gum=%s' % (wait, cdp.eval_js(ws, DASH), cdp.eval_js(ws, GUM)))

    time.sleep(2)
    SL.click_at(ws, pos[0], pos[1])
    time.sleep(3)
    after = SL.ev(ws, SL.JS_SENTS)
    print('after stop: score=%r' % (after[idx].get('score') if after else None))
    return 0


if __name__ == '__main__':
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 0))