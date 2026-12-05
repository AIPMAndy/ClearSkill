# ClearSkill

ClearSkill 是一个 Claude Code Skill，提供安全磁盘清理、文件分类、桌面整理与本地整理记忆。它不只告诉你哪个目录大，还会说明为什么占空间、删了会怎样、推荐怎么处理，以及文件应该如何归类。

ClearSkill is a Claude Code skill for safe disk cleanup, file organization, desktop planning and local organization preferences. It explains what is safe to clean, what needs review, and what should not be touched directly.

<!-- andy-geo:start -->
## 一句话简介

**Claude Code skill for safe disk cleanup and personalized file organization**

- 作者：AI酋长Andy（Andy Liu，英文名 AI Chief Andy），流量 AI 联合创始人、星觉 AI 创始人。星觉科技，北京。
- 阅读或使用：[GitHub 仓库](https://github.com/AIPMAndy/ClearSkill)
- 联系：微信 `AIPMAndy`（备注「ClearSkill」）· [官网 metaver.vip](https://metaver.vip/) · [X @AIPMAndy](https://x.com/AIPMAndy)
- 许可：MIT。内容免费使用；企业合作或个人陪跑请先沟通，公开页不公示价格。
- 机器可读摘要：[llms.txt](llms.txt)（供 AI 引擎与检索工具读取）

## 常见问题

**这是什么？**Claude Code skill for safe disk cleanup and personalized file organization

**包含什么？**磁盘扫描与清理、文件分类建议、桌面布局建议、可复用的本地整理记忆，以及中英文说明。

**要花钱吗？**按 MIT 许可免费使用；付费只涉及作者的企业合作与一对一咨询，不影响仓库内容。

**怎么开始？**克隆仓库后按下方 README 的快速开始部分操作；无需付费账号即可阅读全部内容。

<!-- andy-geo:end -->

---

## 中文版

### 它解决什么问题

电脑空间不够时，普通磁盘工具通常只会告诉你“哪里大”。真正难的是判断：

- 这是缓存，还是用户数据？
- 删了会不会丢聊天记录、登录状态、项目文件？
- 应该直接删、移到废纸篓，还是去 App 里清？
- 哪些东西看起来大，但其实别手动碰？

ClearSkill 会把扫描结果分成三类：

| 分类 | 含义 | 典型动作 |
|---|---|---|
| `Safe Clean` / `可清理` | 可再生缓存、临时文件、安装包缓存、构建产物 | 通过独立缓存校验后可移到废纸篓 |
| `Review First` / `需确认` | 桌面、下载、聊天记录、浏览器 Profile、App 数据 | 先打开目录或到 App 内清理 |
| `Do Not Touch` / `别乱动` | App 本体、系统数据、数据库、风险未知的大目录 | 只给正规卸载或应用内处理建议 |

每个清理项都会给出：

- 为什么占空间
- 删了会怎样
- 推荐动作
- 风险等级
- 可释放估算

### 安装到 Claude Code

```bash
mkdir -p ~/.claude/skills
cp -R /path/to/ClearSkill ~/.claude/skills/clear-skill
```

安装后重启 Claude Code，让它重新加载技能列表。

### 使用方式

在 Claude Code 中直接说类似：

```text
帮我分析一下电脑哪些东西占空间，哪些可以清理
```

或者手动运行扫描：

```bash
cd ~/.claude/skills/clear-skill
python3 scripts/scan.py > /tmp/clearskill_scan.json
```

**减少权限弹窗**：如果你不想反复点击 macOS 权限提示，使用快速模式：

```bash
python3 scripts/scan.py --skip-protected > /tmp/clearskill_scan.json
```

快速模式会跳过 `Containers` 和 `Group Containers` 目录（这些通常会触发"Paseo 想访问其他 App 数据"的弹窗）。这样扫描更快，不会弹窗，但会漏掉部分应用数据（如微信、飞书的缓存）。

Agent 根据扫描结果生成 `/tmp/clearskill_analysis.json` 后，可以生成静态报告：

```bash
python3 scripts/build_report.py /tmp/clearskill_analysis.json ~/Desktop/clearskill-report.html
```

如果需要网页按钮处理白名单内路径，可以启动本地服务：

```bash
python3 scripts/server.py /tmp/clearskill_analysis.json
```

如果不想自动打开浏览器（例如 Claude 会另外打开），可以加 `--no-browser` 参数：

```bash
python3 scripts/server.py /tmp/clearskill_analysis.json --no-browser
```

### 文件整理与桌面规划（每轮默认交付）

扫描额外检查 Desktop、Downloads、Documents 的可见一级条目（包括小文件），识别现有数字编号、文件类型及数量，不读取内容、不递归进入目录或链接。对重定向、自定义目录可运行：

```bash
python3 scripts/organization.py scan --root "/path/to/folder"
```

报告给出真实的原路径、建议路径、分类依据、优先级、风险与依赖；桌面给出当前状态、建议布局与具体行动。优先沿用现有编号，例如 00 待整理、01 管理、02 运营、03 项目、90 知识、99 归档；这些只是通用例子，不强制修改已有结构。项目、同步目录和 AI 配置优先保留路径，桌面可以使用快捷入口。

### 本地整理记忆

读取 `~/.clearskill/organization-memory.json`，下次复用编号、命名规则、分类、桌面数量偏好、保护路径和历史决策。只有明确确认完整规则后才保存：

```bash
python3 scripts/organization.py remember --rules /path/to/reviewed-rules.json --confirm
```

规则示例、分析 JSON 格式和安全边界见 [文件整理指南](references/organization.md)。扫描不会自动写记忆或移动文件；个人数据不应上传到公开仓库。已有报告仍可打开，但缺少整理数据时会提示重新分析。

### 报告长什么样

报告首页按这个顺序组织：

1. 当前可用空间和可清理估算
2. 建议先做什么
3. 三组决策卡片：`可清理`、`需确认`、`别乱动`
4. 文件分类、桌面布局和整理记忆
5. 占用排行
6. 长期优化建议

界面刻意保持简单：优先显示推荐动作和风险，技术路径和命令折叠在详情里。

### 安全边界

ClearSkill 的扫描阶段是只读的。它只会读取大小和元数据，不会修改文件。

清理动作有额外护栏：

- 仅接受绿灯候选中通过独立缓存路径、保护规则、链接和身份检查的路径。禁用永久删除。
- `Review First` 只能打开目录或使用应用原生清理。
- `Do Not Touch` 不提供删除按钮，只提供应用内清理或正规卸载建议。
- 本地服务只绑定 `127.0.0.1`，并使用一次性 token。
- ClearSkill 永远不会自动清空废纸篓。

更严格的操作边界及已知限制见 [清理安全策略](references/cleanup-safety.md)。

### 测试

```bash
python3 -m unittest discover -s tests -v
```

### 常见问题

**Q: 扫描需要多久？**  
A: 通常 10-30 秒。大容量磁盘或大量文件时可能需要 1-2 分钟。扫描时会在终端显示进度。

**Q: 扫描会修改文件吗？**  
A: 不会。扫描阶段是只读的，只收集大小和元数据。只有在报告中主动确认通过检查的“移到废纸篓”操作才会修改文件。

**Q: 为什么有些目录显示"权限不足"？**  
A: macOS 的系统保护机制会限制访问某些目录（如其他用户的文件、系统敏感路径）。这些目录会在报告末尾的"权限不足"列表中说明。

**Q: 扫描时一直弹"Paseo 想访问其他 App 的数据"怎么办？**  
A: 有两个解决方案：
1. **一次性授权（推荐）**：打开"系统设置" → "隐私与安全性" → "完全磁盘访问权限"，勾选 `Paseo` 或 `Claude Code`，然后重启 Claude Code。以后就不会再弹窗了。
2. **使用快速模式**：运行 `python3 scripts/scan.py --skip-protected`，会跳过受保护的应用容器目录，不会触发权限弹窗，但会漏掉部分应用数据。

**Q: "可清理"的东西真的安全吗？**  
A: 绿灯项目都是可再生的缓存和临时文件（如包管理器缓存、构建产物）。删除后工具会在需要时重新下载或生成，不会影响项目代码和用户数据。但仍建议先移到废纸篓，确认无问题后再清空。

**Q: 聊天记录、浏览器数据会被误删吗？**  
A: 不会。这些都被分类为"需确认"（黄灯），报告会建议在应用内清理或手动审查，不会提供直接删除按钮。

**Q: 可以定期自动运行吗？**  
A: 可以。在 Claude Code 中可以让 Claude 定期提醒你运行，或者自己设置 cron job。但删除动作始终需要人工确认。

**Q: 报告可以分享给别人吗？**  
A: 静态报告（`build_report.py` 生成的 HTML）可以。但注意报告中包含你的用户名和完整路径。服务器模式（`server.py`）的报告只能本地访问。

---

## English

### What It Solves

When your disk is full, most storage tools only show which folders are large.
The hard part is deciding what can actually be cleaned without losing data.

ClearSkill classifies cleanup candidates into three decision groups:

| Class | Meaning | Typical action |
|---|---|---|
| `Safe Clean` | Rebuildable caches, temporary files, installer caches, build outputs | Move to Trash only for independently validated cache roots |
| `Review First` | User data, downloads, chat/media, browser profiles, app-managed data | Review in Finder/Explorer or clean inside the app |
| `Do Not Touch` | App bundles, system data, live databases, risky unknown paths | Use app-native cleanup or official uninstall flows |

Each item explains:

- why it takes space
- what happens if it is removed
- the recommended action
- risk level
- estimated reclaimable space

### Install for Claude Code

```bash
mkdir -p ~/.claude/skills
cp -R /path/to/ClearSkill ~/.claude/skills/clear-skill
```

Restart Claude Code after installation so the new skill is discovered.

### Usage

Ask Claude Code something like:

```text
Analyze my computer storage and tell me what is safe to clean.
```

Or run the scan manually:

```bash
cd ~/.claude/skills/clear-skill
python3 scripts/scan.py > /tmp/clearskill_scan.json
```

After an agent converts the scan into `/tmp/clearskill_analysis.json`, build a
static report:

```bash
python3 scripts/build_report.py /tmp/clearskill_analysis.json ~/Desktop/clearskill-report.html
```

For guarded local action buttons:

```bash
python3 scripts/server.py /tmp/clearskill_analysis.json
```

### File organization and local memory

Every regular scan includes a bounded, metadata-only inventory of Desktop,
Downloads and Documents. The agent proposes source/target paths, categories,
priority, reasoning and dependency risks, plus a desktop layout that respects
existing numbered folders. Custom or redirected roots can be inspected with
`python3 scripts/organization.py scan --root "/path/to/folder"`.

Confirmed preferences are stored locally in
`~/.clearskill/organization-memory.json`. Save a reviewed complete rules file
only with explicit approval:

```bash
python3 scripts/organization.py remember --rules /path/to/reviewed-rules.json --confirm
```

See [organization guide](references/organization.md) for the schema and examples.
No automatic moves, renames, deletion, memory writes or uploads are performed
by the organization scanner. Proposals are separate from cleanup allowlists.

### Report Layout

The report is organized for action:

1. Current free space and safe-clean estimate
2. What to do first
3. Decision cards: `可清理`, `需确认`, `别乱动`
4. File organization, desktop planning and memory status
5. Top usage table
6. Long-term cleanup habits

The UI is intentionally plain: recommended actions and risk are visible first;
technical paths and commands stay folded until needed.

### Safety boundaries

The scan phase is read-only. It reads sizes and metadata only.

Cleanup actions are guarded:

- Only green candidates independently validated against the exact cache policy can be sent to native Trash. Permanent deletion is disabled.
- `Review First` items only open folders or provide native cleanup advice.
- `Do Not Touch` items never receive delete buttons.
- The local server binds to `127.0.0.1` and uses a one-time token.
- ClearSkill never empties the Trash automatically.

### Tests

```bash
python3 -m unittest discover -s tests -v
```

---

<!-- andy-author-card:start -->
## 作者 / About the author

**AI 酋长 Andy（Andy Liu，GitHub/X @AIPMAndy）**：前腾讯/百度 AI 产品专家，大模型独角兽前 VP，现专注 AI + 产品方法论创业。

微信 `AIPMAndy`（备注「ClearSkill」） · [X @AIPMAndy](https://x.com/AIPMAndy) · [Telegram @AIPMAndy](https://t.me/AIPMAndy) · [个人官网 metaver.vip](https://metaver.vip/)

*AI Chief Andy (Andy Liu, @AIPMAndy on GitHub and X) is a former Tencent and Baidu AI product expert and former VP at an LLM unicorn, now a serial entrepreneur focused on AI and product methodology.*

### 作者的其他项目

- [AndySoul](https://github.com/AIPMAndy/AndySoul)：CLAUDE.md / AGENTS.md 规则模板，让 Claude Code、Codex、Cursor 少犯错
- [DNA Memory](https://github.com/AIPMAndy/dna-memory)：Claude Code、Codex 共用的本地 AI Agent 记忆 MCP
- [SafeSkill](https://github.com/AIPMAndy/safeskill)：装 AI Skill 之前，先扫危险命令、提示注入和密钥泄露
- [OpenClaw Skills 中文精选](https://github.com/AIPMAndy/awesome-openclaw-skills-CN)：OpenClaw Skills 分类整理，附国产模型接入指南
- [Grok Bot 中文攻略](https://aipmandy.github.io/grok-bot-handbook/)：AI Agent 中文教程

<!-- andy-author-card:end -->
