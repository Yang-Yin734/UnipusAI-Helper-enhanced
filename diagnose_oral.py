#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""口语任务离线诊断 / 回归脚本。

用途：不启动浏览器、不登录、不花 API 费用，直接把 logs/oral_probe 里
真实运行留存下来的页面快照（按钮清单 + 页面文本）还原成一棵等价 DOM，
再调用 UnipusAI_Helper.OralTaskHandler 的**真实方法**，验证它在这类页面上
到底选中了谁、读的是哪段文字。

判定基线 = 页面真实结构（2026-10-22 19:02 Unit2 #1 Passage speaking）：
    oral-paragraph-container        段落容器（正文 + 音频条 + 录音区）
      question-audio > audio-control audio-control-bar > btn-play / controller-btn-group
      record-sentence-container     录音区容器
        record-button-group
          record-button-wrap > ucomp-recorder            <- 纯容器（class 含 recorder）
          record-button-wrap > record-icon button-record <- 真正的录音按钮
          record-button-wrap > question-audio audio-replay（回放）
    btn '提 交'

用法：
    .venv\\Scripts\\python.exe diagnose_oral.py
退出码 0 = 全部符合预期；1 = 有问题（逐条列在 [FAIL] 行）。
"""
import os
import re
import sys

os.environ.setdefault('PYTHONIOENCODING', 'utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from selenium.common.exceptions import NoSuchElementException  # noqa: E402
from selenium.webdriver.common.by import By  # noqa: E402

import UnipusAI_Helper as U  # noqa: E402


# --------------------------------------------------------------------------
# 迷你 DOM：只实现 OralTaskHandler 用到的那一小撮 WebDriver 能力
# --------------------------------------------------------------------------
_TOKEN = re.compile(r'\[([\w-]+)\s*(\*?=)\s*"?([^"\]]*)"?\]|\.([\w-]+)|([a-zA-Z][\w-]*)|(\*)')


def _match_part(el, part):
    """匹配一个复合选择器片段：tag / .class / [attr] / [attr=value] / [attr*=value]。"""
    part = part.strip()
    if not part:
        return False
    pos = 0
    ok = True
    for m in _TOKEN.finditer(part):
        if m.start() != pos:
            return False
        pos = m.end()
        attr, op, val, cls, tag, star = m.groups()
        if cls is not None:
            if cls not in (el.cls or '').split():
                ok = False
        elif attr is not None:
            actual = el.get_attribute(attr)
            if actual is None:
                ok = False
            elif op == '=' and actual != val:
                ok = False
            elif op == '*=' and val not in actual:
                ok = False
        elif tag is not None:
            if el.tag.lower() != tag.lower():
                ok = False
    return ok and pos == len(part)


def _match(el, selector):
    for part in selector.split(','):
        if _match_part(el, part):
            return True
    return False


class El:
    def __init__(self, tag='div', cls='', text='', enabled=True, displayed=True, attrs=None):
        self.tag = tag
        self.cls = cls
        self._text = text
        self.enabled = enabled
        self.displayed = displayed
        self.attrs = attrs or {}
        self.children = []
        self.parent = None
        self.clicks = 0
        self.sent_keys = []

    @property
    def text(self):
        """与 selenium 一致：没有自己的文本时聚合子节点可见文本。"""
        if self._text:
            return self._text
        return '\n'.join(t for t in (c.text for c in self.children) if t)

    def add(self, child):
        child.parent = self
        self.children.append(child)
        return child

    # --- WebDriver API ---
    def get_attribute(self, name):
        if name == 'class':
            return self.cls
        if name == 'text':
            return self.text
        return self.attrs.get(name)

    def is_displayed(self):
        return self.displayed

    def is_enabled(self):
        return self.enabled

    def click(self):
        self.clicks += 1

    def send_keys(self, value):
        self.sent_keys.append(value)

    def play(self):
        self.clicks += 1

    def _walk(self):
        for child in self.children:
            yield child
            for sub in child._walk():
                yield sub

    def find_elements(self, by, selector):
        if by == By.TAG_NAME:
            return [e for e in self._walk() if e.tag.lower() == selector.lower()]
        if by == By.CSS_SELECTOR:
            return [e for e in self._walk() if _match(e, selector)]
        return []

    def find_element(self, by, selector):
        found = self.find_elements(by, selector)
        if not found:
            raise NoSuchElementException(f'{selector} not found')
        return found[0]


class Switch:
    def __init__(self, driver):
        self.driver = driver

    def default_content(self):
        self.driver.frame_idx = None

    def frame(self, idx):
        self.driver.frame_idx = idx


class Driver:
    def __init__(self, root, body_text=''):
        self.root = root
        self.body_text = body_text
        self.frame_idx = None
        self.switch_to = Switch(self)
        self.current_url = 'https://ucontent.unipus.cn/_explorationpc_default/pc.html?cid=TEST'
        self.screenshots = []

    def find_elements(self, by, selector):
        if by == By.TAG_NAME and selector == 'iframe':
            return []
        return self.root.find_elements(by, selector)

    def find_element(self, by, selector):
        return self.root.find_element(by, selector)

    def execute_script(self, script, *args):
        if 'document.body' in script:
            return self.body_text
        if 'arguments[0]' in script and args:
            target = args[0]
            if 'click' in script:
                target.click()
            elif 'play' in script:
                target.play()
            return None
        return None

    def save_screenshot(self, path):
        self.screenshots.append(path)
        return True


# --------------------------------------------------------------------------
# 页面还原
# --------------------------------------------------------------------------
CATALOG = ('新一代大学英语（提高篇） 视听说教程 1\n目录笔记\n'
           'Unit 2 Be yourself, be happy\n2-7 iEnhance\n'
           'Role-play\nPassage speaking\nListening practice\nPassage speaking\n')

DIRECTIONS = ('Directions:\n\nListen to the passage then read it aloud. '
              'To start recording, click on the button. '
              'To replay your own recording, click on the button.')

PASSAGE = (
    'Have you ever found yourself in an awkward situation: a friend of yours asks for a '
    'favor when you are drowning in your own problems. Or perhaps you just do not want to '
    'do it. But you find that even if your inner voice is crying out "no!" for, like, a '
    'thousand times, what comes off your lips is "OK", for which you regret immediately. '
    'A week passes. The friend comes to you and asks about the progress. You have nothing '
    'to offer but a bunch of awkward excuses, and you promise to finish it in a week. '
    'Another week passes. The friend comes to you again. Still, you have nothing to offer '
    'but an apology and some ambiguous explanation. "If you did not want to do it," says '
    'your friend, "you could have just said \'no\' in the first place, and I would turn to '
    'another friend for help." See, agreeing to something that you cannot accomplish does '
    'not help make you better liked; likewise, saying "no" bravely when you feel like it '
    'would not repel your true friends. Just begin listening to your own heart by saying '
    'the simple word "no".')


def build_passage_page():
    """结构 C：Passage speaking —— 一段短文 + 一个共享录音键（真实 class）。"""
    html = El('html')
    body = html.add(El('body'))
    body.add(El('div', 'pc-slider-menu-node pc-menu', CATALOG))
    content = body.add(El('div', 'pc-content'))

    content.add(El('div', 'layout-direction-container', DIRECTIONS))

    para = content.add(El('div', 'oral-paragraph-container',
                          '00:00\n01:20\n1.0x\n0\n' + PASSAGE))
    audio = para.add(El('div', 'question-audio '))
    bar = audio.add(El('div', 'audio-control audio-control-bar', '00:00\n01:20\n1.0x'))
    bar.add(El('button', 'btn-play'))
    bar.add(El('i', 'anticon anticon-play icon-audio-action'))
    bar.add(El('div', 'controller-btn-group', '1.0x'))

    rec = para.add(El('div', 'record-sentence-container'))
    group = rec.add(El('div', 'record-button-group'))
    wrap1 = group.add(El('div', 'record-button-wrap'))
    uwrap = wrap1.add(El('div', 'ucomp-recorder'))
    mic = uwrap.add(El('div', 'record-icon button-record'))
    wrap2 = group.add(El('div', 'record-button-wrap'))
    wrap2.add(El('div', 'question-audio audio-replay'))

    content.add(El('button', 'btn', '提 交'))
    return Driver(html, body_text=CATALOG + '\n' + DIRECTIONS + '\n' + PASSAGE + '\n提 交'), mic


def build_sentence_page(cls='oral-study-sentence', with_noise=True):
    """结构 A：逐句跟读 —— 每句一个句子容器 + 自己的录音键。

    cls='sentence-container' 用来模拟 3-2 Language in use 的真实结构
    （2026-10-29 实测：那页 5 个 `.sentence-container`，旧选择器一条都收不到，
    于是被当成「整段」只录一次就提交）。
    """
    html = El('html')
    body = html.add(El('body'))
    body.add(El('div', 'pc-slider-menu-node pc-menu', CATALOG))
    content = body.add(El('div', 'pc-content'))
    content.add(El('div', 'layout-direction-container',
                   'Directions: Listen again and repeat each sentence you hear.'))
    sents = ['If you want to be happier, you should stop caring so much about what other people think.',
             'Well, what do you find people do that adds to their happiness, or reduces their happiness?',
             "I don't think they're happy, because they're not truly aware of their behavior."]
    for i, s in enumerate(sents):
        node = content.add(El('div', cls, f'{i}\n{s}' if with_noise else s))
        node.add(El('div', 'button-record'))
    content.add(El('button', 'btn', '提 交'))
    return Driver(html, body_text=CATALOG + '\n' + '\n'.join(sents)), sents


def build_discussion_page():
    """结构 D：Role-play / 讨论题 —— 页面没有任何录音控件，只有文本框。"""
    html = El('html')
    body = html.add(El('body'))
    body.add(El('div', 'pc-slider-menu-node pc-menu', CATALOG))
    content = body.add(El('div', 'pc-content'))
    content.add(El('div', 'layout-direction-container',
                   'Work in groups and brainstorm things that make you happy. '
                   'Type your answers in the box below.'))
    content.add(El('div', 'question-content', '请输入答案...'))
    content.add(El('textarea', '', ''))
    content.add(El('button', 'btn', '下一题'))
    body_text = CATALOG + '\nWork in groups and brainstorm things that make you happy.\n下一题'
    return Driver(html, body_text=body_text)


def build_answer_page():
    """结构 B：回答类口语题 —— 给问题，只有一个共享录音键，没有可朗读原文。"""
    html = El('html')
    body = html.add(El('body'))
    body.add(El('div', 'pc-slider-menu-node pc-menu', CATALOG))
    content = body.add(El('div', 'pc-content'))
    content.add(El('div', 'layout-direction-container',
                   'Directions: Work in pairs. Discuss the questions below and record '
                   'your answers.'))
    content.add(El('div', 'oral-personal-state-wrapper',
                   'What makes you happy in your daily life? Why?'))
    rec = content.add(El('div', 'record-button-group'))
    wrap = rec.add(El('div', 'record-button-wrap'))
    uwrap = wrap.add(El('div', 'ucomp-recorder'))
    mic = uwrap.add(El('div', 'record-icon button-record'))
    content.add(El('button', 'btn', '提 交'))
    body_text = (CATALOG + '\nDirections: Work in pairs.\n'
                 'What makes you happy in your daily life? Why?\n提 交')
    return Driver(html, body_text=body_text), mic


DENMARK = ('Denmark is a small country in northern Europe, but it has a big place in the '
           'history of design. Danish furniture, ceramics and textiles are famous all '
           'over the world. The secret is not only good materials, but also the idea that '
           'everyday objects should be beautiful and useful at the same time. When you '
           'visit a Danish home, you will notice how much attention is paid to light, '
           'because the winters there are long and dark.')


def build_unit_test_page(with_record=False):
    """结构 E：Unit test 口语页（真实失败页 2-8 Passage speaking）。

    初始只有 .p-oral-aloud-button > .button-start，点它进入准备倒计时；
    倒计时走完才渲染 .record-icon.button-record。with_record=True 模拟倒计时结束后。
    """
    html = El('html')
    body = html.add(El('body'))
    body.add(El('div', 'pc-slider-menu-node pc-menu', CATALOG))
    oral = body.add(El('div', 'p-oral-aloud'))
    inner = oral.add(El('div'))

    para = inner.add(El('div', 'oral-paragraph-container'))
    media = para.add(El('div', 'paragraphPlayerContainer'))
    media.add(El('div', 'paragraph-media-container'))
    sent = para.add(El('div', 'sentence-container'))
    sent.add(El('span', 'score_layout score-color-theme', ''))
    htmlv = sent.add(El('div', 'sentence-html-container'))
    comp = htmlv.add(El('div', 'component-htmlview'))
    comp.add(El('p', '', DENMARK))

    header = oral.add(El('div', 'p-oral-aloud-header'))
    if with_record:
        rec = header.add(El('div', 'record-sentence-container'))
        group = rec.add(El('div', 'record-button-group'))
        group.add(El('div', 'oral-aloud-paragraph-count-down', '01:46'))
        wrap = group.add(El('div', 'record-button-wrap'))
        uwrap = wrap.add(El('div', 'ucomp-recorder'))
        mic = uwrap.add(El('div', 'record-icon button-record'))
    else:
        btn = header.add(El('div', 'p-oral-aloud-button', 'start'))
        start = btn.add(El('div', 'button-start'))
        mic = start.add(El('span', '', 'start'))

    body.add(El('button', 'btn', '提 交'))
    body_text = CATALOG + '\n' + DIRECTIONS + '\n' + DENMARK + '\n提 交'
    return Driver(html, body_text=body_text), mic


def build_listening_page():
    """结构 F：纯听力/示范页（Practice-1）—— 只有音频 + 播放键，没有任何作答控件。"""
    html = El('html')
    body = html.add(El('body'))
    body.add(El('div', 'pc-slider-menu-node pc-menu', CATALOG))
    content = body.add(El('div', 'pc-content'))
    content.add(El('div', 'layout-direction-container',
                   'Listen to the following sentences and notice how the "r-linking" '
                   'letters sound.'))
    para = content.add(El('div', 'oral-paragraph-container', '00:00\n00:58\n1.0x'))
    audio = para.add(El('div', 'question-audio'))
    bar = audio.add(El('div', 'audio-control audio-control-bar', '00:00\n00:58\n1.0x'))
    bar.add(El('button', 'btn-play'))
    bar.add(El('i', 'anticon anticon-play icon-audio-action'))
    content.add(El('button', 'btn', '提 交'))
    body_text = (CATALOG + '\nListen to the following sentences and notice how the '
                 '"r-linking" letters sound.\n00:00\n00:58\n1.0x')
    return Driver(html, body_text=body_text)


# --------------------------------------------------------------------------
# 断言框架
# --------------------------------------------------------------------------
RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    if detail:
        print(f"         {detail}")


def cls_of(el):
    return (el.get_attribute('class') if el is not None else '') or ''


def _fake_clock():
    """把 U.time.sleep / time.time 换成假时钟，让流程测试瞬间跑完。"""
    import contextlib
    import itertools

    @contextlib.contextmanager
    def ctx():
        real_sleep, real_time = U.time.sleep, U.time.time
        ticks = itertools.count(0)
        U.time.sleep = lambda _s: None
        U.time.time = lambda: next(ticks) * 0.7
        try:
            yield
        finally:
            U.time.sleep, U.time.time = real_sleep, real_time

    return ctx()


def _simulate_record(config, builder):
    """在假时钟上跑一遍 _record_once：不打日志、不真实等待、不碰网络。

    验证的核心是「开始录音 + 结束录音各点一次」——19:02 那次录音根本没开始
    （点到了 ucomp-recorder 容器），录完也没确认页面是否生成回放入口。
    """
    with _fake_clock():
        driver, mic = builder()
        handler = U.OralTaskHandler(driver, config)
        handler._log = lambda _m: None
        handler._shot = lambda _t: ''
        before = mic.clicks
        ok = handler._record_once(mic, 2.0)
        return mic.clicks - before, ok


def _simulate_run(config):
    """假时钟 + 打桩模型/合成/录音，验证 run() 整条决策链路读的是什么。

    这是对 19:02 事故的端到端回归：Passage speaking 页面上，run() 必须
    「先听示范 → 朗读屏幕原文 → 用真录音键录一次 → 提交并校验」，
    而不是「让大模型编一段感想再随便点个容器」。
    """
    driver, _mic = build_passage_page()
    handler = U.OralTaskHandler(driver, config)
    handler._log = lambda _m: None
    handler._shot = lambda _t: ''
    handler._dump_text = lambda *_a, **_k: None
    handler._dump_buttons = lambda *_a, **_k: None
    handler._capture_screenshot = lambda _t: ''
    handler._understand_task_vision = lambda *_a, **_k: None
    handler._understand_task = lambda *_a, **_k: {'is_oral': True,
                                                  'task_type': 'listen_then_read'}
    played = []
    handler._play_demo_audio = lambda target=0: (played.append(target), True)[1]
    calls = []
    handler._synth = lambda text, target=None: (calls.append(('synth', text, target)), 3.0)[1]
    handler._record_once = lambda el, dur: (calls.append(
        ('record', cls_of(el), dur)), True)[1]
    submitted = []
    handler._submit_and_verify = lambda: (submitted.append(True), True)[1]
    with _fake_clock():
        ok = handler.run('Passage speaking')
    return ok, played, calls, submitted


def main():
    # 自检不依赖真实配置：有 config.json 就用它，没有就用内置默认值。
    # 这样分发给别人时，没配过账号也能先跑自检确认环境。
    cfg_path = os.path.join(HERE, 'config.json')
    if os.path.exists(cfg_path):
        config = U.Config.from_json(cfg_path)
    else:
        print('（未找到 config.json，使用内置默认配置继续自检）')
        config = U.Config(
            url='https://ucampus.unipus.cn',
            username='demo',
            password='demo',
            api_key='sk-demo',
            token_full='',
            base_url='https://api.deepseek.com',
            model='deepseek-chat',
            temperature=0.3,
            max_tokens=8192,
        )

    # ================= 场景 1：Passage speaking =================
    print('=' * 78)
    print('场景 1  Passage speaking（短文 + 共享录音键，19:02 真实失败页）')
    print('=' * 78)
    driver, mic = build_passage_page()
    h = U.OralTaskHandler(driver, config)

    checks = h._record_controls() if hasattr(h, '_record_controls') else []
    real_buttons = [c for c in checks if 'button-record' in cls_of(c[1]) or 'record-icon' in cls_of(c[1])]
    print(f'  _record_controls() 命中 {len(checks)} 个；其中真按钮 {len(real_buttons)} 个')
    check('识别到的"录音控件"里只有 1 个是真按钮（其余是容器）',
          len(real_buttons) == 1 and len(checks) > 1,
          f'命中 class: {[cls_of(c[1]) for c in checks]}')

    # 录音键挑得对不对
    if hasattr(h, '_pick_record_button'):
        picked = h._pick_record_button()
        pcls = cls_of(picked[1]) if picked else ''
        check('挑中的录音键是 record-icon/button-record 真按钮，而不是 ucomp-recorder 容器',
              'button-record' in pcls or 'record-icon' in pcls,
              f'挑中: {pcls!r}')
    else:
        check('存在 _pick_record_button()（精确挑真按钮）', False, '方法不存在，run() 用的是 rec_items[0]')

    # 逐句配对（结构 C 本来就该是 0，但必须能退化到"读原文"而不是"AI 编感想"）
    pairs = h._collect_sentence_records()
    check('_collect_sentence_records 在这类页面为 0（预期，需靠段落兜底）', len(pairs) == 0,
          f'实际 {len(pairs)} 对')

    if hasattr(h, '_extract_reading_text'):
        reading = h._extract_reading_text()
        check('能抓到段落原文（.oral-paragraph-container）', PASSAGE[:60] in (reading or ''),
              f'抓到的开头: {(reading or "")[:70]!r}')
        check('原文里不含音频控件噪声（00:00 / 1.0x / 单独 0）',
              not re.search(r'(^|\n)\s*(00:00|01:20|1\.0x|0)\s*(\n|$)', reading or ''),
              f'长度 {len(reading or "")} 字符')
        check('原文里不含中文目录/导航', not re.search(r'[一-鿿]', reading or ''),
              f'{(reading or "")[:40]!r}')
    else:
        reading = ''
        check('存在 _extract_reading_text()（抓页面原文用于朗读）', False, '方法不存在')

    if hasattr(h, '_plan_utterances'):
        plan = h._plan_utterances({'task_type': 'listen_then_read'}, reading, DIRECTIONS)
        texts = [t for _el, t, _sel in plan] if plan and len(plan[0]) == 3 else [t for t in plan]
        joined = ' '.join(texts)
        check('朗读内容 = 页面短文原文（而不是 AI 生成的"感想"）',
              PASSAGE[:60] in joined,
              f'计划朗读: {joined[:90]!r}')
        check('计划里只排 1 段（共享录音键只能录一次）', len(plan) == 1, f'{len(plan)} 段')
        check('这一段标记为 passage（朗读原文，不是 answer）',
              bool(plan) and plan[0][2] == 'passage',
              f'kind={plan[0][2] if plan else None!r}')
        check('录音用的是真按钮而不是容器',
              bool(plan) and 'button-record' in cls_of(plan[0][0]),
              f'元素 class={cls_of(plan[0][0]) if plan else None!r}')
    else:
        check('存在 _plan_utterances()（决定这段到底该念什么）', False,
              '方法不存在 -> run() 落到 _gen_oral_answer() 编感想')

    # 先听一步所需的示范时长，以及录音停止键的探测
    if hasattr(h, '_audio_duration_hint'):
        hint = h._audio_duration_hint()
        check('能读到示范音频时长（01:20 -> 80 秒）', hint == 80, f'{hint} 秒')
    else:
        check('存在 _audio_duration_hint()', False, '方法不存在')

    if hasattr(h, '_stop_control'):
        check('未在录音时不会误把其它控件当停止键', h._stop_control() is None,
              f'{h._stop_control()!r}')
    else:
        check('存在 _stop_control()', False, '方法不存在')

    # 题型判定
    if hasattr(h, '_classify'):
        kind = h._classify(DIRECTIONS, PASSAGE)
        check('题型判定为 read_along / listen_then_read（不是 answer）',
              kind in ('read_along', 'listen_then_read'), f'判定: {kind}')

    # ================= 场景 1b：回答类口语题 =================
    print('=' * 78)
    print('场景 1b  回答类口语题（只有共享录音键、没有可朗读原文）')
    print('=' * 78)
    driver_b, _micb = build_answer_page()
    hb = U.OralTaskHandler(driver_b, config)
    if hasattr(hb, '_extract_reading_text'):
        reading_b = hb._extract_reading_text()
        check('回答类页面不应抓到「可朗读原文」', reading_b == '', f'{reading_b[:60]!r}')
    if hasattr(hb, '_plan_utterances'):
        plan_b = hb._plan_utterances({'task_type': 'answer'}, '', '')
        check('回答类退化为 answer（此时才让大模型组织语言）',
              bool(plan_b) and plan_b[0][2] == 'answer',
              f'{[(cls_of(p[0]), p[2]) for p in plan_b]}')
    if hasattr(hb, '_answer_prompt'):
        prompt_b = hb._answer_prompt()
        check('回答类能取到题干', 'What makes you happy' in (prompt_b or ''),
              f'{prompt_b[:70]!r}')

    # 提交后判定逻辑
    if hasattr(h, '_submitted_evidence'):
        check('提交后出现「下一题」判定为成功',
              h._submitted_evidence('下一题', '提 交') == '下一题')
        check('提交按钮消失也判定为成功',
              h._submitted_evidence('评分中', '提 交') != '')
        check('页面毫无变化时不谎报成功',
              h._submitted_evidence('提 交', '提 交') == '')

    # 语速自适应（段落必须压进示范时长）
    if hasattr(h, '_rate_for'):
        demo = 80
        r_para = h._rate_for(PASSAGE, demo)
        est = (len(PASSAGE) / h.CPS) / (1 + int(r_para.rstrip('%')) / 100.0)
        r_long = h._rate_for(PASSAGE, 40)
        r_free = h._rate_for('Hello world.', None)
        check('短文压进 80 秒示范时长后不超时、也不拖成龟速',
              0.55 * demo <= est <= demo,
              f'语速 {r_para} -> 预计 {est:.1f} 秒 / 上限 {demo} 秒')
        check('目标时长砍半时才加速', int(r_long.rstrip('%')) > 20, f'{r_long}')
        check('未给目标时长时用温和慢速 -5%', r_free == '-5%', f'{r_free}')

    # 录音控制：开始一次、停一次（旧版用固定 sleep + 旧元素引用，常停不下来）
    if hasattr(h, '_record_once'):
        clicks, ok = _simulate_record(config, build_passage_page)
        check('录音流程点了 2 次（开始 + 停止）', clicks == 2, f'点击 {clicks} 次')
        check('没有回放入口时不谎报录音成功', ok is False, f'返回 {ok!r}')

    # 端到端：run() 在 Passage speaking 页面上到底干了什么
    if all(hasattr(h, n) for n in ('run', '_plan_utterances', '_submit_and_verify')):
        ok_run, played, calls, submitted = _simulate_run(config)
        synth = [c for c in calls if c[0] == 'synth']
        rec = [c for c in calls if c[0] == 'record']
        check('run() 返回成功', ok_run is True, f'{ok_run!r}')
        check('run() 先播放示范音频（listen 步骤没被跳过）',
              len(played) == 1 and played[0] == 80, f'played={played}')
        check('run() 合成并朗读的是屏幕原文（不是 AI 编的感想）',
              bool(synth) and PASSAGE[:60] in synth[0][1],
              f'{synth[0][1][:70]!r}' if synth else '没有合成调用')
        check('run() 按示范时长留余量设定语速目标',
              bool(synth) and synth[0][2] == int(80 * 0.92), f'target={synth[0][2] if synth else None}')
        check('run() 只录一段（共享录音键）', len(rec) == 1, f'{len(rec)} 段')
        check('run() 用的是真录音按钮', bool(rec) and 'button-record' in rec[0][1],
              f'{rec[0][1]!r}' if rec else '没有录音调用')
        check('run() 最后确实调用了提交校验', submitted == [True], f'{submitted}')

    # ================= 场景 2：逐句跟读（回归） =================
    print('=' * 78)
    print('场景 2  逐句跟读（结构 A，不能被改坏）')
    print('=' * 78)
    driver2, sents = build_sentence_page()
    h2 = U.OralTaskHandler(driver2, config)
    pairs2 = h2._collect_sentence_records()
    check('逐句配对数量与页面句子数一致', len(pairs2) == len(sents), f'{len(pairs2)} 对 / {len(sents)} 句')
    check('逐句内容不含序号前缀（不读成 "0"）',
          all(p[1] and not re.match(r'^\s*\d+\s*[.)、]?\s*$', p[1]) for p in pairs2),
          f'{[(p[1][:28]) for p in pairs2]}')
    check('逐句内容就是屏幕上的英文句子',
          bool(pairs2) and pairs2[0][1].startswith('If you want to be happier'),
          f'第1句: {pairs2[0][1][:50] if pairs2 else ""!r}')

    # ============ 场景 2c：3-2 那种 .sentence-container 结构 ============
    print('=' * 78)
    print('场景 2c  3-2 Language in use 的 .sentence-container 结构')
    print('=' * 78)
    driver2c, sents2c = build_sentence_page('sentence-container', with_noise=False)
    h2c = U.OralTaskHandler(driver2c, config)
    pairs2c = h2c._collect_sentence_records()
    check('.sentence-container 结构也能逐句配对', len(pairs2c) == len(sents2c),
          f'{len(pairs2c)} 对 / {len(sents2c)} 句')
    plan2c = h2c._plan_utterances({'task_type': 'read_along'}, ' '.join(sents2c), '')
    check('多句页的朗读计划必须逐句（不能并成一条整段）',
          len(plan2c) == len(sents2c) and all(p[2] == 'sentence' for p in plan2c),
          f'计划 {len(plan2c)} 段: {[p[2] for p in plan2c]}')

    # ============ 场景 2b：多句题只录成一句 -> 必须拒绝提交 ============
    print('=' * 78)
    print('场景 2b  多句题只录成一句时绝不能提交（用户实测：只读一句就提交）')
    print('=' * 78)
    driver2b, sents2b = build_sentence_page()
    h2b = U.OralTaskHandler(driver2b, config)
    h2b._log = lambda _m: None
    h2b._shot = lambda _t: ''
    h2b._dump_text = lambda *_a, **_k: None
    h2b._dump_buttons = lambda *_a, **_k: None
    h2b._capture_screenshot = lambda _t: ''
    h2b._understand_task_vision = lambda *_a, **_k: None
    h2b._understand_task = lambda *_a, **_k: {'is_oral': True, 'task_type': 'read_along'}
    h2b._play_demo_audio = lambda target=0: True
    h2b._synth = lambda text, target=None: 2.0
    rec_tries = []

    def _record_only_first(el, _dur):
        rec_tries.append(cls_of(el))
        return len(rec_tries) == 1          # 只有第一次点击有效，其余全失败

    h2b._record_once = _record_only_first
    submitted2b = []
    h2b._submit_and_verify = lambda: (submitted2b.append(True), True)[1]
    with _fake_clock():
        ok2b = h2b.run('Language in use')
    check('多句题只录成 1 句时 run() 返回 False', ok2b is False, f'run() = {ok2b}')
    check('多句题缺段时绝不调用提交', submitted2b == [], f'提交次数 = {len(submitted2b)}')
    check('缺段会补录（尝试次数 > 句数）', len(rec_tries) > len(sents2b),
          f'录音尝试 {len(rec_tries)} 次 / 页面 {len(sents2b)} 句')

    # ================= 场景 3：讨论题误判（回归） =================
    print('=' * 78)
    print('场景 3  Role-play / 讨论题（无录音控件；左侧目录含 "Passage speaking"）')
    print('=' * 78)
    driver3 = build_discussion_page()
    h3 = U.OralTaskHandler(driver3, config)
    check('不把讨论题误判成口语任务（目录里的 "speaking" 不算信号）',
          h3.looks_like_oral() is False,
          f'looks_like_oral() = {h3.looks_like_oral()}；页面文本含 "Passage speaking" 但无录音控件')
    check('口语页仍然能被识别（对照）', h.looks_like_oral() is True,
          f'looks_like_oral() = {h.looks_like_oral()}')

    # ================= 场景 4：假麦克风输入文件必须被重置 =================
    print('=' * 78)
    print('场景 4  假麦克风输入文件（--use-file-for-fake-audio-capture）')
    print('=' * 78)
    if hasattr(U.UCampusBot, '_ensure_oral_input_wav'):
        wav = U.ORAL_INPUT_WAV
        # 伪造「上一次运行残留的那段长语音」
        import wave
        os.makedirs(os.path.dirname(wav), exist_ok=True)
        with wave.open(wav, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b'\x00\x00' * 16000 * 10)      # 10 秒
        U.UCampusBot._ensure_oral_input_wav()
        try:
            with wave.open(wav, 'rb') as w:
                dur = w.getnframes() / float(w.getframerate() or 1)
        except Exception as e:
            dur = -1.0
            print(f'         读取失败: {e}')
        check('启动时把残留的长录音重置为 3 秒静音（否则麦克风先放上一题的语音）',
              abs(dur - 3.0) < 0.2, f'重置后时长 {dur:.2f} 秒')
    else:
        check('存在 UCampusBot._ensure_oral_input_wav()', False, '方法不存在')

    # ================= 场景 5：Unit test 口语页（start -> 准备倒计时 -> 录音键）===
    print('=' * 78)
    print('场景 5  Unit test 口语页（真实失败页 2-8 Passage speaking）')
    print('=' * 78)
    driver5, _mic5 = build_unit_test_page(with_record=False)
    h5 = U.OralTaskHandler(driver5, config)
    check('只有 start 按钮时也认得出是口语任务（旧版判为「非录音任务」交回主流程）',
          h5.looks_like_oral() is True, f'looks_like_oral() = {h5.looks_like_oral()}')
    check('准备阶段没有录音键（符合真实页面）', h5._pick_record_button() is None,
          f'_pick_record_button() = {h5._pick_record_button()!r}')
    if hasattr(h5, '_find_start_button'):
        sb = h5._find_start_button()
        check('能找到 start 按钮并点它进入准备阶段',
              sb is not None and 'start' in ((getattr(sb[1], 'text', '') or '').lower()
                                             + cls_of(sb[1]).lower()),
              f'text={getattr(sb[1], "text", "")!r} class={cls_of(sb[1])!r}' if sb else '没找到 start 按钮')
    else:
        check('存在 _find_start_button()', False, '方法不存在 -> 永远卡在准备阶段')

    driver5b, mic5b = build_unit_test_page(with_record=True)
    h5b = U.OralTaskHandler(driver5b, config)
    check('倒计时走完后能挑到真录音键',
          h5b._pick_record_button() is not None and
          'button-record' in cls_of(h5b._pick_record_button()[1]),
          f'挑中 {cls_of(h5b._pick_record_button()[1]) if h5b._pick_record_button() else None!r}')
    check('能读出准备/录音倒计时（用于判断何时开始录）',
          h5b._countdown_text() == '01:46', f'{h5b._countdown_text()!r}')
    if hasattr(h5b, '_extract_reading_text'):
        r5 = h5b._extract_reading_text()
        check('能从 .sentence-container 抓到朗读原文', DENMARK[:50] in (r5 or ''),
              f'{(r5 or "")[:60]!r}')
    driver5b.body_text = '答题小结\n87分\n共1道题，主观题1道\n主观题已作答 (1/1)\n继续学习'
    check('提交后能读回得分', h5b._read_score() == 87, f'{h5b._read_score()!r}')

    # ================= 场景 6：纯听力/示范页（必修 Practice-1）=================
    print('=' * 78)
    print('场景 6  纯听力/示范页（无作答控件，播完即完成；19:34 日志里「总共回答 0 题」）')
    print('=' * 78)
    if hasattr(U.AISolver, '_complete_media_task'):
        import threading
        drv6 = build_listening_page()
        solver = U.AISolver.__new__(U.AISolver)
        solver.driver = drv6
        solver.stop_requested = threading.Event()
        played = []
        solver._media_probe = lambda: [{'idx': 0, 'duration': 58.38}]
        solver._play_media = lambda idx: (played.append(idx), True)[1]
        states = iter([{'cur': 1.0, 'dur': 58.38, 'paused': False, 'ended': False},
                       {'cur': 30.0, 'dur': 58.38, 'paused': False, 'ended': False},
                       {'cur': 58.3, 'dur': 58.38, 'paused': False, 'ended': True}])
        solver._media_state = lambda idx: next(states)
        with _fake_clock():
            ok6 = solver._complete_media_task('Practice-1')
        check('纯听力页会真的把音频播完（旧版只下载转录、从不播放）', ok6 is True,
              f'返回 {ok6!r}')
        check('播放的是页面上的 audio 元素', played == [0], f'played={played}')
        solver._media_probe = lambda: []
        check('没有媒体时不会误判为完成', solver._complete_media_task('x') is False)
    else:
        check('存在 AISolver._complete_media_task()', False,
              '方法不存在 -> 纯听力页永远 0 题，必修做不完')

    # ================= 汇总 =================
    bad = [r for r in RESULTS if not r[1]]
    print('=' * 78)
    print(f'共 {len(RESULTS)} 项检查，通过 {len(RESULTS) - len(bad)} 项，失败 {len(bad)} 项')
    if bad:
        print('失败项：')
        for name, _ok, detail in bad:
            print(f'  - {name}  ({detail})')
    print('=' * 78)
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())