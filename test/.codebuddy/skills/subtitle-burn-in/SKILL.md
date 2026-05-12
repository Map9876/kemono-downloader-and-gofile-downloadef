---
name: subtitle-burn-in
description: 本技能应用于需要使用 ffmpeg 将 ASS/SRT 字幕烧录到视频文件中的场景。包含 ASS 字幕样式、字体配置、正确字号计算、MKV 内嵌字幕提取、中文字幕流自动识别、MKV 字体提取、Docker torrent 下载等专业知识。用于字幕烧录、ASS/SRT 转换以及内嵌字幕的视频压缩。
---

# 字幕烧录技能

本技能提供使用 ffmpeg 将字幕烧录到视频文件的专业知识，特别擅长 ASS 字幕样式和字体配置。

## 适用场景

在以下情况下使用本技能：
- 将 ASS 或 SRT 字幕烧录到视频文件
- 从 MKV 提取内嵌字幕流（自动识别中文字幕）
- 从 MKV 提取内嵌字体文件
- 使用 Docker 下载 torrent/磁力资源
- 在 ffmpeg 中配置字幕样式（字体、颜色、大小）
- 字幕格式转换（ASS/SRT）
- 计算字幕渲染的正确字体大小
- 确保字幕外观与原始样式一致
- ASS 多样式智能分流（主对话底部 + 注释顶部双字幕压制）

## 环境准备

### 安装 ffmpeg

```bash
apt update && apt install -y ffmpeg
```

### 下载思源黑体（每次必执行）

**重要：每次执行字幕烧录前，必须先执行此步骤。** 不要使用 `apt install fonts-noto-cjk`，因为 Noto 版本的字体 PostScript 名称是 `Noto Sans CJK SC Medium`，与 Adobe 版本不同。必须从 GitHub 下载 Adobe 官方版本，PostScript 名称才是 `SourceHanSansSC-Medium`。

```bash
FONTDIR="/workspace/downloads/fonts"
mkdir -p "$FONTDIR"

# 仅在字体不存在时下载（已存在则跳过）
if [ ! -f "$FONTDIR/OTF/SimplifiedChinese/SourceHanSansSC-Medium.otf" ]; then
  cd "$FONTDIR"
  curl -L -o SourceHanSansSC.zip "https://github.com/adobe-fonts/source-han-sans/releases/download/2.004R/SourceHanSansSC.zip"
  unzip -o SourceHanSansSC.zip -d ./
  rm -f SourceHanSansSC.zip
fi
```

下载完成后字体路径：
- **fontsdir**: `$FONTDIR/OTF/SimplifiedChinese/`
- **PostScript 名称**: `SourceHanSansSC-Medium`
- **字体文件**: `SourceHanSansSC-Medium.otf`

---

## Docker Torrent 下载流程

当用户需要下载 torrent 或磁力资源时，使用以下流程：

### 1. 创建下载目录

```bash
mkdir -p /workspace/downloads
cd /workspace/downloads
```

### 2. 下载 torrent 文件

如果下载的是 torrent 文件 URL：

```bash
docker run --rm -v $(pwd):/downloads -w /downloads alpine wget <torrent_url> -O <filename>.torrent
```

### 3. 使用 aria2 下载内容

```bash
docker run --rm -v $(pwd):/downloads -w /downloads \
  --name aria2_downloader -d alpine sh -c \
  "apk add --no-cache aria2 && aria2c --dir=/downloads --file-allocation=none --enable-rpc=false <torrent_file>"
```

### 4. 监控下载进度

```bash
docker logs aria2_downloader 2>&1 | tail -20
```

### 5. 停止下载

```bash
docker stop aria2_downloader
```

### 6. 检查下载文件

```bash
ls -lh /workspace/downloads/
```

### 状态说明
- `[#a49f43 80MiB/215MiB(37%)` - 正在下载
- `[#a49f43 SEED(0.0)` - 下载完成，开始做种

---

## MKV 内嵌字幕提取

### 一键提取中文字幕（自动识别 + 清理标签）

**不要分步操作。** 用一条命令自动匹配中文字幕流、提取 SRT、清理 HTML 标签，一步到位：

```bash
# 自动识别中文字幕流 → 提取 SRT → 清理 <font> 等标签 → 输出纯文本+时间轴
STREAM=$(ffprobe -i input.mkv 2>&1 | grep -i "Stream.*Subtitle" | grep -iE "chi|chinese|zh|zh-cn|zhcn|cn" | head -1 | grep -oP 'Stream #\K[0-9]+:[0-9]+') && ffmpeg -y -i input.mkv -map "$STREAM" -f srt - 2>/dev/null | sed 's/<[^>]*>//g' > chinese_subtitle.srt
```

**说明**：ffmpeg 的 ASS→SRT 转换会把 ASS override 标签（`{\b0}`、`{\i1}` 等）转为 HTML 标签（`<b>`、`<i>`、`<font>`），无法直接跳过。用管道 `ffmpeg ... | sed 's/<[^>]*>//g'` 可以一步完成清理，无需中间文件。

```bash
# 如需提取 ASS（保持原始样式，用于智能分流等场景）
STREAM=$(ffprobe -i input.mkv 2>&1 | grep -i "Stream.*Subtitle" | grep -iE "chi|chinese|zh|zh-cn|zhcn|cn" | head -1 | grep -oP 'Stream #\K[0-9]+:[0-9]+') && ffmpeg -y -i input.mkv -map "$STREAM" -c:s ass chinese_subtitle.ass
```

**中文匹配关键词（优先级从高到低）：**
`chi`, `chinese`, `zh`, `zh-cn`, `zh_CN`, `zhcn`, `cn`, `zho`, `中文`

如果自动识别失败（未匹配到），再手动用 `ffprobe -i input.mkv 2>&1 | grep -i "Stream.*Subtitle"` 查看所有字幕流并手动指定。

### 从 MKV 提取内嵌字体

MKV 文件可能内嵌了字幕所需的字体文件（attachments），需要提取出来供 ASS 渲染使用：

```bash
# 1. 查看内嵌的附件（字体等）
ffprobe -i input.mkv 2>&1 | grep -i "Stream.*Attachment" -A2
```

输出示例：
```
Stream #0:16: Attachment: otf
    Metadata:
      filename        : AdobeArabic-Bold.otf
Stream #0:17: Attachment: ttf
    Metadata:
      filename        : arial.ttf
```

```bash
# 2. 提取所有附件到指定目录（推荐使用 mkvextract）
apt install -y mkvtoolnix
mkdir -p fonts
cd fonts

# 列出所有附件 ID
mkvextract attachments input.mkv 1:font1.ttf 2:font2.ttf 3:font3.otf ...
```

**注意**：先通过 ffprobe 查看所有附件的文件名，然后按编号提取。例如如果有 17 个附件：

```bash
mkvextract attachments input.mkv 1:AdobeArabic-Bold.otf 2:arial.ttf 3:arialbd.ttf ... 17:fontname.ttf
```

**备选方案（ffmpeg）**：某些 ffmpeg 版本支持 dump_attachment，但不稳定，优先使用 mkvextract。

提取后，字体文件可在 `fonts/` 目录中找到（.ttf/.otf 文件）。

---

## 核心概念

### ASS 与 SRT 字幕

**ASS 字幕**包含完整的样式信息：
- 字体名称、大小、颜色
- 边框/描边设置
- 位置和对齐方式
- 特效和动画

**SRT 字幕**只包含纯文本：
- 无样式信息
- 需要在 ffmpeg 中手动配置字体
- 需要 force_style 参数来设置外观

### 字体大小计算

使用 SRT 字幕配合 ffmpeg 的 subtitles 滤镜时，需要根据 ASS 文件参数计算 FontSize：

```
FontSize = ass_FontSize / (PlayResY / 288)
```

**ASS 文件示例：**
```
PlayResY: 1080
Fontsize: 80

FontSize = 26（用户固定值，适用于 1080p 视频）
```

### 字体名称查找

使用字体的 PostScript 名称，而不是文件名。要找到正确的字体名称：
- 在 Android 上：使用 MT 管理器查看字体文件信息
- 在字体元数据中查找 "Post Script" 字段
- 示例："SourceHanSansSC-Medium"（不是 .ttf 文件名）

## 字幕烧录工作流程

### 完整流程（MKV 内嵌中文字幕 + 智能分流）

1. **安装环境**：`apt update && apt install -y ffmpeg`
2. **下载思源黑体**：从 GitHub 下载 Adobe 版本（见上方"下载思源黑体"步骤，每次必执行）
3. **识别中文字幕流**：`ffprobe -i input.mkv 2>&1 | grep -i "Stream.*Subtitle"`
4. **提取中文字幕并清理标签**：`ffmpeg -i input.mkv -map 0:N -c:s ass chinese_subtitle.ass && sed 's/<[^>]*>//g' input.srt > clean.srt`
5. **智能分流**：`python3 ass_smart_split.py chinese_subtitle.ass --output-dir ./srt`
6. **查看 ffmpeg 命令**：脚本自动输出，复制到 Android 或服务器执行
7. **烧录字幕**：使用 `fontsdir=/workspace/downloads/fonts/OTF/SimplifiedChinese/` 指定字体目录

### 方法一：ASS 字幕烧录（最推荐 — 替换字体后直接渲染）

**最优方案**：从 MKV 提取 ASS → sed 替换字体名 → `ass` 滤镜 + `fontsdir` 渲染。保留所有原始样式/特效/位置/动画，无需转 SRT。

```bash
FONTDIR="/workspace/downloads/fonts/OTF/SimplifiedChinese"

# 1. 提取 ASS（一键自动识别中文字幕流）
STREAM=$(ffprobe -i input.mkv 2>&1 | grep -i "Stream.*Subtitle" | grep -iE "chi|chinese|zh|zh-cn|zhcn|cn" | head -1 | grep -oP 'Stream #\K[0-9]+:[0-9]+') && ffmpeg -y -i input.mkv -map "$STREAM" -c:s ass chinese_subtitle.ass

# 2. 替换 ASS 中所有字体名为思源黑体（保持其他样式不变）
sed -i 's/Fontname:[^,]*/Fontname:SourceHanSansSC-Medium/g' chinese_subtitle.ass

# 3. 烧录（ass 滤镜自动读取 ASS 样式，fontsdir 提供字体）
ffmpeg -y -i input.mkv \
  -vf "ass=chinese_subtitle.ass:fontsdir=${FONTDIR}" \
  -c:v libx264 -crf 19 -c:a copy \
  output.mkv
```

**如需调整字号**（如测试 26 号字）：
```bash
# 同时替换字体名和字号
sed -i 's/Fontname:[^,]*/Fontname:SourceHanSansSC-Medium/g; s/Fontsize:[0-9.]*/Fontsize:26/g' chinese_subtitle.ass
```

**优势**：
- 保留 ASS 所有特性（位置、动画、特效、多样式）
- 无需 SRT 转换，无标签清理问题
- 一条 `sed` 统一替换字体，无 force_style 覆盖问题
- libass 自动换行（`WrapStyle: 0` 时，长字幕按智能规则自动折行）

### 方法二：SRT 字幕烧录（带自定义样式）

如果只需要纯文本字幕（不需要 ASS 特效/位置），用 SRT + force_style：

```bash
FONTDIR="/workspace/downloads/fonts/OTF/SimplifiedChinese"

# 一键提取 + 清理 SRT
STREAM=$(ffprobe -i input.mkv 2>&1 | grep -i "Stream.*Subtitle" | grep -iE "chi|chinese|zh|zh-cn|zhcn|cn" | head -1 | grep -oP 'Stream #\K[0-9]+:[0-9]+') && ffmpeg -y -i input.mkv -map "$STREAM" -f srt - 2>/dev/null | sed 's/<[^>]*>//g' > clean.srt

ffmpeg -y -i input.mkv \
  -vf "subtitles=clean.srt:fontsdir=${FONTDIR}:force_style='FontName=SourceHanSansSC-Medium,FontSize=26,PrimaryColour=&H00F5F5F5,OutlineColour=&H00252525,Outline=0.65,MarginV=13.86666666666652,MarginR=2.66666666666664,MarginL=2.66666666666664'" \
  -c:v libx264 -crf 19 -c:a copy \
  output.mkv
```

**关键参数：**
- `fontsdir`：**必须**指向 `/workspace/downloads/fonts/OTF/SimplifiedChinese/`（GitHub 下载的 Adobe 版本）
- `FontName`：**必须**使用 `SourceHanSansSC-Medium`（Adobe 版本的 PostScript 名称）
- SRT 文件**必须**先 `sed 's/<[^>]*>//g'` 清理 `<font>` 等标签，否则 force_style 不生效

### 提取 ASS 样式信息

从 ASS 文件中，从 [V4+ Styles] 部分提取样式定义：

```
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Text - CN,Source Han Sans SC Medium,80,&H00F5F5F5,&H000000FF,&H00252525,&H00000000,0,0,0,0,100,100,1,0,1,2.5,0,2,10,10,52,1
```

**映射到 ffmpeg 参数：**
- `Fontname` → `FontName`
- `Fontsize` → 使用公式计算
- `PrimaryColour` → `PrimaryColour`
- `OutlineColour` → `OutlineColour`
- `Outline` → `Outline`
- `MarginV` → `MarginV`
- `MarginR` → `MarginR`
- `MarginL` → `MarginL`

## 捆绑资源

### 参考文档

- `references/ffmpeg-subtitle-guide.md`：详细的 ffmpeg 字幕滤镜文档和示例
- `references/ass-style-reference.md`：ASS 字幕样式格式参考

## 最佳实践

1. **首选 ASS 直接渲染**（方法一）— sed 替换字体名 + ass 滤镜，保留所有原始样式/特效/位置，无需 SRT 转换
2. **仅需纯文本字幕时用 SRT + force_style**（方法二）— 适用于不需要 ASS 特效的简洁字幕场景
3. **多样式 ASS 建议先智能分流** — 用 `ass_smart_split.py` 拆分为 main.srt + note.srt，避免字幕叠加
4. **自动换行**：libass 的 `WrapStyle: 0`（默认）会自动智能折行长字幕，通常无需手动拆行
5. **每次烧录前检查字体**：确认 `fontsdir` 下 `SourceHanSansSC-Medium.otf` 存在，PostScript 名称为 `SourceHanSansSC-Medium`
6. **在处理完整视频前先用短片段测试**：`-ss 00:01:00 -t 00:00:30`
7. **修改前保留原始文件的备份**
8. **使用适当的 CRF 值**（20-24 以获得质量与大小的良好平衡）

## 常见问题

- **字体名称错误**：`apt install fonts-noto-cjk` 的 PostScript 名称是 `Noto Sans CJK SC Medium`，**不是** `SourceHanSansSC-Medium`。必须从 GitHub 下载 Adobe 版本
- **force_style 不生效**：SRT 中含有 `<font>` 等标签会覆盖 force_style，必须先 `sed 's/<[^>]*>//g'` 清理
- **字体未找到**：确保 fontsdir 指向 GitHub 下载的 `/workspace/downloads/fonts/OTF/SimplifiedChinese/`
- **大小不正确**：使用公式：fontsize / (PlayResY / 288)
- **颜色不匹配**：从 ASS 文件复制精确的十六进制值（例如 &H00F5F5F5）
- **MKV 内嵌字体缺失**：使用 `ffmpeg -dump_attachment:t "" fonts/` 提取

---

## ASS → SRT 自动转换

### ffmpeg 转换能力

ffmpeg 可以从 MKV 提取 ASS 字幕并自动转换为 SRT：

```bash
# 提取 ASS（保持原始格式，含样式/特效/位置/动画）
ffmpeg -i input.mkv -map 0:3 -c:s ass output.ass

# 直接输出 SRT（ffmpeg 自动转换）
ffmpeg -i input.mkv -map 0:3 output.srt
```

### 转换限制

| 内容 | ASS | SRT |
|---|---|---|
| 时间轴 | 精确到厘秒 | 精确到厘秒 |
| 纯文本 | 保留 | 保留 |
| 字体/颜色/大小 | 保留 | **全部丢失** |
| 位置/对齐 ({\pos}, {\an}) | 保留 | **丢失** |
| 特效 ({\fad}, {\blur}, {\clip}) | 保留 | **标签残留在文本中** |
| 动画 ({\t}, {\move}, {\k}) | 保留 | **标签残留在文本中** |
| 多样式/多角色 | 保留 | **全部统一** |

**结论**：ffmpeg 的 ASS→SRT 转换是基础的，只保留时间轴和纯文本。对于带 `{\pos}`、`{\clip}`、`{\t}` 等标签的复杂 ASS（如 OP/ED 逐字动画），转 SRT 后 ASS override 标签会作为普通文本残留在内容里。

### ASS→SRT + force_style 的优势

这正是 `SRT + force_style` 方案的价值所在：
1. **ASS→SRT** 只提取时间轴和纯文本（丢弃所有样式/特效）
2. **force_style** 统一指定字体、大小、颜色、边距
3. 适用于只需要简洁字幕的场景，不需要原始复杂特效

---

## 用户实际工作流（Android 端 + SRT 统一样式压制）

### 适用场景

用户在 Android 设备上对任意下载的视频统一烧录中文字幕，使用固定的思源黑体样式。流程：

1. 下载视频（torrent/直链/其他）
2. 从 MKV 提取中文字幕流 → ASS
3. ASS → SRT（丢弃原始样式）
4. SRT + force_style 统一压制

### 步骤 1：提取中文字幕并转为 SRT

```bash
# 查看字幕流
ffprobe -i input.mkv 2>&1 | grep -i "Stream.*Subtitle"

# 找到中文字幕流（如 Stream #0:3(chi)），提取 ASS
ffmpeg -i input.mkv -map 0:3 output.ass
```

### 步骤 1.5：智能分流（推荐 — 解决多字幕样式叠加问题）

**问题**：ASS 文件通常包含多种样式（主对话、注释、画面文字、OP/ED 歌词等），直接转 SRT 后所有样式合并，烧录时多行字幕会叠加在一起无法区分。

**方案**：使用 `ass_smart_split.py` 将 ASS 智能拆分为 `main.srt`（主对话，底部）+ `note.srt`（注释/画面文字，顶部），用两个 `subtitles` 滤镜分别烧录。

```bash
# 基本用法 — 自动分类
python3 ass_smart_split.py output.ass --output-dir ./srt

# 手动指定哪些样式放顶部
python3 ass_smart_split.py output.ass --output-dir ./srt --top-styles "Note,Title,Screen,ED - CN"

# 自定义字体和大小
python3 ass_smart_split.py output.ass --fontsdir /path/to/fonts --font SourceHanSansSC-Medium --fontsize 26

# 调整阈值（默认 10%，低于此比例的样式归为注释）
python3 ass_smart_split.py output.ass --threshold 0.05
```

**分类规则（优先级从高到低）：**
1. `--top-styles` 手动指定的样式 → 顶部
2. 名称包含 `UP/Note/Sign/Title/Screen/注释/备注/画面/标题/顶部` → 顶部
3. 事件数占比低于 `--threshold`（默认 10%）→ 顶部
4. 其余 → 底部（主对话）

**输出文件：**
- `main.srt` — 主对话字幕（Alignment=2 底部居中）
- `note.srt` — 注释/画面文字（Alignment=8 顶部居中）
- `all.srt` — 全部合并（单文件备用）
- 还会打印可直接使用的 ffmpeg 命令

**脚本源码**：`/workspace/ass-preview/tools/ass_smart_split.py`（304行，纯 Python，无外部依赖）

### 步骤 2：用固定样式烧录字幕（Android 端命令）

**双字幕压制（主字幕底部 + 注释顶部）：**

```bash
ffmpeg -i "/storage/emulated/0/Android/output.mkv" \
  -vf "subtitles=/storage/emulated/0/srt/main.srt:fontsdir=/storage/emulated/0/srt/:force_style='FontName=SourceHanSansSC-Medium,FontSize=26,PrimaryColour=&H00F5F5F5,OutlineColour=&H00252525,Outline=0.65,MarginV=13.86666666666652,MarginR=2.66666666666664,MarginL=2.66666666666664,Alignment=2', \
       subtitles=/storage/emulated/0/srt/note.srt:fontsdir=/storage/emulated/0/srt/:force_style='FontName=SourceHanSansSC-Medium,FontSize=26,PrimaryColour=&H00F5F5F5,OutlineColour=&H00252525,Outline=0.65,MarginV=52,MarginR=2.66666666666664,MarginL=2.66666666666664,Alignment=8'" \
  -c:v libx264 -crf 19 -c:a copy \
  "/storage/emulated/0/srt/output.mkv"
```

**仅主字幕压制（无注释字幕时）：**

```bash
ffmpeg -i "/storage/emulated/0/Android/output.mkv" \
  -vf "subtitles=/storage/emulated/0/srt/ok.srt:fontsdir=/storage/emulated/0/srt/:force_style='FontName=SourceHanSansSC-Medium,FontSize=26,PrimaryColour=&H00F5F5F5,OutlineColour=&H00252525,Outline=0.65,MarginV=13.86666666666652,MarginR=2.66666666666664,MarginL=2.66666666666664'" \
  -c:v libx264 -crf 19 -c:a copy \
  "/storage/emulated/0/srt/测试.mkv"
```

**双滤镜关键参数说明：**
- 主字幕 `Alignment=2`（底部居中），注释 `Alignment=8`（顶部居中）
- 注释字幕 `MarginV=52` 比主字幕 `MarginV=13.866` 大，确保不贴边
- 两个 `subtitles` 滤镜用逗号连接，ffmpeg 会按顺序叠加渲染

### 步骤 3：观察编码速率

ffmpeg 默认终端输出就会显示实时编码进度，包括 `speed=X`：

```
frame=  120 fps=25.0 q=23.0 size=    1024kB time=00:00:05.00 bitrate=1677.7kbits/s speed=1.25x
```

**各字段含义：**
- `frame`：已编码帧数
- `fps`：当前编码帧率
- `q`：当前量化值（CRF模式下≈23）
- `size`：输出文件大小
- `time`：已编码的时间长度
- `bitrate`：当前比特率
- `speed=X`：**编码速率**（相对于实时播放的倍数）。`speed=1.0x` 表示实时速度，`speed=2.5x` 表示比实时快2.5倍

**如需更详细的进度信息**，添加 `-progress pipe:1 -stats`：

```bash
ffmpeg -progress pipe:1 -stats -i input.mkv \
  -vf "subtitles=..." \
  -c:v libx264 -crf 19 -c:a copy output.mkv
```

**预估总时间**：用 ffprobe 获取视频时长，除以 speed 倍数：

```bash
# 获取视频时长
ffprobe -i input.mkv -show_entries format=duration -v quiet -of csv="p=0"
# 输出: 5400.0 (秒) = 1小时30分
# 如果 speed=1.5x，预估耗时: 5400/1.5 = 3600秒 = 1小时
```

### 完整一键脚本（Linux/服务器端）

```bash
#!/bin/bash
# burn_subtitle.sh - 从 MKV 提取中文字幕并烧录
# 用法: ./burn_subtitle.sh input.mkv output.mkv [subtitle_stream]

INPUT="$1"
OUTPUT="$2"
STREAM="${3:-auto}"  # 自动检测或手动指定（如 0:3）

if [ -z "$INPUT" ] || [ -z "$OUTPUT" ]; then
  echo "用法: $0 <input.mkv> <output.mkv> [stream_id]"
  exit 1
fi

# ===== 1. 下载思源黑体（每次必执行） =====
FONTDIR="/workspace/downloads/fonts/OTF/SimplifiedChinese"
mkdir -p /workspace/downloads/fonts
if [ ! -f "$FONTDIR/SourceHanSansSC-Medium.otf" ]; then
  echo "下载思源黑体..."
  cd /workspace/downloads/fonts
  curl -L -o SourceHanSansSC.zip "https://github.com/adobe-fonts/source-han-sans/releases/download/2.004R/SourceHanSansSC.zip"
  unzip -o SourceHanSansSC.zip -d ./ > /dev/null
  rm -f SourceHanSansSC.zip
  echo "思源黑体下载完成: $FONTDIR"
fi

# ===== 2. 自动检测中文字幕流 =====
if [ "$STREAM" = "auto" ]; then
  STREAM=$(ffprobe -i "$INPUT" 2>&1 | grep -i "Stream.*Subtitle" | grep -iE "chi|chinese|zh|zh-cn|zhcn|cn" | head -1 | grep -oP 'Stream #\K[0-9]+:[0-9]+')
  if [ -z "$STREAM" ]; then
    echo "未找到中文字幕流，可手动指定: $0 $1 $2 0:N"
    ffprobe -i "$INPUT" 2>&1 | grep -i "Stream.*Subtitle"
    exit 1
  fi
  echo "检测到中文字幕流: #$STREAM"
fi

# ===== 3. 提取 SRT 并清理标签（管道一步完成） =====
CLEAN_SRT=$(mktemp --suffix=.srt)
echo "提取字幕流 #$STREAM → 纯文本 SRT..."
ffmpeg -y -i "$INPUT" -map "$STREAM" -f srt - 2>/dev/null | sed 's/<[^>]*>//g' > "$CLEAN_SRT"
echo "SRT 行数: $(wc -l < "$CLEAN_SRT")"

# ===== 4. 烧录字幕 =====
echo "开始烧录字幕..."
ffmpeg -y -i "$INPUT" \
  -vf "subtitles=${CLEAN_SRT}:fontsdir=${FONTDIR}:force_style='FontName=SourceHanSansSC-Medium,FontSize=26,PrimaryColour=&H00F5F5F5,OutlineColour=&H00252525,Outline=0.65,MarginV=13.86666666666652,MarginR=2.66666666666664,MarginL=2.66666666666664'" \
  -c:v libx264 -crf 19 -c:a copy \
  "$OUTPUT"

rm -f "$CLEAN_SRT"
echo "完成！输出: $OUTPUT"
ls -lh "$OUTPUT"
```

---

## force_style 参数速查

### 用户固定参数（思源黑体 Medium）

```
FontName=SourceHanSansSC-Medium
FontSize=26
PrimaryColour=&H00F5F5F5
OutlineColour=&H00252525
Outline=0.65
MarginV=13.86666666666652
MarginR=2.66666666666664
MarginL=2.66666666666664
```

### 所有可用 force_style 参数

| 参数 | 说明 | 示例 |
|---|---|---|
| FontName | 字体PostScript名称 | `SourceHanSansSC-Medium` |
| FontSize | 字号（1080p 固定值） | `26` |
| PrimaryColour | 主文字颜色 | `&H00F5F5F5` |
| SecondaryColour | 卡拉OK颜色 | `&H000000FF` |
| OutlineColour | 描边颜色 | `&H00252525` |
| BackColour | 阴影颜色 | `&H00000000` |
| Outline | 描边宽度 | `0.65` |
| Shadow | 阴影深度 | `0` |
| Alignment | 对齐方式(1-9) | `2`(底部居中) |
| MarginV | 底部边距 | `13.866` |
| MarginL | 左边距 | `2.666` |
| MarginR | 右边距 | `2.666` |
| Bold | 粗体(-1=自动) | `-1` |
| Italic | 斜体 | `0` |
| Underline | 下划线 | `0` |
| StrikeOut | 删除线 | `0` |
| Spacing | 字间距 | `0` |
| Angle | 旋转角度 | `0` |
| BorderStyle | 边框模式(1=轮廓,3=不透明框) | `1` |
