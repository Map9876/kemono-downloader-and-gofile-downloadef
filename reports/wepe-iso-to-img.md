# WePE ISO 下载并转换为 IMG 记录

## 日期
2026-05-11

## 目的
下载 WePE 64位 V2.3 ISO 镜像，转换为 RAW IMG 格式，供 EtchDroid 写入 U 盘使用。

## 操作步骤

### 1. 安装依赖
```bash
apt-get update -qq && apt-get install -y -qq qemu-utils wget
```

### 2. 下载 ISO
```bash
wget -c -O WePE_64_V2.3.iso "https://dl.pyfn.cn:1710/%E5%B8%B8%E7%94%A8%E9%95%9C%E5%83%8F/PE/WePE/WePE_64_V2.3.iso"
```

- **下载链接**: https://dl.pyfn.cn:1710/%E5%B8%B8%E7%94%A8%E9%95%9C%E5%83%8F/PE/WePE/WePE_64_V2.3.iso
- **文件大小**: 218MB (227,559,424 bytes)
- **输出文件**: `/workspace/WePE_64_V2.3.iso`

### 3. 确认文件完整性
- 确认文件大小为 218MB，非 `.iso.temp` 临时文件（未下载完的文件会有 `.temp` 后缀）

### 4. 转换为 IMG
```bash
qemu-img convert -f raw -O raw WePE_64_V2.3.iso wepe64.img
```

- **输出文件**: `/workspace/wepe64.img`
- **输出大小**: 218MB
- **文件名无空格**（避免后续工具处理出错）

### 5. 后续使用
使用 EtchDroid 将 `wepe64.img` 写入 U 盘：
- **EtchDroid 项目**: https://github.com/EtchDroid/EtchDroid/

## 踩坑记录

| 坑 | 说明 |
|----|------|
| 文件名带空格 | 如 `win xp.img` 会导致工具报错，应使用 `winxp.img` 或 `wepe64.img`，不带空格 |
| .iso.temp 文件 | 下载未完成会产生 `.iso.temp` 临时文件，必须确认下载完成后才是完整 `.iso` |
