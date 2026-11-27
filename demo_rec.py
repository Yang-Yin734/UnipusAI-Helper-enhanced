#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用「示范音频」当假麦克风输入，重做 U 校园口语题（逐句跟读）。

思路：评分引擎比对的就是这些示范音频，直接把它们喂进去拿满分。
暂不支持 Mac。

用法:
  python demo_rec.py --url <内容页URL> --index 0 \
      --demo-url https://ucontent.cdn.unipus.cn/.../xxx_96k.mp3 [--dur 5.4]
"""
import argparse
import subprocess
import sys
import time
import urllib.request

import cdp
import prep_wav

JS_ICON = '.oral-study-sentence .record-icon'

JS_POS = """
var ns = document.querySelectorAll('%s');
var n = ns[%d];
if (!n) return null;
n.scrollIntoView({block: 'center'});
var r = n.getBoundingClientRect();
return {x: r.x + r.width / 2, y: r.y + r.height / 2, count: ns.length};
"""

JS_SCORE = """
var sents = document.querySelectorAll('.oral-study-sentence');
var s = sents[%d];
if (!s) return JSON.stringify({err: 'no sentence'});
var sc = s.querySelector('.score_layout');
var a = s.querySelectorAll('audio');
return JSON.stringify({score: sc ? (sc.innerText || '').trim() : null,
                       recDur: a.length > 1 ? a[1].duration : null});
"""

JS_MODALS = """
var out = [];
document.querySelectorAll('.ant-modal-wrap').forEach(function (w, i) {
    var vis = !!(w.offsetWidth || w.offsetHeight);
    if (!vis) return;
    var pick = null;
    var sels = ['.ant-modal-confirm-btns button', '.ant-modal-footer button', '.ant-modal-body button'];
    for (var k = 0; k < sels.length && !pick; k++) {
        var bs = w.querySelectorAll(sels[k]);
        for (var j = 0; j < bs.length; j++) {
            if (bs[j].offsetWidth || bs[j].offsetHeight) { pick = bs[j]; break; }
        }
    }
    if (!pick) {
        var all = w.querySelectorAll('button, a.btn, [role=button]');
        var WANT = ['我知道了', '知道了', '确定', '好的', '关闭', '继续', '继续学习', '开始学习'];
        for (var m = 0; m < all.length && !pick; m++) {
            var t = (all[m].innerText || '').replace(/\\s+/g, '');
            if (WANT.indexOf(t) >= 0 && (all[m].offsetWidth || all[m].offsetHeight)) pick = all[m];
        }
    }
    var r = pick ? pick.getBoundingClientRect() : null;
    out.push({i: i, text: (w.innerText || '').replace(/\\s+/g, ' ').slice(0, 60),
              btn: pick ? (pick.innerText || '').replace(/\\s+/g, '') : null,
              x: r ? Math.round(r.x + r.width / 2) : null,
              y: r ? Math.round(r.y + r.height / 2) : null});
});
return JSON.stringify(out);
"""

JS_CLICK_BTN = """
var w = document.querySelectorAll('.ant-modal-wrap')[%d];
if (!w) return false;
var b = w.querySelector('.ant-modal-confirm-btns button, .ant-modal-footer button, .ant-modal-body button')
     || w.querySelector('button');
if (!b) return false;
if (b.click) { b.click(); }
else { b.dispatchEvent(new MouseEvent('click', {bubbles: true})); }
return true;
"""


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


def download(url, path):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0',
        'Referer': 'https://ucontent.unipus.cn/',
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    with open(path, 'wb') as f:
        f.write(data)
    return len(data)


def to_wav(mp3_path, wav_path, trim=True, tempo=1.0, pad=0.0, lead=0.0,
           norm=False, ar=16000):
    """转单声道 wav。

    trim=True 时裁掉首尾静音；tempo>1 时整体加速（atempo 保持音高）。
    lead>0 在句首垫静音，抵消录音器约 1.2 秒的启动延迟。
    norm=True 走 loudnorm 把响度拉到 -16 LUFS（音量过小会被发音评测扣准确度）。
    ar 是可选的采样率：页面 getUserMedia 报的是 48000，对齐它能少一层重采样。
    """
    ff = prep_wav.find_ffmpeg('ffmpeg')
    chain = []
    if trim:
        chain.append('silenceremove=start_periods=1:start_threshold=-45dB:'
                     'start_silence=0.05')
        chain.append('areverse')
        chain.append('silenceremove=start_periods=1:start_threshold=-45dB:'
                     'start_silence=0.05')
        chain.append('areverse')
    if tempo and abs(tempo - 1.0) > 0.01:
        chain.append('atempo=%.3f' % tempo)
    if norm:
        chain.append('loudnorm=I=-16:TP=-3:LRA=11')
    if lead > 0:
        # Chromium 每次打开假麦克风都从文件头开始播，而录音器要 1.2 秒左右才真正开始采集，
        # 所以在句子前面垫一段静音，正好把这段启动延迟吃掉，录音起点就压在句首。
        chain.append('adelay=delays=%d:all=1' % int(lead * 1000))
    if pad > 0:
        chain.append('apad=pad_dur=%.3f' % pad)
    af = ['-af', ','.join(chain)] if chain else []
    subprocess.run([ff, '-y', '-v', 'error', '-i', mp3_path] + af +
                   ['-ar', str(int(ar)), '-ac', '1', '-c:a', 'pcm_s16le', wav_path],
                   check=True, timeout=90)
    import wave
    with wave.open(wav_path, 'rb') as w:
        return w.getnframes() / float(w.getframerate())


def dismiss(ws, rounds=10):
    """关掉所有可见的 antd 弹窗。

    旧版只看 `.ant-modal-confirm-btns button`，遇到没有 confirm-btns 的弹窗
    （课程须知、评分说明、倒计时提示）就直接 return，于是一层甚至三层
    `.ant-modal-wrap` 留在页面上，后面所有 CDP 坐标点击全部打在遮罩上 ——
    表现就是「点了录音键没反应、录完 0 分、提交按钮点不动」。
    """
    for i in range(rounds):
        try:
            modals = json.loads(ev(ws, JS_MODALS) or '[]')
        except Exception:
            return
        if not modals:
            return
        top = modals[-1]
        if top.get('x') is not None:
            click_at(ws, top['x'], top['y'])
        else:
            ev(ws, JS_CLICK_BTN % top['i'])
        time.sleep(1.0)
    # 点按钮有时关不掉（React 重渲染又弹回来，或者干脆没有可点的按钮），
    # 最后兜底把遮罩从 DOM 里删掉，否则后面所有坐标点击都会打空。
    force_clear(ws)


def dismiss_all(ws):
    """dismiss 的别名，语义更清楚。"""
    return dismiss(ws)


JS_NUKE = """
var n = 0;
document.querySelectorAll('.ant-modal-root, .ant-modal-wrap, .ant-modal-mask').forEach(function (e) {
    e.style.display = 'none';
    e.style.pointerEvents = 'none';
    n += 1;
});
return n;
"""


def force_clear(ws):
    """把这些遮罩**隐藏**掉（不删节点）。

    页面上会叠三四个「本单元学习时间…我知道了」的 antd 弹窗，点按钮关不掉
    （React 重渲染又弹回来），而它们全是全屏 `.ant-modal-mask` 遮罩，只要留在
    页面上，所有 CDP 坐标点击都打在遮罩上——表现就是「点了录音键没反应、
    录完 0 分、提交按钮点不动」。
    注意**不能 remove()**：这些弹窗是 React portal 里的节点，从 DOM 里摘掉会让
    React 在下次 unmount/commit 时抛 `NotFoundError: removeChild`，整个页面
    的事件处理直接失效（看起来页面完好，但点哪儿都没反应）。用 display:none
    隐藏即可，既不挡点击，也不破坏 React 的节点引用。返回隐藏了多少个节点。
    """
    try:
        n = ev(ws, JS_NUKE)
    except Exception:
        n = 0
    time.sleep(0.3)
    return n or 0


JS_MASK_STATE = """
var n = 0;
document.querySelectorAll('.ant-modal-mask, .ant-modal-wrap').forEach(function (e) {
    var b = e.getBoundingClientRect();
    var s = getComputedStyle(e);
    if (s.display !== 'none' && b.width > 200 && b.height > 200) n += 1;
});
return n;
"""


def ensure_clear(ws, tries=3):
    """点掉能点的弹窗，剩下的遮罩直接隐藏。

    为什么要单独一个函数：`dismiss()` 只是「尽力点按钮」，弹窗被 React 重新
    渲染时会再弹回来，而 `sentence_loop` / `redo_passage` 的每一句都要点录音键，
    中间任何一次重弹都会让后续点击全部打空（实测 4-2 Language in use 五句全 0 分
    就是遮罩重新盖回来的那一轮）。所以每次点击前都查一遍可见遮罩，还有就隐藏。
    返回剩下的遮罩数量（正常应为 0）。
    """
    for _ in range(max(1, tries)):
        try:
            dismiss(ws, rounds=2)
        except Exception:
            pass
        try:
            left = ev(ws, JS_MASK_STATE) or 0
        except Exception:
            left = 0
        if not left:
            return 0
        force_clear(ws)
    try:
        return ev(ws, JS_MASK_STATE) or 0
    except Exception:
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', required=True)
    ap.add_argument('--index', type=int, default=0)
    ap.add_argument('--demo-url', default='', help='示范音频 URL；给了 --mp3 时可省略')
    ap.add_argument('--mp3', default='', help='用现成的本地 mp3，跳过下载')
    ap.add_argument('--dur', type=float, default=0, help='录音时长，0=按 wav 时长+0.3')
    ap.add_argument('--tempo', type=float, default=1.0,
                    help='wm 加速比；让周期略短于页面录音窗口，任何起点都能录到完整一句')
    ap.add_argument('--pad', type=float, default=0.0, help='尾部补静音秒数')
    ap.add_argument('--no-trim', action='store_true', help='保留首尾静音不裁')
    ap.add_argument('--lead', type=float, default=0.0,
                    help='句首垫静音秒数；用来抵消录音器的启动延迟（实测约 1.2 秒）')
    ap.add_argument('--no-restart', action='store_true',
                    help='不重启 Edge（Chromium 每次新开麦克风流都会重读假麦克风文件，通常不需要重启）')
    ap.add_argument('--norm', action='store_true',
                    help='用 loudnorm 把响度拉到 -16 LUFS（音量偏小会被发音评测扣准确度）')
    ap.add_argument('--ar', type=int, default=16000,
                    help='wav 采样率；页面 getUserMedia 报 48000，对齐它能少一层重采样')
    args = ap.parse_args()

    import os
    base = os.path.dirname(os.path.abspath(__file__))
    mp3 = os.path.join(base, 'logs', 'demo_rec.mp3')
    wav = os.path.join(base, 'logs', 'oral_input.wav')

    print('[1/5] 准备音频')
    if args.mp3:
        mp3 = os.path.abspath(args.mp3)
        print('  用现成 mp3: %s' % mp3)
    else:
        n = download(args.demo_url, mp3)
        print('  %d 字节' % n)
    to_wav(mp3, wav, trim=not args.no_trim, tempo=args.tempo, pad=args.pad,
           lead=args.lead, norm=args.norm, ar=args.ar)
    dur_wav = prep_wav.duration(wav)
    print('  wav %.2f 秒' % dur_wav)
    # 录音器在点击后约 1.2 秒才真正开始采集，所以停止点击要顺延这么多久
    dur = args.dur or (dur_wav + 1.25)

    print('[2/5] 重启 Edge')
    if args.no_restart:
        print('  跳过重启，直接用当前页面')
        ws = cdp.connect()
        dismiss(ws)
    else:
        cdp.cmd_stop(quiet=True)
        time.sleep(2)
        cdp.cmd_start(args.url)
        time.sleep(6)

        print('[3/5] 导航 + 清弹窗')
        ws = cdp.connect()
        ws.call('Page.navigate', {'url': args.url})
        time.sleep(9)
        ws = cdp.connect()
        dismiss(ws)

    print('[4/5] 录音（第 %d 句，%.2f 秒）' % (args.index, dur))
    pos = ev(ws, JS_POS % (JS_ICON, args.index))
    if not pos:
        print('  找不到录音键')
        return 1
    time.sleep(0.4)
    pos = ev(ws, JS_POS % (JS_ICON, args.index)) or pos
    click_at(ws, pos['x'], pos['y'])
    time.sleep(dur)
    pos = ev(ws, JS_POS % (JS_ICON, args.index)) or pos
    click_at(ws, pos['x'], pos['y'])
    time.sleep(5)

    print('[5/5] 得分')
    print(' ', ev(ws, JS_SCORE % args.index))
    return 0


if __name__ == '__main__':
    sys.exit(main())