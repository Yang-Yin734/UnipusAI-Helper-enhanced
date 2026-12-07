# -*- coding: utf-8 -*-
"""在同一页面上试不同 TTS 音色/语速，比较页面上给出的口语得分。

背景：整段朗读（Passage speaking）没有示范音频可借，只能 edge-tts 合成。
实测同一段 emoji 短文，en-US-GuyNeural 稳定 88~90，够不到用户要求的 95。
这里把候选音色挨个录一遍，看有没有能自然拿高分的音色（音色不同，ASR 对齐
质量差很多，尤其是多音节词和连读）。

用法:
    python voice_probe.py --voices en-US-GuyNeural,en-US-AriaNeural --pad 1.2
    python voice_probe.py --no-record          # 只打印将要试的组合
页面必须已经停在目标口语题上（本脚本不导航、不提交）。
"""
import argparse
import json
import os
import sys
import time

import cdp
import demo_rec
import prep_wav
import redo_passage as R

DEFAULT_VOICES = [
    'en-US-GuyNeural',
    'en-US-AriaNeural',
    'en-US-JennyNeural',
    'en-US-AvaMultilingualNeural',
    'en-US-AndrewMultilingualNeural',
    'en-US-EmmaMultilingualNeural',
    'en-US-BrianMultilingualNeural',
    'en-GB-RyanNeural',
]


JS_DETAIL = """
var el = document.querySelector('.sentence-result-score-detail');
if (!el) return '{}';
var t = (el.innerText || '').replace(/\\s+/g, ' ');
var acc = t.match(/准确度[：:]\\s*(\\d{1,3})/);
var flu = t.match(/流利度[：:]\\s*(\\d{1,3})/);
var com = t.match(/完整度[：:]\\s*(\\d{1,3})/);
return JSON.stringify({
    准确度: acc ? acc[1] : null,
    流利度: flu ? flu[1] : null,
    完整度: com ? com[1] : null
});
"""


def score_of(ws, timeout=40):
    """读页面上的分数（口语评分异步，最多等 timeout 秒）。

    注意 `.score_layout` 会在评分回来之前就渲染成空字符串，所以「拿到空串」
    也必须继续等，否则会把已经录好的句子误判成没得分。顺带把
    「准确度/流利度/完整度」三项拆出来，方便判断是哪一项在拖分。
    """
    end = time.time() + timeout
    last = {}
    while time.time() < end:
        st = json.loads(R.ev(ws, R.JS_SCORE))
        sc = str(st.get('score') or '').strip()
        if sc:
            return sc, last
        detail = json.loads(R.ev(ws, JS_DETAIL) or '{}')
        if detail:
            last = detail
        time.sleep(2)
    return None, last


def ensure_rec(ws, timeout=260):
    """结构 E 的页面（.button-start + 准备倒计时）要先把 start 点掉，录音键才会出现。"""
    rec = json.loads(R.ev(ws, R.JS_REC))
    if rec.get('sel'):
        return rec
    start = json.loads(R.ev(ws, R.JS_START))
    if not start.get('sel'):
        return {}
    print('  先点准备按钮: %s' % start['sel'])
    demo_rec.click_at(ws, start['x'], start['y'])
    waited = 0
    while waited < timeout:
        time.sleep(3)
        waited += 3
        rec = json.loads(R.ev(ws, R.JS_REC))
        if rec.get('sel'):
            print('  倒计时结束（等了 %d 秒），录音键出现' % waited)
            return rec
    return {}


def record(ws, wav, lead=1.3):
    rec = ensure_rec(ws)
    if not rec.get('sel'):
        return False, 'no record button'
    dur = demo_rec.to_wav(wav, wav, tempo=1.0) if False else None
    del dur
    total = _wav_seconds(wav) + 1.3
    demo_rec.click_at(ws, rec['x'], rec['y'])
    time.sleep(total)
    rec2 = json.loads(R.ev(ws, R.JS_REC)) or rec
    demo_rec.click_at(ws, rec2.get('x', rec['x']), rec2.get('y', rec['y']))
    return True, total


def _wav_seconds(path):
    import wave
    with wave.open(path, 'rb') as w:
        return w.getnframes() / float(w.getframerate())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--voices', default=','.join(DEFAULT_VOICES))
    ap.add_argument('--rate', default='+0%')
    ap.add_argument('--lead', type=float, default=1.3)
    ap.add_argument('--pad', type=float, default=1.2)
    ap.add_argument('--no-record', action='store_true')
    args = ap.parse_args()

    voices = [v.strip() for v in args.voices.split(',') if v.strip()]
    print('候选 %d 个音色（rate=%s, lead=%.1f, pad=%.1f）'
          % (len(voices), args.rate, args.lead, args.pad))
    if args.no_record:
        for v in voices:
            print('  -', v)
        return 0

    ws = cdp.connect()
    demo_rec.dismiss(ws)
    raw = json.loads(R.ev(ws, R.JS_TEXT))
    text = ' '.join((raw.get('text') or '').split())
    if len(text) < 40:
        print('抓不到正文，先确认页面停在口语题上:', (raw.get('text') or '')[:80])
        return 1
    print('正文 %d 字符' % len(text))

    mp3 = os.path.join('logs', 'probe_tts.mp3')
    wav = os.path.join('logs', 'oral_input.wav')
    results = []
    for v in voices:
        print('\n>>> %s' % v)
        try:
            R.synth(text, mp3, voice=v, rate=args.rate)
            demo_rec.to_wav(mp3, wav, tempo=1.0, lead=args.lead, pad=args.pad)
            ok, info = record(ws, wav, lead=args.lead)
            if not ok:
                print('  录制失败:', info)
                continue
            sc, detail = score_of(ws)
            print('  得分 %s  %s' % (sc, detail or ''))
            results.append((v, sc, detail))
        except Exception as exc:
            print('  异常: %s' % str(exc)[:90])
        time.sleep(2)

    print('\n===== 汇总 =====')
    for v, sc, detail in sorted(results, key=lambda x: -float(x[1] or 0)):
        print('  %-32s %-5s %s' % (v, sc, detail or ''))
    best = max(results, key=lambda x: float(x[1] or 0)) if results else None
    if best:
        print('最高: %s -> %s 分 %s' % best)
    return 0


if __name__ == '__main__':
    sys.exit(main())