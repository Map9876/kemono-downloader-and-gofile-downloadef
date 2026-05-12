---
name: edgeone-pages
description: 当用户需要通过 CLI 将静态网站（HTML/CSS/JS）部署到 EdgeOne Pages 时使用此技能。涵盖完整工作流：安装 Node.js 环境、安装 EdgeOne CLI、使用 API Token 认证、将本地文件或文件夹部署到 EdgeOne Pages，以及验证部署。当用户提到部署网站、上传 HTML 页面、发布到 EdgeOne，或需要一键部署命令时使用此技能。
---

# EdgeOne Pages 部署

## 概述

使用 EdgeOne CLI 将静态网站（HTML/CSS/JS）部署到腾讯云 EdgeOne Pages。支持通过 API Token 认证一键部署，适用于 CI/CD 流水线或本地部署。

## 前置要求

- EdgeOne Pages API Token（可在 EdgeOne Pages 控制台获取）

## 快速开始

### 1. 一键安装环境（Linux/Debian）

```bash
apt update && apt install -y nodejs npm && npm install -g edgeone edgeone-cli && npm link edgeone-cli
```

> 此命令直接安装 Node.js、npm、EdgeOne 部署 CLI（`edgeone`）和 EdgeOne 缓存管理 CLI（`edgeone-cli`），无需检查。环境已安装时可重复执行（幂等）。
> - **`edgeone`** = Pages 部署命令（`edgeone pages deploy ...`）
> - **`edgeone-cli`** = 缓存管理命令（`edgeone-cli purge/prefetch ...`）

### 3. 一键部署

直接使用 API Token 部署文件夹或 ZIP 文件：

```bash
edgeone-cli pages deploy <目录或ZIP> -n <项目名> -t <Token> [-e production|preview]
```

**已配置的项目：**

| 项目名 | 项目ID | 域名 | API Token |
|--------|--------|------|-----------|
| `cloud-function-test` | pages-7f4d5f2usynr | cloud-function-test.edgeone.run | `JLRWYcpuAv7D+7/RKZF5o6Izy3XhWf/U93ApyVp0CKM=` |
| `dlsite-china` | pages-xlolltjycfco | dlsite-china.map987.edgeone.run | `JLRWYcpuAv7D+7/RKZF5o6Izy3XhWf/U93ApyVp0CKM=` |

**参数说明：**

| 参数 | 是否必填 | 描述 |
|---|---|---|
| `directoryOrZip` | 否 | 要部署的文件夹或 ZIP 路径。省略时 CLI 会自动从项目根目录构建。 |
| `-n, --name` | 是 | 项目名称。项目不存在则自动创建。 |
| `-t, --token` | 是 | 用于认证的 API Token。 |
| `-e, --env` | 否 | 目标环境：`production`（默认）或 `preview`。 |

### 4. 验证部署

部署成功后，CLI 会输出访问地址：

```
EDGEONE_DEPLOY_URL=https://<项目名>.edgeone.run
```

使用 curl 验证：

```bash
curl -s --max-time 10 https://<项目名>.edgeone.run | head -5
```

## 部署流程

### 部署单个 HTML 文件

将单个 HTML 文件放入文件夹作为 `index.html` 进行部署：

```bash
# 创建部署目录
mkdir -p /tmp/deploy
cp /path/to/page.html /tmp/deploy/index.html

# 部署
edgeone pages deploy /tmp/deploy -n my-project -t <API_TOKEN>
```

### 部署已构建的项目

对于有构建产物的项目（如 `dist/`）：

```bash
edgeone-cli pages deploy ./dist -n my-project -t <API_TOKEN>
```

### 部署到预览环境

```bash
edgeone-cli pages deploy ./dist -n my-project -t <API_TOKEN> -e preview
```

## 命令输出解析

部署成功后，CLI 会输出关键信息：

```
EDGEONE_DEPLOY_URL=https://<项目名>.edgeone.run?eo_token=xxx&eo_time=xxx
EDGEONE_DEPLOY_TYPE=preset
EDGEONE_PROJECT_ID=pages-xxxxxxxxxxxx
```

- `EDGEONE_DEPLOY_URL`：部署的线上地址（可能包含临时认证参数）
- `EDGEONE_PROJECT_ID`：用于控制台管理的项目 ID
- 同时会打印控制台 URL，可直接访问管理

**重要：** 部署完成后务必将完整的 CLI 输出报告给用户，包括部署地址和项目 ID。

## 脚本

### `scripts/deploy.sh`

一键部署脚本，用于将本地 HTML 文件或文件夹部署到 EdgeOne Pages。

用法：
```bash
scripts/deploy.sh <文件或文件夹> <项目名> [production|preview]
```

注意：脚本内部已硬编码 API Token，无需手动传入。

详见脚本文件。

## 参考资料

### `references/cli-commands.md`

完整的 EdgeOne CLI 命令参考，包括所有子命令、参数和环境变量管理。

## 常见问题

- **部署时出现 MethodNotAllowed 错误**：请确认 API Token 正确且有足够权限。
- **项目已存在**：CLI 会复用已有项目，这是正常行为。
- **部署超时**：EdgeOne Pages 部署可能需要 1-3 分钟，请耐心等待。
- **npm install 失败**：请先确认已安装 Node.js >= 16（参见步骤 1），并确保网络正常。
- **API Token**：已硬编码在部署脚本中，无需每次手动输入。

## Edge Functions vs Cloud Functions

### 目录规范对比

| 目录名 | 使用场景 | 路由规则 | 文件示例 | 对应路径 |
|--------|----------|----------|----------|----------|
| `edge-functions/` | CLI部署(推荐) | 文件名即路由 | `index.js` | `/` (根路径) |
| `edge-functions/` | CLI部署(推荐) | 支持`[[...]]`通配 | `[[default]].js` | 所有未匹配路径 |
| `cloud-functions/` | CLI部署(Cloud Func) | 文件名即路由 | `proxy.js` | `/proxy` |
| `functions/` | 控制台部署 | 文件名即路由 | `proxy.js` | `/proxy` |

### 关键区别

- **CLI部署**: 用 `edge-functions/` 或 `cloud-functions/` 目录
- **控制台部署**: 用 `functions/` 目录，且需在控制台设置输出目录为 `static/`
- **不能混用**：把 `functions/` 目录通过CLI上传，里面的JS不会被识别为函数路由！
