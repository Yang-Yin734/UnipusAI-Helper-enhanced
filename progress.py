"""把学习记录（scores.json）翻译成 GUI 任务列表能直接用的完成状态。

GUI 的扫描结果来自课程目录页，只能拿到「Unit 序号 + 任务名」；
学习记录（scores.json）里则是「Unit 名 + 节号(1-2) + 任务名 + 状态 + 分数」。
本模块负责把两者对齐，并给出：
  - status: 'done_ok' 已完成且达标 / 'done_low' 已完成但分数偏低 / 'undone' 未开始 / 'unknown' 学习记录里没有
  - decorate(): 在任务名后面追加一个状态尾巴，如 " ✓100" / " ⚠72.6" / " ○未做"
"""

import json
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCORES_PATH = os.path.join(BASE_DIR, 'scores.json')

# 录音类任务的判定关键词（这些题的满分门槛是 rec_target，其余是 other_target）
REC_WORDS = ('speaking', 'language in use', 'role-play', 'role play', 'read aloud',
             'pronunciation', 'my voice', 'oral', 'repeat')

# 学习记录里「没做」的状态词。
# 关键：「未完成」这两个字里就含「完成」，所以绝不能只判断 '完成' in state ——
# 那样 148 条「未完成」会全部被判成已完成，界面上所有任务都变成打勾。
NOT_DONE_WORDS = ('未完成', '未开始', '未学习', '未解锁', '已锁定', '锁定',
                  '未作答', '未参加', '未提交')

_SUFFIX_RE = re.compile(r'\s*(必修|选修)\s*$')
_UNIT_RE = re.compile(r'^\s*Unit\s*0*(\d+)', re.IGNORECASE)
_SECTION_RE = re.compile(r'^\s*(\d+)\s*-\s*(\d+)')


def task_name_of(text):
    """剥掉学习记录里任务名尾巴上的「 必修 / 选修」。"""
    return _SUFFIX_RE.sub('', str(text or '')).strip()


def unit_no_of(unit_text='', section=''):
    """从「Unit 2Be yourself, be happy」或节号「2-2」里取单元序号。"""
    m = _UNIT_RE.match(str(unit_text or ''))
    if m:
        return int(m.group(1))
    m = _SECTION_RE.match(str(section or ''))
    return int(m.group(1)) if m else 0


def section_of(section):
    """节号的 (单元, 小节) 二元组，用于排序。"""
    m = _SECTION_RE.match(str(section or ''))
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def is_rec_task(name):
    low = str(name or '').lower()
    return any(word in low for word in REC_WORDS)


def load(path=None):
    """读 scores.json，返回 {'tasks': [...], 'units': [...], 'path': ..., 'mtime': ...}；读不到返回空结构。"""
    path = path or SCORES_PATH
    if not os.path.exists(path):
        return {'tasks': [], 'units': [], 'missing_units': [], 'path': path, 'mtime': 0}
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return {'tasks': [], 'units': [], 'missing_units': [], 'path': path, 'mtime': 0}
    tasks = data.get('tasks') or []
    for item in tasks:
        item['unit_no'] = unit_no_of(item.get('unit'), item.get('section'))
        item['clean_task'] = task_name_of(item.get('task'))
        item['section_no'] = section_of(item.get('section'))
        # 学习记录里的「必修 / 选修」后缀是权威来源，比目录页的图标更可靠
        item['is_required'] = ('必修' in str(item.get('task') or ''))
    units = data.get('units') or []
    # 单元汇总行显示「已完成」，但 tasks 里这个单元一条都没有 → 抓取时没展开，
    # 学习记录不完整。必须让界面知道，否则整单元会被当成"查无此项"。
    covered = {item['unit_no'] for item in tasks if item.get('unit_no')}
    missing_units = []
    for unit in units:
        if not str(unit.get('state') or '').strip():
            continue
        no = unit_no_of(unit.get('unit'))
        if no and no not in covered:
            missing_units.append(no)
    return {
        'tasks': tasks,
        'units': units,
        'missing_units': sorted(missing_units),
        'path': path,
        'mtime': os.path.getmtime(path),
    }


def build_index(data):
    """{(unit_no, 任务名小写): [entry, ...]}，列表内保持学习记录的原始顺序。"""
    index = {}
    for item in data.get('tasks') or []:
        key = (item.get('unit_no') or 0, (item.get('clean_task') or '').lower())
        index.setdefault(key, []).append(item)
    return index


def lookup(index, unit_no, name, nth=0):
    """按「单元 + 任务名 + 同单元内第几次出现」取学习记录条目。"""
    entries = index.get((int(unit_no or 0), str(name or '').strip().lower())) or []
    if not entries:
        return None
    return entries[nth] if nth < len(entries) else entries[0]


def lookup_group(index, unit_no, name):
    """取一个界面任务对应的**全部**学习记录条目。

    目录页上「Passage」「Conversation」常常是一个 tab，学习记录里却拆成
    Passage-1 / Passage-2 两条，所以必须允许一对多：
      1) 精确同名优先；
      2) 退化为「以它开头」（Passage → Passage-1 / Passage-2）；
      3) 再退化为互相包含（News report → News report 1 / 2 用前缀已覆盖，
         Passage speaking 与 Passage 靠包含兜底）。
    """
    unit_no = int(unit_no or 0)
    key = str(name or '').strip().lower()
    if not key:
        return []
    exact = index.get((unit_no, key)) or []
    if exact:
        return list(exact)
    prefix, contain = [], []
    for (u, task), entries in index.items():
        if u != unit_no or not task:
            continue
        if task.startswith(key):
            prefix.extend(entries)
        elif key in task or task in key:
            contain.extend(entries)
    return prefix or contain


def aggregate_status(entries, rec_target=95.0, other_target=100.0):
    """把一个界面任务对应的多条学习记录合并成一个状态。

    - 没有任何记录 → unknown（学习记录里查不到，通常是新解锁或还没刷新）
    - 只要有一条没做 → undone（合并 tab 里还有子项没完成）
    - 全部做完 → 有一条低分就是 done_low，否则 done_ok
    返回 (status, 最低分)；最低分用于「⚠81.8 需重做」这种提示。
    """
    if not entries:
        return 'unknown', None
    statuses, scores = [], []
    for entry in entries:
        status, score = status_of(entry, rec_target, other_target)
        statuses.append(status)
        if score is not None:
            scores.append(score)
    lowest = min(scores) if scores else None
    if 'undone' in statuses or 'unknown' in statuses:
        return 'undone', lowest
    if 'done_low' in statuses:
        return 'done_low', lowest
    return 'done_ok', lowest


def score_of(entry):
    """把学习记录里的 score 字段（可能是 '100' / '94.2' / '-' / ''）转成 float 或 None。"""
    raw = (entry or {}).get('score')
    if raw in (None, '', '-', '--'):
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def entry_done(entry):
    """学习记录这一条到底做没做。

    判定顺序：先排除「未完成 / 未开始 / 已锁定」这类词，再看有没有「完成」。
    顺序反了就会把「未完成」当成「已完成」—— 这是本模块最容易踩的坑。
    """
    state = str((entry or {}).get('state') or '').strip()
    if not state:
        return False
    if any(word in state for word in NOT_DONE_WORDS):
        return False
    return ('完成' in state) or ('complete' in state.lower()) or ('done' in state.lower())


def status_of(entry, rec_target=95.0, other_target=100.0):
    """把一个学习记录条目归类成 done_ok / done_low / undone / unknown。"""
    if not entry:
        return 'unknown', None
    score = score_of(entry)
    if not entry_done(entry):
        return 'undone', score
    if score is None:
        # 纯播放/无评分项：只要完成就算达标
        return 'done_ok', None
    target = rec_target if is_rec_task(entry.get('clean_task')) else other_target
    return ('done_ok' if score >= float(target) else 'done_low'), score


def decorate(display, status, score, expired=False, deadline=''):
    """任务名后面追加状态：已完成打勾并显示分数，低分标警告，未做标空心圈。

    过了截止时间 / 单元被锁定的，一律标「⏰已截止」——做也不计分，别浪费 token。
    """
    if expired:
        tail = f'（{deadline}）' if deadline else ''
        return f"{display}   ⏰已截止{tail}"
    if status == 'done_ok':
        return f"{display}   ✓{('' if score is None else ('%g' % score))}"
    if status == 'done_low':
        return f"{display}   ⚠{('' if score is None else ('%g' % score))} 需重做"
    if status == 'undone':
        return f"{display}   ○未做"
    return display


def should_select(status, include_done=False, is_required=True, expired=False, locked=False):
    """默认只勾「必修 + 没做过 + 没过截止 + 已解锁」。

    规则来自实际使用：
    - 截止时间已过 → 不做，因为提交也不计入成绩
    - 单元未解锁（顺序解锁，Unit 5~8 常常还没开）→ 不做，点了只会空等
    - 选修 → 不勾，用户只关心必修
    - include_done=True（界面上的「低分」按钮）→ 必修里没做的和低分的一起勾上，用于刷分
    """
    if expired or locked:
        return False
    if not is_required:
        return False
    if include_done:
        return status in ('undone', 'done_low')
    return status in ('undone', 'unknown')


def color_of(status):
    if status == 'done_ok':
        return '#37d987'
    if status == 'done_low':
        return '#ffb25f'
    if status == 'undone':
        return '#9fa8b4'
    return '#6b7280'


def summary(data, rec_target=95.0, other_target=100.0):
    """学习记录整体概览，用来在日志里打印一行。"""
    counters = {'done_ok': 0, 'done_low': 0, 'undone': 0}
    for item in data.get('tasks') or []:
        status, _ = status_of(item, rec_target, other_target)
        if status in counters:
            counters[status] += 1
    total = sum(counters.values())
    return (f"学习记录：共 {total} 条，达标 {counters['done_ok']}，"
            f"低分 {counters['done_low']}，未做 {counters['undone']}")


# ---------------------------------------------------------------- GUI 打标注
# 这段逻辑放在这里（而不是 fluent_ui.py）是为了能被 test_progress.py 直接
# 离线回归 —— 界面层引 PyQt 太重，跑不了自动化测试。

_UNIT_IN_DISPLAY_RE = re.compile(r'Unit\s*(\d+)', re.IGNORECASE)


def unit_no_of_tab(tab):
    """任务所属单元号（1 起）。

    新版扫描结果带 _unit_idx（0 起的目录序号）；旧的两级 Tab 没有这个字段，
    必须从 display 里的「Unit2」解析，绝不能默认成 1 —— 否则所有任务都会去
    Unit 1 的学习记录里找答案，整张表全错。
    """
    idx = (tab or {}).get('_unit_idx')
    if idx is None:
        match = _UNIT_IN_DISPLAY_RE.search(str((tab or {}).get('display', '')))
        idx = (int(match.group(1)) - 1) if match else 0
    try:
        return int(idx) + 1
    except (TypeError, ValueError):
        return 1


def name_from_display(display):
    """从 "  [必修] Unit2 - #1 - Practice-1" 里抠出任务名 Practice-1。"""
    text = str(display or '').strip()
    if ' - ' in text:
        text = text.rsplit(' - ', 1)[-1]
    return text.strip()


def tab_task_name(tab):
    """界面上一个任务的真实名字：优先 l1_title（就是任务名），否则从 display 抠。"""
    return str((tab or {}).get('l1_title') or '').strip() or name_from_display(
        (tab or {}).get('display', ''))


def annotate_tabs(tabs, index, rec_target=95.0, other_target=100.0, missing_units=(),
                  deadlines=None):
    """就地给一屏任务打上 _status / _score / _progress_entries，返回同一个列表。

    deadlines 是 `deadlines.load()` 的结果（键为单元号字符串），用来标出
    已截止 / 已锁定的单元 —— 这些任务不该被默认勾选。
    """
    missing = set(missing_units or ())
    for tab in tabs or []:
        unit_no = unit_no_of_tab(tab)
        entries = lookup_group(index, unit_no, tab_task_name(tab))
        status, score = aggregate_status(entries, rec_target, other_target)
        tab['_status'] = status
        tab['_score'] = score
        tab['_progress_entries'] = entries
        tab['_progress_entry'] = entries[0] if entries else None
        # 该单元整体没抓到（学习记录不完整），界面要显式提示，不能默默标 unknown
        tab['_incomplete_unit'] = (not entries) and (unit_no in missing)
        # 截止时间 / 锁定状态（单元级）
        info = (deadlines or {}).get(str(unit_no)) or {}
        tab['_expired'] = bool(info.get('expired'))
        tab['_locked'] = bool(info.get('locked'))
        tab['_deadline'] = str(info.get('deadline') or '')
        # 学习记录里的「必修 / 选修」后缀比目录页图标可靠，用它校正必修标记
        if entries:
            tab['is_compulsory'] = any(item.get('is_required') for item in entries)
        elif info.get('required') is not None and 'is_compulsory' not in tab:
            # 只有扫描没给标记时才用单元级信息兜底。单元级「是否必修」说的是
            # 这个单元，不是里面每一条任务 —— 拿它覆盖会把选修题标成必修。
            tab['is_compulsory'] = bool(info['required'])
    return tabs


def visible_tabs(tabs, include_expired=False):
    """筛掉已截止 / 已锁定的任务，返回 (可见下标列表, 被隐藏的数量)。

    用户要求：过了截止时间的任务不要出现在列表里（做也不计入成绩，留着只是
    干扰）。界面上留了一个「含已截止」复选框，勾上时才 include_expired=True。
    """
    keep = []
    hidden = 0
    for idx, tab in enumerate(tabs or []):
        item = tab or {}
        if not include_expired and (item.get('_expired') or item.get('_locked')):
            hidden += 1
            continue
        keep.append(idx)
    return keep, hidden


def count_by_status(tabs):
    """统计一屏任务里各状态的数量，供界面标题显示。"""
    counters = {'done_ok': 0, 'done_low': 0, 'undone': 0, 'unknown': 0}
    for tab in tabs or []:
        counters[str(tab.get('_status') or 'unknown')] = \
            counters.get(str(tab.get('_status') or 'unknown'), 0) + 1
    return counters