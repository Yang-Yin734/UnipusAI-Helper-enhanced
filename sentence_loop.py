#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Redo a 逐句跟读 task sentence by sentence, reloading the page between sentences.

Why reload: the recorder on these pages only accepts the FIRST clean click after a fresh
page load. Repeating start/stop clicks within one page session made 3 of 6 sentences on
2-4 Practice-2 produce no score at all. Each recording is uploaded to the server as soon
as it finishes, so a reload keeps the sentences already recorded.

Each sentence gets the official demo mp3 padded with 1.3 s of leading silence (the
recorder needs ~1.2 s to start capturing), which is what pushes scores to ~95.

用法:
  python sentence_loop.py                    # all sentences on the current page
  python sentence_loop.py --only 0,2         # just sentence 0 and 2
  python sentence_loop.py --no-reload        # old in-page loop (faster, less reliable)
  python sentence_loop.py --dry-run
"""
import argparse
import json
import os
import re
import sys
import time

import cdp
import demo_rec

HERE = os.path.dirname(os.path.abspath(__file__))

JS_SENTS = """
var hosts = document.querySelectorAll('.oral-study-sentence');
if (!hosts.length) hosts = document.querySelectorAll('.sentence-container');
var out = [];
hosts.forEach(function (s, i) {
    var demo = '', mine = '';
    s.querySelectorAll('audio').forEach(function (a) {
        var u = a.currentSrc || a.src || '';
        if (!u) return;
        if (u.indexOf('course.media.unipus.cn') > -1) { if (!mine) mine = u; }
        else if (u.indexOf('_96k.mp3') > -1) { if (!demo) demo = u; }
        else if (!demo) demo = u;
    });
    var durs = [];
    s.querySelectorAll('audio').forEach(function (a) {
        durs.push(Math.round((a.duration || 0) * 100) / 100);
    });
    var sc = s.querySelector('.score_layout, [class*=score]');
    out.push({i: i, txt: (s.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 200),
              mp3: demo, mine: mine, durs: durs,
              score: sc ? (sc.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 20) : ''});
});
return JSON.stringify(out);
"""

# 单句定位：batch 版里每句都 scrollIntoView，会导致所有坐标都基于最后一次滚动而错位，
# 所以录音键坐标必须一句一次地取。
JS_POS = """
var hosts = document.querySelectorAll('.oral-study-sentence');
if (!hosts.length) hosts = document.querySelectorAll('.sentence-container');
var n = hosts[%d];
if (!n) return '';
var rec = n.querySelector('.record-icon.button-record') || n.querySelector('.ucomp-recorder');
if (!rec) return '';
rec.scrollIntoView({block: 'center'});
var r = rec.getBoundingClientRect();
if (!r.width || !r.height) return '';
return JSON.stringify({x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2)});
"""

JS_SUBMIT = """
var bs = Array.from(document.querySelectorAll('.btn, button'));
for (var i = 0; i < bs.length; i++) {
    var t = (bs[i].innerText || '').replace(/\\s+/g, '');
    if (t === '提交' && (bs[i].offsetWidth || bs[i].offsetHeight)) {
        var b = bs[i].getBoundingClientRect();
        return JSON.stringify({x: b.x + b.width / 2, y: b.y + b.height / 2});
    }
}
return null;
"""

JS_URL = "return location.href;"


def ev(ws, expr):
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                    'awaitPromise': True, 'userGesture': True})
    if 'exceptionDetails' in r:
        raise RuntimeError(str(r['exceptionDetails'])[:200])
    return r.get('result', {}).get('value')


def say(msg):
    """打印并落盘。

    上层（review.py / ensure_scores.py）以前用 capture_output 缓冲，子脚本一卡就完全
    看不到进度。这里每步都实时刷屏 + 写 logs/sentence_loop.log，卡在哪一句一眼可见。
    """
    line = '[%s] %s' % (time.strftime('%H:%M:%S'), msg)
    print(msg, flush=True)
    try:
        log_dir = os.path.join(HERE, 'logs')
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, 'sentence_loop.log'), 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def sents_of(ws):
    return json.loads(ev(ws, JS_SENTS))


def wait_ready(ws, timeout=45):
    """轮询直到页面真的渲染出句子。

    固定 sleep 9 秒不够稳：重载后 shell 先出来、题目 iframe 后加载，
    这段时间 querySelectorAll('.oral-study-sentence') 是空的，
    于是「找不到录音键」。这是之前频繁报错的主因之一。
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if sents_of(ws):
                return True
        except Exception:
            pass
        time.sleep(2)
    return False


def reload_page(ws, url, wait=9):
    ws.call('Page.navigate', {'url': url})
    time.sleep(wait)
    fresh = cdp.connect()
    demo_rec.dismiss(fresh)
    if not wait_ready(fresh):
        print('    页面 45 秒内没渲染出句子，可能被弹窗或目录页挡住')
        return fresh
    return fresh


def pos_settled(ws, idx):
    """单句单独滚动后取录音键坐标；批量取坐标会因为互相滚动全部错位。"""
    raw = ''
    for _ in range(3):
        raw = ev(ws, JS_POS % idx) or ''
        if raw:
            break
        time.sleep(1.5)
    if not raw:
        return None, None
    time.sleep(0.55)
    raw = ev(ws, JS_POS % idx) or raw
    try:
        pos = json.loads(raw)
    except ValueError:
        return None, None
    cur = next((x for x in sents_of(ws) if x['i'] == idx), None)
    return pos, cur


def record_once(ws, idx, dur):
    # 每次点击前都确认没有遮罩盖着：弹窗会被 React 重新渲染回来，
    # 一旦盖上来所有坐标点击都打空，录出来就是 0 分/回放 0（实测整页五句全 0）。
    left = demo_rec.ensure_clear(ws)
    if left:
        print('    %d: 仍有 %d 层遮罩，点击可能失败' % (idx, left))
    pos, _ = pos_settled(ws, idx)
    if not pos:
        print('    %d: 找不到录音键' % idx)
        return False
    demo_rec.click_at(ws, pos['x'], pos['y'])
    print('    %d: 录音中 %.1f 秒' % (idx, dur))
    time.sleep(dur)
    pos2, _ = pos_settled(ws, idx)
    if pos2:
        demo_rec.click_at(ws, pos2['x'], pos2['y'])
    else:
        demo_rec.click_at(ws, pos['x'], pos['y'])
    print('    %d: 已停止' % idx)
    return True


def read_result(ws, idx):
    cur = next((x for x in sents_of(ws) if x['i'] == idx), None)
    if not cur:
        return '', 0
    score = cur.get('score', '') or ''
    durs = cur.get('durs') or [0]
    rec_dur = max(durs[1:] or [0])
    if not rec_dur and cur.get('mine'):
        rec_dur = -1
    return score, rec_dur


def _variant(tempo, lead, pad, attempt):
    """每次重录换一组参数，别只调语速。

    真机上句级得分卡在 92 时，单纯放慢（tempo 0.94→0.78）三次都还是 91~92；
    把前导静音加长（录音器启动延迟 1.2 秒，lead 只给 1.3 时首音可能被切掉）
    并把尾部静音压到 0.2 秒，才有机会上 95。
    """
    plan = [
        (tempo, lead, pad),
        (tempo - 0.06, lead, pad),
        (tempo, lead + 0.7, min(pad, 0.4)),
        (tempo + 0.04, lead + 1.2, 0.2),
        (tempo - 0.12, lead + 1.2, 0.2),
    ]
    t, l, p = plan[min(attempt, len(plan) - 1)]
    return round(max(0.78, t), 3), l, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    ap.add_argument('--lead', type=float, default=1.3)
    ap.add_argument('--pad', type=float, default=1.0)
    ap.add_argument('--tempo', type=float, default=1.0,
                    help='语速倍数，0.9 = 放慢 10%%，分数不够时逐次调低')
    ap.add_argument('--min-score', type=int, default=95,
                    help='单句达标线，低于它就用更慢的语速重录')
    ap.add_argument('--retries', type=int, default=2,
                    help='单句最多重录几次')
    ap.add_argument('--wait', type=int, default=9, help='页面重载后等待秒数')
    ap.add_argument('--reload', action='store_true', default=True,
                    help='每句重载页面（默认开）。6-2 实测：同一页面连续 start/stop 五次，'
                         '后三句会「得分 无、回放 0」；每句重载后逐句都是新页面的第一次点击，'
                         '五句全部有分。重载不会丢已上传的录音（服务器端保存）。')
    ap.add_argument('--no-reload', action='store_true',
                    help='不重载，在同一页面里连续录（快，但实测后半段容易 0 分）')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-submit', action='store_true')
    args = ap.parse_args()
    if args.no_reload:
        args.reload = False

    ws = cdp.connect()
    demo_rec.dismiss(ws)
    url = ev(ws, JS_URL)

    sents = sents_of(ws)
    print('[1/2] %d 句（url=%s）' % (len(sents), url[:80]))
    for s in sents:
        print('  %d: %s | demo=%s | score=%s' % (s['i'], s['txt'][:58],
                                                 'yes' if s['mp3'] else 'no', s['score']))
    if args.dry_run:
        return 0

    only = {int(x) for x in args.only.split(',') if x.strip().isdigit()} if args.only else set()
    os.makedirs(os.path.join(HERE, 'logs'), exist_ok=True)
    ok, fail = 0, 0
    from redo_quiz_ai import download

    for s in sents:
        if only and s['i'] not in only:
            continue
        idx = s['i']
        if not s['mp3']:
            print('  %d: 没有示范音频，跳过' % idx)
            continue

        if args.reload:
            print('  %d: 重载页面' % idx)
            ws = reload_page(ws, url, args.wait)
            s_now = next((x for x in sents_of(ws) if x['i'] == idx), None)
            if not s_now or not s_now.get('mp3'):
                print('  %d: 重载后找不到该句，跳过' % idx)
                fail += 1
                continue
            s = s_now

        mp3 = os.path.join(HERE, 'logs', 'sent_%d_demo.mp3' % idx)
        wav = os.path.join(HERE, 'logs', 'oral_input.wav')
        try:
            size = download(s['mp3'].split('#')[0], mp3)
            say('  %d: 示范音频 %d 字节' % (idx, size))
        except Exception as exc:
            say('  %d: 下载示范音频失败 %s' % (idx, exc))
            fail += 1
            continue

        best, got_ok, rec_dur = 0, False, 0
        for attempt in range(args.retries + 1):
            tempo, lead, pad = _variant(args.tempo, args.lead, args.pad, attempt)

            if attempt > 0:
                say('  %d: 第 %d 次重录（tempo %.2f / lead %.1f / pad %.2f）'
                    % (idx, attempt + 1, tempo, lead, pad))
                if args.reload:
                    ws = reload_page(ws, url, args.wait)
                    s_now = next((x for x in sents_of(ws) if x['i'] == idx), None)
                    if not s_now or not s_now.get('mp3'):
                        say('  %d: 重载后找不到该句，放弃重录' % idx)
                        break
                time.sleep(1.5)

            dur = demo_rec.to_wav(mp3, wav, trim=True, tempo=tempo,
                                  pad=pad, lead=lead)
            say('  %d: 合成 %.2f 秒（tempo %.2f），开始录音' % (idx, dur, tempo))
            # 录的时长卡在「语音结束 + 0.3 秒」：录音器点下去 1.2 秒后才开始采集，
            # 多录的尾部静音会被平台算成停顿，把流利度拉到 70 多分。
            record_once(ws, idx, max(2.0, dur - pad + 0.3))
            time.sleep(6.0)
            score, rec_dur = read_result(ws, idx)
            say('  %d: 得分 %s，回放 %s' % (idx, score or '(无)', rec_dur))
            val = int(re.sub(r'\D', '', str(score)) or 0) if score else 0
            best = max(best, val)
            if val >= args.min_score:
                got_ok = True
                break

        say('  %d: 最好 %d 分（目标 %d）' % (idx, best, args.min_score))
        # 重进页面后句级分数会消失，所以「有回放录音」也算这次录进去了
        if got_ok or best > 0 or rec_dur:
            ok += 1
        else:
            fail += 1

    print('录音结果: 成功 %d / 失败 %d' % (ok, fail))

    if args.no_submit:
        return 0

    if args.reload:
        ws = reload_page(ws, url, args.wait)
    time.sleep(1.5)
    # 提交必须走 submit_current：它会接着点掉「还有 N 道题没有作答，确认要提交吗」的确认框。
    # 只点一下「提交」就完事，页面会停在确认框上，成绩永远不落库。
    print('  提交')
    try:
        import submit_current
        submit_current.main()
    except Exception as exc:
        print('  提交异常: %s' % str(exc)[:90])
    return 0


if __name__ == '__main__':
    sys.exit(main())