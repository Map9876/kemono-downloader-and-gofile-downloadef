#!/usr/bin/env python3
"""
从 ASS 参数计算 ffmpeg 字幕滤镜的正确 FontSize。

用法：
    python fontsize-calculator.py --fontsize 80 --playresy 1080
    python fontsize-calculator.py --ass subtitle.ass [--style "Text - CN"]
"""

import argparse
import re
import sys
from pathlib import Path


def calculate_fontsize(ass_fontsize, play_res_y):
    """
    从 ASS 字体大小计算 ffmpeg FontSize。

    公式：FontSize = ass_Fontsize / (PlayResY / 288)

    参数：
        ass_fontsize: ASS 文件中的字体大小
        play_res_y: ASS 文件中的 PlayResY 值

    返回：
        ffmpeg 的计算后字体大小
    """
    return ass_fontsize / (play_res_y / 288)


def parse_ass_file(ass_path, style_name=None):
    """
    解析 ASS 文件以提取 fontsize 和 PlayResY。

    参数：
        ass_path: ASS 文件路径
        style_name: 要提取的可选样式名称（如果为 None 则返回所有）

    返回：
        包含 PlayRes 和样式信息的字典
    """
    with open(ass_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 提取 PlayRes
    play_res = {'PlayResX': 384, 'PlayResY': 288}  # 默认值
    script_match = re.search(r'\[Script Info\](.*?)\[', content, re.DOTALL)
    if script_match:
        script_section = script_match.group(1)
        for line in script_section.split('\n'):
            if line.startswith('PlayResX:'):
                play_res['PlayResX'] = int(line.split(':')[1].strip())
            elif line.startswith('PlayResY:'):
                play_res['PlayResY'] = int(line.split(':')[1].strip())

    # 提取样式
    styles_match = re.search(r'\[V4\+ Styles\](.*?)\[', content, re.DOTALL)
    styles = {}

    if styles_match:
        styles_section = styles_match.group(1)

        # 查找格式行
        format_line = None
        for line in styles_section.split('\n'):
            if line.startswith('Format:'):
                format_line = line
                break

        if format_line:
            # 解析格式
            format_fields = [f.strip() for f in format_line.split(':')[1].split(',')]
            format_dict = {field: i for i, field in enumerate(format_fields)}

            # 解析样式行
            for line in styles_section.split('\n'):
                if line.startswith('Style:'):
                    style_part = line.split(':', 1)[1].strip()
                    style_values = [v.strip() for v in style_part.split(',')]
                    current_style_name = style_values[format_dict['Name']]

                    if style_name is None or current_style_name == style_name:
                        styles[current_style_name] = {
                            field: style_values[format_dict[field]]
                            for field in format_fields
                        }

    return {
        'PlayRes': play_res,
        'styles': styles
    }


def main():
    parser = argparse.ArgumentParser(
        description='从 ASS 参数计算 FontSize for ffmpeg',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # 从手动值计算
  python fontsize-calculator.py --fontsize 80 --playresy 1080

  # 从 ASS 文件提取（所有样式）
  python fontsize-calculator.py --ass subtitle.ass

  # 从 ASS 文件提取特定样式
  python fontsize-calculator.py --ass subtitle.ass --style "Text - CN"

  # 提取并显示 ffmpeg 命令模板
  python fontsize-calculator.py --ass subtitle.ass --ffmpeg
        """
    )

    parser.add_argument('--fontsize', type=float, help='ASS 文件中的字体大小')
    parser.add_argument('--playresy', type=int, help='ASS 文件中的 PlayResY 值')
    parser.add_argument('--ass', type=str, help='要解析的 ASS 文件路径')
    parser.add_argument('--style', type=str, help='要提取的特定样式名称')
    parser.add_argument('--ffmpeg', action='store_true', help='输出 ffmpeg 命令模板')

    args = parser.parse_args()

    # 从 ASS 文件解析
    if args.ass:
        ass_path = Path(args.ass)
        if not ass_path.exists():
            print(f"错误：未找到 ASS 文件：{ass_path}", file=sys.stderr)
            sys.exit(1)

        parsed = parse_ass_file(ass_path, args.style)
        play_res = parsed['PlayRes']
        styles = parsed['styles']

        if not styles:
            if args.style:
                print(f"错误：未找到样式 '{args.style}'", file=sys.stderr)
            else:
                print("错误：ASS 文件中未找到样式", file=sys.stderr)
            sys.exit(1)

        play_res_y = play_res['PlayResY']
        print(f"ASS 文件：{ass_path}")
        print(f"PlayResX: {play_res['PlayResX']}")
        print(f"PlayResY: {play_res_y}")
        print()

        for style_name, style_dict in styles.items():
            ass_fontsize = float(style_dict['Fontsize'])
            ffmpeg_fontsize = calculate_fontsize(ass_fontsize, play_res_y)

            print(f"样式：{style_name}")
            print(f"  ASS FontSize: {ass_fontsize}")
            print(f"  PlayResY: {play_res_y}")
            print(f"  除数因子：{play_res_y / 288:.4f}")
            print(f"  FFmpeg FontSize: {ffmpeg_fontsize:.10f}")

            if args.ffmpeg:
                fontname = style_dict.get('Fontname', '').strip('"')
                primary_color = style_dict.get('PrimaryColour', '')
                outline_color = style_dict.get('OutlineColour', '')

                print(f"\nFFmpeg force_style 参数：")
                print(f"  FontName={fontname}")
                print(f"  FontSize={ffmpeg_fontsize:.10f}")
                print(f"  PrimaryColour={primary_color}")
                print(f"  OutlineColour={outline_color}")

                # 计算描边和边距（ASS 使用 1/8 像素单位）
                outline = float(style_dict.get('Outline', 2))
                ffmpeg_outline = outline / 8 * 3

                margin_v = float(style_dict.get('MarginV', 10))
                ffmpeg_margin_v = margin_v / 8

                margin_l = float(style_dict.get('MarginL', 10))
                ffmpeg_margin_l = margin_l / 8

                margin_r = float(style_dict.get('MarginR', 10))
                ffmpeg_margin_r = margin_r / 8

                print(f"  Outline={ffmpeg_outline:.10f}")
                print(f"  MarginV={ffmpeg_margin_v:.10f}")
                print(f"  MarginL={ffmpeg_margin_l:.10f}")
                print(f"  MarginR={ffmpeg_margin_r:.10f}")

                force_style = f"FontName={fontname},FontSize={ffmpeg_fontsize:.10f},PrimaryColour={primary_color},OutlineColour={outline_color},Outline={ffmpeg_outline:.10f},MarginV={ffmpeg_margin_v:.10f},MarginL={ffmpeg_margin_l:.10f},MarginR={ffmpeg_margin_r:.10f}"

                print(f"\n完整的 force_style：")
                print(f"  {force_style}")

            print()

    # 手动计算
    elif args.fontsize and args.playresy:
        fontsize = calculate_fontsize(args.fontsize, args.playresy)
        print(f"ASS FontSize: {args.fontsize}")
        print(f"PlayResY: {args.playresy}")
        print(f"除数因子：{args.playresy / 288:.4f}")
        print(f"\nFFmpeg FontSize: {fontsize:.10f}")
        print(f"\n计算：")
        print(f"  {args.fontsize} / ({args.playresy} / 288)")
        print(f"  = {args.fontsize} / {args.playresy / 288:.4f}")
        print(f"  = {fontsize:.10f}")
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()
