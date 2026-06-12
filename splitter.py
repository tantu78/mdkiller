# -*- coding: utf-8 -*-
"""mdkiller 拆分引擎 — Markdown 按标题层级拆分，原文零修改。"""

import os
import re


def sanitize_name(name: str, max_len: int = 80) -> str:
    """清洗文件名：去除 /\\:*?\"<>| 等非法字符，超长截断，空值兜底。"""
    name = name.strip()
    name = re.sub(r'[/\\:*?"<>|]', '-', name)
    name = re.sub(r'-+', '-', name)
    name = name.strip('-')
    if len(name) > max_len:
        name = name[:max_len].rstrip('-')
    return name if name else 'untitled'


def _scan_headings(lines: list[str]):
    """
    遍历所有行，标记代码块范围，收集 H1/H2 标题位置。
    返回 (code_mask, h1_list, h2_list)
      - code_mask[i]: 第 i 行是否在代码块内
      - h1_list: [(line_index, title_text), ...]
      - h2_list: [(line_index, title_text), ...]
    """
    in_code = False
    code_mask = [False] * len(lines)
    h1_list = []
    h2_list = []

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith('```'):
            in_code = not in_code
        code_mask[i] = in_code

        if in_code:
            continue

        m1 = re.match(r'^# ([^#].*)', line)
        if m1:
            h1_list.append((i, m1.group(1).strip()))
            continue

        m2 = re.match(r'^## ([^#].*)', line)
        if m2:
            h2_list.append((i, m2.group(1).strip()))

    return code_mask, h1_list, h2_list


def _write_file(filepath: str, content_lines: list[str]):
    """写入单个 MD 文件，保留原始行结构。"""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, 'w', encoding='utf-8') as f:
        f.writelines(content_lines)


def _find_h1_parent(h2_line_idx: int, h1_list: list[tuple[int, str]]) -> int:
    """返回某个 H2 行所属的 H1 索引（从 0 开始），若无归属则返回 -1。"""
    parent = -1
    for idx, (h1_line, _) in enumerate(h1_list):
        if h1_line < h2_line_idx:
            parent = idx
        else:
            break
    return parent


def _split_scenario1(lines: list[str], h1_list: list[tuple[int, str]],
                     h2_list: list[tuple[int, str]], output_dir: str) -> dict:
    """场景 1：存在一级标题。以 H1 建文件夹，H2 建 MD 文件。"""
    stats = {'folders': 0, 'files': 0}

    # 前置内容：第一个 H1 之前的所有行
    first_h1_line = h1_list[0][0]
    if first_h1_line > 0:
        preamble = lines[:first_h1_line]
        if any(l.strip() for l in preamble):
            _write_file(os.path.join(output_dir, '前置内容.md'), preamble)
            stats['files'] += 1

    # 为每个 H2 找到父 H1，分组
    h1_children: list[list[tuple[int, str]]] = [[] for _ in h1_list]
    orphan_h2s: list[tuple[int, str]] = []
    for h2_line, h2_title in h2_list:
        parent = _find_h1_parent(h2_line, h1_list)
        if parent >= 0:
            h1_children[parent].append((h2_line, h2_title))
        else:
            orphan_h2s.append((h2_line, h2_title))

    # 逐 H1 处理
    for idx, (h1_line, h1_title) in enumerate(h1_list):
        folder_name = sanitize_name(h1_title)
        folder_path = os.path.join(output_dir, folder_name)

        # H1 节的结束行：下一个 H1 的起始行，或文件末尾
        next_h1_line = h1_list[idx + 1][0] if idx + 1 < len(h1_list) else len(lines)
        children = h1_children[idx]

        if not children:
            # 无二级标题：整段 H1 内容作为一个文件
            section = lines[h1_line:next_h1_line]
            _write_file(os.path.join(folder_path, f'{sanitize_name(h1_title)}.md'), section)
            stats['files'] += 1
        else:
            # H1 标题行到第一个 H2 之间的前置内容
            intro = lines[h1_line:children[0][0]]

            for ci, (h2_line, h2_title) in enumerate(children):
                next_h2_line = (children[ci + 1][0]
                                if ci + 1 < len(children)
                                else next_h1_line)

                if ci == 0 and any(l.strip() for l in intro):
                    # 第一个 H2 文件：附上 H1 前置内容
                    content = intro + lines[h2_line:next_h2_line]
                else:
                    content = lines[h2_line:next_h2_line]

                filename = sanitize_name(h2_title) + '.md'
                _write_file(os.path.join(folder_path, filename), content)
                stats['files'] += 1

        stats['folders'] += 1

    # 尾部补充：最后一个 H1 节的最后一个边界之后、到文件末尾之间的零散内容
    last_boundary = max(
        h1_list[-1][0],
        h2_list[-1][0] if h2_list else 0
    )
    # 最后一个边界的实际结束位置
    last_end = len(lines)
    if h1_list and not h1_children[-1]:
        last_end = (h1_list[-2][0] if len(h1_list) > 1 else h1_list[-1][0])
    elif h2_list:
        last_parent = _find_h1_parent(h2_list[-1][0], h1_list)
        if last_parent >= 0:
            next_h1 = h1_list[last_parent + 1][0] if last_parent + 1 < len(h1_list) else len(lines)
            last_end = next_h1

    # 真正的尾部：last_end 之后如果有非空内容
    if last_end < len(lines):
        tail = lines[last_end:]
        if any(l.strip() for l in tail):
            _write_file(os.path.join(output_dir, '尾部补充.md'), tail)
            stats['files'] += 1

    return stats


def _split_scenario2(lines: list[str], h2_list: list[tuple[int, str]],
                     output_dir: str) -> dict:
    """场景 2：无一级标题，仅按二级标题独立拆分。"""
    stats = {'folders': 0, 'files': 0}

    if not h2_list:
        # 完全无标题，不拆分
        return stats

    # 前置内容：第一个 H2 之前
    first_h2_line = h2_list[0][0]
    if first_h2_line > 0:
        preamble = lines[:first_h2_line]
        if any(l.strip() for l in preamble):
            _write_file(os.path.join(output_dir, '前置内容.md'), preamble)
            stats['files'] += 1

    # 按 H2 切割
    for i, (h2_line, h2_title) in enumerate(h2_list):
        next_h2_line = h2_list[i + 1][0] if i + 1 < len(h2_list) else len(lines)
        content = lines[h2_line:next_h2_line]
        filename = sanitize_name(h2_title) + '.md'
        _write_file(os.path.join(output_dir, filename), content)
        stats['files'] += 1

    # 尾部补充：最后一个 H2 之后
    last_h2_end = len(lines)
    tail = lines[last_h2_end:]
    if tail and any(l.strip() for l in tail):
        _write_file(os.path.join(output_dir, '尾部补充.md'), tail)
        stats['files'] += 1

    return stats


def split_markdown(input_path: str, output_dir: str) -> dict:
    """
    主拆分函数。读取 input_path，按标题层级拆分到 output_dir。
    返回 {'folders': N, 'files': M} 统计信息。
    """
    with open(input_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    if not lines:
        return {'folders': 0, 'files': 0}

    code_mask, h1_list, h2_list = _scan_headings(lines)
    has_h1 = len(h1_list) > 0

    if has_h1:
        return _split_scenario1(lines, h1_list, h2_list, output_dir)
    else:
        return _split_scenario2(lines, h2_list, output_dir)
