# -*- coding: utf-8 -*-
"""mdkiller — Markdown 文件拆分工具 CLI 入口。

用法:
    python mdkiller.py <input_file> [-o <output_dir>]

示例:
    python mdkiller.py "E:\设计\生产实习\大文档.md"
    python mdkiller.py "E:\设计\生产实习\大文档.md" -o ./output
"""

import argparse
import os
import sys

from splitter import split_markdown


def main():
    parser = argparse.ArgumentParser(
        description='mdkiller — 按标题层级拆分超大 Markdown 文件，原文零修改',
    )
    parser.add_argument(
        'input_file',
        help='源 Markdown 文件路径',
    )
    parser.add_argument(
        '-o', '--output-dir',
        default=None,
        help='输出目录（默认: {文件名}_split）',
    )

    args = parser.parse_args()

    if not os.path.isfile(args.input_file):
        print(f'[错误] 输入文件不存在: {args.input_file}')
        sys.exit(1)

    if args.output_dir is None:
        base = os.path.splitext(os.path.basename(args.input_file))[0]
        args.output_dir = os.path.join(
            os.path.dirname(args.input_file) or '.',
            f'{base}_split'
        )

    print(f'[输入] {args.input_file}')
    print(f'[输出] {args.output_dir}')
    print(f'[开始] 正在拆分...')

    stats = split_markdown(args.input_file, args.output_dir)

    print(f'[完成] 生成 {stats["folders"]} 个文件夹, {stats["files"]} 个文件')


if __name__ == '__main__':
    main()
