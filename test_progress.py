"""progress.py 的离线自检：不需要浏览器，也不需要真的登录。

分两段：
  A. 构造数据的单元回归 —— 锁死 v3.9.5 修的三个 bug
       · '完成' in '未完成' 为真，导致 148 条"未完成"全被判成"已做"
       · 老 Tab 扫描路径没有 _unit_idx，全部默认成 Unit 1
       · 一个 tab 对应学习记录多条（Passage -> Passage-1/Passage-2）要合并
  B. 真实 scores.json 体检 —— 三态分布、覆盖完整性、默认勾选规则

退出码 0 = 全过。
"""
import json
import os
import sys
import tempfile

import progress

FAILS = []


def check(name, ok, detail=''):
    if not ok:
        FAILS.append(name)
    line = f'  {"PASS" if ok else "FAIL"}  {name}'
    if detail:
        line += f'   ({detail})'
    print(line)
    return ok


# ---------------------------------------------------------------- A. 单元回归
def unit_tests():
    print('\n########## A. 构造数据回归 ##########')

    # 1. 没做的状态一律 undone —— 「未完成」这三个字里含「完成」，最容易踩
    print('\n-- 未做状态识别 --')
    for state in ('未完成', '未开始', '未学习', '未解锁', '已锁定', '锁定', '未作答', '', '-'):
        entry = {'state': state, 'score': ''}
        check(f'state={state!r} 不算做完', progress.entry_done(entry) is False)
    check("state='已完成' 算做完", progress.entry_done({'state': '已完成'}) is True)
    check("state='Completed' 算做完",
          progress.entry_done({'state': 'Completed'}) is True)

    # 2. 三态判定
    print('\n-- 三态判定 --')
    st, sc = progress.status_of({'state': '已完成', 'score': '100'}, 95, 100)
    check('客观题 100 分 -> done_ok', st == 'done_ok' and sc == 100.0, f'{st}/{sc}')
    st, sc = progress.status_of({'state': '已完成', 'score': '81.8'}, 95, 100)
    check('Practice-2 81.8 分 -> done_low', st == 'done_low' and sc == 81.8, f'{st}/{sc}')
    st, sc = progress.status_of({'state': '未完成', 'score': ''}, 95, 100)
    check('未完成 -> undone', st == 'undone', st)
    st, sc = progress.status_of({'state': '已完成', 'score': '-'}, 95, 100)
    check('已完成但无分数 -> done_ok', st == 'done_ok', st)
    check("score_of('-') is None", progress.score_of({'score': '-'}) is None)
    check("score_of('') is None", progress.score_of({'score': ''}) is None)

    # 3. 单元号解析：display 里带 UnitN，绝不能默认成 1
    print('\n-- 单元号解析 --')
    cases = [
        ('  [必修] Unit3 - #4 - Passage speaking', 3),
        ('[选修] Unit2 - #1 - Unit project', 2),
        ('  [必修] Unit1 - #1 - Practice-1', 1),
        ('Unit 8 - passage speaking', 8),
    ]
    for display, want in cases:
        got = progress.unit_no_of_tab({'display': display})
        check(f'{display.strip()[:34]} -> Unit{want}', got == want, f'got={got}')
    check('有 _unit_idx 时优先用它',
          progress.unit_no_of_tab({'_unit_idx': 4, 'display': 'Unit9 - x'}) == 5)

    # 4. 任务名从 display 里剥，不能拿整串去匹配
    print('\n-- 任务名解析 --')
    display = '  [必修] Unit3 - #4 - Passage speaking'
    check('name_from_display 剥出 Passage speaking',
          progress.name_from_display(display) == 'Passage speaking',
          progress.name_from_display(display))
    check('tab_task_name 优先 l1_title',
          progress.tab_task_name({'display': display, 'l1_title': 'Practice'}) == 'Practice')
    check('tab_task_name 无 l1_title 时回退 display',
          progress.tab_task_name({'display': display}) == 'Passage speaking')

    # 5. 一对多聚合：一个 tab = Passage-1 + Passage-2
    print('\n-- 一对多聚合 --')
    entries = [
        {'state': '已完成', 'score': '100'},
        {'state': '已完成', 'score': '88'},
    ]
    st, sc = progress.aggregate_status(entries, 95, 100)
    check('两条都做完但有低分 -> done_low', st == 'done_low', st)
    check('聚合分数取最低', sc == 88.0, str(sc))
    entries = [
        {'state': '已完成', 'score': '100'},
        {'state': '未完成', 'score': ''},
    ]
    st, sc = progress.aggregate_status(entries, 95, 100)
    check('有一条没做 -> undone', st == 'undone', st)
    check('空 entries -> unknown', progress.aggregate_status([], 95, 100)[0] == 'unknown')

    # 6. lookup_group 前缀匹配（精确优先，无精确才展开前缀）
    print('\n-- lookup_group --')
    index = {
        (3, 'passage'): [{'state': '已完成', 'score': '90', 'clean_task': 'Passage'}],
        (3, 'passage-1'): [{'state': '已完成', 'score': '100', 'clean_task': 'Passage-1'}],
        (3, 'passage-2'): [{'state': '已完成', 'score': '95', 'clean_task': 'Passage-2'}],
        (3, 'news report 1'): [{'state': '已完成', 'score': '75', 'clean_task': 'News report 1'}],
        (3, 'news report 2'): [{'state': '已完成', 'score': '100', 'clean_task': 'News report 2'}],
    }
    group = progress.lookup_group(index, 3, 'Passage')
    check('Passage 有精确匹配就只返回精确的 1 条', len(group) == 1, f'got={len(group)}')
    group = progress.lookup_group(index, 3, 'News report')
    check('News report 无精确匹配 -> 前缀展开 2 条', len(group) == 2, f'got={len(group)}')
    group = progress.lookup_group(index, 3, 'Passage-1')
    check('Passage-1 精确命中', len(group) == 1, f'got={len(group)}')
    check('查不到的返回空', progress.lookup_group(index, 9, 'Nope') == [])

    # 7. merge_units 缺失 -> _incomplete_unit
    print('\n-- 学习记录不完整 --')
    tabs = [
        {'display': '  [必修] Unit1 - #1 - Practice-1', 'l1_title': 'Practice-1'},
        {'display': '  [必修] Unit2 - #1 - Practice-1', 'l1_title': 'Practice-1'},
    ]
    progress.annotate_tabs(tabs, index, 95, 100, missing_units=[1])
    check('缺记录的单元标 _incomplete_unit', tabs[0].get('_incomplete_unit') is True)
    check('有记录的单元不标', tabs[1].get('_incomplete_unit') is False)
    check('缺记录时状态是 unknown', tabs[0].get('_status') == 'unknown', tabs[0].get('_status'))

    # 8. 默认勾选规则：必修 + 未做 + 未截止
    print('\n-- 默认勾选（必修/选修/截止）--')
    for status in ('done_ok', 'done_low'):
        check(f'{status} 默认不勾', progress.should_select(status) is False)
    for status in ('undone', 'unknown'):
        check(f'{status} 默认勾上', progress.should_select(status) is True)
    check('选修一律不勾（even undone）',
          progress.should_select('undone', is_required=False) is False)
    check('已截止一律不勾（even undone）',
          progress.should_select('undone', expired=True) is False)
    check('已截止的必修低分也不勾',
          progress.should_select('done_low', include_done=True, expired=True) is False)
    check('低分模式勾必修未做',
          progress.should_select('undone', include_done=True) is True)
    check('低分模式勾必修低分',
          progress.should_select('done_low', include_done=True) is True)
    check('低分模式不勾选修低分',
          progress.should_select('done_low', include_done=True, is_required=False) is False)

    # 8b. annotate_tabs 带 deadlines：过期单元要打标且不勾
    print('\n-- deadlines 标注 --')
    tabs2 = [
        {'display': '  [必修] Unit1 - #1 - Practice-1', 'l1_title': 'Practice-1'},
        {'display': '  [必修] Unit3 - #1 - Practice-1', 'l1_title': 'Practice-1'},
    ]
    index2 = {
        (1, 'practice-1'): [{'state': '未完成', 'score': '', 'clean_task': 'Practice-1'}],
        (3, 'practice-1'): [{'state': '未完成', 'score': '', 'clean_task': 'Practice-1'}],
    }
    dead = {'1': {'deadline': '2026-10-15', 'expired': True, 'locked': False, 'required': True},
            '3': {'deadline': '2026-11-12', 'expired': False, 'locked': False, 'required': True}}
    progress.annotate_tabs(tabs2, index2, 95, 100, deadlines=dead)
    check('Unit1 标 _expired', tabs2[0].get('_expired') is True)
    check('Unit1 记下截止日', tabs2[0].get('_deadline') == '2026-10-15', tabs2[0].get('_deadline'))
    check('Unit3 不标过期', tabs2[1].get('_expired') is False)
    check('过期的未做任务不勾',
          progress.should_select(tabs2[0]['_status'], expired=tabs2[0]['_expired']) is False)
    check('未过期的未做任务要勾',
          progress.should_select(tabs2[1]['_status'], is_required=True,
                                 expired=tabs2[1]['_expired']) is True)
    check('decorate 标出已截止', '已截止' in progress.decorate('x', 'undone', None, True, '2026-10-15'))
    check('decorate 保留截止日',
          '2026-10-15' in progress.decorate('x', 'undone', None, True, '2026-10-15'))

    # 8c. 已截止任务要从列表里屏蔽掉（用户要求：不出现在任务列表）
    print('\n-- 屏蔽已截止 --')
    keep, hidden = progress.visible_tabs(tabs2)
    check('默认屏蔽已截止任务', keep == [1] and hidden == 1, f'keep={keep} hidden={hidden}')
    check('屏蔽后列表里没有过期的',
          all(not tabs2[i].get('_expired') for i in keep))
    keep2, hidden2 = progress.visible_tabs(tabs2, include_expired=True)
    check('勾「含已截止」后全部可见', keep2 == [0, 1] and hidden2 == 0,
          f'keep={keep2} hidden={hidden2}')
    keep3, hidden3 = progress.visible_tabs([])
    check('空列表不炸', keep3 == [] and hidden3 == 0)
    check('全部过期时列表为空',
          progress.visible_tabs([{'display': 'a', '_expired': True}])[0] == [])

    # 9. missing_units 的算法（用临时文件喂 load）
    print('\n-- missing_units 计算 --')
    fake = {
        'tasks': [
            {'unit': 'Unit 2xx', 'section': '2-1 iPrepare', 'task': 'iPrepare 必修',
             'state': '未完成', 'spent': '', 'score': ''},
        ],
        'units': [
            {'unit': 'Unit 1xx', 'state': '已完成', 'spent': '01:40:05', 'score': '97.9'},
            {'unit': 'Unit 2xx', 'state': '已完成', 'spent': '01:00:00', 'score': '84.1'},
            {'unit': 'Unit 3xx', 'state': '', 'spent': '', 'score': '-'},
        ],
    }
    fd, path = tempfile.mkstemp(suffix='.json')
    os.close(fd)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(fake, f, ensure_ascii=False)
    data = progress.load(path)
    os.unlink(path)
    check('Unit1 有汇总无任务 -> missing_units 含 1',
          data['missing_units'] == [1], str(data['missing_units']))
    check('Unit2 有任务 -> 不在 missing_units', 2 not in data['missing_units'])
    check('Unit3 没状态 -> 不参与判定', 3 not in data['missing_units'])

    # 10. is_rec_task / decorate
    print('\n-- 录音类判定与装饰 --')
    check('Passage speaking 是录音类', progress.is_rec_task('Passage speaking') is True)
    check('Language in use 是录音类', progress.is_rec_task('Language in use') is True)
    check('News report 1 不是录音类', progress.is_rec_task('News report 1') is False)
    tail = progress.decorate('Unit2 - #1 - Practice-1', 'done_low', 81.8)
    check('decorate 带分数字样', '81.8' in tail, tail)


# ------------------------------------------------------------ B. 真实数据体检
def real_data():
    print('\n########## B. 真实 scores.json 体检 ##########')
    data = progress.load()
    if not data['tasks']:
        print('  [跳过] 没有 scores.json，只跑了构造数据回归')
        return
    rec, other = 95.0, 100.0
    print(progress.summary(data, rec, other))

    index = progress.build_index(data)
    check('索引非空', len(index) > 0, f'{len(index)} 个键')

    buckets = {'done_ok': [], 'done_low': [], 'undone': [], 'unknown': []}
    for item in data['tasks']:
        status, score = progress.status_of(item, rec, other)
        buckets[status].append(item)

    print(f"  达标 {len(buckets['done_ok'])} / 低分 {len(buckets['done_low'])} "
          f"/ 未做 {len(buckets['undone'])} / 未知 {len(buckets['unknown'])}")

    # 关键断言：state 里含「未完成」的，一条都不许落进 done_*
    wrong = [it for it in data['tasks']
             if '未完成' in str(it.get('state', '')) and progress.entry_done(it)]
    check('「未完成」没有一条被判成已完成', not wrong,
          f'{len(wrong)} 条误判' if wrong else '')

    # 已完成的条数应该和 units 汇总对得上量级
    done = [it for it in data['tasks'] if progress.entry_done(it)]
    check('至少有 1 条已完成', len(done) >= 1, f'{len(done)} 条')

    # 低分项必须低于目标
    for item in buckets['done_low'][:8]:
        status, score = progress.status_of(item, rec, other)
        target = rec if progress.is_rec_task(item.get('clean_task')) else other
        label = f"{item.get('section')} / {item.get('clean_task')} = {score}（目标 {target:g}）"
        check(f'低分项 {label}', score is not None and score < target)

    missing = data.get('missing_units') or []
    if missing:
        print(f'  [警告] missing_units = {missing} —— 这些单元的学习记录没抓全，'
              f'先跑 4-复核刷分 重新抓取')
    else:
        print('  覆盖完整：每个有进度的单元都抓到了任务')


def main():
    unit_tests()
    real_data()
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
