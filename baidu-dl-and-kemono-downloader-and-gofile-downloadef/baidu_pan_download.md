# 百度网盘分享链接下载方案汇总

## 结论：纯无登录CLI下载已被百度封堵（2024年更新）

### 问题分析
经过实测验证：
```
访问分享页面 → uk=0, bdstoken=空 (新版不提供)
验证提取码 → errno=105 (风控拦截)
获取文件列表 → errno=-9 (验证未通过)
```

百度网盘自2024年起对非登录请求增加了多层风控：
1. **bdstoken 不再内嵌页面** → 需要通过JS动态获取
2. **验证码接口返回105** → 检测到非浏览器环境
3. **需要额外的vcode图形验证** → 纯脚本无法通过

---

## 实际可用方案（按推荐排序）

### 方案A: bypy (Python, 需一次性授权) ⭐推荐

```bash
pip install bypy
bypy info        # 首次会打开浏览器授权一次
bypy list /      # 列出文件
bypy download    # 下载
```
**缺点**: 只能下载自己网盘的文件，不支持直接用分享链接

### 方案B: BaiduPCS-Go (Go语言, 最成熟) ⭐⭐最推荐

GitHub: https://github.com/qjfoidnh/BaiduPCS-Go

```bash
# 下载 (Linux x86_64)
wget https://github.com/qjfoidnh/BaiduPCS-Go/releases/download/v3.9.5/BaiduPCS-Go-v3.9.5-linux-amd64.zip
unzip BaiduPCS-Go-v3.9.5-linux-amd64.zip

# 运行
./BaiduPCS-Go

# 在交互界面中登录 (只需一次)
> login   # 会给出URL，浏览器打开授权即可

# 之后就可以用分享链接了
> d -url https://pan.baidu.com/s/1laqGMtO60libOZQ1Nz0hMw?pwd=16qa
```
**优点**: 
- 支持分享链接直接下载
- 多线程下载（即使限速也能跑满带宽）
- 支持断点续传
- 只需首次登录一次，之后token自动保存

### 方案C: 浏览器开发者工具 + curl ⭐快速临时方案

如果只是偶尔下载一两个文件，最快的方式：

```
1. Chrome 打开分享链接
2. 输入密码进入
3. F12 → Network 标签
4. 点击要下载的文件
5. 找到请求中的 dlink 或 download 地址
6. 右键 Copy as cURL
7. 终端粘贴执行
```
**注意**: 百度的直链有时效性(通常几小时)，过期需重新获取

### 方案D: 浏览器插件

- **Tampermonkey + 百度网盘直链脚本**
  搜索: "百度网盘直链下载" 用户脚本
  安装后网页上会出现"下载按钮"，点击即下载
  
- **IDM / Motrix 下载器扩展**
  安装浏览器扩展后可直接捕获百度网盘的下载请求

### 方案E: 使用第三方解析服务

一些在线工具可以解析百度分享链接：
- **PanDownload 复刻版** (需搜索最新可用地址)
- **亿寻云盘** 等第三方客户端

⚠️ 注意: 第三方服务可能存在安全风险，谨慎使用账号信息

---

## 为什么纯curl/python脚本行不通？

| 时间段 | 百度策略 | 脚本可行性 |
|--------|---------|-----------|
| ~2018 | 页面内嵌所有参数(bdstoken/uk等) | ✅ 完全可行 |
| 2019-2020 | 需要简单cookie | ✅ 基本可行 |
| 2021-2023 | 增加vcode验证 | ⚠️ 需处理验证码 |
| **2024+** | **JS渲染 + 风控105 + 动态bdstoken** | ❌ **基本不可行** |

核心原因：
1. **bdstoken动态化**: 通过前端JS异步获取，不在HTML源码中
2. **风控105错误码**: 服务端检测User-Agent/IP行为模式
3. **验证码升级**: 可能触发滑块/图形验证
4. **Cookie绑定**: 某些关键cookie与JS运行环境绑定

---

## 最终建议

对于你的使用场景（只需要几十KB/s的非会员速度）：

```
最优选: BaiduPCS-Go (一次登录, 长期使用)
快速选: 浏览器F12抓直链 + wget/curl下载  
偶尔选: Tampermonkey脚本辅助下载
```

如果你愿意做一次性的简单授权（打开一个URL点一下），BaiduPCS-Go是最省心的长期方案。
