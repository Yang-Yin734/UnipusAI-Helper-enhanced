# UnipusAI-Helper

<p align="center">
  <img src="images/1.png" alt="UnipusAI-Helper" width="900" />
</p>

<p align="center">
  基于 Selenium、Fluent UI 与 OpenAI 兼容接口的 U 校园 AI 版刷课工具
</p>

<p align="center">  
  <img alt="GUI" src="https://img.shields.io/badge/gui-Fluent_UI-2FA572">
  <img alt="Browser" src="https://img.shields.io/badge/browser-Selenium-43B02A">
  <img alt="AI" src="https://img.shields.io/badge/api-OpenAI%20Compatible-111111">
  <img src="https://img.shields.io/badge/license-AGPLv3-blue.svg" alt="License">
</p>

原 `UnipusAI_Plus` 项目已彻底重构为 `UnipusAI-Helper`。

## 简介

`UnipusAI-Helper` 是从早期 `UnipusAI_Plus` 重构而来的桌面版工具，当前版本为 `3.9.24`，主程序为 `UnipusAI_Helper.py`，配置编辑器为 `config_editor.py`，界面为 Fluent 风格。项目重点在于更稳定的 GUI 体验、多任务的批量处理、单页面的手动处理。

> ### ⚠️ 先读这一节：它现在还不完善
>
> 完整清单见 **[`LIMITATIONS.md`](LIMITATIONS.md)**（对应当前版本，逐条给了实测数字）。三件最要紧的事：
>
> 1. **录音题拿不到稳定 95+**。整段朗读的实测天花板是 **89~91**（把平台自己的示范音频当麦克风输入也只有 90 分），逐句跟读 90~98，短句（`at school`、`fruit and vegetables`）长期卡 90~94。Unit 4/5/6 目前仍有 9 条停在 89~94.8。
> 2. **已截止单元的成绩改不了**。Unit 1（10-15）、Unit 2（10-29）、Unit 3（11-12）已过期，提交不计分，脚本默认也不勾选它们。
> 3. **它依赖平台页面结构**。单元节点索引、`u2/u2g2/u2g9/u2g337` 起始页、`.pc-task`/`.pc-tab-row` 等 class 都是硬编码，平台改版就要重写；录音题还依赖 Edge 的假麦克风与"窗口不在屏幕外"这一前提。
>
> 一句话：**它是"有人看着跑、需要联网、需要大模型 API 的自动化助手"，不是离线一键完成器。**

> **本仓库是二次开发版（衍生作品）**
>
> 上游原仓库：[**YSJohnson/UnipusAI-Helper**](https://github.com/YSJohnson/UnipusAI-Helper)
> 本仓库在原作者代码的基础上做了大量稳定性修复与功能扩展（口语/录音任务、学习记录复核刷分、截止时间识别、CDP 直连调优、离线回归测试等），原仓库仍是这套工具的设计与主体实现来源。所有新增代码同样以 **AGPLv3** 发布；如需原版，请优先使用上面的上游链接。
>
> 另参考：命令行 Rust 实现 [UnipusAI](https://github.com/Zzj-klwgxdz/UnipusAI)（作者 [Zzj-klwgxdz](https://github.com/Zzj-klwgxdz)），本项目的登录态处理与解析思路有参考其做法。

### 与原仓库的差异（增量摘要）

| 方向 | 本仓库新增 |
| --- | --- |
| 口语/录音题 | 真实指针事件点击录音键、`button-start` 倒计时解锁、示范音频当麦克风输入、句首垫静音抵消录音器启动延迟 |
| 分数复核 | 抓学习记录（Ant Design 表格按单元展开）、低于阈值自动重做、平台取最高分 |
| 单元闸门 | 读「学习截止时间」弹窗，已截止/锁定单元自动屏蔽，不再白跑 |
| 稳定性 | 弹窗遮罩复查、单任务超时、浏览器会话自愈、静态审计（裸 except / 无 timeout 子进程 / 裸 input） |
| 工具链 | CDP 直连（`cdp.py`）、`ensure_scores.py` 一键复核、`review.py` 题型分派、离线回归（`test_*.py`） |

---

## 特性

- GUI 控制台：显示任务清单、运行状态、实时日志和调试开关。
- 双模式处理：支持“扫描任务列表”批量处理，也支持“快速处理当前页”。
- 多题型处理：支持单选、多选、填空、写作、选词填空、拖拽排序、下拉选择、词汇测试、听力填空、听力选择、视频选择、视频任务、视频弹窗题、词汇闪卡、Self-check 词汇勾选、My voice 文字作答。
- 音视频辅助：支持本地 Whisper 转写。
- 环境检查：启动时检查 Edge、FFmpeg、网络和运行环境。
- 配置编辑器：提供独立 GUI 编辑器，减少手动修改 JSON 出错的概率。

---

## 使用方法

```powershell
git clone <本仓库地址>
cd UnipusAI-Helper-enhanced
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe config_editor.py
.venv\Scripts\python.exe UnipusAI_Helper.py
```

仓库里**不含** `config.json`——第一次用 `1-首次配置.bat` 会从 `config.example.json` 复制一份出来，再打开配置界面填你自己的账号与 API Key。

如果系统没有 `py` 命令，可将创建虚拟环境的命令改为 `python -m venv .venv`。先运行配置编辑器生成 `config.json`，保存后再启动主程序。

**中途想停下**：双击 `0-停止运行.bat`（桌面也放了一份）。它会停掉本项目所有 python 任务、`msedgedriver`、以及用本项目 profile 启动的 Edge，并释放 `logs\edge_profile` 的锁——不会动你自己开的 Edge 窗口。主程序被强停后如果再启动报 `Chrome instance exited`，也是这个脚本负责清掉残留锁。

### 六个入口

| 脚本 | 用途 |
| --- | --- |
| `1-首次配置.bat` | 第一次用：检查 Python、从模板生成 `config.json`、打开配置界面 |
| `2-启动刷课.bat` | 正常刷课（GUI，含口语任务与单元闸门） |
| `3-自检.bat` | 离线自检（52 项口语/提交回归 + 进度识别回归），不联网、不碰账号 |
| `4-复核刷分.bat` | 抓学习记录 → 对低于阈值（录音类 95 / 其他 100）的题重做 |
| `5-一键刷分.bat` | 复核刷分 + `--all-units`（把所有未截止且有低分/未做的单元依次跑完） |
| `0-停止运行.bat` | 立即停掉所有相关进程并释放浏览器 profile 锁 |

如需跳过环境检查：

```powershell
.venv\Scripts\python.exe UnipusAI_Helper.py --skip-check
```

---

## 配置说明

项目使用 `config.json` 作为本地配置文件，建议使用配置编辑器而不是手动修改。

```json
{
  "username": "",
  "password": "",
  "url": "https://uai.unipus.cn/sso/index.html?service=https%3A%2F%2Fucloud.unipus.cn%2Fhome",
  "api_key": "",
  "base_url": "",
  "model": "",
  "max_tokens": 8192,
  "temperature": 0.3,
  "token_full": "",
  "debug_mode": false
}
```

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `username` | 是 | U 校园 AI 版账号，用于自动登录 |
| `password` | 是 | U 校园 AI 版密码，用于自动登录 |
| `url` | 否 | 登录入口，留空或保持默认值即可 |
| `api_key` | 是 | 大模型接口密钥 |
| `base_url` | 是 | OpenAI 兼容接口地址，例如 `https://api.siliconflow.cn/v1` |
| `model` | 是 | 接口支持的模型名称 |
| `max_tokens` | 否 | 最大 token 数，保持配置编辑器生成的默认数值即可 |
| `temperature` | 否 | 生成温度，保持默认数值即可 |
| `token_full` | 否 | 认证兜底；支持旧版完整 `__token` JSON 或 U校园 5.0 的 JWT，正常登录时留空 |
| `debug_mode` | 否 | 是否开启调试日志，默认 `false` |

---

## 使用指南

1. 配置好基础信息，启动主程序并等待环境检查完成。
2. 程序会自动打开浏览器并执行登录流程。
3. 如果遇到验证码或人机验证，需要在浏览器中手动完成。
4. 系统就绪后，控制台显示系统就绪即为登录成功。

![Task Processing](images/4.png)

5. 先在浏览器点击 `我的课程` -> `选择你要刷的课程`，打开到展示教程目录的页面。

![Task Processing](images/5.png)

6. 可点击“扫描任务列表”，脚本会自动扫描所有单元所有任务并展示出来，你可以自行选择需要刷的任务，或一键选择所有必修任务。

![Task Processing](images/6.png)

7. 点击 `开始处理选中任务` 即可批量全自动处理选中任务。

8. 或者手动打开需要做的某一个页面，进入到题目页面，点击“快速处理当前页”，脚本则只做当前页面。

![Task Processing](images/7.png)

9. 做完后脚本会在延迟几秒后自动提交。  
这是为了模拟真人的思考时间，避免用时过短引起怀疑。  
控制台会提示当前页面处理完毕并自动提交作业。

![Task Processing](images/2.png)

![Task Processing](images/3.png)

---

## 新版 ipublish 播放器教材

`新农科大学英语` 这类 course-v3 教材已完成初步适配，感谢 [Miku196](https://github.com/Miku196) 提供的账号。

支持的题型：

| 题型 | 播放器标记 | 处理方式 |
| --- | --- | --- |
| 单选 / 多选 | `single_choice_group` / `multiple_choice_group` | 按选项字母点击 |
| 判断 | `true_false_group` | 点击 T / F |
| 填空 | `fill_blanks_group` | 按空号写入 `input`（支持一个组里多道小题、多个空） |
| 选词填空 | `fill_blanks_choice_group` | 从候选词中选择后写入 |
| 下拉填空 | `fill_blanks_dropdown_group` | 点开空位抓取候选列表后交给模型选择，按文本精确点选 |
| 简答 / 翻译 / 写作 | `short_answer_group` / `translation_group` / `writing_group` | 写入文本作答框 |

会跳过并提示的题型：口语录音（`oral_personal_state_group`）、附件上传
（`multi_media_upload_group`）、连线匹配（`text_match_group`）、小组讨论（`discussion_group`）。
纯阅读材料（`rich_text_read_group`）不答题，但会作为上下文提供给模型。

使用方式与旧版一致

---

## 口语 / 录音任务（v3.6.1 / v3.6.2 修复）

口语题走 `OralTaskHandler`：合成语音 → 浏览器伪装麦克风 → 点录音 → 提交。
页面结构分四种，处理方式不同：

| 结构 | 页面特征 | 朗读内容 |
| --- | --- | --- |
| A 逐句跟读 | 每句一个 `.oral-study-sentence` + 自己的录音键 | 屏幕上的那一句 |
| C 段落朗读 | `.oral-paragraph-container` 一段短文 + **一个共享录音键** | 屏幕上的那段原文 |
| B/D 回答类 | 只有共享录音键 / 文本框，没有现成原文 | 大模型按题目要求组织口语回答 |
| E 限时口语（Unit test） | `.p-oral-aloud` → `.button-start` → 准备倒计时 → 录音键才出现 | 屏幕上的那段原文 |

v3.6.0 在结构 C 上的三个致命问题（已修）：

1. **只认 `.oral-study-sentence`** —— Passage speaking 的容器是 `.oral-paragraph-container`，逐句配对恒为 0，
   于是被判成「回答类」，让大模型对着整页文本（含左侧目录、播放器时间轴）编了一段感想，
   录进去的根本不是屏幕上的短文。
2. **取 `rec_items[0]` 当录音键** —— 页面里含 `record` 的可点元素有 6 个，其中 5 个是容器
   （`record-sentence-container` / `record-button-group` / `record-button-wrap` / `ucomp-recorder`），
   点容器不会开始录音。真正的按钮是 `.record-icon.button-record`。
3. **整页文本判题型** —— 左侧目录里本来就有 `Passage speaking`、`Listening and speaking`，
   用整页 `innerText` 匹配关键词会把讨论题、听力题统统误判成口语题，进去白等 20 多秒再被模型否掉。

配套修复：

- 「先听」步骤不再被跳过：`Directions: Listen to the passage then read it aloud` 的页面会先播示范音频，
  等它放完（上限 80 秒）再录。
- 语速自适应：按示范音频时长（`01:20` → 80 秒）留 8% 余量反算 edge-tts 语速，避免超时或被截断。
- 录音用「点开始 → 轮询停止键 → 点停止 → 等回放出现 `<audio src>`」代替固定 `sleep`，
  React 换节点也不会再抛 `StaleElementReferenceException`。
- 提交后轮询「下一题 / 评分 / 提交按钮消失」确认真的交上去了，不再点完就结束。
- 假麦克风输入文件 `logs/oral_input.wav` 每次启动重置为 3 秒静音；
  旧实现只在文件不存在时生成，上一次运行的长录音会残留，新会话一开录音先冒出上一道题的声音。
- 视觉模型调用失败一次后本运行内不再重试，避免每题白等一次超时。

### v3.6.2：必修任务「永远做不完」的两类页面

**① 纯听力 / 示范页（`Practice-1`、`Practice-3` 那种）**

页面上没有任何 `input` / `textarea` / 选项，只有 `audio` + `.btn-play` + 一个「我知道了」弹窗。
完成条件是**音频完整播放一遍**（前端据此上报 `course_progress`）。旧版把它当普通题目交给解析器，
一秒钟都没播，日志里永远是「没有匹配的策略 → 找到 0 个可见题目 → 总共回答 0 题」，任务就一直停在「未开始」。

现在解析器找不到题目且一题未答时，会退到 `AISolver._complete_media_task()`：探测页面上所有可见的
`audio` / `video`，点 `.btn-play`（点不动就直接 `play()`），轮询播放进度直到 `ended` 或
`currentTime >= duration` 才算完成，然后继续下一个任务。

**② 限时口语页（`Unit test` 里的 `Passage speaking`）**

进页面只有一个 `start` 按钮，点它之后进入 `.oral-aloud-paragraph-count-down` 的**准备倒计时**
（实测 110 秒），倒计时走完 `.record-icon.button-record` 才渲染出来。旧版在准备阶段就判
「无可点录音控件」→ 交回主流程，任务永远做不了。

现在 `run()` 先 `_find_start_button()` 点 start、`_wait_record_unlock()` 轮询等录音键，再走正常录音流程；
提交后还会从答题小结里读回得分（`_read_score()`）。

> `.record-icon.button-record` 只响应真实指针事件：`element.click()` 和
> `execute_script('arguments[0].click()')` 都点不动它（进度环纹丝不动、录出 0 秒音频）。
> 所以脚本里所有点击统一走 `_real_click()`（`ActionChains` 优先，合成事件兜底）。

离线自检（不启浏览器、不调 API、不花钱，纯假 DOM 回归）：

```bat
4-自检.bat
```

或

```bash
.venv\Scripts\python.exe UnipusAI-Helper\diagnose_oral.py
```

退出码 `0` = 全部通过（当前 47 项）。覆盖：录音键挑选、段落原文抓取与去噪、朗读内容来源、
示范时长解析、语速换算、录音开始/停止次数、提交校验、`looks_like_oral` 误判、假麦克风文件重置、
限时口语页的 start / 倒计时 / 得分回读，以及纯听力页的「播完即完成」。

口语相关新增配置（写在 `config.json`）：

| 字段 | 说明 |
| --- | --- |
| `oral_enabled` | 是否启用口语/录音题自动作答，默认 `true` |
| `vision_model` | 可选，多模态模型名，用于「看」截图判断题型；留空则走行为探测 |
| `vision_api_key` / `vision_base_url` | 视觉模型单独的密钥与地址，留空复用 `api_key` / `base_url` |

---

## 低分自动复核刷分（v3.7.0）

学习记录里低于 90 分的题会自动定位、判题型、重做、提交。整套逻辑在 `review.py` / `review_all.py`，主程序本身不参与（避免和刷课流程抢浏览器）。

### 三步

```bash
python fetch_scores.py --json scores.json     # 抓学习记录的全部分数
python review_all.py --dry-run --limit 3      # 只看定位和题型判定
python review_all.py --threshold 90           # 真跑
```

外层多了一个 `5-复核刷分.bat`，双击即可跑完「抓分 → 预告 → 重做 → 复查」四步。

### 题型判定表

| 页面特征 | 判定 | 处理脚本 |
| --- | --- | --- |
| 有填空框 | 视频/音频填空 | 转录 → `redo_fill.py` |
| 有 2 个以上选项 | 听力选择题 | 下载音频 → Whisper → 模型选 → `redo_quiz_ai.py` |
| 有 2 个以上逐句容器 | 逐句跟读 | `sentence_loop.py` |
| 有录音键、无逐句容器 | 整段朗读 | `redo_passage.py --target <示范时长>` |
| 只有 audio/video、无作答控件 | 纯听力 | 播完即完成 |

### 刷分的两个物理前提

1. **浏览器假麦克风**：Edge 必须带 `--use-file-for-fake-audio-capture=logs\oral_input.wav` 启动，wav 内容就是这段话的 TTS 合成音。
2. **句首垫 1.3 秒静音**：录音器点击后有约 1.2 秒启动延迟，不垫静音就会丢掉句首，完整度直接掉到 80 分以下。`lead=1.3` 是所有脚本的默认值。

### 已知限制

- **平台取历史最高分**，重做只抬不压，可以放心反复提交。
- **已提交的部分朗读题会锁定**：`.record-icon.button-record` 消失后再也无法重录。
- **已提交的选择题会进只读解析页**，同样无法重做。
- Unit 3 之后的单元在课程里是锁定的，脚本不会去碰。

实测（Unit 2 八条低分题）：6 条刷到 90+，2 条因平台锁定停在 81.8 / 75。

---

## 达标刷分（v3.8.0）

学习记录里低于及格线的题会被反复重做，直到满足下表的硬指标：

| 类别 | 目标 |
| --- | --- |
| 非录音类（听力选择 / 视频填空） | 100 分 |
| 录音类（逐句跟读 / 整段朗读） | ≥ 95 分 |

平台只记历史最高分，所以重试不会把已经拿到的高分刷低。

### 一键启动

桌面上的 `一键刷分.bat` 会自动：检查 Edge（没开就启动并登录）→ 检查登录态（掉线自动重登）→ 跑 `ensure_scores.py`。

命令行等价写法：

```bash
python ensure_scores.py              # 所有单元，最多三轮
python ensure_scores.py --unit 2     # 只刷第二单元
python ensure_scores.py --dry-run    # 只看哪些题没达标，不动手
```

### 主程序内建复核（v3.8.0）

不用额外跑脚本：`2-启动刷课.bat` 刷完所有任务后会自己做两件事。

1. **每个单元结束时**读一次学习记录，把低于 95 分的题打印出来（只读，不打断正在刷的课程）。
2. **全部任务结束后**自动调用 `ensure_scores.py`，把不达标的题按「试错取最高」重做到达标，再退出。

三个配置项（`config.json`，都有默认值）：

| 键 | 默认 | 说明 |
| --- | --- | --- |
| `auto_review` | `true` | 关掉就完全不复核，退回 v3.6.x 的行为 |
| `review_target_rec` | `95.0` | 录音类目标分 |
| `review_target_other` | `100.0` | 非录音类目标分 |

复核开始前主程序会先关掉自己的浏览器再交给脚本接管（两个进程不能同时驱动同一个 Edge），登录态存在 `logs\edge_profile` 里，不会被清掉。

### 它是怎么干活的

1. 抓学习记录，列出所有低于 100 的题
2. 逐条导航到该题（目录节点 → 主 tab → 子任务）
3. 探测题型 → 录音类按 95、其他按 100 定目标
4. 没达标就换语速重录（`-12% / -8% / -15% / -5%`，逐句跟读换算成 0.88~0.95 倍速）
5. **每次尝试后重新抓学习记录查这条题的分数**（页面上句级分数一离开就消失，只有学习记录是准的）
6. 一轮跑完再复核，没达标的进下一轮

### 三类页面的重做能力（实测）

- **录音类可以无限重做**：重新进入该节，录音键会回来。
- **客观题提交后变成只读解析页**：选项只剩展示态，不能再改。所以选择题 / 填空必须在第一次提交前答对。提交后仍可用 `quiz_key.py` 把「正确答案」抠出来留档。
- **录音类的天花板约 94~95 分**：TTS 合成音 + 句首垫静音这套方案的极限，再往上要换音色或真人录音。

### 配套小工具

```bash
python quiz_key.py --save                  # 从解析页抠出正确答案串
python redo_quiz_ai.py --answers CABD      # 用已知答案直接重交（跳过转录，几秒完成）
python sentence_loop.py --only 0,2,3,4 --min-score 97   # 只重录指定句
```

---

## 任务状态识别修复（v3.9.5）

### 问题一：所有课程都被标成「已做」

`progress.py` 原来这样判断：

```python
if '已完成' not in state and '完成' not in state:
    return 'undone'
```

**「未完成」这三个字里就含「完成」**，所以第二个条件永远是 False，
148 条 `state='未完成'` 的记录全部掉进「已完成」分支 —— 界面上每个任务都打勾，
看起来像全做完了。

修法：先排除否定词，再看肯定词。

```python
NOT_DONE_WORDS = ('未完成', '未开始', '未学习', '未解锁', '已锁定', '锁定',
                  '未作答', '未参加', '未提交')

def entry_done(entry):
    state = str((entry or {}).get('state') or '').strip()
    if any(word in state for word in NOT_DONE_WORDS):
        return False
    return ('完成' in state) or ('complete' in state.lower()) or ('done' in state.lower())
```

### 问题二：Unit 1 的已完成必修识别不出来

`fetch_scores.py` 抓学习记录时，用一句 JS 把**所有**单元行的展开按钮
（`[class*=iconLayout]`）全点了一遍。但它是 **toggle**：表格默认已经把
Unit 1 展开着，盲点一下就把 Unit 1 **折叠**了 —— Unit 1 的 30 条任务
一条都没抓到，界面上于是显示「学习记录里没有这条任务」，已完成的必修
被当成没做重复跑。

修法：逐个展开，每点一个都核对表格行数，折回去了立刻点回来。

```python
def expand_all_safely(drv):
    total = drv.execute_script("return document.querySelectorAll('[class*=iconLayout]').length;")
    for i in range(total):
        before = drv.execute_script(JS_ROW_COUNT)
        drv.execute_script(JS_EXPAND_ONE % i)
        time.sleep(1.2)
        after = drv.execute_script(JS_ROW_COUNT)
        if after < before:                 # 这一下是「折叠」，点回来
            drv.execute_script(JS_EXPAND_ONE % i)
            time.sleep(1.2)
            print(f'  单元 {i + 1}: 原本已展开，保持展开')
```

另外加了覆盖校验：单元汇总显示「已完成」但一条任务都没抓到时，直接告警 ——
不修的话整单元都会被当成没做。

```
[警告] 这些单元的学习记录显示已完成，但一条任务都没抓到：
  - Unit 1College life: Challenges and opportunities
  说明该单元没展开成功。重跑本脚本，或手动展开后再用 --no-expand。
```

界面上也会同步提示（`_progress_tip` 里的「该单元的学习记录没有抓全」）。

### 问题三：单元号全变成 Unit 1

旧的两级 Tab 扫描路径没有 `_unit_idx`，`int(tab.get('_unit_idx', 0)) + 1`
全部默认成 1；任务名又直接拿拼好的 `display`（`"  [必修] Unit2 - #1 - Practice-1"`）
去匹配学习记录，必然落空。

修法：单元号从 `display` 里用 `Unit\s*(\d+)` 解析，任务名取 ` - ` 之后那段。

### 配套的两个离线回归

```bat
python test_progress.py   # 构造数据 + 真实 scores.json 双段体检
python test_expand.py     # 模拟「Unit1 默认已展开」的表格，验证不会被点折
```

`test_progress.py` 的关键断言：

- `state` 含 `未完成/未开始/已锁定/未作答` 的一律判 undone（10 种写法逐个测）
- 真实数据里「`state` 含‘未完成’却被判成已完成」的条数必须为 **0**
- 无 `_unit_idx` 时单元号从 display 解析（Unit1/2/3/8 四个用例）
- `Passage` 有精确匹配就只返回精确的 1 条，`News report` 无精确才前缀展开 2 条
- `missing_units` 算法：单元汇总有状态但 tasks 里没该单元 → 报缺失
- 默认勾选：`done_ok`/`done_low` 不勾，`undone`/`unknown` 勾上

当前真实数据体检结果（修复后重新抓取）：

```
单元 1 Unit 1College life: 原本已展开，保持展开     ← 修复前这里被点折了
单元 3 … 已展开（83 → 119 行）        …  单元 8 … 263 → 299
展开后表格 299 行

学习记录：共 227 条，达标 62，低分 12，未做 153
PASS  「未完成」没有一条被判成已完成
PASS  低分项 1-2 iExplore 1 / Language in use = 85.0（目标 95）
PASS  低分项 1-8 Unit test / Passage speaking = 80.0（目标 95）
覆盖完整：每个有进度的单元都抓到了任务
```

修复前是 198 条、`missing_units = [1]`（整个 Unit 1 的 30 条任务一条都没抓到）；
修复后 227 条、`missing_units` 为空。如果你看到自己的 `missing_units` 不为空，
跑一次 `4-复核刷分` 重新抓取即可。

## 默认勾选规则（v3.9.7）

### 现在的默认行为

扫描完目录后，**只勾这三样同时满足的任务**：

1. **必修**（选修一律不勾）
2. **没做过**（学习记录里是「未完成 / 未开始」或查不到）
3. **没过截止时间**（单元没截止、也没被锁定）

工具栏三个按钮的语义：

| 按钮 | 行为 |
|---|---|
| `未做` | 重置为「必修 + 未做 + 未截止」 |
| `低分` | 在已选基础上追加「必修 + 已完成但分数没达标」 |
| `全选` / `清空` / `仅必修` | 保持原样（`仅必修` 会勾上过期的必修，用来强行重做） |

### 为什么要把截止时间算进去

平台规则（进任务时弹窗原话）：

> 学习截止时间已过，你可以继续学习，但本次提交得分不计入学习成绩。
> 本单元学习时间：2026-09-24 至 2026-10-15

也就是说截止后**做题不白做，分数不进成绩**。所以默认不勾——否则脚本会花一小时把 Unit 1 全部重刷一遍，成绩一个字都不变。

### 截止时间从哪来

课程页和学习记录页的 DOM 里**没有**这个字段（`_js/probe_deadline.js` 实测 `hits` 为空），只出现在进入任务时的弹窗里。所以新增 `deadlines.py`：

```bat
python deadlines.py --scan     # 逐个单元点进第一个任务，读弹窗，写 logs\deadlines.json
python deadlines.py --show     # 只看已有缓存
python deadlines.py --scan --force   # 忽略缓存全部重探
```

- 每个单元读一次即可（截止时间是单元级的）
- 缓存 6 小时内有效，界面每次扫描会调 `deadlines.load()` 读它
- 目录节点带 `pc-menu-micro-lock` 的直接判为锁定，不去点（点了也不跳）
- 缓存不存在时不报错，按「未截止」处理——宁可多跑一次，也不漏掉还能做的必修

实测结果（2026-11-05）：

```
单元 1: 2026-10-15 已截止 必修
单元 2: 2026-10-29 已截止 必修
单元 3: 2026-11-12 可做 必修
单元 4: 2026-11-26 可做 必修
单元 5-8: 已锁定（pc-menu-micro-lock）→ 视为不可做
```

界面上会显示成：

```
Unit 1 (30 个任务 / 23 必修 / ✓28 ⚠2 ○0)
    ⏰ 本单元已截止（2026-10-15），提交也不计入成绩，默认不勾选
    1-1 iPrepare   ⏰已截止
```

### 相关函数

`progress.py`：

- `should_select(status, include_done=False, is_required=True, expired=False)` —— 规则就这一处，界面和测试都调它
- `annotate_tabs(..., deadlines=None)` —— 就地写 `_expired` / `_locked` / `_deadline`
- `decorate(display, status, score, expired=False, deadline='')` —— 过期渲染成 `⏰已截止（日期）`

`test_progress.py` 覆盖：选修不勾、已截止不勾、低分模式只勾必修、`annotate_tabs` 的 `_expired` / `_deadline`、`decorate` 的截止文案。


## 已截止任务自动屏蔽（v3.9.8）

截止后仍然能作答，但提交的分数不计入学习成绩 —— 留着这些任务只会占地方、误勾选。现在它们直接从任务列表里消失。

| 行为 | 说明 |
|---|---|
| 默认屏蔽 | `logs\deadlines.json` 里判定为「已截止」或「单元已锁定」的任务，扫描后**不进列表** |
| 计数透明 | 状态栏显示「显示 N 个任务…已屏蔽 M 个已截止/锁定任务」，日志也照实报 |
| 想看随时看 | 工具栏勾上「含已截止」，被屏蔽的任务立刻回到列表（灰字 + ⏰ 标注 + 「提交也不计入成绩」提示），默认不勾 |
| 勾选规则不变 | 即使勾出来也不会被默认勾中（`should_select` 对 `expired` 一律返回 False） |

实现落在 `progress.visible_tabs(tabs, include_expired=False)` —— 纯函数，返回 `(可见下标列表, 被隐藏数量)`，GUI 只负责渲染，方便离线回归。

`test_progress.py` 新增 5 条断言：默认屏蔽、屏蔽后列表里不含过期项、勾「含已截止」后全部可见、空列表不炸、全部过期时列表为空。

## 导航死锁与只读空转修复（v3.9.11）

### 症状一：想跳 Unit 3，脚本永远停在 Unit 2

日志反复打印 `导航到 Unit 3 没生效（现在 Unit 2），第 N 次重试`，三次重试全失败，`ensure_scores.py` 报 `定位[1]: FAIL`，整条任务被跳过。用户看到的现象就是「脚本卡死、迟迟做不出来」。

**根因**：内容页是 React 17+，事件委托挂在 root 容器上。CDP 的 `Input.dispatchMouseEvent` 派发的是不可信事件，React 合成事件系统不响应；`element.click()` 同样无效。四种点法全部实测无效：

| 尝试 | 结果 |
|---|---|
| `idxclick '.pc-slider-menu-node' 23` | hash 不动 |
| `click 1270 524`（节点中心） | hash 不动 |
| `element.click()` | hash 不动 |
| **调 `__reactProps$xxx.onClick`** | **立刻跳到 `u3/u3g78/...`** ✅ |

修法：`review_all.JS_CLICK_SECTION` 按文本找节点、检查 `.pc-menu-micro-lock`、直接调 React 的 `props.onClick`，兜底才回退坐标点击。

改完复测：`定位[1]: OK tab=Passage speaking sub=Passage speaking`，连续 4 次成功。

### 症状二：已提交的口语题被反复重做，每次白等两分钟

`3-8 Passage speaking` 91 分想刷到 95，重进页面 `records=0`（录音键和提交按钮都没了）—— 平台已经把它转成只读解析页。以前脚本硬跑满 4 次尝试，每次等待一两分钟，纯烧时间。

修法（`ensure_scores.py`）：

```python
if kind in ('passage', 'sentences') and not info.get('records'):
    print('   本题已提交，页面只读（录音键与提交按钮都不在了），跳过')
    continue
```

实测从「4 次 × 2 分钟」降到 40 秒跳过。

### 一并修的第三个问题：`--rate -12%` 子进程根本没启动

`ensure_scores.py` 用 `cmd += ['--rate', rate]` 传语速，argparse 把负数开头的 `-12%` 当成另一个选项，直接 `error: argument --rate: expected one argument` 并 exit 2 —— 子进程什么也没干，4 次「尝试」全空转。改成 `cmd.append('--rate=' + rate)`。

现在每次尝试的完整输出会落到 `logs\fix_<节号>_<任务名>_try<N>.log`，排查子进程问题先看它。
## 启动失败修复（v3.9.6）

### 症状

双击 `2-启动刷课.bat`，界面还没出来就退出，窗口只剩：

```
selenium.common.exceptions.SessionNotCreatedException: Message: session not created:
Chrome instance exited. Examine ChromeDriver verbose log to determine the cause.
按任意键退出...
```

### 原因

`logs\edge_profile` 是持久化 profile，**同一个目录同一时间只能被一个浏览器实例占用**。

`fetch_scores.py`、`login_auto.py`、`cdp.py`、`4-复核刷分`、`5-一键刷分` 都是用同一个
profile 起 Edge 的，跑完不一定会关掉浏览器。它一旦还挂在后台：

- profile 里的 `Lockfile` / `SingletonLock` 没释放
- selenium 新建会话时 Edge 直接退出 → `Chrome instance exited`

### 修法

`UCampusBot._start_edge()` 在设置 `--user-data-dir` 之后多了一步
`_release_profile_if_busy(profile_dir)`：

1. 用 `Get-CimInstance Win32_Process` 找出命令行里带该 profile 路径的 `msedge.exe`，只杀这些
   （**不会碰你自己开的浏览器**，它们的 profile 是默认的 `User Data`）
2. 删掉 `SingletonLock` / `SingletonCookie` / `SingletonSocket` / `Lockfile`
3. 等 2 秒让文件句柄释放，再交给 selenium

释放过就会打印一行 `已释放上次残留的浏览器 profile`，然后正常启动。

> 这个修复对发布版同样生效：别人装好后先用 `4-复核刷分`，再开 `2-启动刷课`，不会再撞这个错。

## 界面与稳定性（v3.9.0）

### 扫描结果直接标出「做过 / 没做」

扫描课程目录后，每个任务后面都会带上学习记录里的状态，并按状态着色：

| 标记 | 含义 |
| --- | --- |
| `✓100` | 已完成且达标（绿色） |
| `⚠72.6 需重做` | 已完成但分数没到目标（橙色） |
| `○未做` | 学习记录里还没完成（灰色） |
| 无标记 | 学习记录里查不到这条（新解锁，或学习记录没刷新） |

单元标题也会汇总：`Unit 2 (30 个任务 / 23 必修 / ✓22 ⚠5 ○3)`。

**默认只勾「没做过」的任务**，已经做过的一律不勾，避免重复跑。工具栏两个按钮按需追加：

- `未做`：把勾选重置成「只选未完成」
- `低分`：把「已完成但低分」的题追加勾上，用来刷分

状态来自 `scores.json`（学习记录）。没有这个文件时界面照常可用，只是所有任务都按「未做」勾选；
跑过一次 `一键刷分.bat` 或 `fetch_scores.py` 就会有。

离线自检：`python test_progress.py`。

### 为什么以前老是「找不到录音键 / 题型 unknown / 未找到子任务」

这些报错其实**不是逻辑错，而是太早读页面**：

1. 题目正文在 iframe 里异步渲染，打开后要 **20~45 秒**才出现。固定 `sleep(9)` 读到的永远是空页面。
   现在 `review.detect(ws, timeout=45)`、`review_all.wait_counts()`、`sentence_loop.wait_ready()`
   全部改成轮询到真的渲染出内容再继续。
2. `sentence_loop` 原来在同一个 JS 循环里对每句 `scrollIntoView` 再取坐标，句子之间互相滚动，
   坐标全部错位 → 点空 → 「录音 8 秒、回放 0 秒、得分空」。
   现在坐标改成 `JS_POS` **一句一次**地取，并等滚动动画结束后再读一遍。

### 语音质量的两个新开关

`demo_rec.py --norm --ar 48000`：

- `--norm`：`loudnorm` 把响度拉到 -16 LUFS（音量偏小会被发音评测扣准确度）
- `--ar 48000`：对齐页面 `getUserMedia` 报的采样率，少一层重采样

## 浏览器「假死」自愈（v3.9.12）

### 症状

脚本跑着跑着就不动了：Edge 明明开着、教程目录也能翻，但

- 「学习记录」一直显示「加载中」，一行表格都不出来
- 导航点了没反应、日志里反复「导航到 Unit 3 没生效（现在 Unit 2）」
- 整轮复核跑完一条任务都没做，看着像死锁

### 真正的原因

不是代码死锁，是**浏览器到 `ucloud.unipus.cn` 的连接被卡死了**：页面里所有
XHR / `fetch` 都永远停在 pending，既不返回也不报错。实测证据：

```js
// 页面里发一个请求，30 秒都不 resolve
await fetch('/api/tla/courseStudy/courseList', {credentials:'include'})   // 一直挂着
// 同一条 URL 用 PowerShell 请求，20 毫秒就回 401
Invoke-WebRequest https://ucloud.unipus.cn/api/tla/courseStudy/courseList → 401
```

所以页面「看起来正常」但拿不到任何数据。软刷新、`Page.reload(ignoreCache)`
都救不回来，**只有把 Edge 进程杀掉重开才行**。

### 现在的处理

新增 `net_health.py`，用一发带超时的探针请求判断连接是不是活的：

```python
net_health.probe()          # True=连接正常；False=假死
net_health.ensure_healthy() # 假死就自动 stop → start → 重新登录，然后再探一次
```

接入点：

- `fetch_scores.py` 开头先探一次，假死就重启浏览器再抓（`--no-health` 可跳过）
- `ensure_scores.py` 的 `ensure_edge()` 里，页面已就绪但仍探测失败时自动重启

### 顺带修掉的两个「白跑」

| 问题 | 现象 | 修法 |
|---|---|---|
| 学习记录没渲染出来也照样写盘 | `scores.json` 被写成 0 条，界面随后把所有任务判成「没做过」，全量重刷 | 解析结果 < 50 条时**拒绝写盘**并说明原因（`--force` 可强写），写盘前自动备份 `scores.json.bak` |
| 拿「有分数的条数」当健康指标 | 227 条任务里只有 58 条带分数，阈值 120 永远不达标 → 每轮白重抓一次（多花 3 分钟） | 改判「任务总条数」≥150，日志直接打「227 条任务，其中 58 条有分数」 |

## 没做过的任务与选择题准确率（v3.9.13）

### 「第四单元根本没动」的真因

`ensure_scores.py` 解析学习记录时，把**分数列是 `-` 的行直接丢弃**了。
学习记录里「没做过」的任务恰恰没有分数，于是它们永远进不了候选列表——
Unit 4 的 21 条未完成任务就这么被跳过了整个学期。

现在改成按 `state` 判断：`未完成 / 未开始` 的行一律进候选（分数按 0 算），
只有「已完成但没有评分项」（纯听力、`iPrepare`）才跳过。没做的会排在最前面。

### 选择题不再假设「每题 4 个选项」

`redo_quiz_ai.py` 原来用 `for i in range(0, len(options), 4)` 切题，
遇到 10 个选项的页面（3 题：3+3+4）会把最后一题整组丢掉，
还会把两道题的选项混进同一个 prompt，结果只答对零头。

现在按 DOM 分组：每个 `.option` 向上找最近的、恰好含 2~6 个 `.option` 的祖先当作一道题，
**一题一问**（附该题自己的题干），最后再按分组点选。实测：

```
[3/4] 3 道题 / 12 个选项
  第 1 题 -> B
  第 2 题 -> D
  第 3 题 -> D
[3/3] 提交结果: 得分=100 已出小结=True
```

### Whisper 默认换 small

`base` 听数字、人名经常出错，而填空题的答案就是这些细节（`1,077` / `2,000` / `488 meter`）。
`transcribe_media.py --model` 与 `WHISPER_MODEL` 环境变量都能改，默认已改为 `small`；
同一进程内会复用已加载的模型权重。

### 三个「看起来像卡死」的收尾

| 现象 | 原因 | 处理 |
|---|---|---|
| 一轮跑完一条都没动 | 推理型模型的思维链也计入 `max_tokens`，`max_tokens=200/600` 被思维链吃光，正文返回空串 → `解析失败` | 从 400 起翻倍重试到 6400，每次打印 `finish_reason` |
| 提交后还反复重试 3 次 | 客观题/填空题提交即转「只读解析页」，提交按钮消失，重试全靠空转白等 | 输出里出现「只读 / 没找到提交按钮」就收手 |
| 出错后窗口一直挂着等人按键 | 崩溃分支里是裸 `input("按任意键退出")`，后台运行时永久阻塞 | 非交互式（`stdin` 不是 tty）改成 3 秒后 `exit(1)` |

## 发布版整理与配置界面补齐（v3.9.14）

### 新增 `脚本总览.md`

一页看完整个项目：五个入口各自干什么、支持哪些题型、口语题的技术底牌、
平台侧规则、文件地图、故障对照表、已知限制。发出去的发布版里也带这份，
给别人用时先看它，比翻这整篇 README 快得多。

### 配置界面补上新字段

`config_editor.py` 之前只能改账号 / API / 模型 / 温度，而代码里早就有了
口语开关和刷分目标分，导致这些选项只能手改 `config.json`。现在补上：

| 字段 | 界面标签 | 默认 |
|---|---|---|
| `oral_enabled` | 处理口语录音任务 | 勾选 |
| `auto_review` | 跑完后自动复核并重做未达标任务 | 勾选 |
| `review_target_rec` | 录音类目标分 | 95 |
| `review_target_other` | 其他类目标分 | 100 |
| `vision_model` / `vision_api_key` / `vision_base_url` | 视觉模型三件套（留空即跳过截图理解） | 空 |

`_on_save` 里的布尔键改成 `BOOL_KEYS = ("debug_mode", "oral_enabled", "auto_review")` 统一处理，
两个目标分按 float 解析并带默认值兜底。

### 发布包同步范围

只带运行必需的东西：五个 bat 入口、主程序、界面、配置编辑器、抓分与刷分工具链、
`_js` 探针、`images`、`README-FIRST.txt`、`脚本总览.md`、`README.md`、`MEMORY.md`、
`config.example.json`、`requirements.txt`、`LICENSE`。
**不带** `config.json`、`scores.json`、`logs/`、录音、截图、`__pycache__`，也不含任何账号 / API Key。

## 题型适配投稿


我本身能接触到的教材有限 能适配的教材题型也有限 所以不能保证所有题型都适配 目前已知新视野大学英语1 2 3册是基本全部适配 新农科大学英语完成初步适配 其他教材可能会出现不适配的情况。

如果你遇到暂不支持的新题型/新教材 可以在 issue 中投稿页面结构 或者是联系我的邮箱私信发送账号密码（我会在最小范围内使用 这也是最快最高效的方法） 我会在有可复现材料时优先适配 也将会帮助项目变得更加完善。

材料越完整，越容易适配；只有一句“这个题型不支持”的 issue 无法判断页面结构 将被作为无效 issue 关闭。

---

## 致谢

感谢优秀的开源土壤。
感谢 [UnipusAI](https://github.com/Zzj-klwgxdz/UnipusAI) 项目作者 [Zzj-klwgxdz](https://github.com/Zzj-klwgxdz)。这是纯命令行 + 原生 HTTP 实现的 Rust 版 U 校园 AI 版刷课脚本。  
感谢原作者提供的强大解析器框架与思路，特别是其针对 U 校园 AI 版登录认证状态的处理机制。

---

## Star⭐ 承蒙厚爱

[![Star History Chart](https://api.star-history.com/svg?repos=YSJohnson/UnipusAI-Helper&type=Date)](https://www.star-history.com/#YSJohnson/UnipusAI-Helper&Date)

---

## 卡死与一键选择修复（v3.9.15 / v3.9.16）

真实反馈：`脚本总是卡在 2.2 无法进行`、`一键选择方案还是会出错`。查下来是三个独立的卡点叠在一起。

### 卡点 1：主程序完全不看截止时间

`process_selected_tabs` 以前无条件相信勾选列表 —— 只要列表里有它就去点。已截止的单元（Unit 1 截止 10-15、Unit 2 截止 10-29）平台允许进入但不计成绩，这类页面经常停在只读态，点进去就成了无底洞。

现在每个任务进页面前先过一道闸：

```python
blocked = self._unit_blocked_reason(unit_idx)
if blocked:
    if unit_idx not in skipped_units:
        skipped_units.add(unit_idx)
        print(f"    {blocked}，跳过该单元全部任务")
    continue
```

判据来自 `logs/deadlines.json`（`expired` / `locked`）。缓存缺失时不再静默失效，启动批次时会打印一行提醒，告诉你先跑一次复核。

### 卡点 2：单任务没有超时（这是「卡住」的通用原因）

`_process_tab_with_accumulation` 是阻塞调用，页面一旦不响应（等录音键永不出现、只读页没有提交按钮、`wait_counts` 拿不到子任务），整批任务就停在这一条上。

新增 `TASK_TIMEOUT`（默认 900 秒，可用环境变量 `UCAMPUS_TASK_TIMEOUT` 改）与 `_run_with_timeout()`：任务放进守护线程跑，跑满就判 0 题、置停止位让内部尽快退出、然后继续下一条。

### 卡点 3：复核阶段把未解锁单元也当候选

`ensure_scores.expired_units()` 原来只读 `expired`，不看 `locked`；而 `deadlines.json` 里 Unit 5~8 根本没有记录。于是 Unit 5~8 那 100 多条「未完成」全成了候选，复核挨个点进去空等 —— 表现就是卡住不动。

两处补齐：

- 缓存里的 `locked` 也计入跳过集合
- 新增 `locked_units_from_scores()`：按平台的顺序解锁规则，学习记录单元汇总行里找**最后一个有进度的单元 N**，N 之后的一律当未解锁
- 缓存整个为空时，现场调一次 `deadlines.scan()` 再判断

实测效果（同一份 `scores.json`）：

| | 候选条数 | 落在哪些单元 |
|---|---|---|
| 修复前 | 130 | Unit 2 的 46 条 + Unit 5~8 的 100 多条 |
| 修复后 | 18 | 只有 Unit 3、Unit 4 |

### 一键选择的四处容错

1. `_on_select_undone` 里 `tab.get("_status")` 没有默认值 —— 状态缺失时 `should_select(None, …)` 恒为 False，任务静默不勾。改为 `tab.get("_status") or "unknown"`。
2. 没有学习记录时明确提示「全部必修按未做处理，先跑一次 4-复核刷分」，不再假装选中了一堆已做的。
3. 列表分组原来用 `display.split("Unit")[1]`，旧的两级 Tab 的 display 里根本没有 `Unit`，全掉进「其他」组且可能 IndexError；改用 `course_progress.unit_no_of_tab()` 统一解析（`_unit_idx` 优先，其次正则）。
4. **未解锁单元**（v3.9.16）：`deadlines.json` 里没有记录的 Unit 5~8，用 `ensure_scores.locked_units_from_scores()` 推断后并入，界面据此不显示、不勾选；`should_select()` 与 `visible_tabs()` 都把 `locked` 当成和已截止同级。主程序闸门 `_unit_blocked_reason()` 同样补上了这条推断，否则缓存的空白区照样会一条条磨。

顺手还修了一个反向错误：`annotate_tabs()` 以前在「学习记录里没有这条任务」时，拿**单元级**的「是否必修」去覆盖任务级标记，把 Unit 3 里的选修题（Unit project / Role-play）标成必修并勾上。现在只有扫描没给标记时才用单元级兜底。

### 回归

```bash
python test_guards.py     # 新增，19 项：跳过集合 / 缓存缺失降级 / 未解锁推断 / 闸门判定 / 屏蔽与不勾 / 必修标记不被覆盖 / 过期按日期实时判
python test_progress.py   # 原有
python test_expand.py     # 原有
```

---

## 稳定性补强（v3.9.17）

拿真实日志和真机跑出来的六个问题，逐个修掉。

### 1. `口语任务处理异常: tuple index out of range`（口语题直接放弃）

`logs\ucampus_2026-11-14_15-45-19.log` 里 Unit4 #2 Passage speaking 就死在这一行。原因：`_find_start_button()` 返回 `(idx, el)` 二元组，`run()` 里读的是 `start_btn[2]`。

- `_find_start_button()` 统一返回 `(frame_idx, el, label)`；
- `run()` 改成 `label = start_btn[2] if len(start_btn) > 2 else 'start'`；
- 异常分支不再只打 70 字符，`import traceback` 后把完整栈写进 `logs\oral_debug.log`（下次再崩能直接看到行号）。

### 2. 复核阶段「主窗口不动了」

以前 `subprocess.run(..., capture_output=True)` 要等整段复核跑完才有第一行输出，十几分钟零反馈。改为 `Popen` + 逐行转发，界面一直在出 `ensure_scores.py` 的真实进度；并加 `REVIEW_TIMEOUT`（默认 5400 秒，`UCAMPUS_REVIEW_TIMEOUT` 可调），超时强杀并提示手工跑 `4-复核刷分.bat`。

### 3. 截止时间只认缓存快照

`logs\deadlines.json` 是 11-06 抓的，Unit 3 写着 `deadline 2026-11-12 / expired false`。到 11-14 早已过期，缓存还说不算过期 —— 于是 Unit 3 仍被当成可做，白刷一个小时且不计成绩。

`deadlines.py` 新增 `is_expired()`，`load()` 返回前按当天日期重算每个单元的 `expired`，只有拿不到日期才退回缓存布尔值。实测今天：

```
unit 1 -> 'Unit1 已截止（截止 2026-10-15）'
unit 2 -> 'Unit2 已截止（截止 2026-10-29）'
unit 3 -> 'Unit3 已截止（截止 2026-11-12）'
unit 4 -> ''
unit 5~8 -> 'UnitN 未解锁'
```

### 4. 抓学习记录前不查网络，假死就空等 5 分钟

`refresh()` 现在先 `net_health.ensure_healthy()` 探一次页面响应（假死会自动重启 Edge 并重登），抓取超时从 300 秒收到 180 秒，并补上「打开学习记录页…」「抓取表格…」两行进度。

### 5. 题型不认识就直接跳过

`Thinking and speaking`、`Unit project`、`Role-play` 这类页面 `records>0` 但抓不到正文，`review.py` 判 `unknown`，以前直接 `跳过`。

- `unknown` 且有录音键 → 按口语类处理；
- 每道题**最后一次**尝试改用主程序 AI 引擎：`redo_task.py --no-nav`（14 个 Strategy + `OralTaskHandler`，含 AI 组织语言的分支）；
- `redo_task.py` 新增 `--no-nav`：页面已经由 `open_task()` 定位好，再 `get()` 一次会整页重载，hash 路由有时退回本节第一题，等于做错题。

### 6. 一键选择「勾了又没」

`_on_select_low()` 追加勾选低分题后，只要列表重排（勾「含已截止」、重扫、搜索）就按 `_include_low=False` 重算，低分题全部被取消勾选。现在 `_on_select_low` 置 `_include_low=True`、`_on_select_undone` 置 `False`，选择意图能复现。

### 实测（今天，Unit 4 为唯一可做单元）

```
已截止/锁定单元（提交不计成绩，本轮跳过）: Unit 1、Unit 2、Unit 3、Unit 5、Unit 6、Unit 7、Unit 8
需要处理的任务: 9 条（其中没做过的 5 条）
   4-2 Thinking and speaking 未做   4-3 Thinking and speaking 未做
   4-5 Unit project 未做            4-7 Role-play 未做
   4-8 Passage speaking 未做        4-4 Practice-2 88.7
   4-4 Practice-1 89.4              4-7 Passage speaking 90.0
   4-2 Language in use 92.2
```

---

## 稳定性加固（v3.9.18）

这一版针对「跑一晚上回来发现卡住/半途而废」做的静态 + 实机排查，共改六类：

| 风险 | 以前的表现 | 现在的行为 |
|---|---|---|
| 裸 `except:`（82 处） | 出错连 `Ctrl+C` 都吞掉，日志只有一行「异常」 | 全部收窄成 `except Exception:`，口语异常栈写进 `logs/oral_debug.log` |
| 裸 `input()`（6 处） | 环境检查/退出确认在 bat 重定向运行时永久挂起 | 统一走 `safe_input()`，非交互式直接返回默认值并打印提示 |
| 子进程无超时（8 处） | ffmpeg / ffprobe / 子脚本挂住 = 整批挂住 | `demo_rec` / `prep_wav` / `redo_oral` / `redo_sentences` / `review_all` / `fetch_scores` 全部加 `timeout=` |
| 导航无保护（4 处） | 会话失效直接抛异常终止 | `fetch_scores` / `redo_task` 的 `get()` 包 try，失败给明确处置建议 |
| 会话失效整批报废 | Edge 被关掉后只能重跑 | `AISolver._session_alive()` + `_recover_session()`：自动重启浏览器、重新登录、继续后面的任务 |
| 卡在某一节 | 单任务无超时 | `TASK_TIMEOUT`（默认 900 秒）+ `_run_with_timeout()`，超时判 0 题继续下一条 |

配套新增 `audit_ast.py`：用 AST 扫「子进程无超时 / 裸 input / `while True` 无出口 / 裸 except / 裸导航」，`python audit_ast.py` 有 HIGH 级问题直接返回 1。已接进 `3-自检.bat` 与 `test_guards.py`（现 28 项断言）。

```bash
python audit_ast.py      # 静态审计
python test_guards.py    # 闸门 + 稳定性回归
python test_progress.py  # 学习记录状态回归
python test_expand.py    # 表格展开回归
```

---

## 静默卡死排查与提交按钮兜底（v3.9.19）

实跑 Unit 5 时发现两类「明明在干活，界面却一动不动」的情况，都修了：

### 1. 子进程输出被缓冲，卡住时零日志
`review.run()` / `ensure_scores.sh()` 以前用 `subprocess.run(capture_output=True)`：子脚本跑多久，上层就沉默多久；真卡住时日志停在「第 1/4 次尝试」，看不出卡在哪一步。

| 位置 | 现在 |
|---|---|
| `review.run()` | `Popen` + 逐行 `print(flush=True)`，超时 `proc.kill()` |
| `ensure_scores.sh()` | 同上，同时把每行写进 `logs/fix_<节>_<任务>_tryN.log` |
| `sentence_loop.py` | 每句每步 `say()`：既刷屏也追加 `logs/sentence_loop.log` |

### 2. 一次下载卡 20 分钟
`sentence_loop` 逐句跟读要下示范 mp3，`download()` 的超时是 120 秒且无重试：CDN 一卡，三句 × 三次重试就能把一轮复核拖到 20 分钟以上（实测 16:48 起跑，17:22 还在第一句）。
现在 `download(url, path, timeout=25, retries=2)`，25 秒失败重试两次即放弃并记日志；`demo_rec` 的 ffmpeg 超时同时从 180 秒收到 90 秒。

### 3. 「提 交」按钮查一次查不到就放弃
页面上按钮渲染成 `提 交`（中间是全角空格），并且**题目出来之后还要 1~20 秒底部按钮才渲染**；`submit_current.py` 原来查一次、查不到就报「没有可点的提交按钮」，于是整题白做（5-2 News report 1 就是这样三次尝试全空转）。

现在 `submit_current.find_submit()`：
- 轮询最多 25 秒，等到按钮出现再点
- 文本归一化去掉 `\s \u3000 \u00a0`，接受 `提交 / 交卷 / 提交答案 / submit`
- 同时扫顶层 `document` 和同源 `iframe`
- 查不到时打印 `JS_DIAG`（当前 URL、选项数、可见按钮文本、页面尾部），不再是一句无信息量的报错
- 提交后轮询 16 秒等「答题小结 / 得分」渲染，再判断成败

修后同一条 5-2 News report 1：`提交后: {'score': '100', 'summary': True, 'hasSubmit': False}`。

### 回归
`test_guards.py` 扩到 **31 项**，新增第 9 组「不再有静默卡死的调用点」（下载短超时、失败重试、两处子进程实时转发、超时强杀、逐句日志、ffmpeg 超时上限）。

```bash
python audit_ast.py      # 静态审计
python test_guards.py    # 闸门 + 稳定性回归（31 项）
python test_progress.py  # 学习记录状态回归
python test_expand.py    # 表格展开回归
```

---

## 漏必修题与「老是跳到 2.2」（v3.9.20）

用户在 Unit 5 上发现：必修清单里明明还有条目「未完成」，脚本却像没看见；
界面上的页面还老是跳回 Unit 2 第 2 节。查下来是四个独立问题。

### 1. 切主 tab 用坐标点击，滚动/重排后就打空

`review_all.goto` 原本 `tap(tab.x, tab.y)` 点主 tab。实测 `idxclick '.pc-tab-view-container' 1`
连点两次 hash 都不动，页面仍停在 `Listening skills`，于是报「未找到子任务 passage 1-2」，
整条必修被跳过。

修法：新增 `JS_TAB_CLICK` / `JS_TASK_CLICK`，取节点 `__reactProps$*` 的 `onClick` 直接调用
（自身找不到就向上找 6 层父节点），坐标点击只作兜底。和 v3.9.11 修目录节点是同一招。

### 2. tab 顺序导致选错题

`5-8` 的 tab 是 `Passage speaking` 和 `Passage`，按数组顺序先命中前者，`--only 5-8/Passage`
实际跑到了 `Passage speaking` 上。修法：先找「tab 文本 == 任务名」的那个，其余排后面。

### 3. `media` 类型一律跳过 / 播放判超时

- `ensure_scores` 里 `kind in ('unknown','media')` 直接「没有评分项，跳过」。可 `Listening skills`
  （436.8 秒讲解）和 `Pronunciation skills`（230.3 秒示范）在学习记录里是必修「未做」——
  跳过就等于永远缺着。现在 `media + 未做` → 播放到结束，`unknown + 未做` → 交主程序 AI 引擎。
- `review.fix_media` 原来一进页面就读 `duration`，metadata 没加载时读成 0，于是用 30 秒兜底、
  90 秒后判「播放超时」——230 秒的视频永远播不完。现在先等 duration 可用（最多 20 秒）、
  点页面自己的播放按钮、暂停就再推一把，播完再等 8 秒让页面把进度上报。

### 4. 页面老跳回 2-2

`CONTENT_URL` 写死成 2-2 的 URL，所有「退回内容页重试」都跳那儿。现在新增
`review_all.content_url()` / `remember_page()`：导航成功就记下当前题目页到
`logs/last_page.json`，退回时回到最近那一页，没有记录才用默认入口。

### 命中实测（2026-11-25）

```
5-8 / Passage            失败 → 100 分，已完成
5-2 / Listening skills   「跳过」→ 已完成
5-4 / Pronunciation skills「跳过」→ 已完成
5-2 / Passage 1-2        失败 → 100 分，已完成（新增 redo_sort.py）
```

Unit 5 的 **22 条必修全部已完成**。

### 排序题：`redo_sort.py`

`.sortable-list-wrapper` 里「序号块 + 句子块」是并排的兄弟节点，直接把 children 当句子会把
`1.` `2.` 也算进去（模型照着序号排，答案就乱了）。所以先剔掉纯序号块，再把六句话交给模型
按时间/逻辑排序，然后用 CDP 鼠标事件做拖拽（拖着移动 14 步，每步 50ms），每拖一次重读顺序，
最多 3 轮。实测 5-2 Passage 1-2 排成 `E,B,A,D,F,C`，得 100 分。

---

## 录音题的分数上限与「遮罩盖回来」（v3.9.22）

### 结论一：整段朗读 ~90 是平台上限，逐句跟读能到 96

同一个页面同一段文字，换成不同输入源做对照（`voice_probe.py` / `tune_take.py` / `diag_accuracy.py`）：

| 输入 | 准确度 | 流利度 | 完整度 | 总分 |
| --- | --- | --- | --- | --- |
| edge-tts 各种音色（Guy / Ava / Andrew / Emma / Brian） | 89~90 | 76~82 | 96~99 | 88~91 |
| 页面自带 native 示范音频（母语者原声） | 89 | 82 | 97 | **90** |
| 逐句跟读（短句） | — | — | — | 92~98 |

母语者原声当麦克风输入也只有 90，说明这不是音色问题。可优化的只有两点：**尾部静音会被算成停顿**（录制时长卡在语音结束 +0.3 秒）、**语速别加速**（tempo 1.0 最稳，加速 2% 反而掉 3 分）。

### 结论二：`ant-modal-mask` 会在运行中被重新渲染回来

`4-2 Language in use` 曾五句全 0 分（`录音结果: 成功 0 / 失败 5`），而同一批参数在别的页面句级 96~98。`_js/diag_mask.js` 查出页面上盖着一层 `ant-modal-mask`（文本是「本单元学习时间：2026-11-26 截止 是否必修：必修」）——`dismiss()` 只在开头调过一次，弹窗被 React 重新渲染回来后，所有 CDP 坐标点击都落在遮罩上，录音键压根没被按到。

修法：新增 `demo_rec.ensure_clear(ws)`（先点「我知道了」，再查可见遮罩，还有就 `display:none` 隐藏，最多 3 轮），在 `sentence_loop.record_once()` 每句点击前、`redo_passage` 取正文前都调一次。**只要出现「点了没反应 / 录出 0 分 / 提交按钮点不动」，第一件事查 `.ant-modal-mask`**，别先怀疑音色或假麦克风。

### 结论三：整段朗读不要用「示范音频加速」

用页面自带示范音频时 `redo_passage.py --from-demo` 按**原速**录（`--target` 缺省 = 示范时长）。早期版本为了吃掉录音器 1.2 秒启动延迟而设成「示范时长 × 0.98」，实测 `5-4 Practice-2` 从 90 掉到 87。评分轮询也从 30 秒放宽到 80 秒——口语评分是异步的，`score=None` 会被上一级当成「没得分」白跑一轮。

### 高分优化实测（2026-11-26，Unit 4/5/6）

| 任务 | 优化前 | 优化后 |
| --- | --- | --- |
| 4-2 Language in use（5 句） | 92.2 | **94.4** |
| 4-4 Practice-1（12 句） | 89.4 | **94.7** |
| 4-4 Practice-2（6 句） | 88.7 | **93.3** |
| 6-4 Practice-1（5 句） | 94 | **94.8** |
| 单元小计 | U4 97.9 / U5 98.6 / U6 98.2 | **U4 98.5 / U5 98.6 / U6 98.3** |

Unit 4/5/6 的**必修全部「已完成」**，剩下的 9 条是录音类卡在 89~94.8（整段朗读 90 分上限 + 逐句个别短句 90~94），客观题全部 100。

---

## v3.9.24：把「不足」写进版本

这一版没有新功能。它做的是三件事：

1. **新增 [`LIMITATIONS.md`](LIMITATIONS.md)** —— 一份实事求是的清单：能力边界（录音题天花板、已截止单元、客观题一次机会、选修页不确定）、依赖项（Edge/ffmpeg/Whisper/大模型 API/网络）、运行期风险（VPN 导致 TLS 失败、离屏窗口禁采集、遮罩盖回来、长任务无断点续跑）、代码欠账（两套并行实现、硬编码节点索引、学习记录靠点展开、只有 4 个离线回归）、以及**已验证范围**（只有 Unit 4/5/6 与《新一代大学英语（提高篇）视听说教程 1》，Unit 7 未跑完、Unit 8 锁定）。
2. **README 顶部加了显式警告块**，不再让"能跑起来"被误读成"能跑完"。
3. **版本号、`脚本总览.md`、发行说明三处对齐**，发版说明里同样列出当前不足。

为什么值得单独发一版：前面 20 多个小版本都在修"某一类页面做不动"，但一直没有一个地方说明"哪些事情它永远做不到"。使用者踩到录音题 90 分就以为是 bug，实际是平台评分与 TTS 音源的物理差距；有人跑 Unit 1 发现提不了分，实际是截止日已过。把这些写清楚，比再修三个 bug 有用。

---

## License

本项目采用 **GNU Affero General Public License v3.0 (AGPLv3)**。  
你可以自由使用、修改和分发本项目，但任何修改版或衍生作品必须以相同的 AGPLv3 协议开源。即使是作为网络服务运行（SaaS），也必须向用户公开完整的源代码。

> [!WARNING]
> 本项目仅用于 Python 自动化、Web 页面交互、语音识别与大模型接口接入的学习研究。请遵守学校、课程平台和相关法律法规，不要将其用于违反平台规则或影响教学公平的用途。
