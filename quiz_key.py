#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把选择题的「正确答案」从解析页抠出来。

U 校园的听力选择题提交后进入答题小结，点题号（.item-wrong / .item-right）就切到
解析态，每道题下面写着「正确答案：X 你的答案：Y」。把 X 全抠出来就是答案串，
拿去做 `redo_quiz_ai.py --answers XXXX` 就能一次交满分。

  python quiz_key.py            # 只打印答案串
  python quiz_key.py --save     # 顺便写进 logs/quiz_key.txt
"""
import argparse
import os
import re
import sys
import time

import cdp
import demo_rec

HERE = os.path.dirname(os.path.abspath(__file__))

JS_OPEN_EXPLAIN = """
var e = document.querySelector('.item-wrong') || document.querySelector('.item-right');
if (!e) { return 'no-item'; }
e.click();
return 'clicked';
"""

JS_TEXT = "return (document.body.innerText || '');"


def ev(ws, expr):
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                    'awaitPromise': True, 'userGesture': True})
    if 'exceptionDetails' in r:
        raise RuntimeError(str(r['exceptionDetails'])[:200])
    return r.get('result', {}).get('value')


def read_key(ws):
    """切到解析态并返回答案串，例如 'CABD'；拿不到就返回空串。"""
    ev(ws, JS_OPEN_EXPLAIN)
    for _ in range(6):
        time.sleep(1)
        text = ev(ws, JS_TEXT) or ''
        letters = re.findall(r'正确答案[：:]\s*([A-D])', text)
        if letters:
            return ''.join(letters)
    return ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--save', action='store_true', help='写到 logs/quiz_key.txt')
    args = ap.parse_args()

    ws = cdp.connect()
    demo_rec.dismiss(ws)
    key = read_key(ws)
    if not key:
        print('没找到「正确答案」——这页可能不是答题小结，或者还没提交过')
        return 1
    print('答案串: %s（%d 题）' % (key, len(key)))
    if args.save:
        os.makedirs(os.path.join(HERE, 'logs'), exist_ok=True)
        p = os.path.join(HERE, 'logs', 'quiz_key.txt')
        with open(p, 'w', encoding='utf-8') as f:
            f.write(key)
        print('已写入 %s' % p)
    return 0


if __name__ == '__main__':
    sys.exit(main())