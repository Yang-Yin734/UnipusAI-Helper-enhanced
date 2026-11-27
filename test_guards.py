"""「卡在某一节」相关闸门的离线回归。

覆盖三件事：
  1. ensure_scores.expired_units() 要把「已截止」和「未解锁」都算进去
     （只算已截止时，Unit 5~8 这种没解锁的单元会被反复尝试，表现就是卡住）
  2. deadlines 缓存缺失时不能抛异常，也不能假装「全都已截止」
  3. AISolver._unit_blocked_reason() 对 已截止 / 未解锁 / 正常 单元的判断
  4. progress.should_select() 对 None 状态的处理（界面会兜底成 unknown）

不联网、不开浏览器。退出码 0 = 全过。
"""
import json
import os
import sys
import tempfile

import deadlines
import ensure_scores
import progress

HERE = os.path.dirname(os.path.abspath(__file__))

FAILS = []


def check(name, ok, detail=''):
    if not ok:
        FAILS.append(name)
    line = f'  {"PASS" if ok else "FAIL"}  {name}'
    if detail:
        line += f'   ({detail})'
    print(line)


def with_cache(payload):
    """把 deadlines.CACHE 指到一个临时文件，返回 restore 回调。"""
    old = deadlines.CACHE
    tmp = tempfile.mkdtemp(prefix='dl_')
    path = os.path.join(tmp, 'deadlines.json')
    if payload is not None:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False)
    deadlines.CACHE = path
    return old


CACHE_OK = {
    '1': {'deadline': '2020-10-15', 'expired': True, 'required': True},
    '2': {'deadline': '2020-10-29', 'expired': True, 'required': True},
    # 用远期日期，避免「测试跑着跑着就过了截止日」把断言打红
    '3': {'deadline': '2099-12-31', 'expired': False, 'required': True},
    '4': {'deadline': '2099-12-31', 'expired': False, 'required': True},
    '5': {'deadline': '', 'expired': True, 'locked': True},
    '6': {'deadline': '', 'expired': True, 'locked': True},
    # 缓存里写着没过期、但日期早就过了 —— 必须按日期实时判成已截止
    '7': {'deadline': '2020-01-01', 'expired': False, 'required': True},
}


def main():
    print('########## 卡死闸门回归 ##########')

    print('\n-- 1. expired_units() 覆盖 已截止 + 未解锁 --')
    old = with_cache(CACHE_OK)
    try:
        got = ensure_scores.expired_units()
        check('Unit1/2（已截止）在跳过集合里', {1, 2} <= got, str(sorted(got)))
        check('Unit5/6（未解锁 locked）也在跳过集合里', {5, 6} <= got, str(sorted(got)))
        check('Unit3/4（还能做）不被跳过', not ({3, 4} & got), str(sorted(got)))
        check('缓存写过期失效：日期已过即判已截止', 7 in got, str(sorted(got)))
        check('is_expired 覆盖缓存 true/false 两种偏差',
              deadlines.is_expired({'deadline': '2020-01-01', 'expired': False}) is True
              and deadlines.is_expired({'deadline': '2099-01-01', 'expired': False}) is False
              and deadlines.is_expired({'expired': True}) is True)
    finally:
        deadlines.CACHE = old

    print('\n-- 2. 缓存缺失时安全降级 --')
    old = with_cache(None)
    real_locked = ensure_scores.locked_units_from_scores
    ensure_scores.locked_units_from_scores = lambda *a, **k: set()
    try:
        got = ensure_scores.expired_units()
        check('没有缓存时返回空集而不是崩', got == set(), str(got))
    finally:
        ensure_scores.locked_units_from_scores = real_locked
        deadlines.CACHE = old

    print('\n-- 2b. 从学习记录推断未解锁单元 --')
    tmp_dir = tempfile.mkdtemp(prefix='sc_')
    fake_scores = os.path.join(tmp_dir, 'scores.json')
    with open(fake_scores, 'w', encoding='utf-8') as f:
        json.dump({'units': [
            {'unit': 'Unit 1xx', 'state': '已完成', 'spent': '01:00:00', 'score': '97.9'},
            {'unit': 'Unit 2xx', 'state': '95.4%', 'spent': '01:58:23', 'score': '92.8'},
            {'unit': 'Unit 3xx', 'state': '-', 'spent': '-', 'score': '-'},
            {'unit': 'Unit 4xx', 'state': '-', 'spent': '-', 'score': '-'},
        ], 'tasks': []}, f, ensure_ascii=False)
    locked = ensure_scores.locked_units_from_scores(fake_scores)
    check('最后一个有进度的单元之后都算未解锁', locked == {3, 4}, str(sorted(locked)))
    check('没有学习记录时不推断', ensure_scores.locked_units_from_scores(
        os.path.join(tmp_dir, 'missing.json')) == set())

    print('\n-- 3. _unit_blocked_reason() --')
    try:
        import UnipusAI_Helper as U
        solver_cls = U.AISolver
        old = with_cache(CACHE_OK)
        try:
            dummy = object.__new__(solver_cls)
            r1 = solver_cls._unit_blocked_reason(dummy, 1)   # _unit_idx=1 -> Unit2
            r2 = solver_cls._unit_blocked_reason(dummy, 4)   # -> Unit5 locked
            r3 = solver_cls._unit_blocked_reason(dummy, 2)   # -> Unit3 可做
            r4 = solver_cls._unit_blocked_reason(dummy, None)
            check('Unit2 判已截止', '已截止' in r1 and '2020-10-29' in r1, r1)
            check('Unit5 判未解锁', '未解锁' in r2, r2)
            check('Unit3 不拦', r3 == '', r3 or '(空)')
            check('unit_idx 为空时不拦', r4 == '', r4 or '(空)')
            check('超时常量为正数', int(getattr(U, 'TASK_TIMEOUT', 0)) > 0,
                  str(getattr(U, 'TASK_TIMEOUT', None)))
        finally:
            deadlines.CACHE = old
    except Exception as exc:
        check(f'导入主程序失败: {type(exc).__name__}: {str(exc)[:80]}', False)

    print('\n-- 4. should_select() 的状态兜底 --')
    check('unknown + 必修 → 勾', progress.should_select('unknown', is_required=True))
    check('None + 必修 → 不勾（界面需兜底成 unknown）',
          progress.should_select(None, is_required=True) is False)
    check('已截止 → 不勾', progress.should_select('undone', expired=True) is False)
    check('选修 → 不勾', progress.should_select('undone', is_required=False) is False)
    check('低分模式勾 done_low',
          progress.should_select('done_low', include_done=True, is_required=True))

    print('\n-- 5. 未解锁单元：不勾 + 不进列表 --')
    check('未解锁 → 不勾', progress.should_select('undone', locked=True) is False)
    check('低分模式遇未解锁也不勾',
          progress.should_select('done_low', include_done=True, locked=True) is False)
    tabs = [
        {'is_compulsory': True, '_expired': True, '_locked': False, '_status': 'undone'},
        {'is_compulsory': True, '_expired': False, '_locked': False, '_status': 'undone'},
        {'is_compulsory': True, '_expired': False, '_locked': True, '_status': 'undone'},
    ]
    keep, hidden = progress.visible_tabs(tabs, include_expired=False)
    check('已截止与未解锁都被屏蔽', keep == [1] and hidden == 2,
          f'keep={keep} hidden={hidden}')
    keep_all, hidden_all = progress.visible_tabs(tabs, include_expired=True)
    check('勾「含已截止」后全部可见', keep_all == [0, 1, 2] and hidden_all == 0)

    print('\n-- 6. 单元级「必修」不能覆盖任务级「选修」--')
    tab = {'display': '  [选修] Unit3 - #2 - Unit project', '_unit_idx': 2,
           'l1_title': 'Unit project', 'is_compulsory': False}
    progress.annotate_tabs([tab], {}, 95.0, 100.0, [],
                           {'3': {'required': True, 'deadline': '2026-11-12'}})
    check('扫描已判选修时保持选修', tab['is_compulsory'] is False,
          f"is_compulsory={tab['is_compulsory']}")
    tab2 = {'display': '  [必修] Unit3 - #1 - Language in use', '_unit_idx': 2,
            'l1_title': 'Language in use'}
    progress.annotate_tabs([tab2], {}, 95.0, 100.0, [],
                           {'3': {'required': True, 'deadline': '2026-11-12'}})
    check('扫描没给标记时才用单元级兜底', tab2['is_compulsory'] is True)

    print('\n-- 7. 稳定性：非交互不阻塞 / 会话自愈 / 超时分支齐备 --')
    import EnvironmentChecker
    # stdin 被重定向（bat 里 < nul / 计划任务）时必须立刻返回默认值而不是挂住
    old_stdin = sys.stdin
    try:
        sys.stdin = open(os.devnull, 'r')
        got = EnvironmentChecker.safe_input('请输入选项: ', 'Q')
        check('非交互式 safe_input 返回默认值', got == 'Q', f'got={got!r}')
    finally:
        try:
            sys.stdin.close()
        except Exception:
            pass
        sys.stdin = old_stdin

    src = open(os.path.join(HERE, 'UnipusAI_Helper.py'), encoding='utf-8').read()
    check('AISolver 有会话存活探测', 'def _session_alive' in src)
    check('AISolver 有会话自愈', 'def _recover_session' in src)
    check('UCampusBot 提供重建驱动入口', 'def _recreate_driver' in src)
    check('批量循环处理 dead 状态', "status == 'dead'" in src)
    check('_run_with_timeout 返回 dead', "return 'ok' if self._session_alive() else 'dead'" in src)
    check('口语模块有安全暂停函数', 'def _safe_input' in src)
    check('复核子进程实时转发输出', 'for line in proc.stdout' in src)

    print('\n-- 9. 不再有「静默卡死」的调用点 --')
    dl = open(os.path.join(HERE, 'redo_quiz_ai.py'), encoding='utf-8').read()
    check('资源下载有短超时（25 秒）', 'def download(url, path, timeout=25' in dl)
    check('资源下载失败会重试而不是一直挂着', 'for attempt in range(retries + 1)' in dl)
    rv = open(os.path.join(HERE, 'review.py'), encoding='utf-8').read()
    check('review.run 实时转发子脚本输出', 'for line in proc.stdout' in rv)
    check('review.run 有超时强杀', 'proc.kill()' in rv)
    es = open(os.path.join(HERE, 'ensure_scores.py'), encoding='utf-8').read()
    check('ensure_scores.sh 实时转发子进程输出', 'for line in proc.stdout' in es)
    check('ensure_scores.sh 有截止时间强杀', '超过 %d 秒仍未结束' in es)
    sl = open(os.path.join(HERE, 'sentence_loop.py'), encoding='utf-8').read()
    check('sentence_loop 每步落盘日志', 'def say(' in sl and "sentence_loop.log" in sl)
    dm = open(os.path.join(HERE, 'demo_rec.py'), encoding='utf-8').read()
    check('ffmpeg 调用超时不超过 90 秒', 'timeout=90' in dm)

    print('\n-- 10. 静态审计（audit_ast）--')
    import subprocess as _sp
    r = _sp.run([sys.executable, os.path.join(HERE, 'audit_ast.py')],
                capture_output=True, text=True, encoding='utf-8',
                errors='replace', timeout=180)
    check('AST 审计无 HIGH 级问题', r.returncode == 0,
          (r.stdout or '').strip().splitlines()[-1] if r.stdout else r.stderr[-200:])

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
