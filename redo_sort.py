"""排序题（sortable-list-question）自动作答。

题型实测（5-2 Passage 1-2）：
    .question-sequence.question-abs-question
      .question-common-abs-material     ← 题目说明 + 114.6 秒音频
      .question-common-abs-reply × 5    ← 乱序的五句话
      .sortable-list-question           ← 可拖拽容器
    底部 .btn「提 交」

review.detect 只能看到音频，会把它判成 media；主程序的 SortingStrategy 也不认这套
DOM（报「找到 0 个题目容器」）。所以单独做一个：

    [1/4] 读句子   [2/4] 让模型排顺序   [3/4] 拖拽重排   [4/4] 提交

用法：
    python redo_sort.py --dry-run          # 只读句子 + 出顺序，不动页面
    python redo_sort.py                    # 真排 + 提交
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import cdp          # noqa: E402
import demo_rec     # noqa: E402
import review       # noqa: E402

JS_ITEMS = """
var box = document.querySelector('.sortable-list-wrapper')
       || document.querySelector('.sortable-list-question')
       || document.querySelector('.sortable-list-wrapper, .sequence-view');
if (!box) return JSON.stringify({count: 0, items: []});
var nodes = Array.prototype.slice.call(box.children).filter(function (n) {
  var t = (n.innerText || '').replace(/\\s+/g, ' ').trim();
  // 「1.」这种纯序号块单独占一个兄弟节点，必须剔掉，否则模型会把序号当句子
  return t.length > 0 && !/^\\d+[.、]?$/.test(t);
});
if (nodes.length < 2) {
  // 有的实现是「序号 + 文本」两列并排，父容器层级多一层
  nodes = Array.prototype.slice.call(box.querySelectorAll('.sequence-reply-view-item-text'));
}
var out = [];
for (var i = 0; i < nodes.length; i++) {
  var n = nodes[i];
  var r = n.getBoundingClientRect();
  out.push({idx: i,
            text: (n.innerText || '').replace(/\\s+/g, ' ').replace(/^[A-F][.、]\\s*/, '').trim().slice(0, 240),
            x: r.x + Math.min(r.width / 2, 120), y: r.y + r.height / 2,
            h: Math.round(r.height)});
}
return JSON.stringify({count: nodes.length, items: out});
"""

JS_PROMPT = """
var mat = document.querySelector('.question-common-abs-material, .question-abs-question');
return mat ? (mat.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 900) : '';
"""


def ev(ws, expr):
    return review.ev(ws, expr)


def read_items(ws):
    data = json.loads(ev(ws, JS_ITEMS) or '{}')
    items = [it for it in data.get('items') or [] if it.get('text')]
    return items


def ask_order(prompt_text, items, config_path='config.json'):
    """让模型给出正确顺序；返回 1-based 的序号列表（对应 items 的原位置）。"""
    import UnipusAI_Helper as U

    cfg = U.Config.from_json(config_path)
    client = U.OpenAICompatibleClient(cfg)
    lines = ['%d. %s' % (i + 1, it['text']) for i, it in enumerate(items)]
    question = (
        'Task instruction (may be incomplete):\n%s\n\n'
        'Five sentences are listed in a shuffled order:\n%s\n\n'
        'Put them in the most natural order (a coherent paragraph or dialogue). '
        'Reply with ONLY the numbers separated by commas, from first to last. '
        'Use each number exactly once.' % (prompt_text[:600], '\n'.join(lines))
    )
    client.SYSTEM_PROMPT = (
        'You are an English textbook assistant. You answer with a single line of '
        'comma-separated digits. No words, no explanation.'
    )
    answer = client.ask(question) or ''
    nums = []
    for chunk in answer.replace('，', ',').split(','):
        chunk = chunk.strip()
        if chunk.isdigit():
            n = int(chunk)
            if 1 <= n <= len(items) and n not in nums:
                nums.append(n)
    for n in range(1, len(items) + 1):
        if n not in nums:
            nums.append(n)
    return nums, answer.strip()


def drag(ws, src, dst, steps=14):
    """把 src 拖到 dst（CDP 鼠标事件序列）。"""
    x0, y0 = src['x'], src['y']
    x1, y1 = dst['x'], dst['y']
    ws.call('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': x0, 'y': y0})
    ws.call('Input.dispatchMouseEvent',
            {'type': 'mousePressed', 'x': x0, 'y': y0, 'button': 'left',
             'buttons': 1, 'clickCount': 1})
    for i in range(1, steps + 1):
        x = x0 + (x1 - x0) * i / steps
        y = y0 + (y1 - y0) * i / steps
        ws.call('Input.dispatchMouseEvent',
                {'type': 'mouseMoved', 'x': x, 'y': y, 'button': 'left', 'buttons': 1})
        time.sleep(0.05)
    ws.call('Input.dispatchMouseEvent',
            {'type': 'mouseReleased', 'x': x1, 'y': y1, 'button': 'left',
             'buttons': 0, 'clickCount': 1})
    time.sleep(0.7)


def arrange(ws, baseline, order, tries=3):
    """按目标顺序排列表。

    baseline 是第一次读到的句子文本（打乱状态），order 是它的 1-based 排列。
    每拖一次都重读实际顺序：拖拽后 DOM 会重排，用旧坐标继续拖必然错位。
    """
    want = [baseline[n - 1] for n in order if 0 <= n - 1 < len(baseline)]
    for t in range(1, tries + 1):
        items = read_items(ws)
        cur = [it['text'] for it in items]
        if cur == want:
            return True, '第 %d 轮：顺序已对齐' % t
        for pos in range(min(len(want), len(items))):
            items = read_items(ws)
            if pos >= len(items):
                break
            if items[pos]['text'] == want[pos]:
                continue
            src = next((it for it in items if it['text'] == want[pos]), None)
            if not src:
                continue
            drag(ws, src, items[pos])
        time.sleep(1.0)
    cur = [it['text'] for it in read_items(ws)]
    return cur == want, '最终顺序%s对齐' % ('' if cur == want else '未')


def submit(ws, timeout=25):
    """点「提 交」。review.JS_SUBMIT 返回的是 JSON 字符串，要解一下。"""
    for _ in range(timeout):
        raw = ev(ws, review.JS_SUBMIT)
        pos = None
        if raw:
            try:
                pos = json.loads(raw) if isinstance(raw, str) else raw
            except Exception:
                pos = None
        if pos and pos.get('x') is not None:
            demo_rec.click_at(ws, pos['x'], pos['y'])
            time.sleep(2)
            return True
        time.sleep(1)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--section', default='', help='节号，仅用于日志，例如 5-2')
    ap.add_argument('--name', default='', help='任务名，仅用于日志')
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--no-submit', action='store_true')
    args = ap.parse_args()

    ws = cdp.connect()
    demo_rec.dismiss(ws)

    print('[1/4] 读句子')
    items = read_items(ws)
    if len(items) < 2:
        print('    只读到 %d 条，页面可能不是排序题' % len(items))
        return 2
    for it in items:
        print('    %d. %s' % (it['idx'] + 1, it['text'][:70]))
    prompt_text = ev(ws, JS_PROMPT) or ''
    print('    题目说明: %s' % prompt_text[:90])

    print('[2/4] 让模型排顺序')
    baseline = [it['text'] for it in items]
    try:
        order, raw = ask_order(prompt_text, items, args.config)
    except Exception as exc:
        print('    模型调用失败: %s: %s' % (type(exc).__name__, str(exc)[:70]))
        return 3
    print('    模型回答: %s' % raw[:80])
    print('    目标顺序: %s' % ','.join(str(n) for n in order))
    if args.dry_run:
        print('    --dry-run，不动页面')
        return 0

    print('[3/4] 拖拽重排')
    ok, why = arrange(ws, baseline, order)
    print('    %s' % why)
    if args.no_submit:
        return 0 if ok else 4

    print('[4/4] 提交')
    if submit(ws):
        time.sleep(3)
        print('    已点提交')
        for _ in range(12):
            score = ev(ws, review.JS_SCORE) if hasattr(review, 'JS_SCORE') else None
            if score:
                print('    页面得分: %s' % score)
                break
            time.sleep(2)
    else:
        print('    没找到提交按钮')
        return 5
    return 0 if ok else 4


if __name__ == '__main__':
    sys.exit(main())
