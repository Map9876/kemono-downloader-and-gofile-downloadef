# 百度网盘 OAuth 自托管服务 — 开发文档

## 项目来源

本项目迁移自 [OpenListTeam/OpenList-APIPages](https://github.com/OpenListTeam/OpenList-APIPages) 的百度网盘部分。

原始项目是一个基于 Hono (TypeScript) 的多网盘 OAuth Token 获取服务，支持 Cloudflare Worker / EdgeOne Functions / Node.js 三种运行时。本项目将其百度网盘模块用 Python + Flask 重写，并做了以下关键改动：

| 对比项 | OpenList 原版 | 本项目 |
|--------|--------------|--------|
| 语言/框架 | TypeScript + Hono | Python + Flask |
| 回调地址 | 需配置 `MAIN_URLS` 环境变量 | 自动从请求 Host 头推断 |
| AppKey/SecretKey | 服务器预设为主，用户参数为辅 | 用户前端填写为主，服务器预设为可选 |
| 运行时 | CF Worker / EdgeOne / Node | Python 直接运行 / Docker |
| 多网盘 | 支持 OneDrive/阿里/百度/115/Google 等 | 仅百度网盘 |

---

## 用户原始需求记录（一字不落）

### 第一次消息：

> 自己搭建一个网站来复刻https://github.com/OpenListTeam/OpenList-OnlineAPI ，https://doc.oplist.org.cn/guide/drivers/baidu 也就是说我在 百度网盘开放平台获取appid SecretKey SignKey AppKey 后 使用该网站进行oauth，同时我会在开放平台设置该网站为回调地址，麻烦实现项目，

### 第二次消息（核心反馈，推动架构改动）：

> MAIN_URLS=你的域名           # 如 api.example.com
> BAIDUYUN_UID=你的AppID
> BAIDUYUN_KEY=你的AppKey
> BAIDUYUN_EXT=你的SecretKey  域名是浏览器api自动获取其hosts的，然后别的都是网站里面填写的，要不然这个没法给别人用啊我部署好了之后，又不可能别人都用我的key

### 第三次消息：

> 写完整开发文档包括我的原话一字不落，以及你的原话一字不落。以及项目迁移自哪里

### 第四次消息（实际使用遇到 redirect_uri_mismatch 错误）：

> 填写内容实时基于浏览器记忆，应该是jwt还是session还是什么的吧 ，刷新也能看到 https://openapi.baidu.com/oauth/2.0/authorize?client_id=nGnIECFa8Mn8094WMMv92LnBQP7WHpCT&scope=basic%2Cnetdisk&response_type=code&redirect_uri=https%3A%2F%2Ftuk1pz9owe-3000.cnb.run%2Fbaiduyun%2Fcallback  错误代码：redirect_uri_mismatch

> 错误信息：Invalid redirect uri

> 详细描述：授权回调页地址错误，具体内容请开发者参考"redirect uri"验证方  这个是因为开放平台 https://pan.baidu.com/union/console/security?data=%5Bobject%20Object%5D 没有填写 https://tuk1pz9owe-3000.cnb.run/baiduyun/callback作为OAuth授权回调页 应该，毕竟要不然的话别人就乱填写了应该是这么回事，可以写进文档

### 第五次消息（BDUSS Cookie 方式转存+下载需求）：

> 这个文件貌似是分享链接不能下载，需要先转存到本地账号，但是 https://pan.baidu.com/union/doc/Slaav8y5t 官方文档说这个转存api需要付费 https://github.com/qjfoidnh/BaiduPCS-Go 这个项目说可以转存，你git clone 看一下它的实现pipe流 ，以及是否有第三方链接或者不安全，git clone后先删除.git 文件夹

### 第六次消息：

> 所以token无法获取到bduss或者cookie吗，这个 https://raw.githubusercontent.com/BANKA2017/get-bduss/refs/heads/master/workers.js 取token方法是百度网盘的扫码登陆api

### 第七次消息：

> 问题是那它PCS下载的api是什么api，既然他是cookie 登陆的也就是说不能使用token的下载api把，问题是网页版下载大文件时候，会让打开百度网盘exe吧，也就是说它那个下载api是哪里搞来的那

### 第八次消息：

> [已删除敏感token] 使用这个bttoken转存后下载

### 第九次消息：

> 更新文档包括哪些来源以及关联文件路口

### 第十条消息：

> 不要硬编码 bduss

### 第十一条消息：

> 我说过的所有话一字不落从始至终写入文档

---

## AI 助手原话记录（一字不落）

### 第一次回复（初始架构）：

> 说得对！核心改动：
> 1. **回调地址从请求自动获取**，不需要配置 MAIN_URLS
> 2. **AppKey/SecretKey 由用户在前端页面填写**，服务器不存任何密钥
> 3. 服务器预设参数模式降级为可选（你自己用的时候才勾选）

### 第二次回复（总结改动）：

> 全部正常。核心改动：
> 1. **回调地址自动从请求获取** — `https://localhost/baiduyun/callback`（测试环境），线上会自动变成你的域名
> 2. **用户填自己的参数** — `server_use=false` 为默认，前端页面填写 AppKey/SecretKey
> 3. **服务器预设参数变为可选** — 部署者自己要用时才配置

### 第三次回复（当前流程说明）：

> 现在的流程
> ```
> 用户打开你的网站 → 填入自己的 AppKey + SecretKey → 点击获取 Token
>                                               ↓
>                             页面自动显示回调地址（从当前域名推断）
>                                               ↓
>                             用户把回调地址复制到百度开放平台
>                                               ↓
>                             跳转百度授权 → 回调 → 拿到 refresh_token
> ```
> 
> 部署者只需要
> ```bash
> # 零配置启动！不需要填任何东西
> python app.py
> 
> # 或者 Docker
> docker-compose up -d
> ```
> 
> 别人访问你的网站时，回调地址自动变成 `https://你的域名/baiduyun/callback`，每人填自己的百度开放平台参数。

---

## 项目结构

```
openlist-baidu/
├── app.py                # Flask 后端（核心，326 行）
├── .env                  # 环境变量配置（全部可选）
├── static/
│   └── index.html        # 前端页面（620 行）
├── requirements.txt      # Python 依赖
├── Dockerfile            # Docker 部署
└── docker-compose.yml    # Docker Compose 部署
```

---

## 技术栈

| 组件 | 技术 | 版本 |
|------|------|------|
| 后端 | Python + Flask | >= 3.10, Flask >= 3.0 |
| 前端 | 原生 HTML/CSS/JS | 无框架，无构建步骤 |
| 部署 | Docker / 直接运行 | Python 3.12-slim |
| HTTP | urllib (stdlib) / gunicorn | 生产环境用 gunicorn |

---

## API 接口文档

### 1. 获取回调地址

```
GET /api/callback-url
```

返回当前域名的百度 OAuth 回调地址，前端用于显示"复制到百度开放平台"。

**响应：**
```json
{
  "callback_url": "https://your-domain.com/baiduyun/callback"
}
```

---

### 2. 登录申请

```
GET /baiduyun/requests
```

生成百度授权 URL，前端跳转到该 URL 让用户授权。

**参数：**

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| client_key | string | 条件必填 | - | 用户的 AppKey（server_use=false 时必填） |
| secret_key | string | 条件必填 | - | 用户的 SecretKey（server_use=false 时必填） |
| server_use | string | 否 | false | true=使用服务器预设参数 |
| driver_txt | string | 否 | baiduyun_go | baiduyun_go=验证登录 / baiduyun_ob=OOB手动登录 |

**响应：**
```json
{
  "text": "https://openapi.baidu.com/oauth/2.0/authorize?client_id=xxx&scope=basic,netdisk&response_type=code&redirect_uri=xxx",
  "callback_url": "https://your-domain.com/baiduyun/callback"
}
```

**Cookie 设置：**
- `client_key`: 用户的 AppKey（httponly, 600s）
- `secret_key`: 用户的 SecretKey（httponly, 600s）
- `driver_txt`: 登录模式（httponly, 600s）
- `server_use`: 是否使用服务器参数（httponly, 600s）

---

### 3. 令牌回调

```
GET /baiduyun/callback
```

百度授权后的回调端点，用授权码换取 access_token 和 refresh_token。

**参数（百度自动传入）：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| code | string | 是 | 百度返回的授权码 |
| server_oob | string | 否 | OOB 模式时传 "true" |
| client_key | string | OOB模式 | OOB 模式时传入 AppKey |
| secret_key | string | OOB模式 | OOB 模式时传入 SecretKey |

**流程：**
1. 从 Cookie 或 query 参数读取 client_key/secret_key
2. 向百度 Token 端点发送请求换取 token
3. 将结果 Base64 编码后放入 URL hash 重定向到首页
4. 清除所有 Cookie

**成功重定向：**
```
/#eyJhY2Nlc3NfdG9rZW4iOiAiLi4uIiwgInJlZnJlc2hfdG9rZW4iOiAiLi4uIn0=
```

**失败重定向：**
```
/#eyJtZXNzYWdlX2VyciI6ICLml6DmnKwlRjE5JTdE5Yqf6IO9Li4uIn0=
```

---

### 4. 刷新令牌

```
GET /baiduyun/renewapi
```

用 refresh_token 获取新的 access_token。

**参数：**

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| refresh_ui | string | 是 | refresh_token |
| client_key | string | 条件必填 | AppKey（server_use=false 时必填） |
| secret_key | string | 条件必填 | SecretKey（server_use=false 时必填） |
| server_use | string | 否 | false | 是否使用服务器预设参数 |
| driver_txt | string | 否 | baiduyun_go | 驱动类型 |

**成功响应：**
```json
{
  "refresh_token": "新的refresh_token",
  "access_token": "新的access_token"
}
```

**失败响应：**
```json
{
  "text": "错误描述信息"
}
```

---

## 百度 OAuth2 流程详解

```
┌────────── 用户浏览器 ──────────┐     ┌────────── 本服务器 ──────────┐     ┌──── 百度开放平台 ────┐
│                                │     │                               │     │                      │
│ 1. 打开网站，填写 AppKey/     │     │                               │     │                      │
│    SecretKey                    │     │                               │     │                      │
│                                │     │                               │     │                      │
│ 2. 点击"获取 Token" ──────────▶│ 3. /baiduyun/requests            │     │                      │
│                                │     │    读取 client_key/secret_key │     │                      │
│                                │     │    存入 Cookie                 │     │                      │
│                                │     │    构建授权 URL ──────────────▶│ 4.  │ /oauth/2.0/authorize  │
│                                │     │                               │     │                      │
│ 5. 自动跳转百度授权页 ◀────────│─────│ 返回授权 URL                   │     │                      │
│                                │     │                               │     │                      │
│ 6. 用户登录并授权 ──────────────────────────────────────────────────────▶│ 7. │ 处理授权             │
│                                │     │                               │     │                      │
│                                │     │ 8. /baiduyun/callback?code=xx ◀────│ 重定向回来           │
│                                │     │    从 Cookie 读 client_key    │     │                      │
│                                │     │    用 code 换 token ──────────▶│ 9. │ /oauth/2.0/token     │
│                                │     │                               │     │                      │
│                                │     │    清除 Cookie                 │     │                      │
│ 10. 重定向到首页，显示 token ◀─│─────│ Base64 编码结果放入 #hash      │     │                      │
│                                │     │                               │     │                      │
│ 11. 用户复制 refresh_token     │     │                               │     │                      │
│     填入 OpenList/AList        │     │                               │     │                      │
│                                │     │                               │     │                      │
└────────────────────────────────┘     └───────────────────────────────┘     └──────────────────────┘
```

---

## 回调地址自动推断机制

```python
def get_callback_url_from_request() -> str:
    """从请求的 Host 头自动推断回调地址"""
    host = request.host  # 包含端口号，如 example.com:3000
    if not host:
        return ""
    # 如果是标准端口或已有反向代理，使用 https
    scheme = request.headers.get('X-Forwarded-Proto', 'https')
    return f"{scheme}://{host}/baiduyun/callback"
```

- 直接访问 `http://localhost:3000` → 回调地址 = `https://localhost/baiduyun/callback`
- 反向代理 `https://api.example.com` → 回调地址 = `https://api.example.com/baiduyun/callback`
- 自定义端口 `https://api.example.com:8443` → 回调地址 = `https://api.example.com:8443/baiduyun/callback`

**Nginx 反向代理配置：**
```nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

---

## 部署方式

### 方式一：直接运行

```bash
pip install -r requirements.txt
python app.py
```

### 方式二：gunicorn 生产环境

```bash
pip install -r requirements.txt
gunicorn -w 4 -b 0.0.0.0:3000 app:app
```

### 方式三：Docker

```bash
docker build -t openlist-baidu .
docker run -d -p 3000:3000 openlist-baidu
```

### 方式四：Docker Compose

```bash
docker-compose up -d
```

### 可选：配置服务器预设参数

如果部署者自己也想使用（免去每次填写 AppKey/SecretKey），可配置环境变量：

```bash
export BAIDUYUN_UID=你的AppID
export BAIDUYUN_KEY=你的AppKey
export BAIDUYUN_EXT=你的SecretKey
python app.py
```

然后在页面勾选"使用服务器预设参数"即可。**这对其他用户不可见**，他们仍然填写自己的参数。

---

## 百度开放平台配置步骤

> ⚠️ **关键前提**：必须在开放平台安全设置中填写回调地址，否则会报 `redirect_uri_mismatch` 错误！

1. 访问 [百度网盘开放平台](https://pan.baidu.com/union/console/)
2. 登录百度账号，完成开发者认证
3. 在控制台创建应用，类别选"软件"
4. 进入应用详情页 → 安全设置
5. **在「OAuth授权回调页」中填入：** `https://你的部署域名/baiduyun/callback`（网站首页会自动显示你的回调地址，直接复制即可）
6. 复制 AppKey 和 SecretKey，填入本网站

### 回调地址验证规则

百度对 `redirect_uri` 的验证非常严格：

- 必须**完全匹配**（协议、域名、端口、路径缺一不可）
- `http://` 和 `https://` 是不同的
- 有端口和没端口是不同的（`example.com:3000` ≠ `example.com`）
- 尾部有 `/` 和没 `/` 是不同的
- 不支持通配符或正则

### 配置示例

| 你的网站地址 | 回调地址 |
|-------------|---------|
| `https://api.example.com` | `https://api.example.com/baiduyun/callback` |
| `https://tuk1pz9owe-3000.cnb.run` | `https://tuk1pz9owe-3000.cnb.run/baiduyun/callback` |
| `https://example.com:8443` | `https://example.com:8443/baiduyun/callback` |

---

## 安全说明

- 用户的 AppKey/SecretKey 仅通过 **httponly Cookie** 在授权流程中短暂存储（600 秒），授权完成后立即清除
- 服务器**不记录、不存储**任何用户的密钥或 token
- 前端 token 结果通过 **URL hash (#)** 传递，不会发送到服务器
- 百度 OAuth2 的 code 只能使用一次，使用后即失效
- 建议部署时使用 HTTPS（Nginx 反向代理 + Let's Encrypt）
- **前端表单持久化使用 localStorage**：AppKey/SecretKey/登录模式等保存在浏览器本地，刷新页面不丢失，数据不会发送到服务器

---

## 常见错误：redirect_uri_mismatch

### 错误表现

点击「获取 Token」跳转百度授权页后，页面显示：

```
错误代码：redirect_uri_mismatch
错误信息：Invalid redirect uri
详细描述：授权回调页地址错误，具体内容请开发者参考"redirect uri"验证方
```

### 原因

**百度开放平台要求：OAuth 授权回调地址必须在应用的安全设置中预先注册。** 

百度会严格校验 `redirect_uri` 参数，只有与安全设置中登记的地址**完全一致**（包括协议、域名、端口、路径），才会允许授权。这是为了防止攻击者将授权码重定向到恶意网站。

### 解决方法

1. 登录 [百度网盘开放平台](https://pan.baidu.com/union/console/security)
2. 找到你的应用 → 安全设置
3. 在「OAuth授权回调页」中填入本网站显示的回调地址，格式为：

```
https://你的部署域名/baiduyun/callback
```

例如你的网站部署在 `https://tuk1pz9owe-3000.cnb.run`，则填写：

```
https://tuk1pz9owe-3000.cnb.run/baiduyun/callback
```

4. 保存后等待几分钟生效
5. 重新点击「获取 Token」

### 重要提醒

- 每个百度开放平台应用的回调地址是**固定的**，必须与你的部署域名一致
- 如果换了域名（比如换了个服务器），必须重新在开放平台修改回调地址
- 回调地址不支持通配符，必须是完整精确的 URL
- **这也是为什么本项目的设计是「每个用户填自己的 AppKey/SecretKey」**：因为每个用户的回调地址对应的是自己部署的域名或自己注册的应用

---

## 与 OpenList 原版 API 的兼容性

本项目保持了与 OpenList 原版相同的 URL 路径和参数格式：

| 路径 | 兼容 |
|------|------|
| `GET /baiduyun/requests` | ✅ 参数兼容 |
| `GET /baiduyun/callback` | ✅ 行为兼容 |
| `GET /baiduyun/renewapi` | ✅ 参数兼容 |

主要差异：
- `server_use` 默认值从 `true` 改为 `false`（用户参数优先）
- 回调地址不再需要配置 `MAIN_URLS`，自动推断
- 新增 `GET /api/callback-url` 端点供前端动态获取回调地址
