<!-- Sync note: this page mirrors README.md section for section; English is authoritative. Update both in the same commit. -->
# Econ Slides Skill（经济学 Beamer 学术幻灯片）

**把你的经济学论文变成一套专业的 Beamer 演讲——拿到顶级研讨会上也不丢人的那种。**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-ready-8A2BE2.svg)](#安装)
[![Codex](https://img.shields.io/badge/Codex-ready-brightgreen.svg)](#安装)
[![en](https://img.shields.io/badge/lang-English-red.svg)](./README.md)
[![中文](https://img.shields.io/badge/语言-中文-yellow.svg)](./README.zh-CN.md)

*中英文如有出入，以[英文版](./README.md)为准。*

| 核心结论页 | 主结果页 |
|---|---|
| ![示例演讲的 “This paper” 页：两个结果及其数字](docs/images/sample-punchline.png) | ![主结果页：五个批次的生产率都更高，并附一句解读](docs/images/sample-mainresult.png) |

*取自示例演讲，所依据的论文是虚构的。完整的[幻灯片（PDF）](docs/sample-talk/conference-30min.pdf)与[讲稿（PDF）](docs/sample-talk/script.pdf)。*

`econ-slides` 是面向 Claude Code 和 Codex 的 Agent Skill（智能体技能）。它把论文做成演讲，也能修改你已有的幻灯片。它依据经济学家公开发表的演讲建议，保留你的措辞和风格，并且检查编译后的 PDF，而不只是源文件。

*为经济学而生，也适用于任何以证据、模型与回归表为基础的研究报告。*

## 它能做什么

- **论文变演讲。** 给它论文和时长，从几分钟的短报告到 90 分钟的研讨会都可以。动笔之前，你会先看到核心结论的写法和幻灯片清单。
- **修改你的幻灯片。** 缩短标题、重新估计后更新数字、增加备用页，或在报告前检查一遍。它只改你要求改的内容，其他想法以建议的形式提出，删去的每一页都会保留。如果草稿你还没有看过，请说明：它会对照你以前讲过的版本来修改草稿。
- **换时长或场合。** 15 分钟的演讲不是把 90 分钟的演讲讲快。它从你的幻灯片出发，提出哪些页保留、合并或删去。
- **评论人（discussant）幻灯片。** 用一页公允地介绍论文，再给两到三条带标题的点评，每条都附上作者用得上的建议。
- **演讲讲稿。** 可打印的讲稿，与幻灯片及其分步展示逐一对应，按你的时长计时，并为可能的提问准备好回答。

## 安装

需要装有 PyMuPDF 的 Python 3.10+，以及带 XeLaTeX 的 TeX 发行版（TeX Live、MacTeX 或 MiKTeX）。将以下内容粘贴到 Claude Code 或 Codex（安装指令面向智能体，请保持英文原文）：

```text
Help me install the econ-slides skill from
https://github.com/hanlulong/econ-slides-skill: clone it to a stable location,
then link its skills/econ-slides folder as an Agent Skill — into
~/.claude/skills/econ-slides for Claude Code and ~/.agents/skills/econ-slides
for Codex (whichever of the two I use). If an econ-slides link is already there,
replace it.
Verify that xelatex is available, that `python3 --version` is 3.10 or newer,
and that python3 can import pymupdf (PyMuPDF). If xelatex is missing, tell me
which TeX distribution to install (MacTeX, TeX Live or MiKTeX). If the Python
version or the PyMuPDF check fails, create ~/.venvs/econ-slides with a Python
3.10+ and install the repo's requirements.txt there (for example
`uv venv -p 3.12 ~/.venvs/econ-slides && uv pip install -p ~/.venvs/econ-slides -r requirements.txt`),
and tell me to run the skill's scripts with that venv's python. Then confirm
the skill loads.
```

也可以从 [OpenEcon.ai 插件市场](https://github.com/OpenEconAI/plugins)以插件形式安装。在 Claude Code 中：

```text
/plugin marketplace add OpenEconAI/plugins
/plugin install econ-slides@openeconai
```

Codex 则在终端运行：

```bash
codex plugin marketplace add OpenEconAI/plugins
codex plugin add econ-slides@openeconai
```

插件随正式发布的版本更新，可能比本页落后一个版本。各版本新增了什么、旧幻灯片会有哪些变化，见[更新日志](CHANGELOG.md)（英文）。

每个客户端只用一种安装方式：安装插件前，请先删除手动创建的链接。普通请求就会启动本技能。要在 Claude Code 中按名称调用，请输入 `/econ-slides`；插件安装则输入 `/econ-slides:econ-slides`。

<details>
<summary>我装的是哪个版本？更新、修复旧链接与卸载</summary>

完成以下任一步骤后，请开启新的智能体会话。

**插件。** `claude plugin list` 或 `codex plugin list` 会显示版本。更新：

```bash
# Claude Code（或在会话中使用 /plugin）
claude plugin marketplace update openeconai
claude plugin update econ-slides@openeconai

# Codex
codex plugin marketplace upgrade openeconai
```

卸载插件：`claude plugin uninstall econ-slides@openeconai` 或 `codex plugin remove econ-slides@openeconai`。

**手动安装或粘贴提示安装。** 这种安装只是指向克隆目录的链接，版本停留在你上一次 `git pull`。查看链接及其版本（macOS、Linux、Git Bash）：

```bash
for d in ~/.claude/skills ~/.agents/skills ~/.codex/skills; do
  f="$d/econ-slides"; [ -e "$f" ] || continue
  printf '%s -> %s | version %s\n' "$f" "$(readlink "$f" || echo 'a copy')" \
    "$(sed -n 's/^ *version: *//p' "$f/SKILL.md" "$f/skills/econ-slides/SKILL.md" 2>/dev/null | head -1)"
done
```

- **链接以 `skills/econ-slides` 结尾：** 用 `git -C /path/to/econ-slides-skill pull` 更新。
- **链接指向克隆目录本身，或没有显示版本：** 这个链接是 0.1.x 时创建的。此后 `SKILL.md` 已从仓库根目录移到 `skills/econ-slides/`。先拉取更新，再为你使用的客户端建立新链接：

  ```bash
  git -C /path/to/econ-slides-skill pull
  # Claude Code
  ln -sfn "/path/to/econ-slides-skill/skills/econ-slides" ~/.claude/skills/econ-slides
  # Codex：0.1.x 使用 ~/.codex/skills；请删除那个链接，否则技能可能被列出两次
  rm -f ~/.codex/skills/econ-slides
  mkdir -p ~/.agents/skills
  ln -sfn "/path/to/econ-slides-skill/skills/econ-slides" ~/.agents/skills/econ-slides
  ```

  请保留 `-n`。否则 `ln` 会顺着旧链接进入克隆目录，在里面多建一个 `econ-slides` 链接。
- **显示 “a copy”：** 先删除或移走该文件夹，再按上面的命令建立链接（`ln` 不会替换真实的文件夹），或每次更新后重新复制。

卸载时删除链接即可；克隆目录和 `~/.venvs/econ-slides` 可视需要一并删除：

```bash
rm -f ~/.claude/skills/econ-slides ~/.agents/skills/econ-slides ~/.codex/skills/econ-slides
```

在 Windows 上，`cmd /c rmdir "$env:USERPROFILE\.claude\skills\econ-slides"`（`.agents` 和旧的 `.codex` 同理）只删除目录联接，不会动到克隆目录；不要使用 `Remove-Item -Recurse`。要修复旧的目录联接，请先删除它，拉取更新，进入 `econ-slides-skill` 所在的文件夹，再运行下文中与你的客户端对应的 `New-Item` 各行。

</details>

<details>
<summary>手动安装</summary>

请克隆到一个不会再移动的文件夹：链接指向的就是这个克隆目录。

macOS / Linux：

```bash
git clone https://github.com/hanlulong/econ-slides-skill.git

# 仅当 `python3 -c "import pymupdf"` 失败时才需要：把 PyMuPDF 装进专用虚拟环境
python3 -m venv ~/.venvs/econ-slides
~/.venvs/econ-slides/bin/python -m pip install -r econ-slides-skill/requirements.txt

# Claude Code
mkdir -p ~/.claude/skills
ln -sfn "$(pwd)/econ-slides-skill/skills/econ-slides" ~/.claude/skills/econ-slides

# Codex
mkdir -p ~/.agents/skills
ln -sfn "$(pwd)/econ-slides-skill/skills/econ-slides" ~/.agents/skills/econ-slides
```

Windows（PowerShell；使用 `python`，而不是 `python3`）：

```powershell
git clone https://github.com/hanlulong/econ-slides-skill.git
# 仅当 `python -c "import pymupdf"` 失败时才需要：把 PyMuPDF 装进专用虚拟环境
python -m venv "$env:USERPROFILE\.venvs\econ-slides"
& "$env:USERPROFILE\.venvs\econ-slides\Scripts\python.exe" -m pip install -r econ-slides-skill\requirements.txt
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.claude\skills" | Out-Null
New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\skills\econ-slides" -Target "$PWD\econ-slides-skill\skills\econ-slides"
New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\.agents\skills" | Out-Null
New-Item -ItemType Junction -Path "$env:USERPROFILE\.agents\skills\econ-slides" -Target "$PWD\econ-slides-skill\skills\econ-slides"
```

使用虚拟环境时，请以 `~/.venvs/econ-slides/bin/python <skill-dir>/scripts/...` 运行脚本（Windows：`...\Scripts\python.exe`），或告诉智能体哪个 Python 装有 PyMuPDF。也可以用 `uv run --with pymupdf python ...`。全新安装的 PyMuPDF 2.x 约 265 MB；`pymupdf>=1.26,<2` 更小，同样可用。

如果使用精简版 TeX（BasicTeX、TinyTeX 或其他 `scheme-basic` 安装），请补装主题、模板和示例用到的宏包（若 TeX 目录归系统所有，请加 `sudo`）：

```bash
tlmgr install xetex beamer translator pgf xcolor appendixnumberbeamer booktabs \
  multirow threeparttable tcolorbox environ trimspaces needspace setspace \
  microtype mathpazo palatino fontname sansmathaccent koma-script
```

</details>

## 使用

把论文（PDF，如有 LaTeX 源文件一并放入）放进工作文件夹，然后提出请求（中文提问同样有效；示例为英文原文）：

```text
Use econ-slides to make a 30-minute conference talk from this paper, questions included, and a script.
Use econ-slides to make a 60-minute seminar talk from this theory paper.
Use econ-slides to turn last year's seminar deck on this paper into a 20-minute conference talk.
Use econ-slides: the title of slide 6 in talk.tex runs onto a second line. Shorten it.
Use econ-slides to update the numbers in talk.tex from the new Table 2, and list what changed.
Use econ-slides to check my slides. Do not change anything.
Use econ-slides to build my discussion of the attached paper. I have 7 minutes.
```

**第一次运行。** 制作新演讲时，如果你的请求已写明论文和时长，它不会再问别的。它会先给你看主要结论的两三种写法、各页标题以及它的假设，然后继续往下做；如果你说“先给我看计划”，它就会等你回复。之后它会自己检查草稿，最多三轮。最后它会给出一页说明：先是最多三个需要你做的决定，以及一份编号的小建议清单（回答“除第 4 条外都同意”即可），然后列出哪些论断有改动或是它自己的表述、哪些内容离开了演讲、它在论文中发现的错误，以及哪些没有检查。

**生成的文件。** 幻灯片（`.tex`、`.pdf` 及主题文件）；`results.tex`，存放多次出现的论断和数字；`structure-plan.md`，记录决定和出处；`build/`，存放临时文件；如有需要，还有讲稿。大幅修改已有幻灯片时，`old/<date>/` 保留先前版本，`cut-frames.tex` 保留删去的页。对你自己幻灯片的修改建议放在副本 `talk-proposed.tex` 中，等你决定。如果新结果使你的某句话不再成立，整次更新都放在副本里，在你决定之前，你自己的文件保留旧结果。如果使用 Overleaf，请把各个 `.sty` 文件、`results.tex` 和图形文件一并上传。

**未发表的稿件。** 智能体会把读到的内容发送给模型服务商。请确认合作者、数据协议和会议允许这样做，以及是否需要说明使用了 AI。

## 它检查什么

制作整套演讲时，智能体分轮检查。`round.py` 编译幻灯片，用 `check_deck.py` 查找听众会看到的缺陷，并生成 `build/reading.txt`；智能体对照每一页的图像，在其中逐页回答：这一页讲明了什么，听众会在哪里跟不上，哪里看着不对，内容是否属实。幻灯片上的数字另外单独与论文核对一遍。小幅修改之后，它会查看改动的页及其前后页，并用 `compare_decks.py` 确认其他页没有变化。

### 哪些问题会阻止交付

| 检查项 | 缺陷 |
|---|---|
| `compile-error` | 日志中有 TeX 错误 |
| `missing-glyph` | 字体缺少的字符，例如直接输入的 β |
| `undefined-ref` | 未定义的文献引用或交叉引用，或页面上出现 `[?]`、`??` |
| `dead-link` | 按钮或链接没有可到达的目标 |
| `lost-frame` | Beamer 不报错却丢掉的幻灯片 |
| `edge-overflow` | 文字被页面边缘截断 |
| `overfull` | 看得见的溢出：文字、表格或图形超出页面，或文字被其他内容盖住，例如旁边一栏或页脚色条 |
| `nav-footer-overlap` | 按钮盖住页面底部的文字 |
| `placeholder-text` | 没有填写的模板文字 |

其余都只是提示，例如字号过小、标题过长、页面过满。提示从不影响结论。要关闭某条提示，在源文件中加注释 `% econ-slides: waive density -- the audience needs the full table`：写在某个 frame 内只对该页有效，写在别处则对整套幻灯片有效；只关闭一次，则在运行时加上 `--waive density`。

### 检查看不到什么

检查通过不等于可以交付。检查程序无法判断数字是否正确、标签是否压在箭头上、图形是否支持标题的说法，也无法判断演讲是否清楚。请逐页查看，并实际排练。

## 修改风格

默认设置让听众一次只看一件事：标题一眼能读完，单栏，只在论证推进时才分步展示，提问时屏幕上停留的是结论页。你已有的幻灯片会保留自己的外观。

**你自己的规则。** 把 [`talk-preferences.md`](skills/econ-slides/templates/talk-preferences.md) 复制到 `~/.config/econ-slides/`，对所有演讲生效；或放在某套幻灯片旁边，只对它生效。这是一份简短的清单，由你填写：避免哪些词、是否分栏、是否分步展示、你的语速。你在对话中说的话始终优先。

**主题。** 成稿的幻灯片只需改一行 `\usepackage` 即可更换主题。

| 主题 | 外观 | 适用场合 |
|---|---|---|
| `econ-slides-house`（默认） | 无标题栏、居中的蓝色标题、Palatino 数学字体 | 研究报告和论文评论 |
| `econ-slides-clean` | 左对齐标题配细分隔线，几乎不用颜色 | 教学，或需要中性外观时 |
| `econ-slides-boxed` | 深蓝标题栏 | 你的机构惯用标题栏 |
| `econ-slides-compat` | 任何 Beamer 标准主题，例如 Madrid 或 metropolis | 你已有主题 |

最后一种的写法是先 `\usetheme{Madrid}`，再 `\usepackage{econ-slides-compat}`。[主题指南](skills/econ-slides/themes/README.md)列出颜色和宏，并说明用 0.3.1 版制作的幻灯片会有哪些变化。

## 示例演讲

[示例演讲](docs/sample-talk/)按 30 分钟的会议报告制作。讲稿约 21 分钟（含停顿），其余时间留给提问。文件夹中有幻灯片和讲稿（PDF 与 LaTeX）、规划，以及一份写给作者的说明，列出论文中发现的问题。论文是虚构的，来自 [econ-paper-review-skill](https://github.com/hanlulong/econ-paper-review-skill)。

## 仓库结构

<details>
<summary>文件夹、指南与脚本</summary>

```
skills/econ-slides/          技能本体（手动安装时链接这个文件夹）
  SKILL.md                   工作流，以及每类任务需要读哪份指南
  references/
    existing-deck-workflow.md  修改作者的幻灯片、更新结果、多轮修改
    talk-structures.md         听众、时长与演讲路径
    slide-rules.md             标题、措辞、版面、字号、颜色、分步展示
    exhibit-surgery.md         幻灯片上的表格、图表、图形及其中的数字
    source-integrity.md        论断与数字对照论文
    design-checks.md           DiD、RD、IV、shift-share、RCT 等设计必须呈现的内容
    discussant.md              论文评论
    speaker-script.md          讲稿、计时与排练
    style-guide.md             文件、链接、返回按钮与讲义
  themes/                    三套外观、适配任何 Beamer 主题的接口、条形图与瀑布图，
                             以及讲稿版式
  templates/                 可选的起点模板、规划表和个人偏好
  scripts/
    round.py                 运行一轮检查，并列出仍未解决的问题
    compile_deck.py          编译幻灯片并解释 TeX 错误
    check_deck.py            查找 PDF 中看得见的缺陷
    check_script.py          对照讲稿与幻灯片，并为讲稿计时
    compare_decks.py         逐页显示两个版本之间的变化
    check_numbers.py         列出幻灯片上论文中没有的数字
    crop_figure.py           从 PDF 中裁出图形
tests/  evals/               测试，以及应当或不应触发本技能的提问
docs/sample-talk/            示例幻灯片、讲稿与规划
```

脚本是纯 Python 程序，不依赖智能体也能运行，用 `--help` 查看各自的说明。任何能读取 `SKILL.md` 的智能体都能使用本技能。

</details>

## 它不做什么

- 不代写论文，不编造数字，不说论文没有证明的话。
- 不制作 PowerPoint、Keynote 或 Google Slides 文件。
- 不在演讲中加入文献综述部分，而是说明相对最接近的论文新在哪里，因为听众是为你的结果而来。
- 生成的 PDF 没有无障碍标签。如果会议要求无障碍文件，请另行准备。

## 相关项目

- [econ-paper-review-skill](https://github.com/hanlulong/econ-paper-review-skill)：审稿报告。它评判论文，本技能展示论文。
- [econ-writing-skill](https://github.com/hanlulong/econ-writing-skill)：先把论文写好。
- [awesome-ai-for-economists](https://github.com/hanlulong/awesome-ai-for-economists)：更全面的工具索引。

## 致谢

演讲建议参考了以下公开指南：[Jesse Shapiro](https://shapiro.scholars.harvard.edu/notes-and-lectures)、[Rachael Meager](https://sites.google.com/view/rachaelmeager)、[Paul Goldsmith-Pinkham](https://paulgp.com/beamer_tips.pdf)、[John Cochrane](https://faculty.wcas.northwestern.edu/mdo738/teaching/cochrane.pdf)、[Dick Startz](https://www.econ.ucsb.edu/~startz/Guide_Job_Market_Presentations.pdf)、[Marc Bellemare](https://marcfbellemare.com/wordpress/10053)、[Monika Piazzesi](https://web.stanford.edu/~niederle/piazzesi.pdf)、[Alex Tabarrok](https://mason.gmu.edu/~atabarro/HowToGiveAGreatSeminar.pptx)、[Markus Goldstein 与 David Evans](https://blogs.worldbank.org/en/impactevaluations/making-short-presentation-based-your-research-11-tips)、[Donald Davis](https://www.columbia.edu/~drd28/SuccessfulPaperSeminar.pdf)、[Keith Head](https://blogs.ubc.ca/khead/research/research-advice/better-beamer-presentations)、[Shengwu Li](https://sangmino.github.io/Documents/r45.pdf)（理论报告）和 [Eric Zwick](https://www.ericzwick.com/public_goods/love_the_market.pdf)（求职报告）；论文评论参考了 [James Choi](https://sangmino.github.io/Documents/r41.pdf)、[达拉斯联储](https://www.dallasfed.org/~/media/documents/educate/events/esp/tipsdiscussant.pdf)和 [ASHEcon](https://ashecon.org/activities/news/how-to-be-a-good-discussant)。提问占研讨会时间的比例来自 [Dupas、Modestino、Niederle、Wolfers 与 Seminar Dynamics Collective](https://conference.nber.org/conf_papers/f170736.pdf) 的研究。

检查方法借鉴了 [beamer-skill](https://github.com/Noi1r/beamer-skill)（查看渲染后的页面）、[Pedro Sant'Anna 的工作流](https://github.com/pedrohcgs/claude-code-my-workflow)（质量关卡、单独核对数字、预埋缺陷）、[Claes Bäckman 的 AI-research-feedback](https://github.com/claesbackman/AI-research-feedback)（只看幻灯片的初次听众）和 Scott Cunningham 的 [MixtapeTools](https://github.com/scunning1975/MixtapeTools)（TikZ 标签位置、只读标题）。文字和代码均为原创；各指南仅作链接，未复制其内容。

## 许可证

MIT，见 [LICENSE](LICENSE)。

---

如果这个技能为你省下了研讨会前的一个夜晚，请为仓库点一颗星，让更多经济学者找到它。如果它做出了难看或有错的幻灯片，请开一个 issue。在这里，糟糕的幻灯片就是 bug。
