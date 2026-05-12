---
name: gpu-encode-test
description: GPU 编码器测试技能。用于字幕烧录后使用 GPU 硬件加速编码（NVENC / VAAPI / QSV）进行速度和画质对比测试。基于 x264 CRF=19 基准，找到速度最快且画质接近的 GPU 编码参数。
---

# GPU 编码器测试技能

本技能用于在使用 ffmpeg 烧录字幕后，测试各种 GPU 编码器的速度和画质，找到最优参数。

## 适用场景

- 字幕烧录后需要 GPU 加速编码提升速度
- 对比不同 GPU 编码器（NVENC / VAAPI / QSV）的速度和画质
- 基于已有 x264 CRF=19 基准，匹配同等画质的最快 GPU 参数

## 前置条件

### 检查 GPU 和可用编码器

```bash
# 检查 GPU 信息
nvidia-smi 2>/dev/null && echo "--- NVIDIA GPU 可用 ---" || echo "--- 无 NVIDIA GPU ---"
lspci | grep -iE "vga|3d|display" 2>/dev/null
ls /dev/dri/ 2>/dev/null && echo "--- Intel/AMD iGPU 可用 ---" || echo "--- 无 iGPU ---"

# 检查 ffmpeg 支持的 GPU 编码器
ffmpeg -encoders 2>/dev/null | grep -iE "nvenc|vaapi|qsv"
```

### 编码器列表

| 编码器 | 厂商 | 编解码 | 说明 |
|---|---|---|---|
| `h264_nvenc` | NVIDIA | H.264 | NVIDIA 独显 GPU |
| `hevc_nvenc` | NVIDIA | HEVC | NVIDIA 独显 GPU |
| `hevc_vaapi` | Intel/AMD | HEVC | iGPU VAAPI |
| `h264_vaapi` | Intel/AMD | H.264 | iGPU VAAPI |
| `hevc_qsv` | Intel | HEVC | Intel Quick Sync |
| `h264_qsv` | Intel | H.264 | Intel Quick Sync |

---

## 测试流程

### 0. 固定测试条件（所有编码器必须一致）

**所有编码器必须使用完全相同的视频片段、字幕、字体、滤镜参数，只改变 `-c:v` 编码器及其参数。**

```bash
INPUT="Release.that.Witch.S01E05.1080p.CR.WEB-DL.AAC2.0.H.264-VARYG.mkv"
SRT="clean_26.srt"
FONTDIR="/workspace/downloads/fonts/OTF/SimplifiedChinese"
STYLE="force_style='FontName=SourceHanSansSC-Medium,FontSize=26,PrimaryColour=&H00F5F5F5,OutlineColour=&H00252525,Outline=0.65,MarginV=13.86666666666652,MarginR=2.66666666666664,MarginL=2.66666666666664'"
VF="subtitles=${SRT}:fontsdir=${FONTDIR}:${STYLE}"
CLIP="-ss 00:00:58 -t 00:00:30"
AUDIO="-c:a copy"
```

### 1. 准备基准片段

```bash
# x264 CRF=19 CPU 基准（必须跑，后续所有结果与它对比）
cd /workspace/downloads
time ffmpeg -y -i "$INPUT" $CLIP -vf "$VF" -c:v libx264 -crf 19 $AUDIO test_x264_crf19.mp4 2>&1 | tail -3
ls -lh test_x264_crf19.mp4
```

### 2. 测试 GPU 编码器

```bash
# ===== NVENC H.264 =====
for CQ in 24 26 28; do
  echo "=== NVENC H.264 CQ=$CQ ==="
  time ffmpeg -y -i "$INPUT" $CLIP -vf "$VF" -c:v h264_nvenc -cq $CQ -preset p4 -tune hq $AUDIO "test_nvenc_h264_cq${CQ}.mp4" 2>&1 | tail -3
  ls -lh "test_nvenc_h264_cq${CQ}.mp4"
done

# ===== NVENC HEVC =====
for CQ in 24 26 28; do
  echo "=== NVENC HEVC CQ=$CQ ==="
  time ffmpeg -y -i "$INPUT" $CLIP -vf "$VF" -c:v hevc_nvenc -cq $CQ -preset p4 -tune hq $AUDIO "test_nvenc_hevc_cq${CQ}.mp4" 2>&1 | tail -3
  ls -lh "test_nvenc_hevc_cq${CQ}.mp4"
done

# ===== VAAPI HEVC（Intel/AMD iGPU）=====
for QP in 20 24 28; do
  echo "=== VAAPI HEVC QP=$QP ==="
  time ffmpeg -y -i "$INPUT" $CLIP \
    -vf "${VF},format=nv12,hwupload" \
    -c:v hevc_vaapi -qp $QP -vaapi_device /dev/dri/renderD128 -quality quality \
    $AUDIO "test_vaapi_hevc_qp${QP}.mp4" 2>&1 | tail -3
  ls -lh "test_vaapi_hevc_qp${QP}.mp4"
done

# ===== QSV HEVC（Intel Quick Sync）=====
for QP in 20 24 28; do
  echo "=== QSV HEVC QP=$QP ==="
  time ffmpeg -y -i "$INPUT" $CLIP -vf "$VF" -c:v hevc_qsv -global_quality $QP -preset medium $AUDIO "test_qsv_hevc_qp${QP}.mp4" 2>&1 | tail -3
  ls -lh "test_qsv_hevc_qp${QP}.mp4"
done
```

### 3. 汇总对比表格

```bash
echo "=== 全部结果 ==="
for f in test_x264_crf19.mp4 test_nvenc_h264_cq*.mp4 test_nvenc_hevc_cq*.mp4 test_vaapi_hevc_qp*.mp4 test_qsv_hevc_qp*.mp4; do
  [ -f "$f" ] && ls -lh "$f"
done
```

---

## 结果记录模板

测试完成后，整理为表格：

```markdown
## GPU 编码器测试结果

测试片段：30 秒，1080p，字幕烧录

| 编码器 | 参数 | 体积 | 编码速度 | 体积对比 x264 |
|---|---|---|---|---|
| x264 (基准) | CRF=19 | X.XMB | Xs | 基准 |
| h264_nvenc | CQ=XX | X.XMB | Xs | 缩小 X% |
| hevc_nvenc | CQ=XX | X.XMB | Xs | 缩小 X% |
| hevc_vaapi | QP=XX | X.XMB | Xs | 缩小 X% |
| hevc_qsv | QP=XX | X.XMB | Xs | 缩小 X% |
```

---

## 注意事项

1. **NVENC CQ vs CRF**：NVENC 不支持 CRF，使用 `cq` 参数（0-51），通常 CQ=24-26 对应 x264 CRF=19
2. **VAAPI/QSV QP**：使用 `qp` 或 `global_quality`，范围 0-51
3. **字幕烧录 + GPU 编码**：字幕滤镜（subtitles/ass）必须在 CPU 上运行，GPU 编码只加速视频编码部分。如果字幕滤镜已经将帧转到 CPU，编码步骤可以用 `-c:v h264_nvenc` 等直接编码
4. **VAAPI 需要 hwupload**：VAAPI 编码需要先将帧上传到 GPU（`-vf 'format=nv12,hwupload'`），这会与字幕滤镜冲突。如果需要字幕烧录+VAAPI 编码，先烧录字幕输出中间文件，再用 VAAPI 编码；或者使用 `-vf "subtitles=...,format=nv12,hwupload"` 链式滤镜
5. **preset 选择**：测试时用默认/平衡 preset，找到合适质量参数后再微调 preset 平衡速度和质量

---

## 已知 CPU 基准（x264 CRF=19，30秒 1080p）

| 编码器 | CRF | 体积 | 速度 |
|---|---|---|---|
| x264 | 19 | 8.2MB | ~9.3秒 |
| x265 | 19 | 4.0MB | ~15.6秒 |
| x265 | 22 | 3.0MB | ~15.0秒 |
| SVT-AV1 | 20 | 5.0MB | >2分钟 |
| SVT-AV1 | 25 | 3.6MB | 较快 |

**用户偏好**：速度优先，选择 x264 CRF=19。
