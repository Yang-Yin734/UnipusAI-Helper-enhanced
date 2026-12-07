# 当前不足 / Known Limitations

> 本文件对应 `UnipusAI_Helper.py` 的 `APP_VERSION = "3.9.24"`（第 96 行）。
> 最后核对时间：2026-12-07。所有条目都来自实测日志或代码事实，不是主观猜测。
> 如果你打算把它当成「离线也能跑完」的成品，请先读完这一页——它现在仍然是一个**需要人看着跑、需要联网、依赖平台页面结构**的工具。

---

## 一、能力边界（短期内改不掉）

### 1.1 录音类题目拿不到稳定 95+

平台的口语评分由「准确度 / 流利度 / 完整度」三项合成，脚本只能通过 Edge 的**假麦克风**（`--use-file-for-fake-audio-capture`）把 edge-tts 合成的音频喂进去。天花板已经实测出来：

| 题型 | 实测可达 | 说明 |
| --- | --- | --- |
| 整段朗读（Passage speaking / Passage） | **89 ~ 91** | 把平台自己的示范音频（native）当麦克风输入，同样只有 90 分：准确度 89 / 流利度 82 / 完整度 97。说明扣分不在"音色像不像人"，而在合成音的韵律与真人有差距。 |
| 逐句跟读（Language in use / Practice-1/2） | **90 ~ 98** | 单句越短越难。`at school`、`fruit and vegetables` 这类 3~4 词短句长期卡 90~94，`--tempo`、`--lead`、`--pad` 三参数网格都试过。 |
| 开放口语（Thinking and speaking / Unit project） | 不确定 | 由大模型现写一段回答再朗读，分数取决于内容是否切题，脚本无法保证。 |

因此 2026-11-26 复核时的真实状态是：Unit 4/5/6 必修**全部已完成**，但有 **9 条录音题停在 89 ~ 94.8**（4-2 Language in use 94.4、4-4 Practice-1 94.7、4-4 Practice-2 93.3、4-8 Passage speaking 90、5-4 Practice-2 90、5-8 Passage speaking 91、6-4 Practice-1 94.8、6-4 Practice-2 89、6-8 Passage speaking 90）。低于 95 不收工这个目标，在整段朗读上**当前做不到**。

### 1.2 已截止单元的历史低分无法再提分

平台规则写在弹窗里：`学习截止时间已过，你可以继续学习，但本次提交得分不计入学习成绩`。

已经过期的：Unit 1（2026-10-15）、Unit 2（2026-10-29）、Unit 3（2026-11-12）。这些单元里低于 90 的 5 条（1-2 Language in use 85、1-8 Passage speaking 80、2-4 Practice-2 81.8、3-2 News report 1 75）**永远修不回成绩单**，脚本也默认不再勾选它们（`progress.should_select` 里 `expired → False`，界面还有「含已截止」开关）。

### 1.3 客观选择题只有一次机会

提交后页面立刻变「答题小结 + 答案解析」，`submit=false`、选项只读，脚本改不了。所以客观题的正确率完全取决于音频转写 + 大模型判断，答错就是答错，只能指望平台"取历史最高分"。

### 1.4 选修页不保证完成

`Role-play` 选完角色（`Student A` / `Student B`）后，录音控件是 `disabled` 的，需要先在台词行上作答才能激活；`Unit project` 是开放题，只能让模型写一段。这两类脚本**没有做得通的验证记录**，且它们在成绩单里不计分（`--required-only` 会直接跳过）。

---

## 二、依赖项（缺一个就跑不动）

| 依赖 | 要求 | 缺了会怎样 |
| --- | --- | --- |
| Windows + Edge | Edge 安装在 `C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe` | `EnvironmentChecker` 直接拦下 |
| Python | 3.10 ~ 3.12（开发与验证用 3.12.10） | 语法/依赖不兼容 |
| ffmpeg / ffprobe | `winget install Gyan.FFmpeg` 或放进 PATH | 语音合成、时长探测全失败，`_resolve_ffmpeg()` 找不到就崩 |
| 大模型 API | 任意 OpenAI 兼容端点（默认 `https://api.deepseek.com` + `deepseek-chat`） | 客观题、开放题全部无法作答；`api_key` 为空时连启动自检都过不去 |
| edge-tts | 需要联网访问微软 TTS | 录音题没有音频源 |
| Whisper | 默认 `small`，首次运行自动下载约 460 MB | 听力题没有转写文本，选择题只能瞎猜 |
| 网络 | 能直连 `unipus.cn` / `ucontent.unipus.cn` | 见 3.2 |

另外 `requirements.txt` 里 `openai-whisper` 会连带拉 `torch`，全新机器首次安装通常 2~4 GB。

---

## 三、环境与运行期风险

### 3.1 代理 / VPN 会让页面直接打不开

系统里存在 WireGuard 隧道（`wintun`，`192.168.133.2/24`）时，`ucloud.unipus.cn` 会被拉进隧道，表现为 `ERR_CONNECTION_CLOSED` 或 `The SSL connection could not be established`，而 DNS 解析正常、TCP 443 也通。脚本**不会**自己改你的代理设置（`net_health.py` 只做探测与提示）。实测可行的做法：把代理客户端切到「规则 / 分流」模式，让 `unipus.cn`、`unipus.cn` 的 CDN、`media.unipus.cn` 直连。

### 3.2 浏览器会被关掉、会崩、会拿不到麦克风

- Edge 被手动关掉后，所有 CDP 调用报 `URLError: [WinError 10061]`，需要 `cdp.py start <url>` + `login_auto.py` 重连（约 15 秒）。
- 窗口被挪到屏幕外（`--window-position=-2200,0`）时，Chromium 会**禁止媒体采集**：`getUserMedia` 根本不触发，录音 0 秒、得分 0。现在靠 `--disable-features=CalculateNativeWinOcclusion,IntensiveWakeUpThrottling` 等四个开关绕开，但这类行为属于浏览器实现细节，升级 Edge 后可能变。
- 页面上的 `ant-modal` 遮罩会在运行中被 React 重新渲染回来，盖住录音键 → 点击全部落空。现在每次点录音前都调 `demo_rec.ensure_clear()`，但这属于"跟 React 抢时序"，不是根本解法。

### 3.3 长任务会被打断

一次 `--all-units` 跑满 6~8 小时是常态。期间任何中断（网络抖动、Edge 崩溃、机器休眠、用户手动关窗）都会让当前题作废，需要重跑。脚本有单任务超时（`UCAMPUS_TASK_TIMEOUT`，默认 900 秒）与会话自愈，但**没有断点续跑队列**——重跑会从头再筛一遍候选。

---

## 四、代码层面的欠账

### 4.1 两套并行实现，职责有重叠

- **主程序路径**：`UnipusAI_Helper.py`（8428 行）里的 `AISolver` + 14 个 `*Strategy`，负责"从零作答"。
- **工具路径**：`review.py` / `ensure_scores.py` / `redo_*.py` / `sentence_loop.py`，负责"复核 + 刷分"。

两条路径各自判断题型、各自找提交按钮、各自点录音键，逻辑有 30% 以上重复。改一处经常要同步改另一处（v3.9.19 的"提交按钮查不到就放弃"就发生在其中一条）。

### 4.2 平台结构被硬编码

- 单元节点索引写死「每单元 8 节」：`node_index('2-6') = (2-1)*8 + (6-1)`（`review_all.py`）。
- 起始页写死 `u2/u2g2/u2g9/u2g337`（`review_all.CONTENT_URL` 的兜底值）。
- iframe 内容**不能**靠改 `location.hash` 切换：hash 变了，iframe 里还是旧题。只能点 `.pc-slider-menu-node`。
- 依赖 `.pc-tab-row .ant-col`、`.pc-task`、`.pc-menu-micro-lock`、`tr.ant-table-row` 五列顺序等具体 class。

平台一次改版，这些全要重写。

### 4.3 学习记录靠"点展开"抓取

`fetch_scores.py` 的做法是：进学习记录页 → 按单元名逐个点 `[class*=iconLayout]` → 每点一次比对行数（折了立刻点回来）→ 读表格。这套流程 2026-11-25 实测把 198 条修到 227 条（把整个 Unit 1 找回来了），但它对加载时序极敏感：表格出现 `加载中` 超过 45 秒就会抓到 0 行，需要重跑。

### 4.4 缓存与快照

- `logs/deadlines.json` 缓存 6 小时，`deadlines.is_expired()` 会按当天重算，但**单元锁定状态**只能靠"点了看 hash 变不变"判断。
- `scores.json` 是快照，不刷新就会显示旧状态；界面上的 ✓/⏰ 全部基于它。

### 4.5 测试覆盖

只有 4 个离线回归：`diagnose_oral.py`（52 项）、`test_progress.py`、`test_expand.py`、`test_guards.py`（28 项）。它们**不启浏览器、不连平台**，验证的是纯函数与迷你 DOM。真实端到端没有 CI，这一轮 Unit 4/5/6 的结论全靠人工跑真机得出。

---

## 五、已验证范围（别把结论外推）

| 范围 | 状态 |
| --- | --- |
| Unit 1 ~ 3 | 已截止，成绩不可改；仅用于回归历史 bug |
| Unit 4（2026-11-26 截止） | 必修全部完成，98.5 |
| Unit 5（2026-12-10 截止） | 必修全部完成，98.6 |
| Unit 6（2026-12-24 截止） | 必修全部完成，98.3 |
| Unit 7 | 曾解锁（能导航到 `u7/u7g37/u7g408`），**未跑完**，用户中途叫停 |
| Unit 8 | 锁定（`.pc-menu-micro-lock`） |
| 教材 | 只验证过《新一代大学英语（提高篇）视听说教程 1》（`courseResourceId=20001351619`，`course-v2:81540eec3002d99+ngce_vl_tg1_ucloud+2023_08`） |

换一门课、换一个学期，章节索引、题型分布、DOM 都可能不同，上述所有"已验证"结论都不再成立。

---

## 六、如果你要自己接手改

按收益排序：

1. **合并两套实现**：把 `review.*` 的题型探测搬进主程序，让 `AISolver` 只保留一个入口。见 4.1。
2. **做断点续跑**：把候选清单 + 每题的尝试次数落盘，重启后从断点继续。见 3.3。
3. **录音评分再提一档**：整段朗读目前卡在 90，可以试的方向是「分段录 + 平台拼接」或「换更接近朗读风格的 TTS（如 Azure 的 `en-US-AriaNeural` 用 `+0%` 语速 + SSML 停顿）」，但都未验证。
4. **选修补完**：Role-play 需要先在台词行上作答再激活录音键，`Unit project` 需要更长的生成内容。
5. **抽掉硬编码**：把"每单元 8 节""起始页 hash"改成从 `.pc-slider-menu-node` 动态发现。

---

## 七、合规与免责

本项目基于 [YSJohnson/UnipusAI-Helper](https://github.com/YSJohnson/UnipusAI-Helper) 二次开发，遵循 AGPLv3。它会自动登录你的 U 校园账号、自动提交作业——**账号风险、平台规则风险、API 费用都由使用者自己承担**。作者不对任何封号、成绩作废、费用损失负责。不要把 `config.json`（含账号密码与 API Key）发给任何人。
