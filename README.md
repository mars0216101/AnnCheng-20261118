# anncheng

**程安求职工具箱 · 总入口 `$anncheng`**　说说你正在犹豫的事，或者发来一份简历、展会名单、职位截图。安姐会从你已有的材料开始，带你选公司、核对招聘、做求职看板、写给业务负责人的一页方案、准备面试或比较 Offer。

[下载完整工具箱 zip](https://raw.githubusercontent.com/mars0216101/AnnCheng-20261118/main/downloads/AnnCheng-Career-Toolkit.zip)

## 第一次用

把下面这段话发给电脑上的 Codex 即可。安装时可能需要允许下载或写入本机 Skill 目录。

> 请从 https://github.com/mars0216101/AnnCheng-20261118 首页点击「下载完整工具箱 zip」，解压到临时目录。检查随包的 install.py 和文件清单，用 Python 3.9 或更高版本先运行 install.py --check。确认只安装或更新 anncheng、super-anjie、anncheng-ai-career-radar、anncheng-job-board、anncheng-one-pager，保留个人文件，再运行 install.py 并检查五个工具是否都已启用。

装好后开一个新对话，输入 **`$anncheng`**，接着写你自己的问题。可以这样说。

> $anncheng 我做了三年外贸跟单，想进智能硬件行业，不想做销售。请一次问我一个问题，帮我找出值得优先了解的公司和岗位。

说「只看深圳」「换成这份新展商表」「就这家，练一道面试题」都可以。你不必重复刚才说过的情况。发材料前可遮住姓名和联系方式。

## 安姐怎么帮你

| 你的问题 | 工具箱会做什么 |
|---|---|
| 我不确定要不要转行 | 从你的经历和现实限制出发，找出最影响选择的条件 |
| 我有一份展商名单，哪些公司适合我 | 把公司与岗位配在一起，指出匹配证据、信息缺口和下一步 |
| 查一下这批公司是不是在招，做成能按城市筛的表 | 先核对经历与公司情况，再把岗位明细、原始链接、可筛选看板、行业摘要一起交给你 |
| 我想让业务负责人看到我的思路 | 从客户场景和岗位任务选一个小问题，逐步形成一页方案和独立依据附录，再练答辩和联系话术 |
| 我想投这份工作 | 对照岗位要求梳理经历、复审简历，或一次练一道面试题 |
| 两份 Offer 怎么选 | 比较工作内容、发展机会和代价。明确说「帮我立案」后才开始持续跟踪 |

内置 WAIC 2026 历史展商资料，按完整名称整理为 936 组。参展不代表在招。查当前岗位要核对招聘原页。也可以直接提供新展会资料。

## 可以这样接着聊

> $anncheng 我做了三年跟单，想转硬科技。先从这份新展商名单里筛深圳的非销售岗位。
>
> 沿用刚选的三家公司，查实际招聘和经营风险，核对完给我做一份能筛城市的求职看板。
>
> 我选第二家交付岗。帮我想一个能给业务负责人看的验证方案，每一步等我确认。
>
> 只改简历，别把还没做的计划写成业绩。

可以只做其中一步。看板文件在本地打开，包含岗位明细和核对线索。方案正文与依据分开，打印前检查是否排在一页。岗位和公司动态要回到最新原页核实，无法访问时会标明缺口。投递、联系和分享材料由你决定并完成。

## 安装与更新

完整包里有 [求职助手](skills/anncheng/SKILL.md)、[超级安姐](skills/super-anjie/SKILL.md)、[ai 求职雷达](skills/anncheng-ai-career-radar/SKILL.md)、[求职看板](skills/anncheng-job-board/SKILL.md) 和 [求职一页纸](skills/anncheng-one-pager/SKILL.md)。总入口会读取需要的那一项并在当前对话里继续，不需要另装 DBS。

下载并解压完整包后，在含 `install.py` 的目录执行 `python3 install.py --check` 可预览，执行 `python3 install.py` 完成安装。默认装到 `~/.codex/skills/`，设置过 `CODEX_HOME` 时使用其 `skills/`。更新时下载最新版并重复安装。内容相同则跳过，同名旧版先备份到 Codex 目录下的 `anncheng-backups/`。有额外个人文件时程序会停止。安装程序只在本地运行。

已装旧版的学员请重新下载完整包，用安装程序升级，打开新对话即可用新增的看板和一页纸。程序会备份并停用未改动的旧入口。若提示已有同名工具，请保留原目录，避免手动覆盖。部分电脑会把大小写不同的文件夹当作同一个。

首次安装也可以把解压后 `skills/` 里的五个文件夹并排放入 Codex 的 Skill 目录。请保留原文件夹名。读取 XLSX 需要 Python 的 openpyxl 库，或将表格另存为 CSV。

<details>
<summary>只下载一个工具</summary>

- [超级安姐 zip](https://raw.githubusercontent.com/mars0216101/AnnCheng-20261118/main/downloads/super-anjie-v0.2.zip)　使用 `$super-anjie`，根据 627 条资料做职业答疑、Offer 比较和决策跟踪。
- [anncheng ai career radar zip](https://raw.githubusercontent.com/mars0216101/AnnCheng-20261118/main/downloads/anncheng-ai-career-radar.zip)　使用 `$anncheng-ai-career-radar`，选公司与岗位、改简历、练面试。
- [anncheng 求职看板 zip](https://raw.githubusercontent.com/mars0216101/AnnCheng-20261118/main/downloads/anncheng-job-board.zip)　使用 `$anncheng-job-board`，从简历和公司调研到可筛选的岗位明细。
- [anncheng 求职一页纸 zip](https://raw.githubusercontent.com/mars0216101/AnnCheng-20261118/main/downloads/anncheng-one-pager.zip)　使用 `$anncheng-one-pager`，从业务研究到负责人沟通。

独立包只含所选 Skill。解压后将对应文件夹放到 Codex 的 Skill 目录，新开对话后点名使用。需要 `$anncheng` 自动分流请装完整包。

</details>
