# japanese-asmr-parser

japaneseasmr.com 音频下载器。解析页面，提取 RJ 编号，高速下载 mp3/m3u8 音频。

## 下载速度

使用 [nilaoda/N_m3u8DL-RE](https://github.com/nilaoda/N_m3u8DL-RE) 作为 HLS 下载引擎，实测速度对比：

| 方案 | 速度 | 300MB 预估时间 |
|------|------|---------------|
| **N_m3u8DL-RE** | **5.60 MB/s** | **~54s** |
| curl | 3.39 MB/s | ~88s |
| httpx 并行 (16线程) | 0.45 MB/s | ~11min |
| yt-dlp | 0.15 MB/s | ~33min |

比 yt-dlp 快 **37 倍**，比 Python 多线程快 **12 倍**。

## 使用

```bash
cd japanese-asmr-parser
pip install -r requirements.txt
```

下载音频（默认）：

```bash
python -m japanese_asmr download https://japaneseasmr.com/144236/
```

仅下载 mp3/m3u8 音频，不渲染视频：

```bash
python -m japanese_asmr download https://japaneseasmr.com/144236/ --no-video
```

指定输出目录：

```bash
python -m japanese_asmr download https://japaneseasmr.com/144236/ -o ./my_downloads
```

仅查看页面信息（不下载）：

```bash
python -m japanese_asmr info https://japaneseasmr.com/144236/
```

提取 RJ 编号：

```bash
python -m japanese_asmr rj https://japaneseasmr.com/144236/
```

首次使用会自动下载 N_m3u8DL-RE 二进制文件（18MB），支持 Linux / macOS / Windows。

## Python API

```python
from japanese_asmr.parser import parse_page

page = parse_page("https://japaneseasmr.com/144236/")
print(page.title)        # 标题
print(page.rj_number)    # RJ 编号
print(page.audio_urls)   # mp3 或 m3u8 音频链接
print(page.image_url)    # 封面图
```

## 支持格式

- **mp3** — 直接文件下载
- **m3u8 (HLS)** — 通过 N_m3u8DL-RE 多线程下载分段并自动合并，无 N_m3u8DL-RE 时回退到 Python 下载

## 依赖

- Python >= 3.9
- httpx, beautifulsoup4, click
- ffmpeg（渲染视频时需要）
- N_m3u8DL-RE（自动安装，HLS 下载时需要）
