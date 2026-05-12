#!/usr/bin/env python3
"""
提取和解析 ASS 字幕样式信息。
此脚本从 ASS 文件提取样式定义并生成 ffmpeg 兼容的配置。
"""

import re
import json
import sys
import argparse
from pathlib import Path


def parse_ass_styles(ass_file_path):
    """解析 ASS 文件中的所有样式。"""
    with open(ass_file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 查找样式部分
    styles_match = re.search(r'\[V4\+ Styles\](.*?)(?:\[|$)', content, re.DOTALL)
    if not styles_match:
        return None

    styles_section = styles_match.group(1)

    # 提取格式行
    format_line = None
    for line in styles_section.split('\n'):
        if line.startswith('Format:'):
            format_line = line
            break

    if not format_line:
        return None

    # 解析格式字段
    format_fields = [field.strip() for field in format_line.split(':')[1].split(',')]
    format_dict = {field: i for i, field in enumerate(format_fields)}

    # 解析所有样式行
    styles = {}
    for line in styles_section.split('\n'):
        if line.startswith('Style:'):
            # 提取样式名称和值
            style_part = line.split(':', 1)[1].strip()
            style_values = [v.strip() for v in style_part.split(',')]
            style_name = style_values[format_dict['Name']]
            styles[style_name] = {
                field: style_values[format_dict[field]]
                for field in format_fields
            }

    # 从 Script Info 提取 PlayRes
    play_res = {}
    script_match = re.search(r'\[Script Info\](.*?)\[', content, re.DOTALL)
    if script_match:
        script_section = script_match.group(1)
        for line in script_section.split('\n'):
            if line.startswith('PlayResX:'):
                play_res['PlayResX'] = int(line.split(':')[1].strip())
            elif line.startswith('PlayResY:'):
                play_res['PlayResY'] = int(line.split(':')[1].strip())

    return {
        'styles': styles,
        'PlayRes': play_res
    }


def calculate_ffmpeg_fontsize(ass_fontsize, play_res_y):
    """从 ASS 字体大小计算 ffmpeg FontSize。"""
    return ass_fontsize / (play_res_y / 288)


def style_to_ffmpeg_force_style(style_dict, play_res_y=None):
    """将 ASS 样式转换为 ffmpeg force_style 参数。"""
    if play_res_y:
        try:
            ass_fontsize = float(style_dict['Fontsize'])
            ffmpeg_fontsize = calculate_ffmpeg_fontsize(ass_fontsize, play_res_y)
        except (ValueError, KeyError):
            ffmpeg_fontsize = None
    else:
        ffmpeg_fontsize = None

    force_style_parts = []

    # 字体名称
    if 'Fontname' in style_dict:
        fontname = style_dict['Fontname']
        # 移除引号（如果有）
        fontname = fontname.strip('"')
        force_style_parts.append(f"FontName={fontname}")

    # 字体大小（如果已计算）
    if ffmpeg_fontsize:
        force_style_parts.append(f"FontSize={ffmpeg_fontsize}")

    # 颜色
    if 'PrimaryColour' in style_dict:
        force_style_parts.append(f"PrimaryColour={style_dict['PrimaryColour']}")
    if 'OutlineColour' in style_dict:
        force_style_parts.append(f"OutlineColour={style_dict['OutlineColour']}")

    # 描边
    if 'Outline' in style_dict:
        try:
            outline = float(style_dict['Outline'])
            # 从 ASS 单位（通常是 1/8 像素）转换为 ffmpeg
            ffmpeg_outline = outline / 8 * 3
            force_style_parts.append(f"Outline={ffmpeg_outline}")
        except (ValueError, KeyError):
            pass

    # 边距
    if 'MarginV' in style_dict:
        try:
            margin_v = float(style_dict['MarginV'])
            # 从 ASS 单位转换为 ffmpeg
            ffmpeg_margin_v = margin_v / 8
            force_style_parts.append(f"MarginV={ffmpeg_margin_v}")
        except (ValueError, KeyError):
            pass

    if 'MarginL' in style_dict:
        try:
            margin_l = float(style_dict['MarginL'])
            ffmpeg_margin_l = margin_l / 8
            force_style_parts.append(f"MarginL={ffmpeg_margin_l}")
        except (ValueError, KeyError):
            pass

    if 'MarginR' in style_dict:
        try:
            margin_r = float(style_dict['MarginR'])
            ffmpeg_margin_r = margin_r / 8
            force_style_parts.append(f"MarginR={ffmpeg_margin_r}")
        except (ValueError, KeyError):
            pass

    return ','.join(force_style_parts)


def generate_ffmpeg_command(video_path, subtitle_path, force_style, fonts_dir, output_path, crf=23):
    """生成字幕烧录的 ffmpeg 命令。"""
    command = f"""ffmpeg -i "{video_path}" \\
-vf "subtitles={subtitle_path}:fontsdir={fonts_dir}:force_style='{force_style}'" \\
-c:v libx264 -crf {crf} -c:a copy \\
"{output_path}" """
    return command


def main():
    parser = argparse.ArgumentParser(description='提取 ASS 样式用于 ffmpeg 字幕烧录')
    parser.add_argument('ass_file', help='ASS 字幕文件路径')
    parser.add_argument('--style', help='要提取的特定样式名称（默认：全部）')
    parser.add_argument('--json', action='store_true', help='以 JSON 格式输出')
    parser.add_argument('--ffmpeg', action='store_true', help='生成 ffmpeg 命令模板')
    parser.add_argument('--video', help='视频文件路径（用于 --ffmpeg）')
    parser.add_argument('--fonts-dir', help='字体目录（用于 --ffmpeg）')
    parser.add_argument('--output', help='输出视频路径（用于 --ffmpeg）')

    args = parser.parse_args()

    ass_path = Path(args.ass_file)
    if not ass_path.exists():
        print(f"错误：未找到 ASS 文件：{ass_path}", file=sys.stderr)
        sys.exit(1)

    # 解析 ASS 文件
    parsed = parse_ass_styles(ass_path)
    if not parsed:
        print("错误：无法解析 ASS 文件", file=sys.stderr)
        sys.exit(1)

    styles = parsed['styles']
    play_res = parsed['PlayRes']

    # 获取用于字体大小计算的 play_res_y
    play_res_y = play_res.get('PlayResY', 288)

    # 如果指定了样式名称，则过滤
    if args.style:
        if args.style not in styles:
            print(f"错误：未找到样式 '{args.style}'", file=sys.stderr)
            print(f"可用样式：{', '.join(styles.keys())}", file=sys.stderr)
            sys.exit(1)
        styles = {args.style: styles[args.style]}

    # 以 JSON 格式输出
    if args.json:
        output_data = {
            'PlayRes': play_res,
            'styles': styles
        }
        print(json.dumps(output_data, indent=2, ensure_ascii=False))
        return

    # 生成 ffmpeg 命令
    if args.ffmpeg:
        if not args.style:
            print("错误：--ffmpeg 需要 --style", file=sys.stderr)
            sys.exit(1)
        if not args.video or not args.fonts_dir or not args.output:
            print("错误：--ffmpeg 需要 --video、--fonts-dir 和 --output", file=sys.stderr)
            sys.exit(1)

        style_dict = styles[args.style]
        force_style = style_to_ffmpeg_force_style(style_dict, play_res_y)
        subtitle_path = str(ass_path.absolute())

        # 检查文件是 ASS 还是 SRT
        if ass_path.suffix.lower() == '.ass':
            # 对于 ASS，我们可以使用 ass 滤镜
            ffmpeg_cmd = f"""ffmpeg -i "{args.video}" \\
-vf "ass={subtitle_path}" \\
-c:v libx264 -crf 23 -c:a copy \\
"{args.output}" """
        else:
            # 对于 SRT，使用带有 force_style 的 subtitles 滤镜
            ffmpeg_cmd = generate_ffmpeg_command(
                args.video,
                subtitle_path,
                force_style,
                args.fonts_dir,
                args.output
            )

        print(ffmpeg_cmd)
        return

    # 默认：打印样式
    print(f"PlayRes: {play_res}")
    print(f"\n字体大小计算公式：")
    print(f"FontSize = ass_Fontsize / (PlayResY / 288)")
    print(f"        = ass_Fontsize / ({play_res_y} / 288)")
    print(f"        = ass_Fontsize / {play_res_y / 288:.2f}")
    print()

    for style_name, style_dict in styles.items():
        print(f"\n{'='*60}")
        print(f"样式：{style_name}")
        print('='*60)
        for key, value in style_dict.items():
            print(f"  {key:20s}: {value}")

        # 计算并显示 ffmpeg 参数
        print(f"\nFFmpeg Force Style：")
        force_style = style_to_ffmpeg_force_style(style_dict, play_res_y)
        print(f"  {force_style}")


if __name__ == '__main__':
    main()
