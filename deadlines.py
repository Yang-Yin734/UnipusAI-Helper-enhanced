"""抓取每个单元的「学习截止时间 / 是否必修」。

数据来源：进入任一任务时平台弹出的提示框，形如

    学习截止时间已过，你可以继续学习，但本次提交得分不计入学习成绩
    本单元学习时间：2026-09-24至2026-10-15
    是否必修：必修

没截止的单元则只写「本单元学习时间：2026-10-29 截止」。

课程页 / 学习记录页 DOM 里**没有**这个信息（实测 `_js/probe_deadline.js` 的
hits 为空），所以只能进任务时读弹窗。一个单元读一次就够，结果缓存到
`logs/deadlines.json`，缓存默认 6 小时内有效。

用法：
    python deadlines.py --scan          # 逐单元探测并写缓存
    python deadlines.py --scan --force  # 忽略缓存全部重探
    python deadlines.py --show          # 只看缓存
"""
import json
import os
import re
import sys
import time

import cdp

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'logs', 'deadlines.json')

CONTENT_URL = (
    'https://ucontent.unipus.cn/_explorationpc_default/pc.html'
    '?cid=1849006854343581753&theme=3264FA&aitutorialId=39549'
    '&cloudCurriculaId=402160&source=cloud&courseResourceId=20001351619'
    '#/course-v2:81540eec3002d99+ngce_vl_tg1_ucloud+2023_08/courseware/u2/u2g2/u2g9/u2g337'
)

CACHE_TTL = 6 * 3600  # 秒

JS_DIALOG = """
var out = [];
var nodes = document.querySelectorAll('.ant-modal-confirm-content, .ant-modal-body');
for (var i = 0; i < nodes.length; i++) {
  var t = (nodes[i].innerText || '').replace(/\\s+/g, ' ').trim();
  if (t) out.push(t.slice(0, 300));
}
return JSON.stringify(out);
"""

JS_CLICK_NODE = """
var nodes = document.querySelectorAll('.pc-slider-menu-node');
var n = nodes[%d];
if (!n) return 'no node ' + %d + ' of ' + nodes.length;
n.scrollIntoView({block: 'center'});
n.click();
return 'clicked ' + (n.innerText || '').replace(/\\s+/g, ' ').slice(0, 40);
"""

JS_NODE_INFO = """
var n = document.querySelectorAll('.pc-slider-menu-node')[%d];
if (!n) return JSON.stringify({found: false});
return JSON.stringify({
  found: true,
  locked: !!n.querySelector('.pc-menu-micro-lock'),
  text: (n.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 30)
});
"""

# 「本单元学习时间：2026-09-24至2026-10-15」/「本单元学习时间：2026-10-29 截止」
RE_RANGE = re.compile(r'本单元学习时间[：:]\s*(\d{4}-\d{2}-\d{2})\s*[至~-]\s*(\d{4}-\d{2}-\d{2})')
RE_DUE = re.compile(r'本单元学习时间[：:]\s*(\d{4}-\d{2}-\d{2})\s*截止')
RE_REQUIRED = re.compile(r'是否必修[：:]\s*(必修|选修)')


def dismiss(ws):
    """点掉提示框的「我知道了」。"""
    js = """
    var b = document.querySelectorAll('.ant-modal-confirm-btns button');
    for (var i = 0; i < b.length; i++) {
      var t = (b[i].innerText || '').replace(/\\s+/g, '');
      if (t === '我知道了' || t === '确定' || t === 'OK') { b[i].click(); return t; }
    }
    return '';
    """
    try:
        return cdp.eval_js(ws, js)
    except Exception:
        return ''


def parse_dialog(text):
    """从弹窗文本解析出截止时间与必修标记。"""
    info = {'text': text, 'deadline': '', 'expired': False, 'required': None}
    if not text:
        return info
    m = RE_RANGE.search(text)
    if m:
        info['deadline'] = m.group(2)
    else:
        m = RE_DUE.search(text)
        if m:
            info['deadline'] = m.group(1)
    if '学习截止时间已过' in text:
        info['expired'] = True
    elif info['deadline']:
        # 没有「已过」字样时按日期比一次，防止平台文案变化
        today = time.strftime('%Y-%m-%d')
        info['expired'] = info['deadline'] < today
    m = RE_REQUIRED.search(text)
    if m:
        info['required'] = (m.group(1) == '必修')
    return info


def read_dialog(ws):
    try:
        raw = cdp.eval_js(ws, JS_DIALOG)
    except Exception:
        return None
    try:
        texts = json.loads(raw or '[]')
    except Exception:
        return None
    for text in texts:
        if '本单元学习时间' in text or '学习截止' in text:
            return parse_dialog(text)
    return None


def click_node(ws, idx, wait=6.0):
    """点内容页目录树的第 idx 个节点（每单元 8 个），触发进入任务。

    点完必须等 hash 真的变了再读弹窗：内容页是 hash 路由，节点点击后要重新拉
    iframe，抢在前头读弹窗会读到上一个单元的旧状态（Unit 5-8 最初就是这么漏的）。
    """
    try:
        before = cdp.eval_js(ws, 'return location.hash || ""')
    except Exception:
        before = ''
    js = JS_CLICK_NODE % (idx, idx)
    try:
        r = cdp.eval_js(ws, js)
    except Exception as exc:
        return f'err {exc}'
    if str(r).startswith('no node'):
        return str(r)
    deadline = time.time() + max(wait, 8)
    moved = False
    while time.time() < deadline:
        time.sleep(0.8)
        try:
            cur = cdp.eval_js(ws, 'return location.hash || ""')
        except Exception:
            continue
        if cur and cur != before:
            moved = True
            break
    time.sleep(2.0)  # 弹窗比 hash 慢一拍
    return f'{r}{"" if moved else " (hash 未变化)"}'


def is_expired(item, today=None):
    """按日期实时判断是否已过截止。

    缓存里的 `expired` 只是抓取那一刻的快照：Unit 3 是 11-06 抓的（deadline
    2026-11-12，当时 false），到 11-14 就过期了，但缓存还写着 false —— 于是
    主程序仍然把它当选中的任务一条条做，分数还不计入。这里一律按 deadline
    日期重新算，只有拿不到日期时才退回缓存里的布尔值。
    """
    if not item:
        return False
    deadline = str(item.get('deadline') or '').strip()
    if deadline:
        return deadline < (today or time.strftime('%Y-%m-%d'))
    return bool(item.get('expired'))


def load():
    """读缓存；返回前把每个单元的 expired 按当天日期重新判定。"""
    if not os.path.exists(CACHE):
        return {}
    try:
        with open(CACHE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
    except Exception:
        return {}
    for key, item in data.items():
        if key.isdigit() and isinstance(item, dict):
            item['expired'] = is_expired(item)
    return data


def save(data):
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    data['_saved_at'] = int(time.time())
    with open(CACHE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def fresh(data, unit_no):
    item = data.get(str(unit_no)) or {}
    if not item.get('deadline') and not item.get('expired'):
        return False
    saved = data.get('_saved_at') or 0
    return (time.time() - saved) < CACHE_TTL


def scan(units=None, force=False, wait=6.0):
    """逐单元点进第一个任务，读弹窗，写缓存。返回 {unit_no: info}。"""
    ws = cdp.connect()
    data = load()
    todo = list(units or range(1, 9))
    result = {}
    print(f'[{time.strftime("%H:%M:%S")}] 缓存 {len([k for k in data if k.isdigit()])} 个单元')
    for unit in todo:
        key = str(unit)
        if not force and fresh(data, unit):
            result[unit] = data[key]
            print(f'  单元 {unit}: 用缓存 deadline={data[key].get("deadline")} '
                  f'expired={data[key].get("expired")}')
            continue
        idx = (unit - 1) * 8
        # 先看目录节点有没有锁：锁定单元点不动，也不该被选中
        locked = False
        title = ''
        try:
            raw = cdp.eval_js(ws, JS_NODE_INFO % idx)
            node = json.loads(raw or '{}')
            locked = bool(node.get('locked'))
            title = node.get('text') or ''
        except Exception:
            pass
        if locked:
            info = {'text': title, 'deadline': '', 'expired': True,
                    'required': data.get(key, {}).get('required'),
                    'locked': True}
            result[unit] = info
            data[key] = info
            print(f'  单元 {unit}: 已锁定（{title}）→ 视为不可做')
            continue
        r = click_node(ws, idx, wait=wait)
        info = read_dialog(ws)
        dismiss(ws)
        if not info:
            print(f'  单元 {unit}: 没读到弹窗（{r}）')
            continue
        info['locked'] = False
        result[unit] = info
        data[key] = info
        flag = '已截止' if info['expired'] else '可做'
        req = '' if info['required'] is None else ('必修' if info['required'] else '选修')
        print(f'  单元 {unit}: {info["deadline"] or "?"} {flag} {req}  <- {r}')
    save(data)
    return result


def main(argv):
    force = '--force' in argv
    if '--show' in argv:
        data = load()
        print(f'缓存文件: {CACHE}')
        for k in sorted([k for k in data if k.isdigit()], key=int):
            it = data[k]
            print(f'  单元 {k}: deadline={it.get("deadline") or "-"} '
                  f'expired={it.get("expired")} required={it.get("required")}')
        return 0
    if '--scan' not in argv:
        print(__doc__)
        return 0
    scan(force=force)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
