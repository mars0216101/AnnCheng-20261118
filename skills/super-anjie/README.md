# 超级安姐

超级安姐用随包的程安第二大脑资料，帮你分析求职转行、岗位与 Offer、职场协作、销售商务、学习方法和硬科技行业选择。回答会讲清怎么判断、为什么和下一步怎么做。

v0.2 含 28 条问答和 599 条摘编，共 627 条资料。检索在本机运行，回答由你使用的 AI 工具生成。

## 下载和安装

[下载 v0.2 安装包](https://raw.githubusercontent.com/mars0216101/AnnCheng-20261118/main/downloads/super-anjie-v0.2.zip)

解压后，把整个 `super-anjie` 文件夹放到 Codex 的 `~/.codex/skills/`。如果电脑已经安装 Node.js，也可以运行下面的命令。

```sh
npx -y skills add mars0216101/AnnCheng-20261118 --skill super-anjie --agent codex -g -y
```

在新的 Codex 对话里输入 `$super-anjie`，加上你想问的问题和自己的情况。

> $super-anjie 我做过企业销售，现在拿到一个机器人公司的岗位机会。我要确认什么，才能判断这个岗位能不能积累长期有用的能力？

## 跟踪一个决定

平时输入 `$super-anjie` 直接问。想跟踪一个决定时，可以接着说「帮我把这次 Offer 选择立案，记下还需要验证的条件」。有结果后说「把结果回填到这个决定，再复盘一次」。记录保存在本机项目里。

## 查看包内资料

进入 `super-anjie` 目录，用 Python 3 运行下面的命令。检索使用 Python 标准库。回答时会引用相关资料的标题和第二大脑单元编号。行业和岗位信息会变化，旧案例可用来找到核查方向。

```sh
python3 scripts/search.py --topics
python3 scripts/search.py "销售怎么转去硬科技"
```
