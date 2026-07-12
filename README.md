# Lofter → Obsidian

将 Lofter 博客导出的 TXT 文件批量转换为 Obsidian 兼容的 Markdown 文件。

## 功能

- 🗂 批量转换 Lofter TXT → Obsidian MD
- 📅 自动提取发表时间，按日期分组
- 📝 同日多篇自动合并，按时间排序
- ⏱ 后续篇目标题附带具体时间（hh:mm:ss）
- 🧹 自动清理无用元数据（修改时间、空字段）
- 📋 YAML frontmatter（`title` / `created` / `tags`）
- 🕐 正确设置文件系统时间戳（birth time + mtime）

## 安装

```bash
python3 -m venv .venv && source .venv/bin/activate
```

无需额外依赖，仅用 Python 标准库。

## 使用

```bash
# 默认（input/ → output/）
python convert.py

# 自定义路径
python convert.py ./我的txt文件夹 ./输出md文件夹

# 直接输出到 Obsidian 仓库（推荐）
python convert.py ./input '/path/to/obsidian/vault/diary'
```

## 输入格式

TXT 文件需符合 Lofter 导出格式：

```
文章标题

发表时间：2014-11-06 14:04:46
修改时间：2014-11-06 14:04:46

Tag：随笔

正文内容...

插入链接：
评论：
```

## 输出示例

```markdown
---
title: 文章标题
created: 2014-11-06 14:04:46
tags: []
---

### 文章标题

Tag：随笔

正文内容...
```

## 项目结构

```
lofter2obsidian/
├── convert.py      # 主脚本
├── input/          # 放 Lofter 导出的 .txt 文件
├── output/         # 生成的 .md 文件
├── prd.md          # 需求文档
└── README.md
```
