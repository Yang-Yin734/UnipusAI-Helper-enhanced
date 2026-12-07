# -*- coding: utf-8 -*-
"""诊断：页面示范音频（native speaker）转写 vs 页面正文，看准确度差的来源。

如果在 native 示范音频上 Whisper 的转写也和正文差 10%，说明平台的准确度分本来
就有系统性上限（ASR 对某些词固定听错），跟 TTS 音色无关；如果几乎一致，说明
扣分来自我们上传音频的处理链路（重采样/裁剪/语速）。
"""
import json
import os
import re
import sys
import difflib

import cdp
import redo_passage as R
import redo_quiz_ai


def norm(text):
    text = (text or '').lower()
    text = re.sub(r'[^a-z0-9\s\']', ' ', text)
    return [w for w in text.split() if w]


def main():
    ws = cdp.connect()
    raw = json.loads(R.ev(ws, R.JS_TEXT))
    page_text = ' '.join((raw.get('text') or '').split())
    demo = json.loads(R.ev(ws, R.JS_DEMO))
    print('页面正文 %d 字符，示范音频 %s 秒' % (len(page_text), demo.get('dur')))
    if not demo.get('src'):
        print('该页没有示范音频，换一页再测')
        return 1

    mp3 = os.path.join('logs', 'probe_demo.mp3')
    redo_quiz_ai.download(demo['src'], mp3, timeout=90)
    text = redo_quiz_ai.transcribe(mp3)
    print('转写 %d 字符' % len(text))

    a, b = norm(page_text), norm(text)
    sm = difflib.SequenceMatcher(None, a, b)
    print('词级一致率 %.1f%%（页面 %d 词 / 转写 %d 词）' % (sm.ratio() * 100, len(a), len(b)))

    print('\n--- 正文前 40 词 ---\n' + ' '.join(a[:40]))
    print('\n--- 转写前 40 词 ---\n' + ' '.join(b[:40]))

    bad = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'equal':
            continue
        bad.append('%s | 正文: %s | 转写: %s' % (tag, ' '.join(a[i1:i2])[:80], ' '.join(b[j1:j2])[:80]))
    print('\n--- 差异 %d 处 ---' % len(bad))
    for x in bad[:15]:
        print('  ' + x)
    return 0


if __name__ == '__main__':
    sys.exit(main())