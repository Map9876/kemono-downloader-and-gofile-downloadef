# FFmpeg 字幕滤镜指南

## Subtitles 滤镜

ffmpeg 中的 `subtitles` 滤镜将字幕渲染到视频帧上。

### 基本语法

```bash
-vf "subtitles=filename.srt"
```

### 关键参数

- `filename`：字幕文件路径（推荐使用绝对路径）
- `fontsdir`：包含字体文件的目录（.otf/.ttf）
- `force_style`：覆盖字幕样式
- `charenc`：字符编码（例如：UTF-8, GBK）

### SRT 完整示例

```bash
ffmpeg -i input.mkv \
-vf "subtitles=/path/to/subtitle.srt:fontsdir=/path/to/fonts/:force_style='FontName=Arial,FontSize=24,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000'" \
-c:v libx264 -crf 23 -c:a copy \
output.mp4
```

## ASS 滤镜

`ass` 滤镜专门用于 ASS/SSA 字幕文件。

### 基本语法

```bash
-vf "ass=filename.ass"
```

### 示例

```bash
ffmpeg -i input.mkv -vf "ass=/path/to/subtitle.ass" output.mp4
```

## Force Style 格式

`force_style` 参数接受逗号分隔的 key=value 对：

```
FontName=字体名称,FontSize=大小,PrimaryColour=颜色,OutlineColour=颜色,Outline=宽度,MarginV=垂直边距,MarginL=左边距,MarginR=右边距
```

### 常用样式参数

| 参数 | 说明 | 示例 |
|-----------|-------------|---------|
| FontName | 字体 PostScript 名称 | SourceHanSansSC-Medium |
| FontSize | 字体大小（像素） | 24 |
| PrimaryColour | 文本颜色（ABGR） | &H00FFFFFF |
| OutlineColour | 描边颜色（ABGR） | &H00000000 |
| Outline | 描边宽度 | 2.5 |
| MarginV | 垂直边距 | 20 |
| MarginL | 左边距 | 10 |
| MarginR | 右边距 | 10 |
| Alignment | 文本对齐（1-9） | 2 |

## 颜色格式

颜色使用 ABGR 格式指定（Alpha-蓝-绿-红）：

```
&H00BBGGRR
```

示例：
- `&H00FFFFFF` = 白色（Alpha=00, Blue=FF, Green=FF, Red=FF）
- `&H00000000` = 带透明度的黑色
- `&H00252525` = 深灰色

## 视频编码选项

烧录字幕时，考虑这些编码设置：

### 质量控制

```bash
-c:v libx264 -crf 23 -preset medium
```

- **CRF**（恒定速率因子）：18-28（数值越低质量越好，文件越大）
- **Preset**：ultrafast, superfast, veryfast, faster, fast, medium, slow, slower, veryslow

### 音频

```bash
-c:a copy  # 复制音频不重新编码
# 或
-c:a aac -b:a 192k  # 重新编码为 AAC
```

## 常见用例

### 带自定义样式的 SRT

```bash
ffmpeg -i video.mp4 \
-vf "subtitles=/path/to/subs.srt:fontsdir=/usr/share/fonts/:force_style='FontName=DejaVuSans,FontSize=28,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2'" \
output.mp4
```

### 带原始样式的 ASS

```bash
ffmpeg -i video.mp4 -vf "ass=/path/to/subs.ass" output.mp4
```

### 多语言字幕

对于多个字幕轨道，使用多个字幕滤镜或创建单独的输出文件：

```bash
# 英文字幕
ffmpeg -i video.mp4 -vf "ass=english.ass" video_en.mp4

# 中文字幕
ffmpeg -i video.mp4 -vf "ass=chinese.ass" video_cn.mp4
```

## 性能优化

1. **使用绝对路径**来避免路径解析问题
2. **在处理完整视频前用短片段测试**
3. **使用 `-ss` 和 `-t`** 测试特定时间范围：
   ```bash
   -ss 00:01:00 -t 00:00:30  # 测试从 1 分钟开始的 30 秒
   ```
4. **考虑硬件加速**以加快处理速度：
   ```bash
   -c:v h264_nvenc  # NVIDIA GPU
   -c:v h264_videotoolbox  # macOS
   ```
