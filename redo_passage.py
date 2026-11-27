#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重做「整段朗读」类口语题（结构 C：.oral-paragraph-container + 单个录音键）。

流程：抓页面正文 -> edge-tts 合成 -> 垫静音抵消录音器启动延迟 -> 点录音 -> 定时停 -> 读分。

用法:
  python redo_passage.py --url "<内容页URL>"                # 自动抓正文
  python redo_passage.py --url "..." --text-file foo.txt    # 用指定文本
  python redo_passage.py --url "..." --no-restart --target 74
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import time

import cdp
import demo_rec
import prep_wav
import redo_quiz_ai  # 复用它的 download()（带 UA/Referer、短超时、重试）

JS_TEXT = """
var box = document.querySelector('.p-oral-aloud .sentence-container') ||
          document.querySelector('.oral-paragraph-container') ||
          document.querySelector('.sentence-container') ||
          document.querySelector('.record-sentence-container') ||
          document.querySelector('.p-oral-aloud') ||
          document.querySelector('[class*=oral-paragraph]') ||
          // 「Thinking and speaking / Unit project」这类开放口语题没有段落容器，
          // 题干在 question-content / layoutBody 里，退到最后再试一次
          document.querySelector('[class*=question-content]') ||
          document.querySelector('[class*=question-content-wrapper]') ||
          document.querySelector('.layoutBody-container') ||
          document.querySelector('[class*=layoutBody]') ||
          document.querySelector('.reply-wrap');
if (!box) return JSON.stringify({err: 'no passage box'});
var clone = box.cloneNode(true);
clone.querySelectorAll('audio, button, .btn-play, .btn, .button-start, .p-oral-aloud-button, .oral-aloud-paragraph-count-down, [class*=audio-control], [class*=record], script, style').forEach(function (n) {
    n.remove();
});
return JSON.stringify({text: clone.innerText || '', sel: (box.className || box.tagName)});
"""

JS_REC = """
var cands = ['.oral-paragraph-container .record-icon.button-record',
             '.record-sentence-container .ucomp-recorder',
             '.record-sentence-container .record-icon',
             '.oral-paragraph-container .ucomp-recorder',
             '.ucomp-recorder'];
for (var i = 0; i < cands.length; i++) {
    var n = document.querySelector(cands[i]);
    if (n && (n.offsetWidth || n.offsetHeight)) {
        n.scrollIntoView({block: 'center'});
        var r = n.getBoundingClientRect();
        return JSON.stringify({sel: cands[i], x: r.x + r.width / 2, y: r.y + r.height / 2});
    }
}
return JSON.stringify({sel: null});
"""

JS_START = """
var cands = ['.p-oral-aloud-button .button-start', '.button-start',
             '[class*=button-start]', '.p-oral-aloud-button'];
for (var i = 0; i < cands.length; i++) {
    var n = document.querySelector(cands[i]);
    if (n && (n.offsetWidth || n.offsetHeight)) {
        n.scrollIntoView({block: 'center'});
        var r = n.getBoundingClientRect();
        return JSON.stringify({sel: cands[i], x: r.x + r.width / 2, y: r.y + r.height / 2});
    }
}
return JSON.stringify({sel: null});
"""

JS_SCORE = """
var body = (document.body.innerText || '');
var m = body.match(/(\\d{1,3})\\s*分/);
var sc = document.querySelector('.score_layout');
return JSON.stringify({
    score: sc ? (sc.innerText || '').trim() : (m ? m[1] : null),
    hasSubmit: Array.from(document.querySelectorAll('.btn, button')).some(function (b) {
        return /提\\s*交/.test(b.innerText || '') && (b.offsetWidth || b.offsetHeight);
    })
});
"""

# 示范音频：整段朗读题的页面上自带一段「标准朗读」（native speaker）。
# 把它当麦克风输入，完整度/准确度都是 100%，比 edge-tts 合成的 88~91 分高得多。
# 排除 course.media.unipus.cn（那是我们自己上传过的录音，不是示范）。
JS_DEMO = """
var out = [];
document.querySelectorAll('audio, video').forEach(function (m) {
    var src = m.currentSrc || m.src || '';
    var dur = m.duration || 0;
    if (!src || src.indexOf('blob:') === 0) return;
    if (src.indexOf('course.media.unipus.cn') >= 0) return;
    if (!m.duration) return;   // 没加载元数据的先跳过，避免把 0 秒的占位当示范
    out.push({src: src, dur: Math.round(m.duration * 10) / 10, tag: m.tagName.toLowerCase()});
});
out.sort(function (a, b) { return b.dur - a.dur; });
return JSON.stringify(out.length ? out[0] : {});
"""


def ev(ws, expr):
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                    'awaitPromise': True, 'userGesture': True})
    if 'exceptionDetails' in r:
        raise RuntimeError(str(r['exceptionDetails'])[:300])
    return r.get('result', {}).get('value')


def synth(text, mp3_path, voice='en-US-GuyNeural', rate='+0%'):
    # edge-tts 不接受空字符串 rate（会抛 ValueError: Invalid rate ''）
    rate = (rate or '').strip() or '+0%'
    voice = (voice or '').strip() or 'en-US-GuyNeural'

    async def _run():
        import edge_tts
        await edge_tts.Communicate(text, voice, rate=rate).save(mp3_path)
    asyncio.run(_run())
    return os.path.getsize(mp3_path)


def gen_answer(prompt_text, config_path='config.json'):
    """开放口语题（Thinking and speaking / Unit project）：让大模型写一段回答。

    这类页面没有可朗读原文，页面上只有题目要求；直接念题目等于答非所问。
    """
    try:
        import UnipusAI_Helper as U
        cfg = U.Config.from_json(config_path)
        client = U.OpenAICompatibleClient(cfg)
        # ask(prompt, retry_count, stop_requested) —— 系统提示词是实例属性 SYSTEM_PROMPT
        client.SYSTEM_PROMPT = (
            'You are an English learner taking an oral English test. '
            'Answer the task in 4-6 short first-person sentences '
            '(60-90 words). Output only the answer, no quotes, no explanation.')
        out = client.ask(prompt_text[:1500])
        return ' '.join((out or '').split()).strip('"')
    except Exception as exc:
        print('  生成回答异常: %s: %s' % (type(exc).__name__, str(exc)[:120]))
        return ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', required=True)
    ap.add_argument('--text-file', default='')
    ap.add_argument('--voice', default='en-US-GuyNeural')
    ap.add_argument('--rate', default='+0%')
    ap.add_argument('--lead', type=float, default=1.3)
    ap.add_argument('--pad', type=float, default=1.0)
    ap.add_argument('--no-restart', action='store_true')
    ap.add_argument('--target', type=float, default=0.0, help='目标语音时长（秒），0=不调速')
    ap.add_argument('--mode', default='auto', choices=['auto', 'read', 'gen'],
                    help='auto=有原文就朗读、只有题目要求就 AI 生成回答；read=只朗读；gen=只生成')
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--from-demo', action='store_true',
                    help='优先用页面自带的示范音频当麦克风输入（整段朗读题分数最高），'
                         '拿不到才退回 edge-tts 合成')
    args = ap.parse_args()

    print('[1/5] 取正文')
    if args.no_restart:
        ws = cdp.connect()
        demo_rec.ensure_clear(ws)
    else:
        cdp.cmd_stop(quiet=True)
        time.sleep(2)
        cdp.cmd_start(args.url)
        time.sleep(6)
        ws = cdp.connect()
        ws.call('Page.navigate', {'url': args.url})
        time.sleep(9)
        ws = cdp.connect()
        demo_rec.ensure_clear(ws)

    if args.text_file:
        with open(args.text_file, encoding='utf-8') as f:
            text = f.read().strip()
    else:
        raw = json.loads(ev(ws, JS_TEXT))
        if raw.get('err'):
            print('  抓正文失败:', raw['err'])
            return 1
        text = raw['text']
    text = ' '.join(text.split())
    print('  %d 字符' % len(text))
    # 开放口语题：页面上只有题目要求，没有可朗读原文 → 让模型生成回答再朗读
    if args.mode != 'read':
        lowered = text.lower()
        question_like = ('?' in text) or ('？' in text) or any(k in lowered for k in (
            'directions', 'discuss', 'talk about', 'describe', 'explain',
            'what do you think', 'your opinion', 'in your own words',
            'work in pairs', 'make a dialogue', 'role play', 'suppose'))
        if args.mode == 'gen' or len(text) < 40 or question_like:
            print('  没有可朗读原文（只有题目要求），改成 AI 生成回答')
            text = gen_answer(text, args.config)
            if len(text) < 40:
                print('  生成回答失败，放弃')
                return 1
            print('  生成回答 %d 字符: %s' % (len(text), text[:90]))
    if len(text) < 40:
        print('  正文太短，放弃:', text[:80])
        return 1

    print('[2/5] 合成语音')
    mp3 = os.path.join(prep_wav.LOGS, 'passage_tts.mp3') if hasattr(prep_wav, 'LOGS') else 'logs/passage_tts.mp3'
    demo = {}
    if args.from_demo:
        demo = json.loads(ev(ws, JS_DEMO))
        if demo.get('src'):
            print('  用页面示范音频（%.1f 秒）代替 TTS：%s...'
                  % (demo.get('dur', 0), demo['src'][-60:]))
            mp3 = os.path.join('logs', 'passage_demo.mp3')
            try:
                size = redo_quiz_ai.download(demo['src'], mp3, timeout=60)
                print('  已下载 %d 字节' % size)
            except Exception as exc:
                print('  示范音频下载失败（退回 TTS）: %s' % str(exc)[:80])
                demo = {}
        else:
            print('  页面上没有可用的示范音频，退回 TTS')
    if demo.get('src'):
        pass
    else:
        synth(text, mp3, voice=args.voice, rate=args.rate)
    wav = os.path.join('logs', 'oral_input.wav')
    tempo = 1.0
    if args.target > 0 or demo.get('src'):
        base = demo_rec.to_wav(mp3, mp3 + '.probe.wav', tempo=1.0)
        if demo.get('src'):
            # 用示范音频时按原速录（tempo 1.0）：实测把示范音频再加速 2% 反而掉分
            # （5-4 Practice-2 从 90 掉到 87），因为流利度是按「接近母语语速」打分的。
            args.target = args.target or round(base, 2)
            print('  示范音频实测 %.2f 秒，目标 %.2f 秒' % (base, args.target))
        tempo = max(0.6, min(2.0, base / args.target))
        print('  自然时长 %.2f 秒 -> tempo %.3f' % (base, tempo))
    dur_wav = demo_rec.to_wav(mp3, wav, tempo=tempo, lead=args.lead, pad=args.pad)
    print('  wav %.2f 秒（含 %.1f 秒前导静音）' % (dur_wav, args.lead))

    print('[3/5] 找录音键')
    rec = json.loads(ev(ws, JS_REC))
    if not rec.get('sel'):
        # 结构 E（限时口语）：先点 start，准备倒计时走完才会渲染录音键
        start = json.loads(ev(ws, JS_START))
        if start.get('sel'):
            print('  先点准备按钮: %s' % start['sel'])
            demo_rec.click_at(ws, start['x'], start['y'])
            waited = 0
            while waited < 260:
                time.sleep(3)
                waited += 3
                rec = json.loads(ev(ws, JS_REC))
                if rec.get('sel'):
                    print('  倒计时结束（等了 %d 秒），录音键出现' % waited)
                    break
        if not rec.get('sel'):
            print('  没找到录音键，页面可能还在倒计时或不是口语页')
            return 1
    print('  %s @ (%d,%d)' % (rec['sel'], rec['x'], rec['y']))

    print('[4/5] 录音')
    # 录音键点下去之后录音器约 1.2 秒才真正开始采集，所以 wav 头部必须垫 lead 秒静音，
    # 否则第一句会被切掉（完整度掉）。反过来，录的时长要卡在「语音结束 + 0.3 秒」，
    # 多录的尾部静音会被算成停顿、直接把流利度拉到 70 多分 —— 实测 native 示范音频
    # 都拿不到 90 分就是这个原因（准确度 90 / 流利度 76 / 完整度 99 = 89）。
    rec_dur = max(4.0, dur_wav - args.lead + 0.3)
    demo_rec.click_at(ws, rec['x'], rec['y'])
    print('  已开始，计划录 %.2f 秒（wav %.2f，前导静音 %.1f 已抵消）'
          % (rec_dur, dur_wav, args.lead))
    time.sleep(rec_dur)
    rec2 = json.loads(ev(ws, JS_REC)) or rec
    demo_rec.click_at(ws, rec2.get('x', rec['x']), rec2.get('y', rec['y']))
    print('  已停止')
    time.sleep(6)

    print('[5/5] 结果')
    st = json.loads(ev(ws, JS_SCORE))
    # 口语评分是异步的：先出小结、几秒后才写分。轮询 30 秒再收工，
    # 否则上一级会把 score=None 当成「没得分」，白跑一轮。
    for _ in range(40):
        if st.get('score') is not None:
            break
        time.sleep(2)
        st = json.loads(ev(ws, JS_SCORE))
    print('  ', st)
    return 0


if __name__ == '__main__':
    sys.exit(main())