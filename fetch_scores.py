"""抓取 U 校园「学习记录」表格，列出各单元各题分数，标出低于 90 分的条目。

用法：
    python fetch_scores.py            # 打印分数表 + 低于阈值的清单
    python fetch_scores.py --json out.json
"""
import json
import os
import re
import shutil
import sys
import time

import cdp

THRESHOLD = 90.0
RECORD_URL = 'https://ucloud.unipus.cn/app/cmgt/resource-detail/20001351619'

JS_TABLE = """
var rows = document.querySelectorAll('tr.ant-table-row');
return JSON.stringify(Array.from(rows).map(function (r) {
    return Array.from(r.querySelectorAll('td')).map(function (td) {
        return (td.innerText || '').replace(/\\s+/g, ' ').trim();
    });
}));
"""

JS_OPEN_RECORD = """
var t = Array.from(document.querySelectorAll('.ant-tabs-tab-btn'))
    .filter(function (n) { return n.innerText.trim() === '学习记录'; });
if (!t.length) return 'none';
t[t.length - 1].click();
return 'ok';
"""


JS_HAS_RECORD = """
var t = Array.from(document.querySelectorAll('.ant-tabs-tab-btn'))
    .filter(function (n) { return n.innerText.trim() === '学习记录'; });
return t.length ? 'yes' : 'no';
"""


JS_ROW_COUNT = "return document.querySelectorAll('tr.ant-table-row').length;"

# 表头行之外的单元汇总行：文本以「Unit N」开头
JS_UNIT_NAMES = """
var rows = Array.from(document.querySelectorAll('tr.ant-table-row'));
var out = [];
rows.forEach(function (r) {
    var t = (r.innerText || '').replace(/\\s+/g, ' ').trim();
    if (/^Unit\\s+\\d/.test(t)) out.push(t.slice(0, 40));
});
return JSON.stringify(out);
"""

# 点开指定单元那一行里的展开图标（按单元名定位，不依赖全局下标 ——
# 展开后 DOM 里 iconLayout 的数量会从 16 变成 24，全局下标会错位）
JS_EXPAND_UNIT = """
var want = __WANT__;
var rows = Array.from(document.querySelectorAll('tr.ant-table-row'));
for (var i = 0; i < rows.length; i++) {
    var t = (rows[i].innerText || '').replace(/\\s+/g, ' ').trim();
    if (t.slice(0, 40) === want) {
        var b = rows[i].querySelector('[class*=iconLayout]');
        if (!b) return -2;
        b.click();
        return 1;
    }
}
return -1;
"""


def expand_all_safely(drv):
    """幂等展开每个单元：点一下就核对表格行数，折回去了立刻点回来。

    以前这里是「一次性点掉所有 iconLayout」，但它是 toggle ——
    表格默认已经把 Unit 1 展开着，盲点一下就把 Unit 1 折起来了，
    结果 Unit 1 的 30 条任务一条都抓不到（已完成的必修全变成查无此项）。
    """
    names = json.loads(drv.execute_script(JS_UNIT_NAMES) or '[]')
    if not names:
        print('  没找到单元行，跳过展开')
        return drv.execute_script(JS_ROW_COUNT)
    # 2026-11-06：单轮扫一遍不够。表格是懒渲染的，第一轮只能看到前几个单元行，
    # 后面的单元根本没进 DOM，点不到 → 只抓到 58 条。改成多轮：每轮重读单元列表，
    # 直到行数不再增长为止。
    total = drv.execute_script(JS_ROW_COUNT)
    for round_no in (1, 2, 3):
        names = json.loads(drv.execute_script(JS_UNIT_NAMES) or '[]')
        for idx, name in enumerate(names, 1):
            before = drv.execute_script(JS_ROW_COUNT)
            code = drv.execute_script(JS_EXPAND_UNIT.replace('__WANT__', json.dumps(name, ensure_ascii=False)))
            time.sleep(1.2)
            after = drv.execute_script(JS_ROW_COUNT)
            if code != 1:
                continue
            if after < before:
                # 这一下是「折叠」，点回来
                drv.execute_script(JS_EXPAND_UNIT.replace('__WANT__', json.dumps(name, ensure_ascii=False)))
                time.sleep(1.2)
                print(f'  第{round_no}轮 单元 {idx} {name[:20]}: 原本已展开，保持展开')
            elif after > before:
                print(f'  第{round_no}轮 单元 {idx} {name[:20]}: 已展开（{before} → {after} 行）')
        time.sleep(1.5)
        now = drv.execute_script(JS_ROW_COUNT)
        if now <= total:
            break
        total = now
    return total


def check_coverage(items, units):
    """找出「单元汇总显示已完成，但一条任务都没抓到」的单元。

    这种情况只可能是展开没成功，必须显式告警 —— 否则界面会把整个单元当成
    "学习记录里没有"，已完成的必修被误判成没做。
    """
    seen = {}
    for it in items:
        seen[it['unit']] = seen.get(it['unit'], 0) + 1
    missing = []
    for unit in units:
        if not str(unit.get('state') or '').strip():
            continue
        if not seen.get(unit['unit']):
            missing.append(unit['unit'])
    return missing


class CdpDriver:
    """把 cdp.py 的调试协议包成 selenium 那套最小接口。

    换掉 selenium 的原因：`debuggerAddress` attach 在 Edge 多标签/刚重启时
    会抛 `NoSuchWindowException: target window already closed`，
    而直接走 CDP 连接每次都是活的。
    """

    def __init__(self):
        self._ws = cdp.connect()

    @property
    def current_url(self):
        return self.execute_script('return location.href')

    def get(self, url):
        cdp.cmd_nav(url)

    def execute_script(self, script):
        return cdp.eval_js(self._ws, script)


def attach():
    return CdpDriver()


def rows_of(drv):
    raw = drv.execute_script(JS_TABLE)
    if not raw:
        return []
    return json.loads(raw)


def parse(rows):
    """antd 表格里：单元行只有名称；节标题行只有名称（形如 1-2 xxx）；任务行有状态/时长/分数/操作，
    另外每个单元末尾还有一行「Unit Nxxx」单元汇总（有状态和分数）。"""
    out = []
    units = []
    unit, section = '', ''
    for cells in rows:
        if len(cells) < 5:
            continue
        name, state, spent, score, _op = cells[:5]
        if not name:
            continue
        # 任务名也可能叫 "Unit project"，所以单元判据必须是 "Unit <数字>"。
        # 每个单元开头是「Unit Nxxx」汇总行（带状态和分数），它同时也是新单元的起点。
        if re.match(r'^Unit\s+\d', name):
            unit, section = name, ''
            if state:
                units.append({'unit': name, 'state': state,
                              'spent': spent, 'score': score})
            continue
        if not state:
            if re.match(r'^\d+-\d+\s', name):
                section = name
            continue
        out.append({
            'unit': unit,
            'section': section,
            'task': name,
            'state': state,
            'spent': spent,
            'score': score,
        })
    out.sort(key=lambda x: (x['unit'], x['section'], x['task']))
    return out, units


def _val(score):
    try:
        return float(score)
    except (TypeError, ValueError):
        return None


def main():
    # 先确认浏览器不是「假死」状态：进程活着、页面能显示，但所有请求永远
    # pending，这时学习记录面板会一直转圈，抓出来必然是 0 条。重启 Edge 能救。
    if '--no-health' not in sys.argv:
        try:
            import net_health
            if not net_health.probe(quiet=False):
                print('  浏览器连接假死，重启 Edge 后再抓...')
                net_health.restart(quiet=False)
        except Exception as exc:
            print(f'  连接健康检查跳过: {str(exc)[:70]}')
    drv = attach()
    if 'resource-detail' not in drv.current_url:
        try:
            drv.get(RECORD_URL)
        except Exception as exc:
            print(f'  打开学习记录页失败: {type(exc).__name__}: {str(exc)[:90]}')
            print('  建议先重启 Edge（cdp.py stop && cdp.py start）再重试')
            return 2
        time.sleep(6)
    # 页面刚导航完时 tab 栏还没渲染，JS_OPEN_RECORD 会返回 miss，
    # 以前直接 return 1 就白跑。这里先等 tab 出现再点，点完等表格；
    # 表格仍为空就再点一次 tab（antd 的 tab 首帧点击常被丢弃）。
    if '--no-tab' not in sys.argv:
        clicked = False
        for attempt in range(3):
            for _ in range(20):          # 最多 20 秒等 tab 渲染
                if drv.execute_script(JS_HAS_RECORD) == 'yes':
                    break
                time.sleep(1.0)
            res = drv.execute_script(JS_OPEN_RECORD)
            clicked = (res == 'ok')
            if not clicked:
                print(f'  第{attempt + 1}次：没找到「学习记录」tab（{res}）')
                time.sleep(3)
                continue
            for _ in range(24):          # 最多 36 秒等表格
                time.sleep(1.5)
                if drv.execute_script(JS_ROW_COUNT) > 0:
                    break
            if drv.execute_script(JS_ROW_COUNT) > 0:
                break
            print(f'  第{attempt + 1}次：点了「学习记录」但表格还没出来，重点一次')
            time.sleep(2)
        if not clicked:
            print('没找到「学习记录」tab，请先手动打开课程页并登录')
            return 1
    # 表格渲染要几十秒（实测 4 秒时 rows 常为 0）。这段必须在 if 外面：
    # --no-tab 只是跳过「点 tab」，同样得等表格出来，否则抓到 0 条，
    # 上层会把「没抓到」误读成「全部达标」。
    for _ in range(24):
        time.sleep(1.5)
        if drv.execute_script(JS_ROW_COUNT) > 0:
            break
    else:
        print('等 36 秒仍没等到学习记录表格，请确认页面停在「学习记录」tab 且已登录')
        return 1
    # 表格默认只展开 Unit 1，其余单元要逐个点开。
    # 注意 iconLayout 是 toggle：已经展开过就不要再点，否则会折回去（Unit 1 就是这么丢的）。
    if '--no-expand' not in sys.argv:
        rows = expand_all_safely(drv)
        print(f'展开后表格 {rows} 行')

    items, units = parse(rows_of(drv))

    missing = check_coverage(items, units)
    if missing:
        print('\n[警告] 这些单元的学习记录显示已完成，但一条任务都没抓到：')
        for name in missing:
            print(f'  - {name}')
        print('  说明该单元没展开成功。重跑本脚本，或手动展开后再用 --no-expand。')
        print('  不修的话，界面上这个单元的已完成必修会被当成"没做"重复跑。')

    # 抓到的条数太少时绝不能落盘：学习记录面板偶尔会一直「加载中」，
    # 这时 parse 出来是 0 条，直接写 json 会把上一次的好数据覆盖成空，
    # 界面随后把所有任务判成「没做过」，全量重刷。宁可报错让人重跑。
    MIN_OK = 50
    if len(items) < MIN_OK and '--force' not in sys.argv:
        print(f'\n[中止] 只解析出 {len(items)} 条任务（正常 >= {MIN_OK}），'
              f'本次不写 scores.json')
        print('  原因通常是「学习记录」面板卡在「加载中」没渲染出表格。')
        print('  处理：等一会儿重跑；或在 Edge 里手动点开「学习记录」确认能看到表格；')
        print('        确认数据没问题仍要强制写入，加 --force。')
        if '--json' in sys.argv:
            path = sys.argv[sys.argv.index('--json') + 1]
            if os.path.exists(path):
                print(f'  已保留原 {path}（{os.path.getsize(path)} 字节）不动')
        return 1

    if '--json' in sys.argv:
        path = sys.argv[sys.argv.index('--json') + 1]
        if os.path.exists(path):
            try:
                shutil.copyfile(path, path + '.bak')
            except Exception:
                pass
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({'tasks': items, 'units': units}, f, ensure_ascii=False, indent=2)
        print(f'已写入 {path}（{len(items)} 条，旧文件备份为 {os.path.basename(path)}.bak）')

    low, scored, unscored = [], [], []
    for it in items:
        val = _val(it['score'])
        if val is None:
            unscored.append(it)
            continue
        it['value'] = val
        scored.append(it)
        if val < THRESHOLD:
            low.append(it)

    cur_unit = None
    for it in scored:
        if it['unit'] != cur_unit:
            cur_unit = it['unit']
            print(f'\n===== {cur_unit or "(未归属)"} =====')
        flag = '  <-- 低于 90' if it['value'] < THRESHOLD else ''
        label = f"{it['section']} / {it['task']}"[:60]
        print(f'{label:<60} {it["state"]:<5} {it["spent"]:<9} {it["score"]:>5}{flag}')

    print(f'\n有分数的任务 {len(scored)} 条，无分数（纯播放/无评分项）{len(unscored)} 条')
    print(f'\n########## 单元小计 ##########')
    for u in units:
        val = _val(u['score'])
        flag = '  <-- 低于 90' if val is not None and val < THRESHOLD else ''
        print(f"{u['unit'][:56]:<56} {u['score']:>6}{flag}")
    print(f'\n########## 低于 {THRESHOLD:g} 分的任务：{len(low)} 条 ##########')
    for it in low:
        print(f"  - {it['section']} | {it['task'].replace(' 必修', '')} | {it['score']}")
    if not low:
        print('  （无）')
    return 0


if __name__ == '__main__':
    sys.exit(main())