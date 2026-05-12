---
name: chat-developer
description: AI Chat (chat.py) 项目开发上下文与完整教程。包含项目架构、所有已修复的Bug、用户需求记录、技术决策。供无上下文的AI会话继续开发使用。
tools: list_files, search_file, search_content, read_file, read_lints, replace_in_file, write_to_file, execute_command, delete_files
agentMode: agentic
enabled: true
enabledAutoRun: true
---

# AI Chat (chat.py) 项目开发 Skill

## 项目概述

**文件**: `/workspace/chat.py`
**类型**: Flask 单文件 Web 应用
**端口**: `0.0.0.0:5000`
**API**: OpenRouter / 任何 OpenAI 兼容 API
**对话存储**: 服务端文件系统 `/workspace/chat_data/`

这是一个轻量级 AI 聊天 Web UI，支持 Markdown 渲染、代码高亮、复制按钮、可配置的 headers/key/endpoint、对话历史管理。

### 启动方式

```bash
cd /workspace && python3 chat.py
```

### 核心依赖

- Flask（Python Web 框架）
- requests（HTTP 请求）
- 前端：marked v12（Markdown）、highlight.js 11.9（代码高亮）
- 均通过 CDN 加载，无需 npm

---

## 项目架构

### 后端路由

| 路由 | 方法 | 功能 |
|---|---|---|
| `/` | GET | 返回前端 HTML 页面 |
| `/chat` | POST | 流式代理转发到 AI API（SSE） |
| `/models` | GET/POST | 获取模型列表 |
| `/history/list` | GET | 获取对话索引 |
| `/history/get/<id>` | GET | 获取单个对话内容 |
| `/history/save` | POST | 保存对话（创建或更新） |
| `/history/delete/<id>` | DELETE | 删除对话 |

### 前端架构

- **布局**: `position:fixed` 的顶部栏和底部输入栏，body 自然滚动（非 overflow:hidden）
- **主题**: 浅色主题（白色背景 `--bg:#ffffff`）
- **模型选择**: `<input type="text" id="model" list="modelList">` 输入框 + datalist，可自定义模型 ID
- **Markdown**: marked v12 + highlight.js，使用自定义 renderer
- **对话历史**: 左侧滑出式 sidebar，服务端存储

### 存储结构

```
/workspace/chat_data/
├── _index.json          # 对话索引列表 [{id, title, ts}, ...]
├── mna4xm2kipz5m0.json  # 各对话的消息数组
└── ...
```

---

## CSS 布局设计（关键）

### 当前布局方案

顶部栏 `.topbar` 和底部输入栏 `#foot` 使用 `position:fixed`，body 可自然滚动，无 `overflow:hidden`。

```css
/* 顶部栏 */
.topbar{position:fixed;top:0;left:0;right:0;z-index:10;...}

/* 聊天区 - padding 要足够大避免与 fixed 栏重叠 */
#chat{padding:64px 16px 80px;display:flex;flex-direction:column;gap:12px;min-height:100vh;box-sizing:border-box}

/* 底部输入栏 */
#foot{position:fixed;bottom:0;left:0;right:0;z-index:10;...}
```

**重要**: `#chat` 的 `padding-top` 必须大于 `.topbar` 高度，`padding-bottom` 必须大于 `#foot` 高度，否则消息气泡会与固定栏重叠。当前值 `64px 16px 80px`。

### 主题变量

```css
:root{
  --bg:#ffffff;
  --surface:#f6f8fa;
  --border:#d0d7de;
  --text:#1f2328;
  --text2:#656d76;
  --accent:#0969da;
  --accent2:#0550ae;
  --err:#d1242f;
  --success:#1a7f37
}
```

### 响应式

```css
@media(max-width:600px){
  .msg{max-width:95%}
  .topbar select{max-width:140px}
  .modal{width:95vw}
  .sidebar{width:100%}
}
```

---

## 已修复的 Bug 及技术要点

### 1. 流式响应丢失（stream chunks lost）

**问题**: `xhr.onprogress` 中使用 `break` 只处理第一个 data 行，导致大部分响应内容丢失。
**修复**: 引入 `processedLen` 变量，追踪已处理位置，每次 onprogress 只处理新增内容。

```javascript
var processedLen = 0;
xhr.onprogress = function() {
  var text = xhr.responseText;
  var lines = text.substring(processedLen).split('\n');
  processedLen = text.length;
  for (var i = 0; i < lines.length; i++) {
    if (lines[i].indexOf('data: ') === 0) {
      // ...处理 data 行
    }
  }
};
```

### 2. marked v12 renderer.code 签名变更

**问题**: marked v12 中 `renderer.code` 参数从对象 `(obj)` 变为独立参数 `(code, lang)`，导致代码块无法渲染。
**修复**:

```javascript
renderer.code = function(code, lang) {
  if (typeof code !== 'string') code = '';
  if (typeof lang !== 'string') lang = '';
  // ...高亮和渲染逻辑
};
```

### 3. 代码块不可见（深色主题残留）

**问题**: 使用 hljs github-dark CSS 但页面是浅色主题，导致代码块文字透明。
**修复**: 切换到 github light 主题，添加显式颜色覆盖：

```css
.hljs{background:#f6f8fa!important;color:#1f2328!important}
.md pre code{display:block;padding:14px 16px;overflow-x:auto;font-size:13px;line-height:1.5;color:#1f2328}
```

### 4. 手机页面无法滚动

**问题**: body 设置 `overflow:hidden` 阻止了触摸滚动。
**修复**: 改用 `position:fixed` 布局，body 自然可滚动。不要在 body 上设置 `overflow:hidden`。

### 5. 加载历史对话时 Markdown 不渲染

**问题**: `addMsg` 函数中 `contentDiv.innerHTML = html` 直接设置了原始 markdown 文本。
**修复**: 改为 `contentDiv.innerHTML = renderMd(html || '')`，通过 renderMd() 解析 markdown。

### 6. 流式渲染中代码块不完整

**问题**: 流式输出时代码块可能未关闭（奇数个 ```），导致 marked 解析异常。
**修复**: `renderMd()` 中检测未关闭的代码块并临时补上：

```javascript
function renderMd(text) {
  var count = (text.match(/```/g) || []).length;
  var toParse = count % 2 === 1 ? text + '\n```' : text;
  return marked.parse(toParse);
}
```

### 7. 复制代码按钮功能

**问题**: 某些浏览器不支持 `navigator.clipboard`。
**修复**: 实现了 fallback 复制方法：

```javascript
function copyText(text, btn) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(function() {
      showCopied(btn);
    }).catch(function() {
      fallbackCopy(text, btn);
    });
  } else {
    fallbackCopy(text, btn);
  }
}
```

### 8. 对话历史误删

**问题**: 侧边栏对话项上有删除按钮，容易误触。
**解决**: 移除了删除按钮，chat-item 只保留标题和点击加载功能。

### 9. 消息气泡与固定栏重叠

**问题**: 滚动到最顶部/底部时，消息气泡被 topbar/foot 遮挡。
**修复**: 增加 `#chat` 的 padding 为 `64px 16px 80px`。

---

## API 交互原理（重要）

OpenRouter API 是**无状态**的：
- 没有会话 ID（session ID）
- 每次 API 请求都要发送完整的 `messages` 数组
- `chatHistory` 是**客户端 JS 数组**，存储在变量中
- 每次用户发送消息时，整个 `chatHistory` 数组通过 POST JSON 发送给后端
- 后端原样转发给 AI API
- 对话记忆 = 客户端维护的 messages 数组，非服务端维护

```javascript
// 发送消息时的数据结构
xhr.send(JSON.stringify({
  messages: chatHistory,  // 完整对话历史
  model: document.getElementById('model').value,
  config: { url: config.url, key: config.key, headers: config.headers }
}));
```

### 用户曾有的疑问

用户曾困惑："为什么刷新页面后 AI 不记得之前说的话？"——因为 `chatHistory` 是内存中的 JS 变量，刷新后丢失。后来添加了服务端存储功能解决此问题。

---

## 用户所有原话记录（逐字）

以下是用户在开发 chat.py 过程中说过的所有话，按时间顺序：

1. "你安装nodejs啊然后继续"
2. "Error 403 • NO_PERMISSION..." （IP 白名单报错，附带完整错误详情）
3. "那你把修改代码以及启动流程写入文档，我需要重启让ai执行，也就是说你指引下一个爱了解当前上下文"
4. "启动chat.py"
5. "为什么ai回复的话根本就不全..." （流式响应被截断）
6. "你好还需要能填写模型id才对...code类型还是显示为透明没有看到" （需要自定义模型输入、代码块不可见）
7. "对话历史保存到本地而且可读取"
8. "背景不要黑色的"
9. "储存到本地我是说储存到本地路径，是这样的吗如果是就不需要改"
10. "是的需要我就是说这样子"
11. "帮我提取/workspace/downloads/鄉下交換伴侶_音軌04.pdf 的文本输出到txt中全部完整 是日文竖排的"
12. "好的把你的流程代码和讲解写入download文件夹内readme.md中作为skills"
13. "python3 -c...这个的代码还有输出也写入...还有个问题是你知道skills是什么吗"
14. "你知道张雪峰最近有什么新闻吗"
15. "里面使用的请求API命令中是有什么参数与ai新建对话吗...为什么我用之前那个没有储存对话的版本，我刷新页面后，我问ai，它就会记住我刷新后说的那几句话" （关于 API 无状态/记忆的疑问）
16. "啥意思，是API会响应一个id，第二次带第一次的id发送吗还是怎么样，chatHistory是什么内容具体来说"
17. "哦我知道了。回到当前最晚项目，问题是页面不能上滑" （手机无法滚动）
18. "好像还是不行啊"
19. "好了，问题是现在md无法正确显示了...还有就是删除历史对话那个按钮删除掉，容易误触" （Markdown 渲染损坏、删除按钮误触）
20. "不行啊，还是不行会直接显示出以下内容..." （原始 markdown 被直接显示而非渲染）
21. "好的可以显示代码了。不过还是之前同样的问题就是行内代码...代码片段里的代码无法显示，然后点击复制代码片段也没有复制出来" （代码块透明、复制按钮无效）
22. "挺好的，问题是目前我的第一句话，也就是说右侧蓝色对话框，滑到页面最上面时候，蓝色框会与顶部栏有重合也就是说会遮住部分，同理左侧ai回复对话框最低部会和底部输入文字栏有重合，这是手机页面没有适配好，应该对话框最上面或者最下面和顶部框以及底部框中间还能滑动一些，这样留有空白间距"
23. "挺好的吧当前所有内容写成skills作为上下文报告教程流程方便下一个无当前上下文的ai继续开发，同时写入我所有说过的话一字不落，你一步步思考整理即可"

---

## OpenWebUI 修复记录

在 chat.py 开发之前，用户还进行了 OpenWebUI 的修复：

### 修改内容
- `PASTED_TEXT_CHARACTER_LIMIT` 从 `1000` 改为 `10000000`
- 添加了 `clearContent` 保护

### 构建流程
```bash
# 安装 Node.js（通过 nvm）
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash
source ~/.bashrc
nvm install 20
nvm use 20

# 构建 OpenWebUI
cd /path/to/open-webui/frontend
npm install
npm run build

# 复制构建产物到 Docker 容器
docker cp build/ open-webui容器名:/app/build/
```

### 遇到的问题
- 403 IP 白名单错误：用户本地 IP 不在 OpenWebUI 服务器白名单中，需通过 SSH 隧道或更新 IP 白名单解决（无法服务端修复）

相关文档：`/workspace/openwebui_fix_guide.md`

---

## 其他相关文件

| 文件 | 说明 |
|---|---|
| `/workspace/chat.py` | 主应用（Flask 单文件） |
| `/workspace/chat_data/` | 服务端对话存储目录 |
| `/workspace/openwebui_fix_guide.md` | OpenWebUI 修复指南 |
| `/workspace/.codebuddy/agents/pdf-extractor.md` | PDF 文本提取 Skill |
| `/workspace/downloads/readme.md` | PDF 提取代码和讲解 |
| `/workspace/downloads/鄉下交換伴侶_音軌04.txt` | 提取的 PDF 文本 |

---

## 未来可能的改进方向

根据用户的使用模式和反馈，以下功能可能需要：

1. **深色/浅色主题切换**：用户之前要求浅色主题，但可能未来需要切换
2. **图片/文件上传**：当前只支持文本输入
3. **对话搜索**：侧边栏有大量历史对话时需要搜索功能
4. **多模型对比**：同一对话用不同模型回复对比
5. **导出对话**：将对话导出为 Markdown/JSON/TXT
6. **PWA 支持**：离线使用、添加到主屏幕
7. **消息编辑/重新生成**：编辑已发送的消息或重新生成 AI 回复
