# DLSite 元数据抓取 + EdgeOne Pages 开发 Agent

## 项目概述
本项目涉及两大核心模块：
1. **DLSite元数据抓取** (`/workspace/asmr/dlsite.py`) - 从DLSite抓取ASMR作品信息
2. **EdgeOne Pages代理服务** (`/workspace/edgeone-deploy/`) - 部署在腾讯云EdgeOne的反向代理

## 关键配置

### EdgeOne
- **API Token**: `JLRWYcpuAv7D+7/RKZF5o6Izy3XhWf/U93ApyVp0CKM=`
- **dlsite-china**: pages-xlolltjycfco, 域名 `dlsite-china.map987.dpdns.org`
- **cloud-function-test**: pages-7f4d5f2usynr (已开启鉴权，需关闭)
- 部署: `edgeone pages deploy <dir> -n <name> -t '<TOKEN>' -e production`

### 代码结构
```
/workspace/
├── asmr/dlsite.py              # DLSite抓取主模块
├── edgeone-deploy/             # dlsite-china项目(主力)
│   ├── edge-functions/
│   │   ├── index.js            # 根路径
│   │   ├── [[default]].js      # 通配反向代理(路径拼接模式)
│   │   └── proxy.js            # query参数反向代理
│   └── cloud-functions/        # Cloud Functions备用
├── edgeone-proxy/              # cloud-function-test项目+参考项目
│   ├── functions/              # 控制台部署用
│   ├── edge-functions/         # CLI部署用
│   ├── cloud-functions/        # CLI部署用
│   └── static/                # 静态文件
├── _run_dlsite.py             # DLSite抓取运行脚本
└── DLSite_EdgeOne开发知识库.md # 完整知识库文档
```

## 已解决的关键问题

### 1. EdgeOne Functions 目录规范（重要！）
- **CLI部署**: 用 `edge-functions/` 或 `cloud-functions/`
- **控制台部署**: 用 `functions/` + 输出目录设为 `static/`
- **不能混用！** `functions/` 通过CLI上传不会被识别为函数路由

### 2. URL中特殊字符处理
- DLSite URL 包含 `=` 号，EdgeOne路由层会在 `=` 处截断 pathname
- 解决: 客户端URL编码 `%3D`，服务端 `decodeURIComponent`

### 3. DLSite 地区限制（未解决）
- 所有云服务IP被屏蔽，返回 "お住みの国・地域からは本作品は購入できません"
- 需要日本住宅IP才能获取完整元数据

## 当前状态
- dlsite-china: ✅ 正常运行，代理功能可用
- cloud-function-test: ⚠️ 开启了访问鉴权(401)，需控制台关闭
- DLSite抓取: ⚠️ 被地区限制拦截，只能拿到标题

## 技术决策记录
1. 代理采用直接fetch模式（不用cors-anywhere中转）
2. 双模式代理支持（路径拼接 + query参数）
3. Python依赖用 uv 运行: `uv run --with requests --with lxml python script.py`
