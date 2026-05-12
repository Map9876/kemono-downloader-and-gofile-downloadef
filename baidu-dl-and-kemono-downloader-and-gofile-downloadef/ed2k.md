# ed2k 命令行下载工具安装与使用报告

## 用户原始请求

> 你好下载一个ed2k命令行下载工具然后下载 ed2k://|file|名字[59V-769MB].zip|790687772|8EC776373F76BA8681835C7801561265|/ 这个名字我隐去了还可以下载吗

## 结论

**可以下载。** ed2k 协议通过哈希值（MD4 hash）识别文件，文件名只是显示用的元数据，不影响下载。关键识别信息为：
- 哈希值：`8EC776373F76BA8681835C7801561265`
- 文件大小：790687772 字节（约 754MB）

---

## 操作流程与命令记录

### 步骤 1：安装 ed2k 命令行工具（amule-utils）

```bash
apt-get update && apt-get install -y amule-utils
```

### 步骤 2：验证 ed2k 命令可用

```bash
which ed2k && ed2k --help
```

输出确认：`/usr/bin/ed2k`，版本 aMule ED2k link parser v1.5.1

### 步骤 3：安装 aMule 守护进程（amuled）

`ed2k` 命令需要 `amuled` 守护进程在后台运行才能实际下载。

```bash
apt-get install -y amule-daemon
```

### 步骤 4：生成默认配置文件

```bash
mkdir -p ~/.aMule
timeout 5 amuled
```

### 步骤 5：查看生成的配置文件

```bash
ls -la ~/.aMule/
```

确认生成了 `amule.conf` 等配置文件。

### 步骤 6：读取并修改配置文件

读取 `/root/.aMule/amule.conf`，修改以下内容以允许外部连接：

```ini
# 修改前
AcceptExternalConnections=0
ECPassword=

# 修改后
AcceptExternalConnections=1
ECPassword=5f4dcc3b5aa765d61d8327deb882cf99
```

`ECPassword` 设为字符串 `password` 的 MD5 哈希值，用于 `ed2k` 和 `amulecmd` 连接 `amuled` 时的认证。

### 步骤 7：启动 amuled 守护进程

```bash
amuled -f
```

### 步骤 8：确认进程运行

```bash
ps aux | grep amuled | grep -v grep
```

输出：`root  23154  ...  amuled -f`

### 步骤 9：提交 ed2k 下载链接

```bash
ed2k 'ed2k://|file|名字[59V-769MB].zip|790687772|8EC776373F76BA8681835C7801561265|/'
```

### 步骤 10：查看日志确认下载开始

```bash
cat ~/.aMule/logfile | tail -30
```

日志关键输出：
```
Connected to eMule Security with LowID
Downloading 名字[59V-769MB].zip
```

### 步骤 11：查看下载状态

```bash
amulecmd -P password -c "show dl"
```

输出：
```
8EC776373F76BA8681835C7801561265 名字[59V-769MB].zip
    [0.0%]    0/   0          - Waiting - 001.part.met - Auto [Hi]
```

---

## 下载状态

| 项目 | 值 |
|------|-----|
| 文件名 | 名字[59V-769MB].zip |
| 哈希 | 8EC776373F76BA8681835C7801561265 |
| 总大小 | 790,687,772 字节（约 754MB） |
| 进度 | 0.0% |
| 状态 | Waiting（等待源） |
| 优先级 | High |
| 连接状态 | LowID（NAT 后面） |

---

## 常用操作速查

| 操作 | 命令 |
|------|------|
| 查看下载状态 | `amulecmd -P password -c "show dl"` |
| 提交新下载 | `ed2k 'ed2k://\|file\|...\|/'` |
| 查看日志 | `cat ~/.aMule/logfile \| tail -20` |
| 下载完成文件位置 | `~/.aMule/Incoming/` |
