# -*- coding: utf-8 -*-
"""整段朗读题的参数扫描：前导静音 / 语速 / 音源，一次跑完并把三项明细打出来。

背景：6-4 Practice-2、6-8 Passage speaking 稳定卡在 88~91，而逐句跟读能到 96。
把页面自带的 native 示范音频直接当麦克风输入，得分也还是 90
（准确度 89 / 流利度 82 / 完整度 97）—— 说明拖分的不只是 TTS 音色，
还有「录音起始对齐」和「尾部多录的静音」。这个脚本就是用来验证这两点的。

用法:
    python tune_take.py --url "<内容页 url>" --source demo --lead 2.5
    python tune_take.py --lead 1.3,2.5,3.5 --target 0,57.7
"""
import argparse
import json
import os
import sys
import time

import cdp
import demo_rec
import redo_passage as R

JS_DETAIL = r"""
var el = document.querySelectorAll('[class*=score-detail], .sentence-result-score-detail');
var t = '';
for (var i = 0; i < el.length; i++) { if ((el[i].innerText || '').trim()) { t = el[i].innerText; break; } }
t = t.replace(/\s+/g, ' ');
var a = t.match(/准确度[：:]\s*(\d{1,3})/), f = t.match(/流利度[：:]\s*(\d{1,3})/), c = t.match(/完整度[：:]\s*(\d{1,3})/);
return JSON.stringify({acc: a ? a[1] : null, flu: f ? f[1] : null, com: c ? c[1] : null});
"""


def wait_score(ws, timeout=75):
    end = time.time() + timeout
    while time.time() < end:
        st = json.loads(R.ev(ws, R.JS_SCORE))
        sc = str(st.get('score') or '').strip()
        if sc:
            return sc
        time.sleep(3)
    return None


def one_take(ws, src_kind, lead, target, pad, voice, rate):
    """录一次，返回 (score, detail)。"""
    ws = cdp.connect()
    demo_rec.dismiss(ws)
    raw = json.loads(R.ev(ws, R.JS_TEXT))
    text = ' '.join((raw.get('text') or '').split())
    if len(text) < 40:
        return None, {'err': 'no text'}

    mp3 = os.path.join('logs', 'tune_take.mp3')
    demo = {}
    if src_kind == 'demo':
        demo = json.loads(R.ev(ws, R.JS_DEMO))
        if not demo.get('src'):
            return None, {'err': 'no demo'}
        import redo_quiz_ai
        redo_quiz_ai.download(demo['src'], mp3, timeout=90)
    else:
        R.synth(text, mp3, voice=voice, rate=rate)

    wav = os.path.join('logs', 'oral_input.wav')
    base = demo_rec.to_wav(mp3, mp3 + '.probe.wav', tempo=1.0)
    tempo = 1.0 if target <= 0 else max(0.6, min(2.0, base / target))
    dur = demo_rec.to_wav(mp3, wav, tempo=tempo, lead=lead, pad=pad)
    rec_dur = max(4.0, dur - lead + 0.3)

    rec = json.loads(R.ev(ws, R.JS_REC))
    if not rec.get('sel'):
        return None, {'err': 'no rec button'}
    demo_rec.click_at(ws, rec['x'], rec['y'])
    time.sleep(rec_dur)
    rec2 = json.loads(R.ev(ws, R.JS_REC)) or rec
    demo_rec.click_at(ws, rec2.get('x', rec['x']), rec2.get('y', rec['y']))
    sc = wait_score(ws)
    ws = cdp.connect()
    det = json.loads(R.ev(ws, JS_DETAIL) or '{}')
    return sc, det


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='')
    ap.add_argument('--source', default='demo', choices=['demo', 'tts'])
    ap.add_argument('--lead', default='1.3')
    ap.add_argument('--target', default='0')
    ap.add_argument('--pad', type=float, default=0.2)
    ap.add_argument('--voice', default='en-US-GuyNeural')
    ap.add_argument('--rate', default='+0%')
    ap.add_argument('--reload', action='store_true', default=True)
    args = ap.parse_args()

    leads = [float(x) for x in args.lead.split(',')]
    targets = [float(x) for x in args.target.split(',')]

    for lead in leads:
        for target in targets:
            if args.url and args.reload:
                cdp.cmd_nav(args.url)
                time.sleep(12)
            print('\n=== source=%s lead=%.1f target=%.1f pad=%.2f ===' % (args.source, lead, target, args.pad))
            try:
                sc, det = one_take(None, args.source, lead, target, args.pad, args.voice, args.rate)
                print('  得分 %s  明细 %s' % (sc, det))
            except Exception as exc:
                print('  异常: %s: %s' % (type(exc).__name__, str(exc)[:90]))
            time.sleep(3)
    return 0


if __name__ == '__main__':
    sys.exit(main())