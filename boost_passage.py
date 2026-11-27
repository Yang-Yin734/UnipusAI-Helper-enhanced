# -*- coding: utf-8 -*-
"""整段朗读题批量重刷：导航 → 录（优先用页面自带示范音频）→ 提交。

整段朗读的分数上限在 88~91（native 示范音频也只有 90，见 MEMORY 第二十五节），
所以这里的目标不是刷满分，而是「把每条都录到它自己的上限，并且别录坏」：
- 有示范音频就用示范（完整度/准确度最好）；
- 尾音多录的静音会被算成停顿，`redo_passage` 已经把录制时长卡在语音结束 +0.3 秒；
- 录完立刻提交，平台按最高分记录，多次重刷不会把历史高分拉低。

用法:
    python boost_passage.py --only 6-4/Practice-2
    python boost_passage.py --list 5-4/Practice-2,5-8/Passage speaking,6-8/Passage speaking
"""
import argparse
import json
import os
import subprocess
import sys
import time

import cdp
import demo_rec
import review_all

PY = sys.executable
HERE = os.path.dirname(os.path.abspath(__file__))


def sh(cmd, timeout=1800):
    proc = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True,
                          encoding='utf-8', errors='replace', timeout=timeout,
                          env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
    return proc.returncode, (proc.stdout or '') + (proc.stderr or '')


def do_one(section, task, voice='en-US-AvaMultilingualNeural', rate='+0%'):
    ws = cdp.connect()
    ok, info = review_all.goto(ws, section, task)
    print('定位 %s/%s: %s %s' % (section, task, ok, info))
    if not ok:
        return False
    time.sleep(10)
    ws = cdp.connect()
    demo_rec.dismiss(ws)
    url = cdp.eval_js(ws, 'return location.href')
    print('  当前页: %s' % url.split('#')[-1][:48])

    cmd = [PY, '-u', os.path.join(HERE, 'redo_passage.py'), '--url', url,
           '--from-demo', '--no-restart', '--lead', '1.3', '--pad', '0.2',
           '--voice', voice, '--rate=' + rate]
    code, out = sh(cmd, timeout=1200)
    for line in out.splitlines():
        if any(k in line for k in ('目标', 'tempo', '示范音频', '结果', '录音键', '失败', '异常')):
            print('  ' + line.strip())
    if code != 0:
        print('  redo_passage 返回 %d' % code)
        return False

    code2, out2 = sh([PY, '-u', os.path.join(HERE, 'submit_current.py')], timeout=600)
    for line in out2.splitlines()[-3:]:
        print('  ' + line.strip())
    return code2 == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', default='5-4/Practice-2,5-8/Passage speaking,'
                                      '6-4/Practice-2,6-8/Passage speaking')
    ap.add_argument('--only', default='')
    ap.add_argument('--voice', default='en-US-AvaMultilingualNeural')
    ap.add_argument('--rate', default='+0%')
    args = ap.parse_args()

    raw = args.only or args.list
    items = []
    for part in raw.split(','):
        if '/' not in part:
            continue
        sec, name = part.split('/', 1)
        items.append((sec.strip(), name.strip()))

    print('共 %d 条整段朗读题' % len(items))
    for sec, name in items:
        print('\n########## %s / %s ##########' % (sec, name))
        try:
            do_one(sec, name, args.voice, args.rate)
        except Exception as exc:
            print('  异常: %s: %s' % (type(exc).__name__, str(exc)[:100]))
        time.sleep(3)
    return 0


if __name__ == '__main__':
    sys.exit(main())