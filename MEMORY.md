# 脚本记忆 / Script Memory

> 这里记录「必须记住、否则会重复踩坑」的实机结论。改脚本前先读这一页。

## 一、分数复核规则（用户要求）

- 每次跑完刷课，都要去课程页的 **学习记录** tab 复查分数。
- **低于 90 分** 的任务要重做一遍（`fetch_scores.py` 会自动标出 `<-- 低于 90`）。
- **先看学习截止时间**：进入任务时弹出的 antd 说明框里写着
  `本单元学习时间：2026-09-24至2026-10-15`。
  截止时间已过的单元，**重做也不计分**（它自己会提示「本次提交得分不计入学习成绩」）。
  已知：Unit 1 截止 2026-10-15（已过，重做无意义）；Unit 2 截止 2026-10-29（有效）。

## 二、学习记录页（抓分数用）

- URL：`https://ucloud.unipus.cn/app/cmgt/resource-detail/20001351619`
- 两组 tab：上层「教程学习 / 作业 / 考核方案 / 综合成绩 / 学习报告 / 补充资源」，
  下层「教程目录 / 学习记录 / 讨论」。要点**最后一个**文本为「学习记录」的
  `.ant-tabs-tab-btn`。
- 数据是 antd Table（`tr.ant-table-row`），每行 5 个 `td`：
  `[名称, 状态, 时长, 分数, 操作]`。
- 行类型（靠 `parse()` 区分）：
  - 单元汇总行：`Unit 1College life...`，**有状态和分数**（同时是新单元的起点）
  - 节标题行：`1-2 iExplore 1: Listening and speaking`，无状态
  - 任务行：有状态 / 时长 / 分数
  - 任务名也可能叫 `Unit project`，所以判单元只能用 `^Unit\s+\d`，不能 `startswith('unit ')`
- **表格默认只展开 Unit 1**。单元行左侧的 `[class*=iconLayout]` 图标是 **toggle**：
  点一次展开（45 行 → 262 行），再点一次折回去。
  所以 `fetch_scores.py --no-expand` 用于「已经手工/上一命令展开好了」的情况。
- 推荐流程：
  ```powershell
  python cdp.py evalf _js\expand_all.js        # 展开全部单元（262 行）
  python fetch_scores.py --no-tab --no-expand --json scores.json
  ```

## 三、口语录音拿高分的唯一可靠做法（★ 关键结论）

**结论：用官方示范音频 + 首部垫静音，实测 92~97 分。**

### 为什么之前一直卡在 79 分

三道坎，全都要过：

1. **录音器有约 1.2 秒启动延迟**
   点「录音键」到真正开始采集之间约 1.2 秒。假麦克风在这 1.2 秒里照样在播，
   所以录音**从句子中段开始**，开头全丢 → 完整性判 0。
   → 解法：在 wav 的句子前面**垫 1.3 秒静音**（`ffmpeg -af adelay=delays=1300:all=1`），
   正好把这段延迟吃掉，录音起点落在句首。

2. **Chromium 每次新开麦克风流都从 wav 文件头开始读**
   所以「相位扫描」是白费力气（16 次扫描分数一模一样，`colors` 分布完全一致），
   而且**换 wav 不需要重启 Edge**，改完文件下一次点录音就生效。

3. **用 edge-tts 合成音上限只有 79 分**
   语速、音色怎么调都上不去。改用**题目自带的示范音频**（`.question-audio.audio-origin`
   里 `audio` 的 `src`，形如
   `https://ucontent.cdn.unipus.cn/edx/course-v1:Unipus+ngce_vl_tg1+2018_09/resource/audio/<hash>_96k.mp3`）
   当假麦克风输入，配合上面第 1 条，直接 92~97 分。

### 落地脚本

```powershell
# 单句：用示范音频 + 垫静音
python demo_rec.py --url "<内容页URL>" --index 0 --demo-url "<示范mp3>" --lead 1.3 --pad 1.0
# 已经录过一次、只想补录某句（不重启 Edge）
python demo_rec.py --url ... --index 3 --demo-url ... --lead 1.3 --no-restart
# 批量（逐句跟读题，5 句）
python redo_sentences.py --url "<内容页URL>" --start 0
```

参数含义：
- `--lead 1.3`：句首垫静音，抵消录音器启动延迟（核心）
- `--pad 1.0`：句尾也留一点静音，避免循环接回句首造成重复
- `--tempo 1.0`：不改语速；示范音频本身语速就是标准
- `--no-trim`：不裁首尾静音（需要保留示范音频原始段落时用）

### 实测数据（2-2 Language in use，5 句，2026-10-22）

| 句 | 示范音频时长 | 得分 |
|----|------------|------|
| 1 | 5.16s | 97 |
| 2 | 6.00s | 92 |
| 3 | 4.17s | 95 |
| 4 | 4.34s | 92 |
| 5 | 4.87s | 95 |

整题从 **79.4 → 94.2**，单元小计 84.1 → 84.8。

## 四、内容页关键选择器

- 主 tab：`.pc-tab-row .ant-col`（Listening skills / Passage / Conversation / News report 1 / News report 2）
  —— **只能 CDP 坐标点击**（DOM `click()` 和 selenium ActionChains 都无效）
- 子任务 tab：`.pc-header-tasks-container .pc-task`
- 目录树：`.pc-slider-menu-node`（64 个：0-7=Unit1，8-15=Unit2，16-63=Unit3-8 全锁 `.pc-menu-micro-lock`）
- **`1-2` 的 `Language in use` 和 `Thinking and speaking` 在 `Conversation` 主 tab 下的第 3、4 个 `.pc-task`**
- 逐句跟读（结构 A）：`.oral-study-sentence` × N，每个内含
  `.score_layout`（得分）/ `.question-audio.audio-origin`（示范音）/ `.ucomp-recorder > .record-icon.button-record`（录音键）/ `.question-audio.audio-replay`（回放）
- 录音状态**不体现在 class 上**，永远 `record-icon button-record`；判定是否真在录，
  只能 hook `navigator.mediaDevices.getUserMedia` 看有没有被调用
- 提交按钮：文本去空格后等于 `提交` 的 `.btn`；有未作答项时会弹
  `.ant-modal-confirm`「还有N道题没有作答，确认要提交吗？」——**先补录，别点确定**
- **全屏遮罩 `.ant-modal-wrap` 会吃掉所有 CDP 点击**，干活前先清弹窗

## 五、工具清单

| 脚本 | 用途 |
|------|------|
| `cdp.py` | 原生启动 Edge（9222）+ CDP 客户端；`start/stop/tabs/nav/eval/evalf/idxclick/shot` |
| `demo_rec.py` | 用示范音频录一句（本页第三、四节的核心实现） |
| `redo_sentences.py` | 逐句跟读题批量重录 |
| `fetch_scores.py` | 抓学习记录、标出 <90 分 |
| `submit_current.py` | 点「提 交」并回报结果 |
| `scan_phase.py` / `rec_try.py` | 相位扫描实验用（已证明无效，保留作纪念） |
| `prep_wav.py` | 文本 → 假麦克风 wav（edge-tts），含 `find_ffmpeg()` |
| `scan_outline.py` | 扫目录，列必修/未完成 |
| `diagnose_oral.py` | 离线自检（47 项），改口语代码后先跑这个 |
| `review.py` | **万能单页修复器**：判题型 → 分派到对应脚本 → 回报得分 |
| `review_all.py` | **一键复核**：读 scores.json → 逐个定位低分页 → 调 review.py |
| `test_review.py` | 题型判定回归（5 个已知页面，改 detect 后必跑） |
| `redo_quiz_ai.py` | 听力选择题：下载音频 → 转录 → 模型选 → 点选提交（`--answers CABD` 可覆盖） |
| `redo_fill.py` | 视频/音频填空重做（`--answers-file` 传答案 JSON） |
| `redo_passage.py` | 整段朗读重做（`--url --target <秒>`） |
| `sentence_loop.py` | 逐句跟读批量重做（每句重载页面） |
| `transcribe_media.py` | 只转录音频/视频 |

## 六、踩坑速查

- `pwsh` 里 `python -c "..."` 会被 PowerShell 吃掉双引号 → 一律写成 `_js/xxx.js` + `cdp.py evalf`
- `Runtime.evaluate` 不接受顶层 `return`，必须包 IIFE
- PowerShell `>` 重定向是 UTF-16LE，python 读要 `| Out-File -Encoding utf8`
- selenium 启动 Edge 会覆盖 `--remote-debugging-port`，attach 9222 必须用原生启动
- `Start-Process -ArgumentList` 传含空格路径要自己加引号，否则路径被拆开

## 七、自动复核低分（v3.7.0 刷分体系）

### 三步跑完
```bash
python fetch_scores.py --json scores.json     # 抓学习记录全部分数
python review_all.py --dry-run --limit 2      # 先看定位和题型判定对不对
python review_all.py --threshold 90           # 真跑：定位 + 重做 + 提交
```
依赖 9222 上的 Edge：`python cdp.py start <url>`；掉登录后 `python cdp.py evalf _js\login.js`。

### 题型判定（`review.py` 的 `JS_DETECT`，按优先级从上到下）
| 特征 | 判定 | 处理 |
|---|---|---|
| `blanks > 0` | 视频/音频填空 | 转录 → `redo_fill.py` |
| `options >= 2` | 听力选择题 | 转录 → 模型选 → `redo_quiz_ai.py` |
| `sents > 1` | 逐句跟读 | `sentence_loop.py`（每句重载 + lead 1.3） |
| `records > 0` | 整段朗读 | `redo_passage.py --target <示范时长>` |
| `audios/videos > 0` | 纯听力 | 播完即完成 |

### 关键规则
- **平台取历史最高分**：重做只抬不压，可放心多次提交。
- **Unit 1 已过截止（2026-10-15）重做不计分**；Unit 2 截止 2026-10-29 前有效；Unit 3-8 全锁。
- **锁定检测**：`.record-icon.button-record` 消失 = 朗读题已提交锁定（2-4 Practice-2 停 81.8）；出现「正确答案」且无提交按钮 = 选择题锁定（2-8 Conversation 停 75）。两种在 `review.py` 里直接跳过。
- 提交弹「还有 N 道题没有作答」→ **先补录，别点确定**。
- 播完不等于得分：2-4 Practice-2 播完仍 81.8。
- `sentence_loop.py` 的 `record_once` **必须先 `sleep(dur)` 再点停止**，漏了只录到 0.5 秒。

### 实测成绩（Unit 2 八条低分，6/8 达标）
`2-2 Language in use 94.2`、`2-3 Viewing-2 100`、`2-4 Practice-4 90`、`2-6 News report 1 100`、`2-7 Passage speaking 90`、`2-8 Passage speaking 90`；平台锁死的两条：`2-4 Practice-2 81.8`、`2-8 Conversation 75`。

### 回归测试
`python test_review.py` —— 5 个已知页面的题型判定，5/5 通过。改 `JS_DETECT` 或分派逻辑后必跑。

## 八、达标刷分（v3.8.0，用户定的硬指标）

### 验收线
| 类别 | 目标 |
|---|---|
| 非录音类（听力选择 / 视频填空） | **100 分** |
| 录音类（逐句跟读 / 整段朗读） | **≥ 95 分** |

平台只记历史最高分，所以随便重试，不会把高分刷低。

### 唯一入口
```bash
python ensure_scores.py                # 全部单元，最多 3 轮
python ensure_scores.py --unit 2       # 只第 2 单元
python ensure_scores.py --dry-run      # 只看候选（低于 100 的都会列出来）
python ensure_scores.py --limit 1      # 本轮只做 1 条
```
桌面已放 `一键刷分.bat`（位于发布目录或桌面均可），会自动检查 Edge（不通就 `cdp.py start`）、检查 sso 掉线（自动 `_js/login.js`），然后跑 `ensure_scores.py`。

### 每题的判定流程
1. `refresh()` 抓学习记录，列出所有 <100 的题
2. `open_task()` 回内容页 → 目录节点 → 主 tab → 子任务
3. `review.detect()` 定题型 → 录音类目标 95，其他目标 100
4. 不达标就换语速重试（`RATES = -12% -8% -15% -5% -18%`，逐句跟读换算成 `tempo 0.88 / 0.92 ...`）
5. **每次尝试后重新抓学习记录查这条题的分数**（页面上的句级分数重进就消失，只有学习记录权威）
6. 一轮做完再复核一遍，没达标的进下一轮

### 重做能力的真实边界（实测）
- **录音类可以无限重做**：重新进入该节，`.record-icon.button-record` 会回来（`_js/state.js` 显示 `records=6 submit=true readonly=false`）。
- **客观题提交后只读**：`2-8 Conversation` 重进后 `readonly=true submit=false`，选项变展示态，`redo_quiz_ai --answers` 会报「没找到提交按钮」。所以客观题**必须在第一次提交前就答对**；提交后只能靠 `quiz_key.py` 抠出正确答案留档，若平台允许重做再用 `--answers` 一次交满分。
- **录音类的天花板约 94~95**：edge-tts 合成音 + 句首垫 1.3 秒静音，实测句级稳定 92~95，再往上需要换音色或真人录音。
- **Unit 1 已过截止（2026-10-15），重做不计分**。

### 客观题抠答案（提交后才能用）
```bash
python quiz_key.py --save      # 点 .item-wrong/.item-right 切解析态，抠「正确答案：X」
python redo_quiz_ai.py --answers CABD
```
`redo_quiz_ai.py` 给了 `--answers` 就跳过下载 + Whisper + 模型，几秒即可重交。

### 单题微调
```bash
python sentence_loop.py --only 0,2,3,4 --min-score 97 --retries 2   # 只重录指定句，逐次放慢
python review.py --type passage --rate=-15%
```
## 九、主程序内建复核（v3.8.0，用户 m01976 要求「拓展 2-启动刷课.bat」）

规则不是另开入口，而是长在 `UnipusAI_Helper.py` 里：双击 `2-启动刷课.bat` 刷完所有任务后自动复核。

- `Config` 新增三字段：`auto_review`(默认 true)、`review_target_rec`(95.0)、`review_target_other`(100.0)，`from_json` 同步读取；`config.json` 与 `config.example.json` 都已补上。
- `AISolver._unit_scores_check(unit_idx)`：换单元前用当前 selenium 会话读一次学习记录，打印低于 95 的题（只查不做，避免中途抢浏览器打断刷课）。
- `AISolver._review_and_redo()`：`process_selected_tabs` 末尾调用。先 `driver.quit()` 让出浏览器（selenium 独占调试端口，CDP 9222 抢不到），再 `subprocess.run([sys.executable, ensure_scores.py, '--target-rec', ..., '--target-other', ...])`，登录态在 `logs\edge_profile` 里不会丢。
- `ensure_scores.py` 新增 `ensure_edge()` + `_login_if_needed()`：Edge 没开就 `cdp.py start` 拉起，页面停在登录页就自动跑 `_js/login.js`。**判断登录页必须用子进程读 `document.body.innerText`**——复用旧 ws 会在 Edge 刚启动时读到空白页，导致后面全部 `定位: FAIL 目录节点不存在`。
- 实测（2026-10-23）：`--dry-run` 正确列出 5 条低分；`--limit 1` 真实跑完一轮 4 次尝试，每次都能 `定位: OK` + 读回 94.2，链路无异常。
- **已知天花板**：TTS 假麦克风在逐句/整段题上稳定停在 81.8~94.2，换语速（-5%~-18%）不改变分数；要冲 95+ 只能换更自然的音色或真人录音。客观题（听力选择 / 视频填空）由答案驱动，可以稳定 100。

## 十、按单元推进（sweep_unit.py，v3.8.1）

`ensure_scores.py` 只处理「有分数但不达标」的题；没做过的题它不管。补一个 `sweep_unit.py`：

```bash
python sweep_unit.py --unit 3 --dry-run   # 列出该单元未完成任务
python sweep_unit.py --unit 3             # 挨个做完
python sweep_unit.py --unit 3 --limit 4   # 只做前 4 条
```

- 数据源 `scores.json`，筛 `state` 里没有「已完成」的行；`task` 字段要剥掉「 必修 / 选修」后缀。
- 每题走 `ensure_scores.open_task()` 定位 → `review.detect()` 判题型 → 子进程跑 `review.py --type <kind>`。
- **每题必须用子进程**：`sentence_loop/review` 内部会 `Page.navigate` + 重新 `cdp.connect()`，在同进程里复用旧 ws 会 `OSError: socket closed`。
- `review.py` 的 `--rate` 值要写成 `--rate=-12%`，`['--rate', '-12%']` 会被 argparse 当成选项报 `expected one argument`。
- `ensure_scores.open_task()` 每次 nav 后必须单独判断是否被踢到 sso（内容页有独立 CAS 会话）：`if 'sso.' in cur and 'login' in cur: _login_if_needed(); goto_url(CONTENT_URL)`，否则整轮都是「目录节点不存在（no node）」。
- `3-1 iPrepare` 这种节没有 `.pc-task` 子任务，`review_all.goto` 会报「未找到子任务」，直接跳过即可。
- 实测（2026-10-23 / Unit 3）：quiz 100 分、media 播完即完成、sentences 4/5 句（最好 93）。blanks 题可能下载失败（`downloaded 2355 bytes` + `moov atom not found` = 下到的是 HTML 错误页，需要 UA/Referer）。

### `--engine ai`：交给主程序的 14 个 Strategy

`review.py` 只认四类页面（选项 / 填空 / 逐句 / 整段）。Unit 3 里的「排序题（把 6 个句子排成对话）」「News report 的 8 空填空」它都做不动，这时换主程序的解析器：

```bash
python sweep_unit.py --unit 3 --engine ai --limit 3   # 先试 3 条
python sweep_unit.py --unit 3 --engine ai             # 整单元
```

- `run_fixer(..., engine='ai')` 走 `redo_task.py --url <当前页>`：selenium attach 到 9222，直接复用 `UnipusAI_Helper.QuestionParser` 的 14 个 Strategy（Sorting / BankedCloze / StandardChoice / FillIn / ...）。
- 实测 2026-10-23：`3-2 Conversation-2` 排序题 AI 给出 `B D A C F E` 并提交成功；`3-2 News report 1` 8 空填空（four meters wide / 1,077 / four centimeters thick / 2,000 / 500 to 600 …）一次填完提交成功。
- 两条路都走子进程：单题里的 socket 断、页面重载都隔离开，不拖垮整轮。

## 十一、报错与低分的两个真根因（v3.9.0 修，2026-10-29）

### 根因 1：题目正文在 iframe 里异步渲染，要 20~45 秒

打开/切换题目后，先出来的是外壳（左侧目录 + 顶部 tab），正文要 20 秒以上才渲染。
任何「打开就判题型 / 点完就找元素」的写法都会得到 `sents=0 / tabs=0 / tasks=0`，于是报：
`题型=unknown`、`未找到子任务 xxx`、`找不到录音键`、`定位: FAIL`。

实测（2-2 Language in use，`open_task` 后每 3 秒轮询一次 `sents`）：

```
poll0 sents=0 → poll1 0 → poll2 0 → poll3 0 → poll4 0 → poll5 0 → poll6 0 → poll7 sents=5
```

修法（三处都改成轮询，不再用固定 `sleep`）：

| 位置 | 函数 | 说明 |
|---|---|---|
| `review.py` | `detect(ws, timeout=45)` | 轮询到 `classify(info) != 'unknown'` 才返回 |
| `review_all.py` | `wait_counts(ws, 'tabs'/'tasks', timeout)` | 点完目录节点等 tab 栏、点完 tab 等子任务列表 |
| `sentence_loop.py` | `wait_ready(ws, timeout=45)` | 重载后等到真的查出句子再动手 |

调用方记得传超时：`review.detect(ws, timeout=45)`（`ensure_scores.open_task` 已改）。

### 根因 2：批量取坐标 → 全部错位

`sentence_loop` 的 `JS_SENTS` 原来在 `forEach` 里对**每句**执行 `scrollIntoView` 再取 rect，
每次滚动都会移动其它句子，最后返回的坐标全基于「最后一次滚动」的状态，点下去自然打空
（表现：录音 8 秒、回放 0 秒、得分空）。2-4 Practice-2 六句里三句 0 分就是这个原因。

修法：`JS_SENTS` 只取文本 / 示范 mp3 / 分数；坐标改用 `JS_POS % idx` **一句一次**地取，
并 `sleep(0.55)` 等滚动动画结束再读第二次（`pos_settled`）。

### 顺带加的语音质量选项

`demo_rec.to_wav(..., norm=False, ar=16000)`：

- `norm=True` → `loudnorm=I=-16:TP=-3:LRA=11`，音量偏小会被发音评测扣准确度；
- `ar=48000` → 对齐 `getUserMedia` 报的 `sampleRate: 48000`，少一层重采样。

命令行对应 `--norm` / `--ar 48000`。

## 十二、图形界面的章节完成状态（v3.9.0）

`progress.py` 把学习记录 `scores.json` 翻译成任务状态，GUI 直接用：

- 三态：`done_ok`（已完成且达标）/ `done_low`（已完成但低分）/ `undone`（未做）/ `unknown`（记录里没有）
- 每个任务后面直接标出来：`✓100`、`⚠72.6 需重做`、`○未做`，并按状态着色（绿 / 橙 / 灰）
- 单元标题汇总：`Unit 2 (30 个任务 / 23 必修 / ✓22 ⚠5 ○3)`
- **默认只勾「没做过」的**，已做的一律不勾（`progress.should_select`），避免重复跑
- 工具栏新增两个按钮：「未做」只勾未完成、「低分」追加勾选低分题（刷分用）
- 状态栏会写清楚：`发现 N 个任务：达标 X、低分 Y、未做 Z；已自动勾选需处理项`

离线自检：`python test_progress.py`（读真实 `scores.json`，验证三态判定 / 默认勾选规则 / 统计，实测 198 条 PASS）。

## 十三、导航校验与 Edge 僵死自愈（v3.9.1，2026-10-29）

### 坑 1：`open_task` 报「定位 OK」却停在错的单元

`review_all.goto` 以前只按目录节点序号点一下就 `return True`，点空了也当成功。
表现：请求 `open_task('3-2', ...)`，实际停在 **2-2**（`hash` 是 `u2/...`），
于是后面「题型 unknown / 找到 0 个题目容器 / 总共回答 0 题」全是连带报错。

修法：

```python
def hash_unit(h):
    m = re.search(r'/courseware/u(\d+)/', h or '')
    return int(m.group(1)) if m else None
```

- 点完目录节点后校验 `hash_unit` 是否等于节号前缀（`3-2` → `3`）
- 不等于就退回内容页**重试一次**，仍不对则 `return False, '点目录节点没跳到 Unit N（现在 Unit M）'`
- 点开子任务后再校验一次，防止「子任务跳走」
- `ensure_scores.open_task` 外层再包一层：`goto` 失败重来、题型仍 `unknown` 也重来（最多 2 轮）

实机验证：`定位[1]: OK tab=Conversation sub=Language in use`、`hash_unit = 3`、`题型=sentences`、`sents=5`。

### 坑 2：Edge 僵死时进程直接死掉，日志只剩一行

`cdp.current_target()` 在没有页面时是 `print(...)` + `sys.exit(1)`。
`SystemExit` 不是 `Exception` 子类，所以 `try/except Exception` 抓不到 ——
整轮程序就打印一句「没有可用的页面标签，先 cdp.py start」然后无声退出。

修法：`ensure_scores._pages_ok()` 改用**子进程** `cdp.py tabs` 探测（不碰 `cdp.connect`），
`ensure_edge()` 在不可用时自动 `cdp.py start` + 登录，最多重试 4 次。

实机日志：

```
  Edge 未就绪，正在重启...
  检测到登录页，正在自动登录...
  Edge 已就绪
edge_ok= True
```

### 实机成绩

`3-2 Language in use`（5 句 `.sentence-container`）：

- 修前：72.6 分（旧版只录 1 句就提交）
- 修后：`录音结果: 成功 5 / 失败 0`（第 4 句 93 分、回放 6.91 秒）→ 提交后 **94.6 分**

差 0.4 分到 95，再换语速（`-8%`）或音色多试一轮即可。

## 十五、目录节点必须调 React 的 props.onClick（v3.9.11）

### 症状

`review_all.goto()` 想跳到 Unit 3 / Unit 4，日志反复 `导航到 Unit 3 没生效（现在 Unit 2）`，重试 3 次全失败，`ensure_scores.py` 报 `定位[1]: FAIL`，整条任务被跳过 —— 看起来像「脚本卡死」。

### 排查记录（同一台机、同一页面复现）

| 尝试 | 结果 |
|---|---|
| `cdp.py idxclick '.pc-slider-menu-node' 23` | hash 一动不动 |
| `cdp.py click 1270 524`（节点中心） | hash 一动不动 |
| `element.click()`（DOM 原生） | hash 一动不动 |
| `document.elementFromPoint(1323,525)` | 返回一个 0×0 的「加载中」div（干扰项，不是遮罩） |
| **取 `__reactProps$xxx.onClick` 直接调用** | **一次就跳到 `u3/u3g78/u3g137/u3g596`** ✅ |

### 根因

内容页是 React 17+，事件委托挂在 root 容器上。CDP 的 `Input.dispatchMouseEvent` 派发的是**不可信事件**，React 的合成事件系统对它不响应；`element.click()` 同理。节点上挂着 `__reactProps$<随机后缀>`，里面就是真正的 `onClick`。

### 正确做法

```js
var key = Object.keys(node).find(k => k.indexOf('__reactProps$') === 0);
var props = node[key];
props.onClick({
  preventDefault: function () {}, stopPropagation: function () {},
  currentTarget: node, target: node,
  nativeEvent: {stopPropagation: function () {}}
});
```

已封装成 `review_all.JS_CLICK_SECTION`（按文本找节点 → 检查 `.pc-menu-micro-lock` → 调 React onClick → 兜底才回退 CDP 坐标点击），`goto()` 统一走它。改完 `定位[1]: OK tab=Passage speaking sub=Passage speaking` 连续成功。

页面上的「提交」「开始录音」等按钮如果出现点不动，优先试这条路。

## 十六、口语题提交后只读，别空转（v3.9.11）

`3-8 Passage speaking` 91 分想刷到 95，重进页面后 `records=0`（录音键和提交按钮都不见了）—— 平台把它转成只读解析页，**录音类任务提交过就不能重做**。

以前 `ensure_scores.py` 会硬跑满 `MAX_TRY=4` 次，每次白等一两分钟。现在加了判定：

```python
if kind in ('passage', 'sentences') and not info.get('records'):
    print('   本题已提交，页面只读（录音键与提交按钮都不在了），跳过')
    continue
```

实测从「4 次 × 2 分钟」降到 40 秒跳过。

## 十七、没做过的任务为什么会「凭空消失」（v3.9.13，2026-11-06）

学习记录里「没做过」的任务，分数列是 `-`。`ensure_scores._parse_scores_file`
老代码 `if not raw or raw in ('-','None'): continue` 直接把这些行丢掉，
于是未完成任务永远进不了候选 —— Unit 4 的 21 条一次都没被做过。

现在按 state 判断：`未完成/未开始` 进候选（分数按 0），只有「已完成且无评分项」才跳过。

## 十八、选择题不能假设「每题 4 个选项」（v3.9.13）

`redo_quiz_ai` 老代码 `for i in range(0, len(options), 4)` 切题：
10 个选项（3 题 3+3+4）时最后一题整组丢失，不同题的选项还混进同一个 prompt。

改为按 DOM 分组：每个 `.option` 向上找最近的、恰好含 2~6 个 `.option` 的祖先当一道题，
一题一问。实测 `3 道题/12 个选项 → B/D/D → 100 分`。

## 十九、推理型模型的 max_tokens 陷阱（v3.9.13）

思维链（reasoning_content）也算在 max_tokens 里。`max_tokens=200/600` 时思维链吃光额度，
正文返回空串，日志只看到「模型回答: 」「解析失败」。现在从 400 起翻倍重试到 6400。

## 二十、`review.ev()` 不能吃 IIFE（v3.9.13）

`cdp.py evalf _js/x.js` 与 `review.ev()` 都会把内容包成 `(function(){ ... })()`，
所以探针 JS 必须是「裸语句 + 顶层 return」。写成 `(function(){...})()` 时外层没有 return，
结果永远是 `null`（这次排查「页面状态读不出来」时踩到）。

## 二十一、卡死与误选（v3.9.15）

- 主程序以前完全不看截止时间，勾了就点。已截止单元页面常停在只读态 → 表现为「卡住不动」。现在 `_unit_blocked_reason()` 在进页面前拦掉。
- 单任务必须有自己的超时。`_process_tab_with_accumulation` 是阻塞调用，页面不响应就整批停住。`TASK_TIMEOUT`（默认 900 秒，`UCAMPUS_TASK_TIMEOUT` 可改）配 `_run_with_timeout()`。
- `ensure_scores` 判断跳过单元要同时看 `expired` 和 `locked`；`deadlines.json` 里没有记录的单元（如 Unit 5~8）要用学习记录推断：最后一个有进度的单元之后全算未解锁。候选从 130 条降到 18 条。
- 界面 `tab.get("_status")` 必须给默认值 `"unknown"`，否则 `should_select(None)` 恒 False，任务静默不勾。
- 分组解析禁止用 `display.split("Unit")[1]`（旧的两级 Tab display 里没有 Unit），统一走 `progress.unit_no_of_tab()`。

## 二十二、v3.9.17 六个真 bug（2026-11-14，全部真机复现过）

1. **`口语任务处理异常: tuple index out of range`**：`_find_start_button()` 返回 `(idx, el)` 两元组，`run()` 读 `start_btn[2]`。整条口语任务被异常吞掉。已统一成三元组 `(idx, el, label)`，并把 `traceback` 写进 `logs\oral_debug.log`（以前只打 70 字符消息，看不出行号）。
2. **复核阶段「窗口不动」**：`subprocess.run(capture_output=True)` 要等整段跑完才有一行输出。改 `Popen` 逐行转发 + `REVIEW_TIMEOUT`（默认 5400 秒）强杀。
3. **`expired` 只认缓存快照**：`deadlines.json` 是 11-06 抓的，Unit 3 写着 deadline 2026-11-12 / expired false；到 11-14 早过期还照样刷。`deadlines.is_expired()` 现在按当天日期重算，`load()` 返回前统一刷新。实测：Unit1/2/3 已截止、Unit4 可做、Unit5~8 未解锁。
4. **抓学习记录不查网络**：浏览器连接假死时页面 XHR 永不返回，`fetch_scores` 静默卡满 300 秒。`refresh()` 现在先 `net_health.ensure_healthy()`，抓取超时收到 180 秒，并打印「打开学习记录页…／抓取表格…」。
5. **`records==0` 一律当「已提交只读」**：4-8 Passage speaking 学习记录明明是「未做」，却因为录音键还没渲染（iframe 要 20~45 秒）被判只读跳过 —— 表现就是「第四单元做不动」。现在只有学习记录显示已做才允许判只读，否则先 `wait_records()` 等 50 秒、仍没有就继续试。修完实测 **4-8 从「未做」录到 90 分并提交成功**。
6. **一键选择「勾了又没」**：`_on_select_low()` 追加低分题后，列表一重排就按 `_include_low=False` 重算，全被取消。现在两个按钮分别置 `True/False`，意图能复现。

顺带：`redo_task.py` 新增 `--no-nav`（页面已定位好，再 `get()` 会整页重载、hash 路由退回本节第一题）；`ensure_scores` 每道题**最后一次**尝试改走主程序 AI 引擎（`redo_task.py --no-nav`）兜底 `unknown` 题型；`review.fix_roleplay` 轮询 40 秒等角色卡片渲染，`fix_sentences` 等录音键渲染。

## 二十三、静态审计查出来的「卡死体质」（v3.9.18，2026-11-14）

用户报「跑着跑着就卡住」，除了逻辑 bug，还有一批**结构性隐患**。写了 `audit_ast.py`（AST 扫描）一次性清掉：

- **裸 `except:` 82 处**（`UnipusAI_Helper.py` 79 + `EnvironmentChecker.py` 3）：连 `KeyboardInterrupt` 一起吞，出错没有任何线索。全部改成 `except Exception:`。
- **裸 `input()` 6 处**：`EnvironmentChecker.show_fix_guide()` 的菜单、`manual_specify_path()`、三处「按回车键退出」。bat 里重定向 stdin 时 `input()` 立即 `EOFError`，菜单循环就永远转；被父进程拉起时则永久挂起。统一改成 `safe_input()` / `_safe_input()`：stdin 不是终端就打印提示并返回默认值（菜单默认 `Q` = 退出）。
- **子进程无超时 8 处**：`demo_rec.to_wav`(180s)、`prep_wav.duration`(60s)/`to_wav`(180s)、`redo_oral.synth`(300s)/`wav_duration`(90s)、`redo_sentences`(600s)、`review_all`(300s)、`fetch_scores` 导航。ffmpeg 卡在坏文件上时以前是整夜不动。
- **裸导航 4 处**：`fetch_scores.drv.get()`、`redo_task.drv.get()` 包 try，明确提示「先重启 Edge 再重试」并返回非 0。
- **`while True` 3 处**：菜单循环有 `sys.exit` 出口（审计规则已把 `sys.exit/os._exit/quit` 认作出口），`review.py` 的轮询都有 deadline。

**新增能力：会话自愈。** 以前 Edge 被人关掉 / 崩掉，整批任务直接作废，只能重跑。现在：
- `AISolver._session_alive()` 探测 `driver.current_url`；
- `_run_with_timeout()` 多返回一个 `'dead'`；
- `process_selected_tabs` 遇 `'dead'` → `_recover_session()` → `UCampusBot._recreate_driver()`（quit 旧驱动 → 重建 → 重启 PopupWatcher → 重新登录）→ `processed_hashes.clear()` → 继续后面的任务。
- 恢复失败才结束批次，并打印原因。

审计命令：`python audit_ast.py`（HIGH 级为 0 才返回 0），已接进 `test_guards.py` 第 8 组和 `3-自检.bat`。

## 二十四、选择题答错就是「一次机会被浪费」（v3.9.21，2026-11-26）

Unit 6 头一轮跑完，客观题的分数分布很难看：`6-2 Conversation-2 = 25`、`6-3 Viewing and understanding-1 = 5`、`6-2 Passage-1 = 80`。三个原因叠在一起：

1. **只扫 `<audio>` 且 `dur > 5`**：`redo_quiz_ai.py` 原来这样找材料，而 6-3 V-1 的材料是 **249 秒的视频**（`<video>`），页面上同时还有 8 个 2~3 秒的小音频（每题回放）→ 全被过滤掉，脚本打印「页面上没有长音频，可能不是听力题」后 exit 1，整题交白卷。
   改成扫 `audio, video`、按 `{tag, src, dur}` 返回，实测命中 `video 249.3 秒`，下载 12 MB → 转写 3008 字符。
2. **推理型模型的 `max_tokens` 陷阱**：`_ask_text` 从 400 起，思维链吃光额度后 `finish_reason=length` 且正文为空，`re.search(r'\b([A-F])\b', '')` 取不到字母 → 8 题全部落回 A，得分 5。改成起点 2000、翻倍到 8000，`temperature=0.0`。
3. **一题一问浪费上下文且容易走神**：新增 `ask_all(config, transcript, groups)` 一次问完所有题，system 里写死「只输出 JSON，形如 {"1": "A"}」「判断题 True = 与材料一致」，`transcript[:14000]`，漏掉的题再 `ask_group` 逐题补。

**提交前的完整性闸门**（最关键的一条）：`missing = [g['gid']+1 for g in groups if g['gid'] not in answers]` 只要非空就打印「本次不提交，避免浪费唯一一次机会」并 `return 2`。客观题提交后页面进「答案解析」，虽然平台按最高分记录、重进仍可作答，但一次答错就白烧一整轮转录时间。

离线验证脚本 `test_quiz_offline.py`：拿真实转录（`logs/quiz_audio.txt`）+ 6-3 V-1 的 8 句陈述调 `ask_all`，断言「拿全 8 个答案」「字母合法」，实测 `{"0":"B","1":"B","2":"A","3":"B","4":"B","5":"A","6":"B","7":"B"}` 与人工核对完全一致。

## 二十五、整段朗读 90 分是平台上限，别再怀疑音色（v3.9.21）

Unit 4/5/6 的 `Passage speaking` 一路卡在 88~91，而逐句跟读能到 96。为了确认瓶颈在哪，做了三组对照：

| 输入 | 准确度 | 流利度 | 完整度 | 总分 |
| --- | --- | --- | --- | --- |
| edge-tts（Guy / Ava / Andrew / Emma / Brian） | 89~90 | 76~82 | 96~99 | 88~91 |
| **页面自带 native 示范音频** | **89** | **82** | **97** | **90** |
| 逐句跟读（短句，示范音频） | — | — | — | 92~97 |

**native speaker 的原始录音当麦克风输入也只有 90 分**，说明这不是音色问题，是平台对长段落的评分上限（`diag_accuracy.py` 显示同一段音频用 Whisper 转写与正文词级一致率 96.8%，差异只有 `antisocial/anti social`、`neighbors/neighbours` 这类拼写变体）。可做的只有两件小事：

- **尾部多录的静音会被算成停顿**：`rec_dur = dur_wav + 1.3` 改成 `dur_wav - lead + 0.3`（前导静音已在抵消录音器 1.2 秒启动延迟，尾部要卡在语音结束 +0.3 秒）。流利度 76 → 82，总分 89 → 90。
- **语速越快越差**：target 52/48/44（tempo 1.07~1.27）稳定 89，慢到 62/70 反而不出分。target = 示范时长（tempo 1.0）最好。

附带发现：`6-4 Practice-2` 这类页面上其实**带 native 示范音频**（`c1b059da…96k.mp3`，57.7 秒），`redo_passage.py --from-demo` 可以直接下载来当麦克风；`6-8 Passage speaking`（emoji 短文）页面上一个 `audio/video` 都没有，只能 TTS。

新增诊断工具：`voice_probe.py`（同一页面挨个音色试分，会把 `.score_layout` 的空串当「还没评分」继续等）、`tune_take.py`（前导静音 × 语速 × 音源参数扫描，附准确度/流利度/完整度明细）、`diag_segments.py`（一个页面到底有几个录音键、每个键管哪段文本）、`diag_accuracy.py`（示范音频转写 vs 页面正文的词级一致率）。

## 二十六、弹窗遮罩会「点着点着又盖回来」，必须每次点击前复查（v3.9.22，2026-11-26）

### 症状
`4-2 Language in use` 五句全部「得分 0 / 回放 0」，`sentence_loop` 打印 `录音结果: 成功 0 / 失败 5`；同一天同一批参数在别的页面上句级能到 96~98。页面看起来完好，`document.hasFocus()` 为 true、`visibilityState` 为 `visible`、窗口也在屏幕内（排除了离屏禁采集那条）。

### 真因
`_js/diag_mask.js` 一查就露馅：

```
{"masks":[
  {"cls":"ant-modal-root","text":"! 本单元学习时间：2026-11-26 截止 是否必修：必修 我知道了","w":1492,"h":0},
  {"cls":"ant-modal-mask","text":"","w":1492,"h":869},
  {"cls":"ant-modal-wrap","text":"本单元学习时间…","w":1492,"h":869}],
 "sents":5,"recs":5,"gum":"none"}
```

`dismiss()` 只在**开头**调了一次，而 antd 弹窗会在路由/数据刷新后被 React 重新渲染回来；只要它盖着，所有 `Input.dispatchMouseEvent` 都落在 mask 上 → 录音键没被按到 → `getUserMedia` 根本不调用（`window.__gum` 一直是 `no-hook`）→ 录 0 秒 → 0 分。

### 修法
`demo_rec.ensure_clear(ws)`：先 `dismiss()`（尽力点「我知道了」），再查可见遮罩数量（`JS_MASK_STATE`，只算 `display!=none && 宽高>200` 的），还有就 `force_clear()`（`display:none; pointer-events:none`，**绝不 remove**，否则 React commit 抛 `NotFoundError: removeChild` 把整页事件搞死）；最多重试 3 轮，返回剩余遮罩数。

调用点：`sentence_loop.record_once()` 每句点击前、`redo_passage.main()` 取正文前（`--no-restart` 与重启两条路径都改）。改完后同一页面五句 97/95/96/94/93，学习记录 92.2 → **94.4**。

### 教训
凡是「点击没反应 / 录出来 0 分 / 提交按钮点不动」，**第一件事查 `.ant-modal-mask` 是否可见**，不要先去怀疑音色、语速、假麦克风。诊断脚本 `diag_rec.py` 已经把「遮罩数 → sents/recs → gum 计数 → stroke-dashoffset」串成一条线。
