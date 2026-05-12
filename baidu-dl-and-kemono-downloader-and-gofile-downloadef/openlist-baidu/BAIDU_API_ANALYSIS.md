# 百度网盘下载与转存 API 完整分析报告

## 原始需求与问题（用户原话，一字不落）

### 第1条：

> 这个文件貌似是分享链接不能下载，需要先转存到本地账号，但是 https://pan.baidu.com/union/doc/Slaav8y5t 官方文档说这个转存api需要付费 https://github.com/qjfoidnh/BaiduPCS-Go 这个项目说可以转存，你git clone 看一下它的实现pipe流 ，以及是否有第三方链接或者不安全，git clone后先删除.git 文件夹

### 第2条：

> 所以token无法获取到bduss或者cookie吗，这个 https://raw.githubusercontent.com/BANKA2017/get-bduss/refs/heads/master/workers.js 取token方法是百度网盘的扫码登陆api

### 第3条：

> 问题是那它PCS下载的api是什么api，既然他是cookie 登陆的也就是说不能使用token的下载api把，问题是网页版下载大文件时候，会让打开百度网盘exe吧，也就是说它那个下载api是哪里搞来的那

### 第4条：

> [已删除敏感token] 使用这个bttoken转存后下载

### 第5条：

> 更新文档包括哪些来源以及关联文件路口

### 第6条：

> 不要硬编码 bduss

### 第7条：

> 我说过的所有话一字不落从始至终写入文档

---

## 来源与关联文件索引

### 外部来源

| 来源 | URL | 说明 |
|---|---|---|
| 百度网盘开放平台官方文档 | https://pan.baidu.com/union/doc/Slaav8y5t | 官方 API 文档，转存接口需付费 |
| BaiduPCS-Go (qjfoidnh) | https://github.com/qjfoidnh/BaiduPCS-Go | 逆向工程项目，Cookie 方式免费转存+下载 |
| BANKA2017/get-bduss | https://github.com/BANKA2017/get-bduss | 扫码登录获取 BDUSS |
| workers.js (扫码登录核心) | https://raw.githubusercontent.com/BANKA2017/get-bduss/refs/heads/master/workers.js | 扫码登录流程的 Cloudflare Worker 实现 |

### BaiduPCS-Go 源码文件（本地已克隆，`.git` 已删除）

本地路径前缀：`BaiduPCS-Go/`（相对于 `openlist-baidu/` 目录）

#### 转存相关

| 文件路径 | 说明 |
|---|---|
| `BaiduPCS-Go/baidupcs/transfer.go` | 转存核心 API：`AccessSharePage()` 访问分享页、`PostShareQuery()` 验证提取码、`ExtractShareInfo()` 获取文件列表、`GenerateRequestQuery()` 执行转存 POST |
| `BaiduPCS-Go/internal/pcscommand/transfer.go` | 转存 6 步流程编排：调用上述 API 完成完整转存流程 |

#### 下载相关

| 文件路径 | 说明 |
|---|---|
| `BaiduPCS-Go/baidupcs/download.go` | 下载核心 API：`LocateDownload()` 获取 CDN 直链、`LocatePanAPIDownload()` 网页端下载、`DownloadFile()` / `DownloadStreamFile()` |
| `BaiduPCS-Go/baidupcs/prepare.go` | `PrepareLocateDownload()` 构造 locatedownload 请求 URL（含签名参数），`PrepareLocatePanAPIDownload()` 网页端下载签名 |
| `BaiduPCS-Go/internal/pcsfunctions/pcsdownload/download_task_unit.go` | 下载任务单元：分块、重试、进度监控 |
| `BaiduPCS-Go/internal/pcsfunctions/pcsdownload/pcsdownload.go` | PCS 下载协调入口 |
| `BaiduPCS-Go/internal/pcsfunctions/pcsdownload/download_link.go` | 下载链接数据结构 |
| `BaiduPCS-Go/internal/pcsfunctions/pcsdownload/download_statistic.go` | 下载速度/进度统计 |
| `BaiduPCS-Go/requester/downloader/downloader.go` | 底层下载引擎：并发分块下载、断点续传、写入管理 |
| `BaiduPCS-Go/requester/downloader/config.go` | 下载器配置（分块大小、并发数、超时等） |

#### 签名相关

| 文件路径 | 说明 |
|---|---|
| `BaiduPCS-Go/baidupcs/netdisksign/locatedownloadsign.go` | **locatedownload 签名**：`SHA1(SHA1(bduss)hex + uid + salt + time + devuid)`，salt = `ebrcUYiuxaZv2XGu7KIYKxUrqfnOfpDF` |
| `BaiduPCS-Go/baidupcs/netdisksign/devuid.go` | **devuid 生成**：`MD5(feature).upper() + "|0"` |
| `BaiduPCS-Go/baidupcs/netdisksign/sign2.go` | **sign2 签名**：RC4 算法，用于 `/api/download` 网页端下载 |
| `BaiduPCS-Go/baidupcs/netdisksign/sign2.js` | **sign2 原始 JS**：从百度网页 JS 逆向出的签名算法参考实现 |
| `BaiduPCS-Go/baidupcs/netdisksign/share_sign.go` | **分享签名**：用于获取分享链接详细信息 |

#### 认证/Cookie 相关

| 文件路径 | 说明 |
|---|---|
| `BaiduPCS-Go/baidupcs/baidupcs.go` | **核心结构体**：`NewPCS(appID, bduss)` 构造函数、`SetStoken()` 设置 STOKEN Cookie、`GetBDUSS()` 获取 BDUSS、`UpdatePCSCookies()` 去重 Cookie、常量 `PanAppID="250528"` |
| `BaiduPCS-Go/baidupcs/internal/panhome/panhome.go` | 访问 pan.baidu.com 首页，提取签名数据 |
| `BaiduPCS-Go/baidupcs/internal/panhome/parse.go` | 解析首页 HTML/JSON，提取 sign1/sign3/timestamp |
| `BaiduPCS-Go/baidupcs/internal/panhome/sign.go` | 首页签名生成（调用 sign2） |
| `BaiduPCS-Go/baidupcs/internal/panhome/cache.go` | 首页签名缓存层 |

#### 其他重要文件

| 文件路径 | 说明 |
|---|---|
| `BaiduPCS-Go/baidupcs/share.go` | 分享 API：`ShareSet()` 创建分享、`ShareCancel()` 取消分享、`ShareList()` 列出分享 |
| `BaiduPCS-Go/baidupcs/prepare.go` | 所有 Prepare* 函数和操作常量定义（`OperationLocateDownload` 等） |
| `BaiduPCS-Go/baidupcs/upload.go` | 上传 API（秒传、分片上传） |
| `BaiduPCS-Go/baidupcs/cloud_dl.go` | 离线下载任务管理 |
| `BaiduPCS-Go/baidupcs/extends.go` | 扩展操作：导出文件信息、秒传信息、修复 MD5 |
| `BaiduPCS-Go/baidupcs/file_directory.go` | 文件/目录列表、元信息、搜索 |
| `BaiduPCS-Go/baidupcs/pcserror/` | PCS 错误处理和解析 |

### 本项目 Python 文件

| 文件路径 | 说明 |
|---|---|
| `openlist-baidu/baidu_oauth_download.py` | OAuth access_token 方式下载器（原有脚本，转存需付费） |
| `openlist-baidu/baidu_bduss_download.py` | **BDUSS Cookie 方式下载器**（新增，免费转存+下载，仿 BaiduPCS-Go 实现） |
| `openlist-baidu/app.py` | Flask Web 应用入口 |
| `openlist-baidu/debug_combined.py` | 调试/测试工具 |
| `openlist-baidu/BAIDU_API_ANALYSIS.md` | 本文档 |

### 关键常量速查

| 常量 | 值 | 来源文件 |
|---|---|---|
| `PanAppID` | `"250528"` | `baidupcs/baidupcs.go:114` |
| `PCSBaiduCom` | `"pcs.baidu.com"` | `baidupcs/baidupcs.go:108` |
| `PanBaiduCom` | `"pan.baidu.com"` | `baidupcs/baidupcs.go:110` |
| `DotBaiduCom` | `".baidu.com"` | `baidupcs/baidupcs.go:118` |
| `NetdiskUA` | `"netdisk;P2SP;3.0.0.8;netdisk;11.12.3;..."` | `baidupcs/baidupcs.go:116` |
| 签名 salt | `"ebrcUYiuxaZv2XGu7KIYKxUrqfnOfpDF"` | `baidupcs/netdisksign/locatedownloadsign.go:42` (字节码形式) |
| `clienttype` (安卓) | `17` | `baidupcs/prepare.go:465` |

---

## 一、认证体系：两套完全独立的体系，无法互转

| | OAuth access_token | BDUSS (Cookie) |
|---|---|---|
| **来源** | 开放平台 OAuth 授权流程 | 百度账号登录（密码/扫码） |
| **获取方式** | 开放平台 OAuth2.0 授权 | 扫码登录 / 密码登录 / Cookie导出 |
| **作用域** | 仅开放平台 API (`/xpan/*`) | 网页端 + 客户端全部功能 |
| **能否互取** | **不能** — 无接口用 token 换 BDUSS | **不能** — 无接口用 BDUSS 换 token |
| **转存能力** | 需付费 | 免费 |
| **下载能力** | 限自有文件，需 access_token 参数 | 自有文件 + 转存后的文件，需 Cookie + 签名 |
| **官方性** | 官方开放平台，有文档 | 非官方，逆向工程 |

---

## 二、API 对照表：哪些接口需要哪种认证

| API 路径 | 功能 | access_token | BDUSS Cookie | 说明 |
|---|---|---|---|---|
| `/rest/2.0/xpan/file?method=list` | 列出网盘文件 | ✅ | ❌ | 开放平台 API |
| `/rest/2.0/xpan/file?method=filemanager` | 文件管理/获取dlink | ✅ | ❌ | 开放平台 API |
| `/rest/2.0/xpan/share/wxlist` | 获取分享文件列表 | ✅ | ❌ | 开放平台 API |
| `/rest/2.0/xpan/share/download` | 分享链接直接下载 | ✅ | ❌ | 常被限制/失败 |
| `/rest/2.0/xpan/share/save` | 分享链接转存 | ✅ (付费) | ❌ | **需付费开通** |
| `/rest/2.0/pcs/file?method=download` | PCS 下载文件 | ✅ | ✅ | 双模：带token或带Cookie均可 |
| `/rest/2.0/pcs/file?method=locatedownload` | 获取CDN下载链接 | ❌ | ✅ (需签名) | 仅客户端接口，需 Cookie + 签名 |
| `/rest/2.0/pcs/stream?method=download` | 流式下载 | ❌ | ✅ | 备选下载接口 |
| `/share/transfer` | 网页端转存 | ❌ | ✅ | **免费转存的关键接口** |
| `/api/download` | 网页端获取dlink | ❌ | ✅ (需sign) | 需从页面提取签名 |
| `/share/verify` | 验证分享提取码 | ❌ | ✅ | 转存前置步骤 |
| `/share/list` | 获取分享文件列表 | ❌ | ✅ | 转存前置步骤 |
| `/api/precreate` | 秒传/上传预创建 | ❌ | ✅ | 上传相关 |

---

## 三、BaiduPCS-Go 的转存流程详解

来源项目：[https://github.com/qjfoidnh/BaiduPCS-Go](https://github.com/qjfoidnh/BaiduPCS-Go)

认证方式：**BDUSS Cookie + STOKEN Cookie**

### 转存 6 步流程

```
Step 1: AccessSharePage(featureStr, first=true)
        → GET https://pan.baidu.com/s/{shareKey}
        → 正则从 HTML 提取: bdstoken, uk, share_uk, shareid

Step 2: GenerateShareQueryURL("verify") + PostShareQuery
        → POST https://pan.baidu.com/share/verify?shareid=xxx&uk=xxx&...
        → 提交: pwd=提取码, bdstoken=xxx
        → 返回: randsk (加密密钥)

Step 3: UpdatePCSCookies(true)
        → 更新 CookieJar，去除重名 Cookie
        → 这一步关键！验证后的 Cookie 才有权限转存

Step 4: AccessSharePage(featureStr, first=false)
        → 再次 GET 分享页面（带新 Cookie）
        → 获取更新后的 bdstoken, shareid, share_uk

Step 5: GenerateShareQueryURL("list") + ExtractShareInfo
        → GET https://pan.baidu.com/share/list?shareid=xxx&uk=xxx&...
        → 获取分享文件的 fs_id 列表

Step 6: GenerateRequestQuery("POST", transMetas)
        → POST https://pan.baidu.com/share/transfer?app_id=250528&...
        → 提交: fsidlist=[12345,67890], path=/目标目录
        → 转存完成！文件出现在自己网盘
```

### 关键参数

| 参数 | 值 | 说明 |
|---|---|---|
| `app_id` | `250528` | 百度网盘网页版固定 app_id |
| `clienttype` | `0` | 网页端 |
| `channel` | `chunlei` | 春雷渠道 |
| `web` | `1` | 网页标识 |
| `fsidlist` | `[123,456]` | 要转存的文件 fs_id JSON 数组 |
| `path` | `/来自：分享下载` | 转存目标路径 |

---

## 四、BaiduPCS-Go 的下载 API 详解

### 4.1 主力下载：`locatedownload` — 伪装安卓客户端

这是 BaiduPCS-Go 能下载大文件的**核心秘密**。

网页版下载大文件会弹窗要求打开百度网盘客户端，而 BaiduPCS-Go 伪装成**安卓客户端** (`clienttype=17`)，绕过了这个限制。

```
POST https://pcs.baidu.com/rest/2.0/pcs/file?method=locatedownload
     &app_id=250528
     &path=/xxx
     &ver=4.0
     &clienttype=17            ← 关键！17 = 安卓客户端
     &ant=1
     &check_blue=1
     &es=1
     &esl=1
     &time={timestamp}
     &rand={signature}
     &devuid={devuid}
     &cuid={devuid}
```

返回 CDN 直链：
```json
{
  "urls": [
    {"url": "https://xxx.bdstatic.com/file/...", "encrypt": 0},
    {"url": "https://xxx.bdstatic.com/file/...", "encrypt": 1}
  ]
}
```

### 签名算法 (Python 等价实现)

```python
import hashlib, time

def dev_uid(bduss: str) -> str:
    """计算 devuid"""
    md5_hex = hashlib.md5(bduss.encode()).hexdigest().upper()
    return md5_hex + "|0"

def locate_download_sign(uid: int, bduss: str) -> dict:
    """计算 locatedownload 签名"""
    t = int(time.time())
    duid = dev_uid(bduss)

    # rand = SHA1( SHA1(bduss)hex + uid_str + salt + time_str + devuid )
    bduss_sha1 = hashlib.sha1(bduss.encode()).hexdigest()
    salt = "ebrcUYiuxaZv2XGu7KIYKxUrqfnOfpDF"  # 硬编码的 salt
    rand_input = bduss_sha1 + str(uid) + salt + str(t) + duid
    rand = hashlib.sha1(rand_input.encode()).hexdigest()

    return {
        "time": str(t),
        "rand": rand,
        "devuid": duid,
        "cuid": duid,
    }
```

### 4.2 备选下载1：`/api/download` — 网页端 Ajax

```
POST https://pan.baidu.com/api/download
     sign=xxx&timestamp=xxx&fidlist=[123,456]
```

签名 `sign` 的生成：
1. 从 `https://pan.baidu.com/disk/home` 页面 HTML 正则提取 `sign1` 和 `sign3`
   ```regex
   "sign1":"(.*?)"[\s\S]*"sign3":"(.*?)","timestamp":(\d*?),
   ```
2. 用 RC4 算法加密：`result = RC4(sign3, sign1)`（`sign2.js` / `sign2.go`）
3. Base64 编码：`sign = Base64Encode(result)`

### 4.3 备选下载2：`/rest/2.0/pcs/file?method=download`

```
GET https://d.pcs.baidu.com/rest/2.0/pcs/file?method=download
    &access_token=xxx          ← OAuth 方式
    &path=/xxx

或

GET https://d.pcs.baidu.com/rest/2.0/pcs/file?method=download
    (Cookie: BDUSS=xxx)        ← Cookie 方式
    &app_id=250528
    &path=/xxx
```

这个接口**双模**，但对分享链接文件无效——必须先转存到自己的网盘。

---

## 五、扫码登录获取 BDUSS — BANKA2017/get-bduss

来源：[https://github.com/BANKA2017/get-bduss](https://github.com/BANKA2017/get-bduss)

核心文件：[workers.js](https://raw.githubusercontent.com/BANKA2017/get-bduss/refs/heads/master/workers.js)

这是百度网盘的**扫码登录 API**，与开放平台 OAuth 完全无关，获取的是 BDUSS Cookie。

### 扫码登录流程

```
Step 1: 获取二维码
        GET https://passport.baidu.com/v2/api/getqrcode?lp=pc
        → 返回: { sign: "xxx", imgurl: "https://..." }
        → 将 imgurl 展示给用户扫码

Step 2: 轮询扫码状态
        GET https://passport.baidu.com/channel/unicast?channel_id={sign}&callback=a
        → 返回 JSONP，解析 errno:
          errno=1           → 未扫码，继续轮询
          errno=0 + status=true   → 已扫码，等待确认
          errno=0 + status=false  → 已确认！获取到 channel_v.v (临时bduss)

Step 3: 用临时 bduss 登录获取完整信息
        GET https://passport.baidu.com/v3/login/main/qrbdusslogin?bduss={channel_v.v}
        → 返回完整登录信息:
          - data.session.bduss      → BDUSS ✅
          - data.session.stoken     → STOKEN ✅ (转存必需！)
          - data.session.ptoken     → ptoken
          - data.session.ubi        → ubi
          - data.user.username      → 用户名
          - data.user.userId        → 用户ID
          - data.user.displayName   → 显示名
```

### Python 等价实现

```python
import urllib.request
import json
import re
import time

def get_qrcode() -> dict:
    """获取扫码登录二维码"""
    url = "https://passport.baidu.com/v2/api/getqrcode?lp=pc"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0")
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return {"sign": data["sign"], "imgurl": data["imgurl"]}

def poll_scan(sign: str) -> dict:
    """轮询扫码状态，返回 {status, bduss_temp}"""
    url = f"https://passport.baidu.com/channel/unicast?channel_id={sign}&callback=a"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0")
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read().decode("utf-8")

    errno = int(re.search(r'"errno":([\-0-9]+)(?:,|})', text).group(1))
    if errno == 1:
        return {"status": "waiting", "bduss_temp": None}
    elif errno == 0:
        channel_v_str = re.search(r'"channel_v":"(.*)"}\)', text).group(1).replace("\\\\", "")
        channel_v = json.loads(channel_v_str)
        if channel_v.get("status"):
            return {"status": "scanned", "bduss_temp": None}
        else:
            return {"status": "confirmed", "bduss_temp": channel_v["v"]}
    else:
        return {"status": "error", "bduss_temp": None}

def get_full_bduss(bduss_temp: str, full: bool = False) -> dict:
    """用临时 bduss 获取完整登录信息"""
    url = f"https://passport.baidu.com/v3/login/main/qrbdusslogin?bduss={bduss_temp}"
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0")
    with urllib.request.urlopen(req, timeout=20) as resp:
        text = resp.read().decode("utf-8")
        # 百度返回的 JSON 中单引号需替换
        text = text.replace("'", '"').replace("\\&", "&")
    data = json.loads(text)
    if data.get("code") == "110000":
        result = {
            "bduss": data["data"]["session"]["bduss"],
            "stoken": data["data"]["session"]["stoken"],
        }
        if full:
            result.update({
                "ptoken": data["data"]["session"]["ptoken"],
                "ubi": data["data"]["session"]["ubi"],
                "username": data["data"]["user"]["username"],
                "userId": data["data"]["user"]["userId"],
                "displayName": data["data"]["user"]["displayName"],
            })
        return result
    return {}

def qr_login(full: bool = False) -> dict:
    """完整扫码登录流程"""
    # Step 1: 获取二维码
    qr = get_qrcode()
    print(f"请扫码: {qr['imgurl']}")
    sign = qr["sign"]

    # Step 2: 轮询
    while True:
        result = poll_scan(sign)
        if result["status"] == "confirmed":
            break
        elif result["status"] == "error":
            print("二维码已过期或无效")
            return {}
        time.sleep(2)

    # Step 3: 获取完整信息
    info = get_full_bduss(result["bduss_temp"], full=full)
    print(f"登录成功! BDUSS={info.get('bduss', '?')[:20]}...")
    return info
```

---

## 六、完整下载链路对比

### OAuth access_token 方式（当前 baidu_oauth_download.py）

```
OAuth 授权 → access_token
    ↓
/xpan/share/wxlist (token认证) → 获取分享文件列表
    ↓
/xpan/share/download (token认证) → 尝试获取下载链接 ← 经常失败！
    ↓ 失败时
/xpan/share/save (token认证, 付费!) → 转存 ← 需付费！
    ↓ 转存后
/d.pcs.baidu.com/.../file?method=download&access_token=xxx → 下载
```

**问题：分享链接直接下载经常失败，转存需要付费，链路断在这里。**

### BDUSS Cookie 方式（BaiduPCS-Go 的方案）

```
扫码登录 → BDUSS + STOKEN
    ↓
GET /s/{key} (Cookie认证) → 提取 bdstoken, shareid
    ↓
POST /share/verify (Cookie认证) → 验证提取码，获取 randsk
    ↓
POST /share/transfer (Cookie认证) → 免费转存到自己网盘 ✅
    ↓
POST /pcs/file?method=locatedownload (Cookie+签名) → 获取CDN直链
    ↓
直接从CDN下载（带Cookie）← 伪装安卓客户端，不弹窗！
```

---

## 七、安全性分析

| 风险点 | 说明 | 严重程度 |
|---|---|---|
| **BDUSS 等同于明文密码** | 泄露 BDUSS 即被盗号，可执行任意操作 | 🔴 高 |
| **非官方 API** | `/share/transfer`、`locatedownload` 均为逆向工程所得，百度随时可能修改或封禁 | 🟡 中 |
| **硬编码 app_id** | `250528` 是百度网盘网页版固定 app_id，百度可能随时更换 | 🟡 中 |
| **硬编码签名 salt** | `ebrcUYiuxaZv2XGu7KIYKxUrqfnOfpDF` 是从客户端逆向提取的 | 🟡 中 |
| **无第三方服务器** | 所有请求都走 `pan.baidu.com`、`pcs.baidu.com`、`passport.baidu.com` | 🟢 安全 |
| **扫码登录不经过第三方** | BANKA2017/get-bduss 的 workers.js 是 Cloudflare Worker 代理，但你也可以本地实现 | 🟡 中 |

### 关于 workers.js 的安全说明

[BANKA2017/get-bduss](https://github.com/BANKA2017/get-bduss) 的 workers.js 部署在 Cloudflare Workers 上，作为代理转发请求到 `passport.baidu.com`：
- 如果你部署自己的 Worker → 你的 BDUSS 经过你的 Worker，安全可控
- 如果你用别人的 Worker → **你的 BDUSS 会经过别人的服务器**，有泄露风险
- 建议本地实现扫码登录，不经任何第三方

---

## 八、结论与建议

### 当前问题根因

`baidu_oauth_download.py` 使用 OAuth access_token，但：
1. **分享链接直接下载** (`/xpan/share/download`) 经常返回错误
2. **转存接口** (`/xpan/share/save`) 需要付费
3. **access_token 无法调用网页端接口** (`/share/transfer`)

### 建议方案：扫码登录 + 网页端转存

1. 用扫码登录获取 BDUSS + STOKEN
2. 用 Cookie 认证调用 `/share/transfer` 免费转存
3. 转存后用 `locatedownload`（伪装安卓客户端）获取 CDN 直链下载
4. 或转存后用 OAuth token 的 PCS 下载接口下载

### BaiduPCS-Go 中没有使用 Pipe 流

搜索整个项目，没有找到 `io.Pipe` 的使用。所谓的"流"指的是 `DownloadStreamFile`，它使用 `/rest/2.0/pcs/stream?method=download` 接口，只是 PCS 的另一种下载路径，与转存无关。
