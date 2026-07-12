# Lofter → Obsidian 转换工具 — PRD

## 需求概述

将 Lofter 导出的 TXT 文件批量转换为 Obsidian 兼容的 Markdown 文件（带 YAML frontmatter properties）。

## 功能需求

### 1. 输入与输出
- 扫描输入目录下的所有 `.txt` 文件
- 生成 `.md` 文件到输出目录
- 支持命令行参数：`python convert.py <输入目录> <输出目录>`
- 默认：`input/` → `output/`

### 2. 文件名处理
- TXT 文件名（不含扩展名）→ MD 内容中的 **三级标题** (`###`)
- TXT 内容中的"发表时间"（精确到秒）→ MD **文件名**，仅取日期部分 `yyyy-mm-dd.md`

### 3. 同天多篇合并
- 同一天有多篇时合并到一个 MD 文件，按时间顺序排列
- 第一篇：frontmatter + `### 标题` + 内容
- 后续各篇：`---` 分割线 + `### 标题 hh:mm:ss` + 内容

示例结构：
```markdown
---
title: 最早那篇的标题
created: 2014-11-06 14:04:46
tags: []
---

### 第一篇标题
第一篇内容

---

### 第二篇标题 16:22:10
第二篇内容

---

### 第三篇标题 23:15:33
第三篇内容
```

### 4. Frontmatter Properties
```yaml
---
title: <TXT文件名>
created: <发表时间，精确到秒，如 2014-11-06 14:04:46>
tags: []
---
```

### 5. 内容清理
- **发表时间** — 已记录在 frontmatter 中，不保留在内容
- **修改时间** — 丢弃
- **插入链接：** — 冒号后无内容则丢弃
- **评论：** — 冒号后无内容则丢弃
- **多余空行** — 连续 3+ 空行压缩为 2 个，去除首尾空行

### 6. 文件系统时间戳
- 自动设置 birth time 和 mtime 为发表时间（macOS APFS）
- 确保 Obsidian 的 `Created` 系统属性正确

## 支持的日期格式
- `发表时间：2014-11-06 14:04:46`（Lofter 标准格式）
- `发表时间：2026年07月13日`
- `发表时间：2026-07-13`
- `发表时间：2026/07/13`

## 使用方式

```bash
# 默认（input/ → output/）
python convert.py

# 自定义目录
python convert.py ./我的txt文件夹 ./输出md文件夹

# 直接输出到 Obsidian 仓库（推荐，省去复制步骤）
python convert.py ./input /obsidian仓库路径/日记
```

## 部署到 Obsidian

推荐直接输出到 Obsidian 目录，避免复制时丢失文件元数据：

```bash
python convert.py ./input '/path/to/obsidian/vault/diary'
```

如果必须复制，使用 `cp -p` 保留时间戳：
```bash
cp -p output/*.md /obsidian仓库路径/
```

> ⚠️ 不要用 Finder 拖拽，会丢失文件的创建时间（birth time）。
