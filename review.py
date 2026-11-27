#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-page auto fixer: detect the task type on whatever page Edge is showing and redo it.

This is the front door for the review workflow. It looks at the live DOM, decides which
strategy applies, runs it, submits, and reports the score. Nothing is hard-coded to a
particular unit or task number.

  python review.py                 # detect + fix + submit the current page
  python review.py --detect        # only print the detected type and stats
  python review.py --type quiz     # force a strategy
  python review.py --no-submit

Supported strategies:
  quiz       听力 / 阅读选择题（选项是 div.option，题目只念在音频里）
  blanks     视频 / 段落填空（div.comp-abs-input 输入框）
  sentences  逐句跟读（.oral-study-sentence × N，每句一个录音键）
  passage    整段朗读（单个录音键 + 一段原文，可能带 start 准备按钮）
  media      纯听力 / 示范页（只有音频播放器，播完即完成）
"""
import argparse
import json
import subprocess
import sys
import os
import time

import cdp
import demo_rec

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

JS_DETECT = """
var sub = Array.from(document.querySelectorAll('.btn, button')).some(function (b) {
    return (b.innerText || '').replace(/\\s+/g, '') === '提交' && (b.offsetWidth || b.offsetHeight);
});
var box = document.querySelector('.p-oral-aloud .sentence-container') ||
          document.querySelector('.oral-paragraph-container') ||
          document.querySelector('.record-sentence-container');
var body = (document.body.innerText || '');
return JSON.stringify({
  options: document.querySelectorAll('.option').length,
  blanks: document.querySelectorAll('.comp-abs-input').length,
  records: document.querySelectorAll('.record-icon.button-record, .ucomp-recorder').length,
  sents: document.querySelectorAll('.oral-study-sentence').length,
  audios: document.querySelectorAll('audio').length,
  videos: document.querySelectorAll('video').length,
  passageChars: box ? (box.innerText || '').replace(/\\s+/g, ' ').trim().length : 0,
  oralAloud: document.querySelectorAll('.p-oral-aloud').length,
  startBtn: document.querySelectorAll('.button-start').length,
  countdown: document.querySelectorAll('[class*=count-down]').length,
  rolePlay: body.indexOf('Choose a role') > -1 ? 1 : 0,
  submit: sub,
  url: location.href
});
"""

JS_SUBMIT = """
function pickSubmit(nodes) {
  // 「提 交」在页面上可能是 <a class="btn">、<button>，也可能只是状态条里的 div。
  // 取面积最小的那个：它是真正的按钮，而不是包着它的整条工具栏。
  var best = null;
  for (var i = 0; i < nodes.length; i++) {
    var n = nodes[i];
    var t = (n.innerText || '').replace(/\\s+/g, '');
    if (t !== '提交' && t !== '提交答案' && t !== '确认提交') continue;
    var b = n.getBoundingClientRect();
    if (!b.width || !b.height) continue;
    var area = b.width * b.height;
    if (!best || area < best.area) {
      best = {area: area, x: b.x + b.width / 2, y: b.y + b.height / 2, tag: n.tagName};
    }
  }
  return best;
}
var hit = pickSubmit(Array.prototype.slice.call(
    document.querySelectorAll('.btn, button, a, [role=button]')));
if (!hit) {
  hit = pickSubmit(Array.prototype.slice.call(
      document.querySelectorAll('[class*=course-page], [class*=submit]')));
}
return hit ? JSON.stringify(hit) : null;
"""

JS_SUMMARY = """
var t = document.body.innerText || '';
var m = t.match(/(\\d{1,3})\\s*分/);
return JSON.stringify({score: m ? m[1] : null,
                       done: t.indexOf('答题小结') > -1 || t.indexOf('继续学习') > -1,
                       hasSubmit: Array.from(document.querySelectorAll('.btn, button')).some(function (b) {
                           return (b.innerText || '').replace(/\\s+/g, '') === '提交' && (b.offsetWidth || b.offsetHeight);
                       })});
"""


def ev(ws, expr):
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                    'awaitPromise': True, 'userGesture': True})
    if 'exceptionDetails' in r:
        raise RuntimeError(str(r['exceptionDetails'])[:200])
    return r.get('result', {}).get('value')


def classify(info):
    """把 JS_DETECT 读到的计数归类成题型。"""
    if info['blanks'] > 0:
        return 'blanks'
    if info['options'] >= 2:
        return 'quiz'
    if info['rolePlay'] and info['records'] == 0:
        # Role-play：先「Choose a role Man / Woman」，选完才出对话脚本和录音键。
        # 选角后 body 里那句提示可能还在，所以只在「还没有录音键」时才走 roleplay。
        return 'roleplay'
    if info['sents'] > 1:
        # 录音键在已录过 / 提交后的页面上会消失，但句子容器还在，仍按逐句跟读处理
        return 'sentences'
    if info['records'] > 0:
        return 'passage'
    if info.get('oralAloud') or info.get('startBtn') or info.get('countdown'):
        # 结构 E 限时口语：进页面只有 .button-start，点完要等 1~2 分钟倒计时才渲染录音键
        return 'passage'
    if info['audios'] > 0 or info['videos'] > 0:
        return 'media'
    return 'unknown'


def detect(ws, timeout=0):
    """读页面结构。

    题目正文在 iframe 里，重载后要 20 秒以上才渲染出来；
    打开页面就立刻 detect 只会得到 unknown（这是之前「题型 unknown、频繁报错」的主因）。
    timeout>0 时会轮询到结构可识别为止。
    """
    deadline = time.time() + timeout
    info = None
    while True:
        try:
            info = json.loads(ev(ws, JS_DETECT))
        except Exception:
            info = None
        if info is not None and classify(info) != 'unknown':
            break
        if timeout <= 0 or time.time() >= deadline:
            break
        time.sleep(2)
    if info is None:
        raise RuntimeError('页面结构读取失败（JS 执行异常）')
    info['kind'] = classify(info)
    return info


def run(cmd, timeout=1200):
    """跑子脚本并实时转发输出。

    以前用 subprocess.run(capture_output=True)：子脚本卡住时上层一行输出都看不到，
    用户看到的就是「窗口不动」。现在逐行打印，卡在哪一步一眼可见。
    """
    print('    $ ' + ' '.join(cmd[1:]), flush=True)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1')
    t0 = time.time()
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding='utf-8', errors='replace',
                                env=env, bufsize=1)
    except Exception as exc:
        print('      ! 启动失败 %s' % str(exc)[:90], flush=True)
        return False
    try:
        for line in proc.stdout:
            line = line.rstrip()
            if line:
                print('      ' + line, flush=True)
        proc.wait(timeout=max(1, timeout - (time.time() - t0)))
    except subprocess.TimeoutExpired:
        print('      ! 超过 %d 秒仍未结束，强制结束' % timeout, flush=True)
        try:
            proc.kill()
        except Exception:
            pass
        return False
    finally:
        try:
            proc.stdout.close()
        except Exception:
            pass
    return proc.returncode == 0


def _clear(ws):
    """点击前统一清遮罩：ant-modal 会在运行中被 React 渲染回来，盖住就是「点了没反应」。"""
    try:
        left = demo_rec.ensure_clear(ws)
    except Exception:
        left = 0
    if left:
        print('    警告: 还有 %d 层遮罩没清掉，接下来的点击可能打空' % left)
    return left


def fix_quiz(ws, info, submit):
    # redo_quiz_ai 直接作用在当前页面上，不需要 --url；--dry-run 只是不点提交
    st = json.loads(ev(ws, """
    var t = document.body.innerText || '';
    return JSON.stringify({readonly: t.indexOf('正确答案') > -1,
                           hasSubmit: Array.from(document.querySelectorAll('.btn, button')).some(function (b) {
                               return (b.innerText || '').replace(/\\s+/g, '') === '提交' && (b.offsetWidth || b.offsetHeight);
                           })});
    """))
    if st['readonly'] and not st['hasSubmit']:
        print('    页面已是「答案解析」只读模式（该题已提交且不支持重做），跳过')
        return False
    _clear(ws)
    return run([PY, os.path.join(HERE, 'redo_quiz_ai.py')] +
               ([] if submit else ['--dry-run']))


JS_MEDIA_SRC = """
var out = [];
document.querySelectorAll('audio, video, source').forEach(function (m) {
    var s = m.currentSrc || m.src || m.getAttribute('src') || '';
    if (s && s.indexOf('blob:') !== 0 && s.indexOf('http') === 0) out.push(s);
});
return JSON.stringify(out);
"""


def fix_blanks(ws, info, submit):
    # 页面 URL 是 HTML，不能当媒体地址下载；必须从 audio/video 节点取真实 src。
    try:
        srcs = json.loads(ev(ws, JS_MEDIA_SRC) or '[]')
    except Exception:
        srcs = []
    srcs = [s for s in srcs if s]
    if not srcs:
        print('    没找到可下载的音频地址，跳过')
        return False
    media = srcs[0]
    print('    音频: %s' % media[-60:])
    tpath = os.path.join(HERE, 'logs', 'review_transcript.txt')
    ok = run([PY, os.path.join(HERE, 'transcribe_media.py'), '--url', media, '--out', tpath])
    if not ok:
        return False
    _clear(ws)
    return run([PY, os.path.join(HERE, 'redo_fill.py'), '--transcript', tpath] +
               ([] if submit else ['--dry-run']))


def fix_sentences(ws, info, submit, rate=''):
    if info.get('records', 0) == 0:
        # 录音键可能只是还没渲染（iframe 要 20~45 秒），等等看
        try:
            info = detect(ws, timeout=40)
        except Exception:
            pass
    if info.get('records', 0) == 0 and info.get('sents', 0) <= 1:
        print('    录音键与句子容器都不在，重新进入该节后重试')
        return False
    cmd = [PY, os.path.join(HERE, 'sentence_loop.py')]
    if rate:
        # rate 形如 '-12%'，逐句跟读用 tempo 换算：-12% -> 0.88 倍速
        try:
            tempo = 1.0 + float(rate.strip().rstrip('%')) / 100.0
        except ValueError:
            tempo = 1.0
        cmd += ['--tempo', '%.2f' % tempo]
    if not submit:
        cmd.append('--no-submit')
    return run(cmd)


JS_ROLE = """
var cand = Array.from(document.querySelectorAll(
    '.role-list .role, .role, button, .btn, .option, [class*=role], [class*=Role], [class*=character], div, span'));
var want = {'Man': 1, 'Woman': 1, '男人': 1, '女人': 1, 'RoleA': 1, 'RoleB': 1,
            '角色A': 1, '角色B': 1, 'A': 1, 'B': 1,
            'StudentA': 1, 'StudentB': 1, '学生A': 1, '学生B': 1};
for (var i = 0; i < cand.length; i++) {
    var e = cand[i];
    if (!(e.offsetWidth || e.offsetHeight)) continue;
    var t = (e.innerText || '').replace(/\\s+/g, '').trim();
    if (t.length > 20) continue;
    if (want[t] || /^(Man|Woman|Student A|Student B|Role ?[AB])$/i.test((e.innerText || '').trim())) {
        // 只取最内层可点元素，避免点到包着一整片的父容器
        if (e.querySelector('.role, button, .btn')) continue;
        var b = e.getBoundingClientRect();
        if (b.width < 8 || b.height < 8) continue;
        return JSON.stringify({x: b.x + b.width / 2, y: b.y + b.height / 2, text: t});
    }
}
return null;
"""


def fix_roleplay(ws, info, submit, rate=''):
    """Role-play: pick a role first, then the page turns into a sentence/passage recorder."""
    # 角色卡片是异步渲染的，刚进页面读大概率还是空的 —— 轮询到出现为止
    hit = None
    deadline = time.time() + 40
    while time.time() < deadline:
        try:
            hit = json.loads(ev(ws, JS_ROLE) or 'null')
        except Exception:
            hit = None
        if hit:
            break
        time.sleep(3)
    if not hit:
        print('    没找到 Man / Woman 角色按钮（等了 40 秒，页面可能不是 Role-play）')
        return False
    print('    选择角色: %s @ (%d,%d)' % (hit['text'], hit['x'], hit['y']))
    _clear(ws)
    ws.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': hit['x'], 'y': hit['y']})
    ws.call('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': hit['x'],
                                         'y': hit['y'], 'button': 'left', 'buttons': 1, 'clickCount': 1})
    ws.call('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': hit['x'],
                                         'y': hit['y'], 'button': 'left', 'buttons': 0, 'clickCount': 1})
    time.sleep(6)
    demo_rec.ensure_clear(ws)
    after = detect(ws)
    print('    选角后题型=%s（sents=%d records=%d passes=%d）'
          % (after['kind'], after['sents'], after['records'], after['passageChars']))
    kind = after['kind']
    if kind in ('sentences', 'passage') and kind in FIXERS:
        return FIXERS[kind](ws, after, submit, rate)
    print('    选角后仍无法识别，跳过')
    return False


def fix_passage(ws, info, submit, rate='-12%'):
    # redo_passage 自己会导航到 --url；--target 让合成语音贴近示范音频时长
    # 空 rate 会让 edge-tts 抛 ValueError: Invalid rate ''（role-play 选角后转 passage 时会传空）
    rate = (rate or '').strip() or '-12%'
    url = info['url']
    cmd = [PY, os.path.join(HERE, 'redo_passage.py'), '--url', url, '--no-restart',
           '--rate=' + rate]
    return run(cmd)


def fix_media(ws, info, submit):
    """纯音视频页：播放到结束（这是它的完成条件）。

    两个坑：
      1. 刚进页面时 metadata 还没加载，duration 读出来是 0；以前用 30 秒兜底，
         230 秒的教学视频必然「播放超时」，学习记录永远不更新；
      2. 只调 media.play() 有时不触发页面自己的进度上报，要先点它自己的播放按钮。
    """
    total = 0.0
    for _ in range(20):
        try:
            durs = json.loads(ev(ws, """
            var out = [];
            document.querySelectorAll('audio, video').forEach(function (m) { out.push(m.duration || 0); });
            return JSON.stringify(out);
            """) or '[]')
        except Exception:
            durs = []
        total = max([d for d in durs if isinstance(d, (int, float))] or [0])
        if total > 1:
            break
        time.sleep(1)
    if not total:
        total = 600.0
    print('    最长媒体 %.1f 秒' % total)

    try:
        pos = json.loads(ev(ws, """
        var n = document.querySelector('.btn-play, .anticon-play, [class*=play-btn], .vjs-big-play-button, .audio-control-box');
        if (!n) return 'null';
        var r = n.getBoundingClientRect();
        return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2});
        """) or 'null')
    except Exception:
        pos = None
    if pos:
        _clear(ws)
        demo_rec.click_at(ws, pos['x'], pos['y'])
        print('    点了页面播放按钮')
        time.sleep(1)
    try:
        ev(ws, """
        document.querySelectorAll('audio, video').forEach(function (m) { try { m.play(); } catch (e) {} });
        return 1;
        """)
    except Exception:
        pass

    deadline = time.time() + total + 120
    while time.time() < deadline:
        try:
            st = json.loads(ev(ws, """
            var a = document.querySelector('audio, video');
            return JSON.stringify(a ? {cur: a.currentTime || 0, dur: a.duration || 0,
                                       ended: !!a.ended, paused: !!a.paused} : null);
            """) or 'null')
        except Exception:
            st = None
        if not st:
            break
        if st['ended'] or (st['dur'] and st['cur'] >= st['dur'] - 0.4):
            print('    播放完成（%.1f/%.1f 秒）' % (st['cur'], st['dur'] or 0))
            time.sleep(8)
            return True
        if st['paused']:
            try:
                ev(ws, "var a=document.querySelector('audio, video'); if(a){a.play();} return 1;")
            except Exception:
                pass
        time.sleep(2)
    print('    播放超时（没到结尾）')
    return False


FIXERS = {
    'quiz': fix_quiz,
    'blanks': fix_blanks,
    'sentences': fix_sentences,
    'passage': fix_passage,
    'media': fix_media,
    'roleplay': fix_roleplay,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--detect', action='store_true')
    ap.add_argument('--type', default='', choices=['', 'quiz', 'blanks', 'sentences',
                                                   'passage', 'media', 'roleplay'])
    ap.add_argument('--no-submit', action='store_true')
    ap.add_argument('--rate', default='', help='录音类合成语速，例如 -12%%，留空用脚本默认')
    args = ap.parse_args()

    ws = cdp.connect()
    demo_rec.ensure_clear(ws)
    info = detect(ws, timeout=45)
    if info['kind'] == 'unknown':
        print('      等了 45 秒仍认不出题型，可能是目录页 / 空白页 / 还没加载完')
    print('[1/3] 页面: %s' % info['url'][:90])
    print('      options=%d blanks=%d records=%d sents=%d audios=%d videos=%d passage=%d'
          % (info['options'], info['blanks'], info['records'], info['sents'],
             info['audios'], info['videos'], info['passageChars']))
    kind = args.type or info['kind']
    print('      题型判定: %s' % kind)
    if args.detect:
        return 0
    if kind not in FIXERS:
        print('      无法判定题型，退出')
        return 2

    print('[2/3] 执行 %s 策略' % kind)
    ok = FIXERS[kind](ws, info, not args.no_submit, args.rate) \
        if kind in ('passage', 'sentences', 'roleplay') else FIXERS[kind](ws, info, not args.no_submit)
    if not ok:
        print('[3/3] 策略执行失败')
        return 1

    if not args.no_submit and kind != 'media':
        # 这里以前只是「读一下状态」就叫提交结果 —— 其实一个提交动作都没做，
        # 于是一路「录到 91 分、学习记录死活不变」。真正的提交流程在 submit_current：
        # 点「提交」→ 等确认框「还有 N 道题没有作答」→ 点「确定」。
        time.sleep(2)
        ws = cdp.connect()
        demo_rec.ensure_clear(ws)
        print('[3/3] 提交')
        try:
            import submit_current
            submit_current.main()
        except Exception as exc:
            print('      提交异常: %s' % str(exc)[:90])
        ws = cdp.connect()
        demo_rec.ensure_clear(ws)
        sm = json.loads(ev(ws, JS_SUMMARY))
        print('[3/3] 提交结果: 得分=%s 已出小结=%s 提交按钮仍存在=%s'
              % (sm['score'], sm['done'], sm['hasSubmit']))
    else:
        print('[3/3] 已跳过提交')
    return 0


if __name__ == '__main__':
    sys.exit(main())