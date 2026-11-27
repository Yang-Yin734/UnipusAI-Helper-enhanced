#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按达标线反复重做，直到每一题都达标。

用户设定的规则：
  1. 非录音类（听力选择题 / 视频填空）= 满分 100
  2. 录音类（逐句跟读 / 整段朗读）= 至少 95
  3. 允许试错：平台只记历史最高分，所以同一题可以反复交
  4. 每做完一题立刻读页面得分；每一轮结束再抓一次学习记录复核，没达标的进下一轮
  5. 录音类每题会换一次语速再试（分数不够多半是完整度问题）

用法：
  python ensure_scores.py                 # 处理全部单元，最多三轮
  python ensure_scores.py --unit 2        # 只处理第 2 单元
  python ensure_scores.py --dry-run       # 只列出候选，不动手
  python ensure_scores.py --rounds 5      # 多试几轮

前置：Edge 开着 9222（cdp.py start），没掉登录。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

import cdp
import demo_rec
import review
import review_all

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

TARGET_REC = 95.0      # 录音类
TARGET_OTHER = 100.0   # 非录音类
ROUNDS = 3
MAX_TRY = {'quiz': 2, 'blanks': 3, 'sentences': 4, 'passage': 4}
RATES = ['-12%', '-8%', '-15%', '-5%', '-18%']

RECORD_URL = 'https://ucloud.unipus.cn/app/cmgt/resource-detail/20001351619'
CONTENT_URL = ('https://ucontent.unipus.cn/_explorationpc_default/pc.html'
               '?cid=1849006854343581753&theme=3264FA&aitutorialId=39549'
               '&cloudCurriculaId=402160&source=cloud&courseResourceId=20001351619'
               '#/course-v2:81540eec3002d99+ngce_vl_tg1_ucloud+2023_08'
               '/courseware/u2/u2g2/u2g9/u2g337')


def _creds():
    """从 config.json 读账号密码；没有就返回 (None, None)。

    `_js/login.js` 是模板（`__USERNAME__` / `__PASSWORD__` 占位），
    发布版里不包含任何明文账号。
    """
    path = os.path.join(HERE, 'config.json')
    try:
        with open(path, encoding='utf-8') as fp:
            data = json.load(fp)
        return str(data.get('username') or ''), str(data.get('password') or '')
    except Exception:
        return '', ''


def _login_if_needed(ws=None):
    """页面停在登录页就自动登录一次（账号来自 config.json）。

    用子进程读页面文本而不是复用 ws：ws 在 Edge 刚启动时可能是旧 target，
    复用会读到空白页，导致「登录页没认出来 → 后面全部定位失败」。
    """
    r = sh([PY, os.path.join(HERE, 'cdp.py'), 'eval',
            'return document.body ? document.body.innerText.slice(0, 120) : ""'], timeout=90)
    txt = (r.stdout or '') + (r.stderr or '')
    if '登录' not in txt and 'sso' not in txt.lower():
        return
    user, pwd = _creds()
    if not user or not pwd:
        print('  config.json 里没有账号密码，请先运行「1-配置」填写')
        return
    print('  检测到登录页，正在自动登录...')
    try:
        import login_auto
        print(f'  登录结果: {login_auto.login(quiet=True)}')
    except Exception as exc:
        print(f'  自动登录失败: {exc}；请手动登录后重跑')
    time.sleep(12)


def _pages_ok():
    """用子进程探测有没有可用的页面（避免直接 cdp.connect）。

    `cdp.current_target()` 在没有页面时会 print + sys.exit(1)，SystemExit 不是
    Exception 子类，进程会直接死掉 —— 这就是「只打印一行『没有可用的页面标签』
    然后什么都没发生」的真凶。
    """
    r = sh([PY, os.path.join(HERE, 'cdp.py'), 'tabs'], timeout=90)
    out = ((r.stdout or '') + (r.stderr or '')).lower()
    if '没有可用的页面标签' in out or 'urlerror' in out or 'refused' in out:
        return False
    return 'http' in out


def ensure_edge():
    """Edge 没开/掉线/僵死时自动拉起并登录，返回 True 表示可继续。

    除了「没开」，还有一种更隐蔽的状态：进程活着、页面能渲染，但浏览器到
    ucloud 的连接已经卡死，所有 XHR 永远 pending —— 表现就是「学习记录」
    一直转圈、导航永远不生效、脚本看着像死锁。这种情况只有重启进程能救，
    交给 net_health 判断。
    """
    if _pages_ok():
        _login_if_needed()
        try:
            import net_health
            if not net_health.probe(quiet=True):
                print('  浏览器连接假死（页面能看但请求全挂），重启 Edge...')
                net_health.restart(quiet=False)
                if not net_health.probe(quiet=True):
                    print('  重启后连接仍异常，请手动检查浏览器/网络')
                    return False
                print('  重启后连接已恢复')
        except Exception as exc:
            print(f'  连接健康检查跳过: {str(exc)[:70]}')
        return True
    print('  Edge 未就绪，正在重启...')
    sh([PY, os.path.join(HERE, 'cdp.py'), 'start', RECORD_URL], timeout=180)
    time.sleep(14)
    for _ in range(4):
        if _pages_ok():
            _login_if_needed()
            print('  Edge 已就绪')
            return True
        time.sleep(8)
    print('  Edge 启动失败，请手动打开浏览器后重试')
    return False


def target_of(kind):
    return TARGET_REC if kind in ('sentences', 'passage') else TARGET_OTHER


def locked_units_from_scores(path=None):
    """从学习记录的单元汇总行推断「还没解锁」的单元。

    平台是按顺序解锁的（日志里那句「U校园需完成前一单元后才会解锁下一单元」），
    而没解锁的单元在汇总行里 `state` / `spent` / `score` 全是 `-`。
    做法：找到最后一个**有进度**的单元号 N，N 之后的单元一律当未解锁。
    这样 Unit 5~8 不会被复核阶段当成「未做」反复点进去空等。
    """
    path = path or os.path.join(HERE, 'scores.json')
    if not os.path.exists(path):
        return set()
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return set()
    units = data.get('units') or []
    last_active = 0
    parsed = []
    for item in units:
        m = re.match(r'^Unit\s*(\d+)', str(item.get('unit') or ''), re.IGNORECASE)
        if not m:
            continue
        number = int(m.group(1))
        busy = any(str(item.get(k) or '-').strip() not in ('-', '', 'None')
                   for k in ('state', 'spent', 'score'))
        parsed.append(number)
        if busy:
            last_active = max(last_active, number)
    if not last_active:
        return set()
    return {number for number in parsed if number > last_active}


def expired_units(only_known=False):
    """读 deadlines 缓存 + 学习记录，返回不该再刷的单元号集合。

    Unit 1（截止 10-15）、Unit 2（截止 10-29）这类过了学习截止时间的单元，
    平台允许继续作答，但提交得分不计入学习成绩。去重做它们就是纯烧时间：
    一条录音题要几十秒，几十条能耗掉半小时，表现出来就是「卡死在第二单元」。

    only_known=True 时只认 deadlines 缓存里明确的 expired / locked，
    不用「最后一个有进度的单元之后都算锁定」这条推断 —— 那条推断依赖学习记录里
    已有数据，碰上刚解锁、学习记录还是空白的单元（比如做完 Unit 5 后的 Unit 6）
    会把它误判成锁定，用户点名要跑某个单元时不该被这条推断挡住。
    """
    try:
        import deadlines
        data = deadlines.load()
    except Exception:
        data = {}
    out = set()
    for key, info in (data or {}).items():
        if not str(key).isdigit() or not isinstance(info, dict):
            continue
        if info.get('expired') or info.get('locked'):
            out.add(int(key))
    if not only_known:
        locked = locked_units_from_scores()
        if locked:
            out |= locked
    if not out:
        # 缓存没有就现场探一次（复核阶段浏览器已经是 CDP 可控的）
        try:
            import deadlines as _dl
            print('  截止时间缓存为空，现场探测一次（约 1 分钟）...')
            _dl.scan()
            for key, info in (_dl.load() or {}).items():
                if str(key).isdigit() and isinstance(info, dict) and (
                        info.get('expired') or info.get('locked')):
                    out.add(int(key))
        except Exception as exc:
            print(f'  现场探测失败（忽略）: {str(exc)[:60]}')
    if not out:
        print('  [提示] 没有截止时间缓存（logs/deadlines.json），'
              '本轮不跳过任何单元；先跑一次 4-复核刷分 或 '
              'python deadlines.py --scan 可避免重做已截止单元')
    return out


def unit_of(section):
    m = re.match(r'^(\d+)-', str(section or ''))
    return int(m.group(1)) if m else 0


def sh(args, timeout=600, log_name=''):
    """跑子进程，边跑边把输出打印出来。

    以前用 capture_output：子脚本跑 15 分钟，上层一行都不输出，看着就是「脚本卡死」。
    现在逐行转发（同时写 logs/<log_name>），配合各脚本自己的超时，任何一步卡住都能定位。
    """
    cmd_line = ' '.join(str(a) for a in args)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1')
    log_path = ''
    if log_name:
        try:
            os.makedirs(os.path.join(HERE, 'logs'), exist_ok=True)
            log_path = os.path.join(HERE, 'logs', log_name)
        except Exception:
            log_path = ''

    class _R(object):
        returncode = 0
        stdout = ''
        stderr = ''

    r = _R()
    try:
        proc = subprocess.Popen(args, cwd=HERE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True,
                                encoding='utf-8', errors='replace',
                                env=env, bufsize=1)
    except Exception as exc:
        r.returncode = 1
        r.stderr = str(exc)
        print('    启动子进程失败: %s' % str(exc)[:90], flush=True)
        return r

    lines = []
    deadline = time.time() + timeout
    sink = open(log_path, 'w', encoding='utf-8') if log_path else None
    try:
        if sink:
            sink.write('CMD: %s\n' % cmd_line)
            sink.flush()
        for line in proc.stdout:
            line = line.rstrip('\n')
            lines.append(line)
            if line.strip():
                print(line, flush=True)
            if sink:
                sink.write(line + '\n')
                sink.flush()
            if time.time() > deadline:
                print('    ! 超过 %d 秒仍未结束，强制结束' % timeout, flush=True)
                proc.kill()
                break
        proc.wait(timeout=5)
    except Exception as exc:
        try:
            proc.kill()
        except Exception:
            pass
        print('    ! 子进程异常: %s' % str(exc)[:90], flush=True)
        r.returncode = 1
    finally:
        try:
            proc.stdout.close()
        except Exception:
            pass
        if sink:
            sink.write('\nEXIT: %s\n' % proc.returncode)
            sink.close()

    r.returncode = proc.returncode if proc.returncode is not None else 1
    r.stdout = '\n'.join(lines)
    return r


def goto_url(url, wait=9):
    sh([PY, os.path.join(HERE, 'cdp.py'), 'nav', url], timeout=180)
    time.sleep(wait)


def state_of(section, name, path=None):
    """直接从 scores.json 读某条任务的 (done, score)，不受「无分数行被丢弃」影响。

    为什么单独写一个：`_parse_scores_file` 会把「已完成但没有分数」的行丢掉
    （纯听力 / 讲解视频这类没有评分项），于是上层 `refresh()` 的结果里查不到它，
    打印出来就是 `已完成=None`，紧接着 `if not hit.get('done')` 恒真 →
    明明播完了还要再交 AI 引擎重跑一遍，白等 20 分钟。
    """
    path = path or os.path.join(HERE, 'scores.json')
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return None, None
    want_sec = (section or '').strip()
    want_name = (name or '').strip().lower()
    for t in data.get('tasks', []):
        sec = str(t.get('section') or '')
        if not re.match(r'^\d+-\d+', sec) or sec.split()[0] != want_sec:
            continue
        raw = str(t.get('task') or '')
        nm = re.sub(r'\s*(必修|选修)\s*$', '', raw).strip().lower()
        if nm != want_name:
            continue
        state = str(t.get('state') or '').strip()
        done = ('完成' in state) and not any(w in state for w in
                                             ('未完成', '未开始', '未学习', '未解锁', '锁定'))
        raw_score = str(t.get('score') or '').strip()
        score = None
        if raw_score and raw_score not in ('-', 'None'):
            try:
                score = float(raw_score)
            except ValueError:
                score = None
        return done, score
    return None, None


def _parse_scores_file(path):
    """把 scores.json 变成候选行。

    ⚠ 老版本这里把「没有分数」的行直接丢掉，导致**没做过的任务永远进不了候选**
    （学习记录里没做过的分数列是 `-`），于是第四单元 21 条未完成任务一条都不会被做。
    现在保留这类行，用 done 标记区分：
      - done=False（未完成/未开始）→ 必须做，分数按 0 处理
      - done=True 但没有分数（纯听力/无评分项）→ 不做
    """
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    rows = []
    for t in data.get('tasks', []):
        section = str(t.get('section') or '')
        m = re.match(r'^(\d+-\d+)', section)
        if not m:
            continue
        state = str(t.get('state') or '').strip()
        done = ('完成' in state) and not any(w in state for w in
                                             ('未完成', '未开始', '未学习', '未解锁', '锁定'))
        raw = str(t.get('score') or '').strip()
        val = None
        if raw and raw not in ('-', 'None'):
            try:
                val = float(raw)
            except ValueError:
                val = None
        if val is None and not done:
            # 没做过：当成 0 分，好让它进候选
            val = 0.0
        if val is None:
            # 已完成但没有分数（纯听力 / 无评分项），没什么可做的
            continue
        task_raw = str(t.get('task') or '')
        name = re.sub(r'\s*(必修|选修)\s*$', '', task_raw).strip()
        rows.append({'section': m.group(1), 'name': name, 'score': val, 'done': done,
                     'required': '必修' in task_raw})
    return rows


def _task_count(path):
    """学习记录里一共抓到多少条任务（含没做的）。

    注意别拿「有分数的条数」当健康指标：227 条任务里只有 58 条带分数
    （纯听力/未完成都没有分数），以前拿 120 当阈值，于是每一轮都误判
    「没抓全」，白跑一次重抓（3 分钟）。
    """
    try:
        with open(path, encoding='utf-8') as f:
            return len(json.load(f).get('tasks') or [])
    except Exception:
        return 0


def refresh():
    """抓学习记录 → 返回 [{section, name, score}]"""
    # 抓之前先探一次网络：浏览器连接假死时页面 XHR 永不返回，
    # fetch_scores 会静默卡满 300 秒超时（用户看到的就是「主程序不动了」）。
    try:
        import net_health
        net_health.ensure_healthy(auto_restart=True, quiet=True)
    except Exception as exc:
        print('   网络自检跳过: %s' % str(exc)[:60])
    print('   打开学习记录页...')
    goto_url(RECORD_URL, wait=10)
    path = os.path.join(HERE, 'scores.json')
    print('   抓取学习记录表格...')
    sh([PY, os.path.join(HERE, 'fetch_scores.py'), '--json', 'scores.json'], timeout=180)
    rows = _parse_scores_file(path)
    total = _task_count(path)
    # fetch_scores 偶尔抓不全（表格没展开完就取数）。正常是 227 条任务。
    if total < 150:
        print('   学习记录只抓到 %d 条任务（正常 227 条），重抓一次' % total)
        try:
            import net_health
            net_health.ensure_healthy(auto_restart=True, quiet=True)
        except Exception:
            pass
        goto_url(RECORD_URL, wait=12)
        sh([PY, os.path.join(HERE, 'fetch_scores.py'), '--json', 'scores.json'], timeout=180)
        rows = _parse_scores_file(path)
        total = _task_count(path)
        if total < 150:
            print('   [警告] 仍只抓到 %d 条任务，本轮结论可能不可信' % total)
    else:
        print('   学习记录 %d 条任务，其中 %d 条有分数' % (total, len(rows)))
    return rows


def page_score(ws):
    try:
        d = json.loads(review.ev(ws, review.JS_SUMMARY))
        return float(d['score']) if d.get('score') else None
    except Exception:
        return None


def wait_records(ws, timeout=50):
    """等录音键出现。

    iframe 里的口语组件实测要 20~45 秒才渲染，刚 open_task 完立刻读是 0 个。
    以前把 records==0 当成「已提交只读」直接跳过，于是没做过的口语题被永久跳过
    （4-8 Passage speaking 就吃这个亏：学习记录里明明是「未做」）。
    """
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            last = review.detect(ws, timeout=0)
        except Exception:
            last = None
        if last and (last.get('records') or last.get('startBtn') or last.get('countdown')):
            return last
        time.sleep(3)
    return last


def open_task(section, name):
    """回到内容页 → 三级导航到目标子任务；返回 (ws, info) 或 (None, None)

    2026-10-29 加两道自愈：
      1. `review_all.goto` 现在校验 hash 里的单元号，跳错单元直接算失败；
      2. 题型还是 unknown（正文没渲染出来）时，退回内容页重导一次再探测。
    以前这里只跑一次、不管结果就继续，于是「定位 OK 却停在别的单元」「题型 unknown」
    都被当成正常流程往下走，日志里全是后面那些莫名其妙的报错。
    """
    if not ensure_edge():
        return None, None
    ws = cdp.connect()
    cur = review.ev(ws, 'return location.href') or ''
    if 'ucontent.unipus.cn' not in cur or 'pc.html' not in cur:
        goto_url(review_all.content_url(), wait=11)
        ws = cdp.connect()

    # 内容页走自己的一套 CAS 会话，掉线时会被踢到 sso。
    # 这一步必须单独判断：只在启动时 check 一次，就会在整轮中途全部「目录节点不存在」。
    cur = review.ev(ws, 'return location.href') or ''
    if 'sso.' in cur and 'login' in cur:
        print('   内容页会话失效，重新登录...')
        _login_if_needed()
        goto_url(review_all.content_url(), wait=12)
        ws = cdp.connect()

    info = None
    for attempt in (1, 2):
        demo_rec.dismiss(ws)
        try:
            ok, why = review_all.goto(ws, section, name)
        except Exception as exc:
            ok, why = False, '导航异常 %s' % str(exc)[:70]
        print('   定位[%d]: %s %s' % (attempt, 'OK' if ok else 'FAIL', why))
        if ok:
            # 题目正文在 iframe 里，切换后要 20 秒以上才渲染；不等待就会判成 unknown
            try:
                info = review.detect(ws, timeout=45)
            except Exception as exc:
                # 页面切完的瞬间偶尔读不到 DOM（JS 执行报错 / 目标正在重建），
                # 以前这里直接抛出去把整轮批量打断。重连一次再读，仍失败就跳过本题。
                print('   页面结构读取失败（%s），重连后重试' % type(exc).__name__)
                try:
                    time.sleep(3)
                    ws = cdp.connect()
                    info = review.detect(ws, timeout=45)
                except Exception as exc2:
                    print('   仍然读不到页面结构（%s），跳过这一条'
                          % type(exc2).__name__)
                    continue
            print('   题型=%s（options=%d blanks=%d records=%d sents=%d）'
                  % (info['kind'], info['options'], info['blanks'],
                     info['records'], info['sents']))
            if info['kind'] != 'unknown':
                return ws, info
            print('   正文没渲染出来（题型 unknown），退回内容页重导一次')
        if attempt == 2:
            break
        goto_url(review_all.content_url(), wait=12)
        ws = cdp.connect()
    return (ws, info) if info else (None, None)


def run_all_units(args):
    """`--all-units`：逐单元串行跑一遍。

    为什么用子进程而不是在本进程里循环：每轮都要重新抓学习记录、重启/接管浏览器，
    一次 `--unit N` 已经把这些状态跑通了；进程内循环最容易残留上一个单元的
    ws/页面状态（历史上「老是跳到 2.2」「Unit 6 被误判锁定」都是这类残留）。
    子进程隔离 + 每个单元独立日志，出问题只影响那一个单元。
    """
    if not ensure_edge():
        return 2
    rows = refresh()
    if not rows:
        print('学习记录一条都没抓到，--all-units 无法决定顺序，中止。')
        return 1
    skip = set() if args.include_expired else expired_units(only_known=False)
    todo = {}
    for r in rows:
        u = unit_of(r['section'])
        if u in skip:
            continue
        if args.required_only and not r.get('required'):
            continue
        if r['score'] < TARGET_OTHER:
            todo.setdefault(u, 0)
            todo[u] += 1
    if not todo:
        print('所有可做单元都已达目标分，无需处理。')
        return 0
    units = sorted(todo)
    print('将依次处理 %d 个单元: %s'
          % (len(units), '、'.join('Unit %d(%d 条)' % (u, todo[u]) for u in units)))
    py = sys.executable or 'python'
    failed = []
    for u in units:
        cmd = [py, '-u', os.path.abspath(__file__), '--unit', str(u),
               '--target-rec', str(TARGET_REC), '--target-other', str(TARGET_OTHER)]
        if args.rounds:
            cmd += ['--rounds', str(args.rounds)]
        if args.required_only:
            cmd.append('--required-only')
        if args.dry_run:
            cmd.append('--dry-run')
        if args.include_expired:
            cmd.append('--include-expired')
        print('\n================ Unit %d 开始 ================' % u)
        proc = subprocess.run(cmd, cwd=HERE, env={**os.environ, 'PYTHONIOENCODING': 'utf-8'},
                              capture_output=True, text=True, encoding='utf-8', errors='replace',
                              timeout=14400)
        tail = (proc.stdout or '').splitlines()
        for line in tail:
            print('  ' + line)
        err = (proc.stderr or '').strip()
        if err:
            print('  [stderr] ' + err.splitlines()[-1][:160])
        print('================ Unit %d 结束（exit %d）================' % (u, proc.returncode))
        if proc.returncode != 0:
            failed.append(u)
    if failed:
        print('\n以下单元返回了非 0：%s' % '、'.join('Unit %d' % u for u in failed))
        return 1
    print('\n所有单元处理完毕。')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--unit', type=int, default=0)
    ap.add_argument('--rounds', type=int, default=ROUNDS)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--limit', type=int, default=0, help='本轮最多处理几条')
    ap.add_argument('--only', default='', metavar='节号/任务名',
                    help='只处理指定的一条，例如 --only 3-4/Practice-2')
    ap.add_argument('--target-rec', type=float, default=95.0,
                    help='录音类目标分，默认 95')
    ap.add_argument('--target-other', type=float, default=100.0,
                    help='非录音类目标分，默认 100')
    ap.add_argument('--include-expired', action='store_true',
                    help='连已截止单元一起处理（默认跳过，因为提交不计成绩）')
    ap.add_argument('--required-only', action='store_true',
                    help='只处理必修任务（选修默认也做，但有些选修页没有评分项，'
                         '会白等 3 次尝试；只做必修时加上这个参数更快）')
    ap.add_argument('--all-units', action='store_true',
                    help='把每个「未截止且有低分/未做」的单元依次跑一遍（等于自动轮流执行 --unit N）')
    args = ap.parse_args()

    # 主程序会从 config.json 把目标分传进来，所以这里允许运行期覆盖
    global TARGET_REC, TARGET_OTHER
    TARGET_REC = args.target_rec
    TARGET_OTHER = args.target_other

    if args.all_units and not args.unit and not args.only:
        return run_all_units(args)

    if not ensure_edge() and not args.dry_run:
        return 2

    for rnd in range(1, args.rounds + 1):
        print('\n########## 第 %d/%d 轮 ##########' % (rnd, args.rounds))
        rows = refresh()
        if not rows:
            # 抓不到学习记录时绝不能往下走：0 条候选会被当成「全部达标」，
            # 整轮白跑还显示成功。这种情形多半是 Edge 没开着登录态、
            # 或者页面停在内容页没回到学习记录页。
            print('学习记录一条都没抓到，没法判断哪些题需要做。')
            print('请确认：① Edge 已由脚本拉起并登录 ② 学习记录页能正常打开')
            print('已自动重抓过一次仍失败，本轮中止。')
            return 1
        skip_units = set() if args.include_expired else expired_units(only_known=bool(args.unit))
        if skip_units:
            print('已截止/锁定单元（提交不计成绩，本轮跳过）: %s'
                  % '、'.join('Unit %d' % u for u in sorted(skip_units)))
        cand = []
        skipped_expired = 0
        skipped_optional = 0
        for r in rows:
            if args.unit and not r['section'].startswith('%d-' % args.unit):
                continue
            if skip_units and unit_of(r['section']) in skip_units:
                skipped_expired += 1
                continue
            if args.required_only and not r.get('required'):
                skipped_optional += 1
                continue
            # 没做过的必做；做过的低于 95 必做；95~99.9 的进页面看是录音类还是客观类
            if r['score'] < TARGET_OTHER:
                cand.append(r)
        # 没做的排前面，省得刷完一轮高分回头才发现还有新课没动
        cand.sort(key=lambda r: (r.get('done', True), r['score']))
        if skipped_expired:
            print('跳过已截止单元里的 %d 条（要强制处理加 --include-expired）'
                  % skipped_expired)
        if skipped_optional:
            print('跳过选修里的 %d 条（要一起做就去掉 --required-only）'
                  % skipped_optional)
        print('需要处理的任务: %d 条（其中没做过的 %d 条）'
              % (len(cand), sum(1 for r in cand if not r.get('done', True))))
        for r in cand:
            print('   %-8s %-26s %s'
                  % (r['section'], r['name'],
                     ('未做' if not r.get('done', True) else r['score'])))
        if args.only:
            sec_w, _, name_w = args.only.partition('/')
            sec_w = sec_w.strip()
            name_w = name_w.strip().lower()
            picked = [r for r in cand
                      if r['section'].strip() == sec_w
                      and r['name'].strip().lower() == name_w]
            print('--only %s 命中 %d 条' % (args.only, len(picked)))
            cand = picked
            if not cand:
                print('指定任务不在本轮候选里（分数已达标或名字不对）')
                return 0
        if not cand:
            print('已全部达标（录音类 ≥95，非录音类 =100）')
            return 0
        if args.dry_run:
            continue
        if args.limit:
            cand = cand[:args.limit]

        for r in cand:
            sec, name, cur = r['section'], r['name'], r['score']
            label = '未做' if not r.get('done', True) else ('%s 分' % cur)
            print('\n--- %s / %s（当前 %s）' % (sec, name, label))
            ws, info = open_task(sec, name)
            if not ws:
                continue
            kind = info['kind']
            if kind == 'unknown' and info.get('records'):
                # 有录音键但正文抓不到（开放题 / Thinking and speaking 这类）。
                # 归到口语类，最后一步会交给主程序 AI 引擎处理，比直接跳过强。
                print('   题型未知但有录音键，按口语类处理')
                kind = 'passage'
            target = target_of(kind)
            if kind == 'media' and not r.get('done', True):
                # 纯音视频页（Listening skills 讲解视频、Pronunciation skills 示范音）：
                # 学习记录显示「未做」，说明完成条件是「播放到结束」。
                # 以前这里一律跳过 → 这几条必修永远缺着（用户报的「漏必修题」）。
                print('   纯音视频页 + 学习记录未做 → 播放直到结束')
                out = sh([PY, os.path.join(HERE, 'review.py'), '--type', 'media'],
                         timeout=2400,
                         log_name='media_%s_%s.log'
                                  % (sec.replace('/', '-'), name.replace(' ', '_')))
                for ln in [x for x in (out.stdout or '').splitlines() if x.strip()][-3:]:
                    print('      ' + ln)
                refresh()
                done2, score2 = state_of(sec, name)
                print('   播放后: 得分=%s 已完成=%s' % (score2, done2))
                if not done2:
                    # 播完了却还不算完成，说明这页真正的题目藏在播放器下面
                    # （5-2 Passage 1-2 是「听音频 + 排序」，只有 audio 时会被判成 media）。
                    # 交给主程序那 14 个 Strategy（含排序/填空）再判一次。
                    print('   播完仍未完成 → 交主程序 AI 引擎再判（可能是排序/填空等交互题）')
                    out2 = sh([PY, os.path.join(HERE, 'redo_task.py'), '--no-nav'],
                              timeout=1200,
                              log_name='media_ai_%s_%s.log'
                                       % (sec.replace('/', '-'), name.replace(' ', '_')))
                    for ln in [x for x in (out2.stdout or '').splitlines() if x.strip()][-3:]:
                        print('      ' + ln)
                    refresh()
                    done3, score3 = state_of(sec, name)
                    print('   AI 引擎后: 得分=%s 已完成=%s' % (score3, done3))
                continue
            if kind == 'unknown' and not r.get('done', True):
                # 页面结构不认识但学习记录明确没做：不要丢，交给主程序 AI 引擎判一次。
                print('   题型未知 + 学习记录未做 → 交主程序 AI 引擎尝试')
                out = sh([PY, os.path.join(HERE, 'redo_task.py'), '--no-nav'],
                         timeout=1200,
                         log_name='unknown_%s_%s.log'
                                  % (sec.replace('/', '-'), name.replace(' ', '_')))
                for ln in [x for x in (out.stdout or '').splitlines() if x.strip()][-3:]:
                    print('      ' + ln)
                refresh()
                done2, score2 = state_of(sec, name)
                print('   尝试后: 得分=%s 已完成=%s' % (score2, done2))
                continue
            if kind in ('unknown', 'media'):
                print('   没有评分项，跳过')
                continue
            if cur >= target:
                print('   当前 %s 已达该类目标 %s，跳过' % (cur, target))
                continue
            if kind in ('passage', 'sentences') and not info.get('records'):
                # 录音键可能只是还没渲染出来。只有「学习记录里已经做过」才允许
                # 判成只读页；未做的题无论有没有录音键都要继续试。
                probing = wait_records(ws, timeout=50)
                if probing and probing.get('records'):
                    info = probing
                    kind = 'passage' if probing.get('kind') in ('unknown', 'rollplay') else probing.get('kind', kind)
                    info['kind'] = kind
                    print('   录音键已渲染出来（等了一会儿），继续')
                elif r.get('done', True):
                    print('   本题已提交，页面只读（录音键与提交按钮都不在了），跳过')
                    continue
                else:
                    print('   没等到录音键，但学习记录显示「未做」→ 继续尝试（不是只读页）')

            none_streak = 0
            for attempt in range(1, MAX_TRY.get(kind, 2) + 1):
                rate = RATES[(attempt - 1) % len(RATES)] if kind in ('passage', 'sentences') else ''
                # 最后一次尝试换引擎：review.py 的轻量策略覆盖不到时（正文抓不到、
                # 结构不认识），交给主程序那套 14 个 Strategy + OralTaskHandler。
                use_ai = (attempt == MAX_TRY.get(kind, 2))
                print('   >> 第 %d/%d 次尝试%s%s'
                      % (attempt, MAX_TRY.get(kind, 2),
                         ('，语速 %s' % rate) if rate else '',
                         '，改用主程序 AI 引擎' if use_ai else ''))
                if use_ai:
                    # 页面刚刚由 open_task 定好位，用 --no-nav 直接作答，
                    # 别再 get() 一次（hash 路由会退回本节第一题）。
                    cmd = [PY, os.path.join(HERE, 'redo_task.py'), '--no-nav']
                else:
                    cmd = [PY, os.path.join(HERE, 'review.py'), '--type', kind]
                if rate:
                    # 必须连写：argparse 会把 '-12%' 当成另一个选项，
                    # 报 "argument --rate: expected one argument" 然后 exit 2，
                    # 子进程什么也没干 —— 这是 4 次尝试分数一动不动的真因。
                    cmd.append('--rate=' + rate)
                out = sh(cmd, timeout=1200,
                         log_name='fix_%s_%s_try%d.log'
                                  % (sec.replace('/', '-'), name.replace(' ', '_'),
                                     attempt))
                for ln in [x for x in (out.stdout or '').splitlines() if x.strip()][-3:]:
                    print('      ' + ln)
                # 客观/填空题一旦提交，页面就转「只读解析页」，提交按钮彻底消失。
                # 这时继续换语速重试纯属空转（每次白等 1~2 分钟，看起来像卡死），直接收手。
                blob = (out.stdout or '') + (out.stderr or '')
                if '只读' in blob or '没找到提交按钮' in blob:
                    print('   平台已锁分（页面转只读解析页），本次重试到此为止')
                    break
                # 页面上的句级分数重进后会消失，只有学习记录里的总分是权威值
                rows2 = refresh()
                got = next((x['score'] for x in rows2
                            if x['section'] == sec and x['name'] == name), None)
                print('   学习记录得分: %s（目标 %s）' % (got, target))
                if got is not None and got >= target:
                    print('   达标 ✔')
                    break
                if got is None:
                    # 学习记录里连分数列都没有：这题不计分（选修的开放口语题就是这样），
                    # 再换语速重试也是空转 —— 一次尝试要 2~3 分钟，直接收手。
                    none_streak += 1
                    if none_streak >= 2:
                        print('   连续两次都没有学习记录分数（该题不计分），停止重试')
                        break
                else:
                    none_streak = 0
                ws, info = open_task(sec, name)
                if not ws:
                    break

    print('\n########## 最终复核 ##########')
    rows = refresh()
    skip_units = set() if args.include_expired else expired_units(only_known=bool(args.unit))
    mine = [r for r in rows
            if not args.unit or r['section'].startswith('%d-' % args.unit)]
    expired = [r for r in mine if unit_of(r['section']) in skip_units]
    live = [r for r in mine if unit_of(r['section']) not in skip_units]
    bad = [r for r in live if r['score'] < TARGET_REC]
    tgt = [r for r in live if TARGET_REC <= r['score'] < TARGET_OTHER]
    if bad:
        print('仍低于 95（可做单元）: %d 条' % len(bad))
        for r in bad:
            print('   %-8s %-26s %s'
                  % (r['section'], r['name'],
                     ('未做' if not r.get('done', True) else r['score'])))
    if tgt:
        print('95~99（录音类算达标，客观类还需满分）:')
        for r in tgt:
            print('   %-8s %-26s %s' % (r['section'], r['name'], r['score']))
    if expired:
        print('已截止单元（提交不计成绩，不在处理范围）: %d 条' % len(expired))
        for r in expired:
            print('   %-8s %-26s %s' % (r['section'], r['name'], r['score']))
    if not bad and not tgt:
        print('可做单元全部达标')
    return 0


if __name__ == '__main__':
    sys.exit(main())