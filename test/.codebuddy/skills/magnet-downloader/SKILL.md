---
name: magnet-downloader
description: This skill provides a complete one-click Docker-based solution for downloading torrent files and magnet links using aria2. It should be used when users need to download torrents, magnet links, or .torrent files via a containerized environment.
---

# 磁力下载技能

基于 Docker + aria2 的一键磁力下载方案。支持 torrent 文件和磁力链接。

## 前置要求

- Docker 已安装并运行

## 一键下载命令

### 1. 下载 Torrent 文件

```bash
cd /workspace/downloads && \
docker run --rm -v $(pwd):/downloads -w /downloads --name aria2_downloader \
  alpine sh -c "apk add --no-cache aria2 && aria2c --dir=/downloads --file-allocation=none --enable-rpc=false '/downloads/$(basename /path/to/file.torrent)'" &
```

### 2. 下载磁力链接

```bash
cd /workspace/downloads && \
docker run --rm -v $(pwd):/downloads -w /downloads --name aria2_downloader \
  alpine sh -c "apk add --no-cache aria2 && aria2c --dir=/downloads --file-allocation=none --enable-rpc=false 'magnet:?xt=urn:btih:...'" &
```

### 3. 查看下载进度

```bash
docker logs -f aria2_downloader
```

### 4. 停止下载

```bash
docker stop aria2_downloader
```

## 完整操作流程

### 下载 Torrent 文件的完整流程

```bash
# 1. 准备目录
mkdir -p /workspace/downloads
cd /workspace/downloads

# 2. 复制 torrent 文件（如果是本地文件）
cp /path/to/file.torrent ./

# 3. 启动下载（后台运行）
docker run --rm -v $(pwd):/downloads -w /downloads --name aria2_downloader -d \
  alpine sh -c "apk add --no-cache aria2 && aria2c --dir=/downloads --file-allocation=none --enable-rpc=false '/downloads/file.torrent'"

# 4. 查看日志（等待下载完成）
docker logs -f aria2_downloader
# 当看到 "SEED" 时表示下载完成，按 Ctrl+C 退出日志

# 5. 停止容器
docker stop aria2_downloader

# 6. 检查结果
ls -lh /workspace/downloads/
```

### 下载磁力链接的完整流程

```bash
# 1. 准备目录
mkdir -p /workspace/downloads
cd /workspace/downloads

# 2. 启动下载（后台运行）
docker run --rm -v $(pwd):/downloads -w /downloads --name aria2_downloader -d \
  alpine sh -c "apk add --no-cache aria2 && aria2c --dir=/downloads --file-allocation=none --enable-rpc=false 'magnet:?xt=urn:btih:YOUR_MAGNET_LINK_HERE'"

# 3. 查看日志
docker logs -f aria2_downloader

# 4. 下载完成后停止
docker stop aria2_downloader
```

## 从 URL 下载 torrent 文件再下载内容

```bash
# 1. 下载 torrent 文件
cd /workspace/downloads
curl -L -o file.torrent "https://example.com/file.torrent"

# 2. 下载内容
docker run --rm -v $(pwd):/downloads -w /downloads --name aria2_downloader -d \
  alpine sh -c "apk add --no-cache aria2 && aria2c --dir=/downloads --file-allocation=none --enable-rpc=false '/downloads/file.torrent'"

# 3. 查看日志
docker logs -f aria2_downloader
```

## 日志状态说明

| 状态 | 含义 |
|------|------|
| `[#a49f43 80MiB/215MiB(37%)` | 正在下载，显示进度百分比 |
| `[#a49f43 SEED(0.0)` | 下载完成，开始做种 |
| `CN:44` | 连接数（Connections） |
| `SD:10` | 做种者数量（Seeders） |
| `DL:4.2MiB` | 下载速度 |
| `ETA:44s` | 预计剩余时间 |

## 批量下载

```bash
# 多个磁力链接依次下载
cd /workspace/downloads

for magnet in \
  "magnet:?xt=urn:btih:LINK1" \
  "magnet:?xt=urn:btih:LINK2" \
  "magnet:?xt=urn:btih:LINK3"
do
  echo "下载: $magnet"
  docker run --rm -v $(pwd):/downloads -w /downloads --name "aria2_$(date +%s)" \
    alpine sh -c "apk add --no-cache aria2 && aria2c --dir=/downloads --file-allocation=none --enable-rpc=false '$magnet'"
done
```

## 高速下载配置

如需更高的下载速度，使用以下配置：

```bash
docker run --rm -v $(pwd):/downloads -w /downloads --name aria2_downloader -d \
  alpine sh -c "apk add --no-cache aria2 && aria2c \
    --dir=/downloads \
    --file-allocation=none \
    --max-connection-per-server=16 \
    --split=32 \
    --min-split-size=10M \
    --seed-time=0 \
    --enable-rpc=false \
    'magnet:?xt=urn:btih:...'"
```

## 常见问题

### 容器无法启动
```bash
# 检查 Docker 状态
docker ps

# 检查磁盘空间
df -h
```

### 文件权限问题
```bash
# 更改文件所有者为当前用户
sudo chown -R $(id -u):$(id -g) /workspace/downloads/
```

### 下载速度慢
- 检查种子健康度（看日志中的 SD 数值）
- 使用高速下载配置增加连接数
- 尝试更换 tracker
