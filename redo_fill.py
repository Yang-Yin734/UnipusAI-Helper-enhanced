#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fill-in-the-blank task redo: read transcript + question text, ask the LLM, type the answers.

Works on U Campus 填空 tasks whose blanks are `div.comp-abs-input` (contenteditable-like divs).

用法:
  python redo_fill.py --transcript logs/v23v2.txt            # answer and submit
  python redo_fill.py --transcript logs/v23v2.txt --dry-run  # only show the plan
"""
import argparse
import json
import re
import sys
import time

import cdp
import demo_rec

JS_Q = """
var box = document.querySelector('.fill-bl') || document.querySelector('.comp-scoop-reply') ||
          document.querySelector('.layoutBody-container');
if (!box) return null;
var clone = box.cloneNode(true);
clone.querySelectorAll('.comp-abs-input').forEach(function (n, i) {
    var sp = document.createElement('span');
    sp.textContent = ' __' + (i + 1) + '__ ';
    n.parentNode.replaceChild(sp, n);
});
return (clone.innerText || '').replace(/\\n{3,}/g, '\\n\\n').slice(0, 4000);
"""

JS_BOX = """
var out = [];
document.querySelectorAll('.comp-abs-input').forEach(function (n, i) {
    var r = n.getBoundingClientRect();
    out.push({i: i, x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
              vis: !!(n.offsetWidth || n.offsetHeight)});
});
return JSON.stringify(out);
"""

JS_BOX_ONE = """
var n = document.querySelectorAll('.comp-abs-input')[%d];
if (!n) return null;
n.scrollIntoView({block: 'center'});
var r = n.getBoundingClientRect();
return JSON.stringify({x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
                       vis: !!(n.offsetWidth || n.offsetHeight)});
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


def ask(config, transcript, question):
    from openai import OpenAI
    client = OpenAI(api_key=config['api_key'], base_url=config['base_url'])
    prompt = ('下面是教学视频的完整转录文本：\n\n%s\n\n'
              '下面是根据该视频设计的填空题，__1__ 表示第 1 个空，以此类推：\n\n%s\n\n'
              '请为每个空填上最合适的词或短语（优先使用转录里出现过的词，保持原形）。'
              '只输出一个 JSON 对象，键是空号，值是答案，例如 {"1":"external","2":"new"}。'
              % (transcript[:14000], question))
    # 推理型模型的思维链也算在 max_tokens 里：600 常被思维链吃光，正文返回空串。
    # 所以先用小额度试，拿不到内容就翻倍重试，直到 4800。
    max_tokens = 600
    last_reason = ''
    while max_tokens <= 4800:
        resp = client.chat.completions.create(
            model=config.get('model', 'deepseek-chat'),
            messages=[
                {'role': 'system', 'content': '你是英语教学助手，严格依据给定转录填空，不臆造。'},
                {'role': 'user', 'content': prompt},
            ],
            temperature=0.1,
            max_tokens=max_tokens,
        )
        choice = resp.choices[0]
        text = (choice.message.content or '').strip()
        if text:
            return text
        last_reason = str(choice.finish_reason)
        print('    空回答（finish_reason=%s，max_tokens=%d），加大额度重试' % (last_reason, max_tokens))
        max_tokens *= 2
    print('    模型连续返回空内容（最后 finish_reason=%s）' % last_reason)
    return ''


def parse_answers(text, count):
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
            n = int(str(k).strip().lstrip('_'))
        except Exception:
            continue
        if 1 <= n <= count:
            out[n] = str(v).strip()
    return out


def clear_box(ws):
    for typ in ('keyDown', 'keyUp'):
        ws.call('Input.dispatchKeyEvent', {'type': typ, 'modifiers': 2, 'key': 'a',
                                          'code': 'KeyA', 'windowsVirtualKeyCode': 65,
                                          'nativeVirtualKeyCode': 65})
    for typ in ('keyDown', 'keyUp'):
        ws.call('Input.dispatchKeyEvent', {'type': typ, 'key': 'Delete', 'code': 'Delete',
                                          'windowsVirtualKeyCode': 46,
                                          'nativeVirtualKeyCode': 46})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--transcript', required=True)
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--answers', default='', help='JSON override, e.g. {"1":"busy"}')
    ap.add_argument('--answers-file', default='', help='path to a JSON file with the same shape')
    args = ap.parse_args()

    with open(args.config, encoding='utf-8') as f:
        config = json.load(f)
    with open(args.transcript, encoding='utf-8') as f:
        transcript = f.read().strip()

    ws = cdp.connect()
    demo_rec.ensure_clear(ws)

    question = ev(ws, JS_Q)
    if not question:
        print('没找到填空题容器')
        return 1
    boxes = json.loads(ev(ws, JS_BOX))
    print('[1/3] %d 个空' % len(boxes))

    answer_text = ask(config, transcript, question)
    answers = parse_answers(answer_text, len(boxes))
    print('[2/3] 模型回答:', answer_text.replace('\n', ' ')[:400])
    if args.answers or args.answers_file:
        try:
            if args.answers_file:
                with open(args.answers_file, encoding='utf-8') as f:
                    raw = json.load(f)
            else:
                raw = json.loads(args.answers)
            override = {int(k): v for k, v in raw.items()}
            answers.update(override)
            print('  已用外部答案覆盖 %d 个空' % len(override))
        except Exception as exc:
            print('  外部答案解析失败:', exc)
    if not answers:
        print('  解析失败')
        return 1

    if args.dry_run:
        for n in sorted(answers):
            print('  __%d__ = %s' % (n, answers[n]))
        return 0

    print('[3/3] 填写')
    for n in sorted(answers):
        idx = n - 1
        pos = ev(ws, JS_BOX_ONE % idx)
        if not pos:
            print('  __%d__ 找不到输入框' % n)
            continue
        p = json.loads(pos)
        demo_rec.click_at(ws, p['x'], p['y'])
        time.sleep(0.4)
        clear_box(ws)
        time.sleep(0.2)
        ws.call('Input.insertText', {'text': answers[n]})
        print('  __%d__ <- %s' % (n, answers[n]))
        time.sleep(0.5)

    time.sleep(1.5)
    sub = ev(ws, JS_SUBMIT)
    if sub:
        s = json.loads(sub)
        demo_rec.click_at(ws, s['x'], s['y'])
        print('  已点提交')
        time.sleep(4)
        demo_rec.ensure_clear(ws)
    else:
        print('  没找到提交按钮')
    return 0


if __name__ == '__main__':
    sys.exit(main())