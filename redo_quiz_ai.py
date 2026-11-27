#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""听力选择题重做：下载页面音频 -> Whisper 转录 -> 大模型选答案 -> 真实点击 -> 提交。

U 校园的 News report / Conversation 类听力题，题干只念在音频里（页面上只有 1. 2. 3. 4.），
所以必须先把音频转成文字才能让模型答对。

用法:
  python redo_quiz_ai.py            # 当前页面
  python redo_quiz_ai.py --dry-run  # 只转录和出答案，不点不提交
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

import cdp
import demo_rec

JS_AUDIO = """
// 不能只看 <audio>：6-3 Viewing and understanding 这类题的材料是**
// 视频**（249 秒 mp4），页面上同时挂着 8 个 2~3 秒的小音频（每题的回放）。
// 老代码只收 audio 且要求 dur>5，于是 8 个小音频全被过滤掉 →
// 打印「页面上没有长音频，可能不是听力题」→ 整题交白卷得 0 分。
var out = [];
document.querySelectorAll('audio, video').forEach(function (a) {
    out.push({tag: a.tagName.toLowerCase(), src: a.currentSrc || a.src,
              dur: Math.round((a.duration || 0) * 10) / 10});
});
return JSON.stringify(out);
"""

JS_GROUPS = """
// 不能假设「每题固定 4 个选项」：Unit 4 的 Conversation 一页 10 个选项（3+3+4），
// 老代码按 4 个切会把最后一题整组丢掉、还会把不同题的选项混进同一个 prompt。
// 这里按 DOM 分组：每个选项向上找最近的、恰好含 2~6 个 .option 的祖先当作一道题。
var all = Array.prototype.slice.call(document.querySelectorAll('.option'));
function boxOf(node) {
    var p = node.parentElement, lv = 0;
    while (p && lv < 8) {
        var n = p.querySelectorAll('.option').length;
        if (n >= 2 && n <= 6) return p;
        p = p.parentElement; lv++;
    }
    return node.parentElement;
}
function txtOf(n) { return (n.innerText || '').replace(/\\s+/g, ' ').trim(); }
function stemOf(box, nodes) {
    var t = txtOf(box);
    for (var i = 0; i < nodes.length; i++) {
        var ot = txtOf(nodes[i]);
        if (ot) t = t.split(ot).join(' ');
    }
    return t.replace(/\\s+/g, ' ').trim().slice(0, 400);
}
var boxes = [];
var seen = [];
for (var i = 0; i < all.length; i++) {
    var b = boxOf(all[i]);
    if (seen.indexOf(b) < 0) { seen.push(b); boxes.push(b); }
}
var out = [];
for (var g = 0; g < boxes.length; g++) {
    var box = boxes[g];
    var nodes = Array.prototype.slice.call(box.querySelectorAll('.option'));
    if (nodes.length < 2) continue;
    var opts = [];
    for (var k = 0; k < nodes.length; k++) {
        opts.push({idx: all.indexOf(nodes[k]), letter: 'ABCDEFGH'.charAt(k), text: txtOf(nodes[k]).slice(0, 160)});
    }
    out.push({gid: out.length, stem: stemOf(box, nodes), opts: opts});
}
return JSON.stringify(out);
"""

JS_RADIOS = """
var out = [];
document.querySelectorAll('.option').forEach(function (n, i) {
    var t = ((n.innerText) || '').replace(/\\s+/g, ' ').trim();
    if (t && /^[A-D][\\s.、]/.test(t)) {
        out.push({i: i, text: t.slice(0, 90)});
    }
});
return JSON.stringify(out);
"""

JS_RADIO_POS = """
var rs = document.querySelectorAll('.option');
var r = rs[%d];
if (!r) return null;
r.scrollIntoView({block: 'center'});
var b = r.getBoundingClientRect();
return JSON.stringify({x: b.x + b.width / 2, y: b.y + b.height / 2,
                       text: ((r.innerText) || '').replace(/\\s+/g, ' ').trim().slice(0, 60)});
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


def ev(ws, expr):
    if 'return ' in expr:
        expr = '(function(){%s})()' % expr
    r = ws.call('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                    'awaitPromise': True, 'userGesture': True})
    if 'exceptionDetails' in r:
        raise RuntimeError(str(r['exceptionDetails'])[:200])
    return r.get('result', {}).get('value')


def download(url, path, timeout=25, retries=2):
    """下载音频/视频资源。

    超时必须短：CDN 偶尔卡住不返回，原来 timeout=120 会让一句话卡两分钟，
    逐句跟读里三句 × 三次重试就能把整轮复核拖到 20 分钟以上（表现为「脚本不动」）。
    """
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0',
                'Referer': 'https://ucontent.unipus.cn/',
            })
            with urllib.request.urlopen(req, timeout=timeout) as r, open(path, 'wb') as f:
                f.write(r.read())
            size = os.path.getsize(path)
            if size < 1024:
                raise IOError('下载内容只有 %d 字节，可能不是媒体文件' % size)
            return size
        except Exception as exc:
            last = exc
            if attempt < retries:
                time.sleep(1.0)
    raise IOError(str(last)[:120])


_WHISPER_CACHE = {}


def transcribe(path, model_name=None):
    """Transcribe with Whisper. 默认 small —— base 听数字/人名经常错，而填空答案就是这些细节。

    同一个进程里重复调用会复用已加载的模型，避免每次重新加载权重。
    """
    import whisper
    name = model_name or os.environ.get('WHISPER_MODEL', 'small')
    model = _WHISPER_CACHE.get(name)
    if model is None:
        model = whisper.load_model(name)
        _WHISPER_CACHE[name] = model
    res = model.transcribe(path, language='en', fp16=False)
    return res.get('text', '').strip()


def _ask_text(config, prompt, system='你是英语听力考试助手，只听材料内容作答，不猜测。',
              json_mode=False, max_tokens=2000, stop=None):
    """问一次模型。

    两个坑（6-3 Viewing and understanding 实测）：
    1. 推理型模型的思维链也计入 max_tokens，400/800 直接 finish_reason=length 返回空正文，
       然后外层只拿到一个空串 → 正则从**空串**里取不到字母，只好退回上一题/字母表开头，
       于是 8 道题全部选 A，得分 5 分。这里把起点提到 2000 并允许翻倍到 8000。
    2. 让模型「只输出一个字母」并不可靠：它常在正文里列选项（A True. B False.），
       正则抓到的是题干里的第一个字母。改用 JSON 模式拿结构化结果，取不到才退回正则。
    """
    from openai import OpenAI
    client = OpenAI(api_key=config['api_key'], base_url=config['base_url'])
    kwargs = {}
    if json_mode:
        kwargs['response_format'] = {'type': 'json_object'}
    if stop:
        kwargs['stop'] = stop
    last_reason = ''
    while max_tokens <= 8000:
        resp = client.chat.completions.create(
            model=config.get('model', 'deepseek-chat'),
            messages=[
                {'role': 'system', 'content': system},
                {'role': 'user', 'content': prompt},
            ],
            temperature=0.0,
            max_tokens=max_tokens,
            **kwargs
        )
        choice = resp.choices[0]
        text = (choice.message.content or '').strip()
        if text:
            return text
        last_reason = str(choice.finish_reason)
        print('    空回答（finish_reason=%s，max_tokens=%d），加大额度重试'
              % (last_reason, max_tokens))
        max_tokens *= 2
    print('    模型连续返回空内容（最后 finish_reason=%s）' % last_reason)
    return ''


def ask_all(config, transcript, groups):
    """一次问完所有题，返回 {gid: 'A'}。

    为什么改成一次问完：一题一次调用时每题都要重新塞一遍 12000 字符转录，
    既慢又容易在长上下文里丢题干；而且问 8 次就有 8 次抽风机会。
    串成一次 + JSON 模式，答案还天然对齐题号。
    """
    lines = []
    for g in groups:
        opts = ' / '.join('%s. %s' % (o['letter'], o['text']) for o in g['opts'])
        stem = (g.get('stem') or '').strip() or '(题干在材料里)'
        lines.append('第%d题 题干：%s\n  选项：%s' % (g['gid'] + 1, stem[:400], opts[:600]))
    system = ('你是英语考试助手。依据材料内容判断每道题，只输出 JSON，'
              '形如 {"1": "A", "2": "B"}，不要任何解释。'
              '判断题里 True 表示「与材料一致」，False 表示「与材料矛盾」。')
    prompt = ('材料完整转录：\n%s\n\n共 %d 道题：\n%s\n\n'
              '逐题给出唯一正确选项字母，输出 JSON：{"1": "?", ...}'
              % (transcript[:14000], len(groups), '\n'.join(lines)))
    text = _ask_text(config, prompt, system=system, json_mode=True, max_tokens=2000)
    answers = {}
    m = re.search(r'\{.*\}', text or '', re.S)
    if m:
        try:
            raw = json.loads(m.group(0))
        except Exception:
            raw = {}
        for k, v in raw.items():
            try:
                gid = int(str(k).strip()) - 1
            except Exception:
                continue
            letter = str(v).strip().upper()[:1]
            if letter in 'ABCDEF':
                answers[gid] = letter
    missing = [g for g in groups if g['gid'] not in answers]
    if missing:
        print('  JSON 模式漏了 %d 题，逐题补问' % len(missing))
        for g in missing:
            letter = ask_group(config, transcript, g, g['gid'], len(groups))
            if letter:
                answers[g['gid']] = letter
    return answers


def ask_group(config, transcript, group, gid, total):
    """兜底：单题提问（JSON 模式漏题时用）。"""
    lines = []
    for o in group['opts']:
        lines.append('  %s. %s' % (o['letter'], o['text']))
    prompt = ('下面是考试材料（听力/视频）的完整转录：\n\n%s\n\n\n这是第 %d/%d 题，题干：\n%s\n\n'
              '可选答案（顺序即页面顺序）：\n%s\n\n'
              '依据转录内容选出唯一正确答案。只输出 JSON：{"answer": "A"}。'
              % (transcript[:12000], gid + 1, total,
                 (group.get('stem') or '(题干在材料里)')[:600], '\n'.join(lines)))
    text = _ask_text(config, prompt, json_mode=True, max_tokens=1200)
    m = re.search(r'"answer"\s*:\s*"([A-F])"', text or '')
    if m:
        return m.group(1)
    # 没有 JSON 才退回裸字母，并且只认「单独成词」的字母
    letters = re.findall(r'(?<![A-Za-z])([A-F])(?![A-Za-z])', text or '')
    return letters[-1] if letters else ''


def ask_llm(config, transcript, options):
    """兼容老调用：把扁平 options 按 4 个一组问。新代码走 ask_group。"""
    groups = [{'gid': i // 4, 'stem': '',
               'opts': [{'idx': i + k, 'letter': 'ABCDEFGH'[k], 'text': o['text']}
                        for k, o in enumerate(options[i:i + 4])]}
              for i in range(0, len(options), 4) if len(options[i:i + 4]) == 4]
    answers = {}
    for g in groups:
        letter = ask_group(config, transcript, g, g['gid'], len(groups))
        if letter:
            answers[g['gid'] + 1] = letter
    return json.dumps(answers, ensure_ascii=False)


def parse_answers(text):
    import re
    m = re.search(r'\{.*\}', text, re.S)
    if not m:
        return {}
    try:
        raw = json.loads(m.group(0))
    except Exception:
        return {}
    out = {}
    for k, v in raw.items():
        try:
            out[int(str(k).strip())] = str(v).strip().upper()[:1]
        except Exception:
            continue
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--keep-audio', action='store_true')
    ap.add_argument('--answers', default='',
                    help='直接给答案串（如 CABD）覆盖模型判断，用于人工校对过的题')
    args = ap.parse_args()

    with open(args.config, encoding='utf-8') as f:
        config = json.load(f)

    ws = cdp.connect()
    demo_rec.ensure_clear(ws)

    groups = json.loads(ev(ws, JS_GROUPS))
    total_opts = sum(len(g['opts']) for g in groups)
    print('[3/4] %d 道题 / %d 个选项' % (len(groups), total_opts))
    if not groups:
        print('  没找到选项，可能不是选择题页')
        return 1

    if args.answers:
        # 已经有校对过的答案时不必下载音频、不必 Whisper、不必问模型：几秒就能交
        letters = [ch for ch in args.answers.upper() if ch in 'ABCDEF']
        print('[1/4] 已给外部答案，跳过下载与转录')
        answers = {}
        for g in groups:
            if g['gid'] < len(letters):
                answers[g['gid']] = letters[g['gid']]
        print('  使用外部答案:', answers)
    else:
        auds = json.loads(ev(ws, JS_AUDIO))
        auds = [a for a in auds if a.get('dur', 0) > 5]
        if not auds:
            print('页面上没有长音频/长视频，可能不是听力题')
            return 1
        auds.sort(key=lambda a: -a['dur'])
        url = auds[0]['src']
        print('[1/4] %s %.1f 秒' % (auds[0].get('tag', 'audio'), auds[0]['dur']))

        os.makedirs('logs', exist_ok=True)
        ext = os.path.splitext(url.split('?')[0])[1] or '.mp3'
        mp3 = os.path.join('logs', 'quiz_audio' + ext)
        size = download(url, mp3)
        print('  已下载 %d 字节 -> %s' % (size, mp3))

        print('[2/4] Whisper 转录')
        text = transcribe(mp3)
        with open(os.path.join('logs', 'quiz_audio.txt'), 'w', encoding='utf-8') as f:
            f.write(text)
        print('  %d 字符：%s...' % (len(text), text[:160]))

        answers = ask_all(config, text, groups)
        for g in groups:
            print('  第 %d 题 -> %s' % (g['gid'] + 1, answers.get(g['gid']) or '(没答出来)'))
    print('  解析:', answers)
    if not answers:
        print('  解析失败')
        return 1
    # 客观题很多是一次性的：6-3 Viewing and understanding-1 提交后再进来只剩
    # 「查看答题小结 / 继续学习」，连「提交」按钮都没有，错一次就永久留在低分。
    # 所以答案不全时宁可不交（下次重跑还有机会），也不要赌一把交上去。
    missing = [g['gid'] + 1 for g in groups if g['gid'] not in answers]
    if missing:
        print('  第 %s 题没拿到答案 → 本次不提交，避免浪费唯一一次机会' % missing)
        return 2

    if args.dry_run:
        print('dry-run，不点击')
        return 0

    print('[4/4] 点选并提交')
    for g in groups:
        letter = answers.get(g['gid'])
        if not letter:
            continue
        target = next((o for o in g['opts'] if o['letter'] == letter), None)
        if not target:
            print('  第 %d 题没有选项 %s' % (g['gid'] + 1, letter))
            continue
        pos = ev(ws, JS_RADIO_POS % target['idx'])
        if not pos:
            print('  第 %d 题找不到选项 %s' % (g['gid'] + 1, letter))
            continue
        p = json.loads(pos)
        demo_rec.click_at(ws, p['x'], p['y'])
        print('  第 %d 题选 %s -> %s' % (g['gid'] + 1, letter, p['text'][:50]))
        time.sleep(1)

    time.sleep(2)
    # 客观题提交同样会弹「还有 N 道题没有作答，确认要提交吗」，
    # 统一交给 submit_current，它会接着点确认框并回报最终状态。
    print('  提交')
    try:
        import submit_current
        submit_current.main()
    except Exception as exc:
        print('  提交异常: %s' % str(exc)[:90])
    return 0


if __name__ == '__main__':
    sys.exit(main())