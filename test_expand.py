"""fetch_scores.expand_all_safely 的离线验证。

模拟一个「Unit 1 默认已展开、其余折叠」的学习记录表格，检查：
  · 已展开的单元不会被点成折叠（这是 Unit 1 那 30 条任务丢失的真实原因）
  · 折叠的单元会被逐个点开
  · 按单元名定位（不按全局下标 —— 展开后 iconLayout 会从 16 个变成 24 个）
  · check_coverage 能报出「有汇总无任务」的单元

不联网、不开浏览器。退出码 0 = 全过。
"""
import json
import re
import sys

import fetch_scores

FAILS = []

PER_UNIT = 10  # 每个单元展开后多出 10 行


def check(name, ok, detail=''):
    if not ok:
        FAILS.append(name)
    line = f'  {"PASS" if ok else "FAIL"}  {name}'
    if detail:
        line += f'   ({detail})'
    print(line)


class FakeTable:
    """iconLayout 是 toggle：点一下切换展开状态。"""

    NAMES = ['Unit 1College life', 'Unit 2Be yourself', 'Unit 3A journey']

    def __init__(self, expanded=(0,)):
        self.expanded = set(expanded)
        self.toggles = []

    @property
    def rows(self):
        return 1 + PER_UNIT * len(self.expanded)

    def execute_script(self, js):
        text = js or ''
        if 'return document.querySelectorAll' in text:
            return self.rows
        if 'out.push(t.slice(0, 40))' in text:
            return json.dumps(self.NAMES, ensure_ascii=False)
        if 'iconLayout' in text and '.click()' in text:
            m = re.search(r'var want = (".*?");', text)
            if not m:
                raise AssertionError(f'没解析出 want: {text[:80]!r}')
            want = json.loads(m.group(1))
            if want not in self.NAMES:
                return -1
            idx = self.NAMES.index(want)
            self.toggles.append(idx)
            if idx in self.expanded:
                self.expanded.discard(idx)
            else:
                self.expanded.add(idx)
            return 1
        raise AssertionError(f'未知脚本: {text[:60]!r}')


def main():
    print('########## expand_all_safely 回归 ##########')

    print('\n-- 场景 1：Unit1 默认已展开，Unit2/3 折叠 --')
    t = FakeTable(expanded=(0,))
    rows = fetch_scores.expand_all_safely(t)
    check('三个单元全部展开', t.expanded == {0, 1, 2}, str(sorted(t.expanded)))
    check('最终行数 = 1 + 3*10', rows == 1 + 3 * PER_UNIT, f'rows={rows}')
    check('Unit1 被点折后都点回来了（偶数次点击 = 折一次恢复一次）',
          t.toggles.count(0) % 2 == 0, f'toggles={t.toggles}')

    print('\n-- 场景 2：全部已展开（不能把任何一个点折） --')
    t = FakeTable(expanded=(0, 1, 2))
    rows = fetch_scores.expand_all_safely(t)
    check('展开状态保持不折', t.expanded == {0, 1, 2}, str(sorted(t.expanded)))
    check('行数不变', rows == 1 + 3 * PER_UNIT, f'rows={rows}')

    print('\n-- 场景 3：全部折叠 --')
    t = FakeTable(expanded=())
    rows = fetch_scores.expand_all_safely(t)
    check('三个单元都被点开', t.expanded == {0, 1, 2}, str(sorted(t.expanded)))
    check('行数 = 1 + 3*10', rows == 1 + 3 * PER_UNIT, f'rows={rows}')

    print('\n-- check_coverage --')
    items = [{'unit': 'Unit 2xx'}]
    units = [
        {'unit': 'Unit 1xx', 'state': '已完成', 'score': '97.9'},
        {'unit': 'Unit 2xx', 'state': '已完成', 'score': '84.1'},
        {'unit': 'Unit 3xx', 'state': '', 'score': '-'},
    ]
    missing = fetch_scores.check_coverage(items, units)
    check('Unit1 有汇总无任务 -> 报缺失', missing == ['Unit 1xx'], str(missing))
    check('Unit2 有任务 -> 不报', 'Unit 2xx' not in missing)
    check('Unit3 无状态 -> 不参与', 'Unit 3xx' not in missing)
    check('全部抓到时不报',
          fetch_scores.check_coverage(items + [{'unit': 'Unit 1xx'}], units) == [])

    print('\n' + '=' * 60)
    if FAILS:
        print(f'共 {len(FAILS)} 项失败：')
        for name in FAILS:
            print(f'  - {name}')
        return 1
    print('全部通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())
