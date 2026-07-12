#!/usr/bin/env python3
"""
Lofter → Obsidian Markdown 批量转换工具

将 Lofter 导出的 TXT 文件转换为 Obsidian 兼容的 Markdown 文件，包含：
- YAML frontmatter（created / title / tags）
- 按日期合并同天多篇
- 自动清理无用的导出元数据（修改时间、空字段）
- 设置正确的文件系统时间戳（birth time + mtime）
"""

import re
import sys
import os
import ctypes
import ctypes.util
import struct
from datetime import datetime
from pathlib import Path


def extract_publish_datetime(text: str) -> tuple[str, str] | None:
    """
    从文本中提取发表时间，返回 (完整时间, 日期部分)。

    支持格式：
    - 发表时间：2014-11-06 14:04:46  ← Lofter 导出格式
    - 发表时间：2026年07月13日
    - 发表时间：2026-07-13
    - 发表时间：2026/07/13
    """
    patterns = [
        # Lofter 格式：发表时间：2014-11-06 14:04:46
        r'发表时间[：:]\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2}\s+\d{1,2}:\d{2}:\d{2})',
        # 中文格式：2026年07月13日
        r'发表时间[：:]\s*(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日',
        # 纯日期：2026-07-13, 2026/07/13
        r'发表时间[：:]\s*(\d{4})[-/](\d{1,2})[-/](\d{1,2})',
    ]

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            if len(match.groups()) == 1:
                # Lofter 格式，完整时间
                full_datetime = match.group(1).strip()
                # 提取日期部分（首个 10 个字符 YYYY-MM-DD）
                date_part = full_datetime[:10]
                return full_datetime, date_part
            else:
                # 年月日三组
                year, month, day = match.groups()
                date_str = f"{int(year):04d}-{int(month):02d}-{int(day):02d}"
                full_datetime = f"{date_str} 00:00:00"
                return full_datetime, date_str

    return None


def clean_content(content: str) -> str:
    """清理 TXT 内容：去除修改时间、空字段、多余空行。"""
    lines = content.splitlines()

    # 要过滤掉的行（前缀匹配）
    discard_prefixes = [
        '修改时间',
        '发表时间',
    ]

    filtered_lines = []
    skip_rest = False
    for line in lines:
        stripped = line.strip()

        # 丢弃以 discard_prefixes 开头的行
        if any(stripped.startswith(p) for p in discard_prefixes):
            continue

        # 丢弃空的"插入链接："和"评论："（冒号后只有空白或无内容）
        if re.match(r'^(插入链接|评论)\s*[：:]\s*$', stripped):
            skip_rest = True
            continue

        # 如果已经遇到了要丢弃的空字段，跳过后续行
        # 但如果遇到非空行（且不是另一个空字段），停止跳过
        if skip_rest:
            if stripped == '':
                continue
            else:
                skip_rest = False

        filtered_lines.append(line)

    # 清理：将连续的 3+ 个空行压缩为最多 2 个空行，去除首尾空行
    result = '\n'.join(filtered_lines)
    # 将 3+ 个连续换行压缩为 2 个
    result = re.sub(r'\n{3,}', '\n\n', result)
    # 去除首尾空白
    result = result.strip()

    return result


def parse_txt_file(txt_path: Path) -> dict | None:
    """解析单个 TXT 文件，返回结构化信息。"""
    content = txt_path.read_text(encoding="utf-8")

    # 提取发表时间
    result = extract_publish_datetime(content)
    if not result:
        print(f"  ⚠️ 跳过：未找到发表时间 - {txt_path.name}")
        return None

    full_datetime, date_part = result
    title = txt_path.stem
    cleaned = clean_content(content)

    return {
        "date_part": date_part,
        "full_datetime": full_datetime,
        "title": title,
        "content": cleaned,
        "filename": txt_path.name,
    }


def build_entry_md(entry: dict, is_first: bool) -> str:
    """构建单篇文章的 MD 内容。"""
    # 非第一篇时，在标题后追加时间（hh:mm:ss）
    if is_first:
        heading = f"### {entry['title']}"
    else:
        # 从 full_datetime 提取 hh:mm:ss，如 "2014-11-06 16:22:10" → "16:22:10"
        time_part = entry['full_datetime'][-8:] if ' ' in entry['full_datetime'] else ''
        heading = f"### {entry['title']} {time_part}"
    md = f"{heading}\n\n{entry['content']}"
    return md


def set_btime_macos(path: str, timestamp: float) -> bool:
    """在 macOS 上设置文件创建时间（birth time），使用系统 setattrlist 调用。"""
    try:
        libc = ctypes.CDLL(ctypes.util.find_library('c'))

        class AttrList(ctypes.Structure):
            _fields_ = [
                ('bitmapcount', ctypes.c_ushort),
                ('reserved', ctypes.c_ushort),
                ('commonattr', ctypes.c_uint),
                ('volattr', ctypes.c_uint),
                ('dirattr', ctypes.c_uint),
                ('fileattr', ctypes.c_uint),
                ('forkattr', ctypes.c_uint),
            ]

        # ATTR_CMN_CRTIME = 0x00000020
        attr = AttrList(
            bitmapcount=16, reserved=0,
            commonattr=0x00000020,
            volattr=0, dirattr=0, fileattr=0, forkattr=0,
        )

        # timespec: tv_sec (int64) + tv_nsec (int64)
        buf = struct.pack('<qq', int(timestamp), 0)

        result = libc.setattrlist(
            path.encode('utf-8'),
            ctypes.byref(attr),
            buf,
            len(buf),
            0,
        )
        return result == 0
    except Exception:
        return False


def set_file_timestamp(file_path: Path, datetime_str: str):
    """用发表时间同时设置文件的 mtime 和 birth time（macOS），让 Obsidian 正确识别。"""
    try:
        dt = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M:%S")
        ts = dt.timestamp()
        # 设置修改时间和访问时间
        os.utime(file_path, (ts, ts))
        # 设置创建时间（macOS）
        if sys.platform == 'darwin':
            set_btime_macos(str(file_path), ts)
    except Exception:
        pass  # 静默失败，不影响主流程


def main():
    # 默认输入输出目录
    script_dir = Path(__file__).parent
    input_dir = script_dir / "input"
    output_dir = script_dir / "output"

    # 支持命令行参数：python txt_to_md.py <输入目录> <输出目录>
    if len(sys.argv) >= 2:
        input_dir = Path(sys.argv[1])
    if len(sys.argv) >= 3:
        output_dir = Path(sys.argv[2])

    if not input_dir.exists():
        print(f"❌ 输入目录不存在: {input_dir}")
        sys.exit(1)

    # 创建输出目录
    output_dir.mkdir(parents=True, exist_ok=True)

    # 查找并解析所有 txt 文件
    txt_files = sorted(input_dir.glob("*.txt"))
    if not txt_files:
        print(f"❌ 在 {input_dir} 中未找到 .txt 文件")
        sys.exit(1)

    print(f"📂 输入目录: {input_dir}")
    print(f"📂 输出目录: {output_dir}")
    print(f"📄 找到 {len(txt_files)} 个 TXT 文件\n")

    # 解析所有文件
    entries = []
    for txt_file in txt_files:
        entry = parse_txt_file(txt_file)
        if entry:
            entries.append(entry)

    # 按日期分组
    groups: dict[str, list[dict]] = {}
    for entry in entries:
        date = entry["date_part"]
        if date not in groups:
            groups[date] = []
        groups[date].append(entry)

    # 按日期排序 — 先写到临时目录，设好时间戳后再移到输出目录
    # Obsidian 的文件监听器只在文件移入输出目录后才索引，此时时间戳已正确
    import tempfile
    import shutil
    tmp_dir = Path(tempfile.mkdtemp(dir=output_dir.parent, prefix=".tmp_md_"))

    total_entries = 0
    try:
        for date_part in sorted(groups.keys()):
            day_entries = groups[date_part]
            day_entries.sort(key=lambda e: e["full_datetime"])

            first = day_entries[0]
            merged_parts = []

            for i, entry in enumerate(day_entries):
                entry_md = build_entry_md(entry, is_first=(i == 0))
                if i == 0:
                    merged_parts.append(entry_md)
                else:
                    merged_parts.append(f"---\n\n{entry_md}")

            merged_body = "\n\n".join(merged_parts)

            frontmatter = f"""---
title: {first['title']}
created: {first['full_datetime']}
tags: []
---

"""
            md_content = frontmatter + merged_body + "\n"

            # 先写入临时文件，设好时间戳
            tmp_path = tmp_dir / f"{date_part}.md"
            tmp_path.write_text(md_content, encoding="utf-8")
            set_file_timestamp(tmp_path, first['full_datetime'])

            # 再移到输出目录 — Obsidian 此时才感知到该文件
            final_path = output_dir / f"{date_part}.md"
            shutil.move(str(tmp_path), str(final_path))

            file_names = ", ".join(e["filename"] for e in day_entries)
            print(f"  ✅ 已生成: {final_path.name} ({len(day_entries)}篇: {file_names})")
            total_entries += len(day_entries)
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

    print(f"\n🎉 完成！生成 {len(groups)} 个 MD 文件，共合并 {total_entries} 篇内容")


if __name__ == "__main__":
    main()
