---
name: ass-preview
description: ASS Preview 项目开发上下文与完整教程。包含项目架构、前后端实现、Docker部署、字体渲染(ffmpeg/libass)、所有已修复Bug、用户需求记录、技术决策。供无上下文的AI会话继续开发使用。
tools: list_files, search_file, search_content, read_file, read_lints, replace_in_file, write_to_file, execute_command, delete_files
agentMode: agentic
enabled: true
enabledAutoRun: true
---

# ASS Preview 项目开发上下文

## 项目概述

**路径**: `/workspace/ass-preview/`
**类型**: Vue 3 + FastAPI + FFmpeg 字幕预览工具
**功能**: 上传 ASS 字幕文件和字体文件，在浏览器中实时预览字幕渲染效果，支持服务端 FFmpeg 渲染和客户端 Canvas 渲染两种模式。

### 技术栈

| 层 | 技术 | 版本 |
|---|---|---|
| 前端框架 | Vue 3 (Composition API) | ^3.5.0 |
| 构建工具 | Vite | ^5.4.0 |
| 语言 | TypeScript | ~5.6.0 |
| 后端框架 | FastAPI | 0.115.0 |
| ASGI服务器 | uvicorn | 0.30.0 |
| 字幕渲染 | FFmpeg + libass | 系统安装 |
| 容器化 | Docker + docker-compose | - |
| Python | 3.12-slim | Docker镜像 |

### 部署信息

- **Docker容器名**: `ass-preview-ass-preview-1`
- **端口映射**: `8900:8000` (主机8900 → 容器8000)
- **外网地址**: `https://5aa29tukto-8900.cnb.run`
- **容器操作系统**: Debian (python:3.12-slim)

### Volume 映射（docker-compose.yml）

| 容器内路径 | 本地路径 | 用途 |
|---|---|---|
| `/app/data/fonts` | `./data/fonts` | 用户上传的字体文件 |
| `/app/data/uploads` | `./data/uploads` | ASS字幕文件 + 背景图 |
| `/app/data/previews` | `./data/previews` | FFmpeg渲染缓存 |

## 项目结构

```
ass-preview/
├── Dockerfile              # 多阶段构建（node:20-alpine → python:3.12-slim）
├── docker-compose.yml      # 单服务，端口8900:8000，3个volume挂载
├── .dockerignore           # 排除 node_modules/dist/data
├── render_test.sh          # 两步法渲染脚本（colorkey overlay）
├── render_test2.sh         # 直接渲染脚本（图片源 + select帧）
├── backend/
│   ├── main.py             # FastAPI后端（251行），所有API + FFmpeg渲染
│   └── requirements.txt    # fastapi, uvicorn, python-multipart, aiofiles
├── frontend/
│   ├── index.html          # 入口HTML，加载Google Fonts（Noto Sans SC/Serif SC）
│   ├── package.json        # vue 3.5, vite 5.4, typescript 5.6
│   ├── vite.config.ts      # 端口3000，/api代理到localhost:8000
│   ├── tsconfig.json       # ES2020, strict, @/* alias
│   ├── env.d.ts            # Vite/Vue类型声明
│   └── src/
│       ├── main.ts         # Vue应用入口
│       ├── App.vue         # 根组件（97行）：欢迎页、拖放、键盘快捷键
│       ├── types/
│       │   └── ass.ts      # TypeScript类型定义
│       ├── components/
│       │   ├── TopBar.vue        # 顶栏：打开ASS、加载字体、Demo、帮助
│       │   ├── SideBar.vue       # 侧栏：样式列表、颜色点、事件计数
│       │   ├── ScreenArea.vue    # 预览区：FFmpeg/Canvas双模式渲染
│       │   ├── Timeline.vue      # 时间轴：事件条、播放控制、速度选择
│       │   ├── DetailPanel.vue   # 详情面板：样式参数表、颜色色块、预览图
│       │   └── WelcomeOverlay.vue# 欢迎页：3步引导、拖放提示
│       ├── composables/
│       │   ├── useAss.ts         # ASS解析、上传、demo数据（143行）
│       │   ├── useFonts.ts       # 字体管理CRUD（27行）
│       │   └── usePlayer.ts      # 播放器状态、时间控制（70行）
│       └── utils/
│           └── canvas-renderer.ts# 客户端Canvas字幕渲染器（148行）
└── data/
    ├── fonts/              # 19个字体文件（~107MB）
    ├── uploads/            # ASS字幕 + 背景图
    └── previews/           # FFmpeg渲染缓存PNG
```

## 后端 API 详解（main.py）

### 核心常量

```python
BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
FONTS = DATA / "fonts"        # /app/data/fonts
UPLOADS = DATA / "uploads"    # /app/data/uploads
PREVIEWS = DATA / "previews"  # /app/data/previews
```

### API 路由

| 方法 | 路径 | 功能 |
|---|---|---|
| POST | `/api/upload-ass` | 上传ASS文件，解析返回styles/events/颜色/时间戳 |
| POST | `/api/upload-font` | 上传字体文件（.ttf/.otf/.ttc/.woff/.woff2） |
| GET | `/api/fonts` | 列出已上传字体 |
| DELETE | `/api/fonts/{name}` | 删除字体 |
| GET | `/api/render-frame` | 渲染指定时间/分辨率的帧（缓存到previews/） |
| GET | `/api/render-style` | 渲染样式预览图 |
| POST | `/api/render-styles-batch` | 批量渲染所有样式 |
| GET | `/api/preview/{name}` | 提供缓存预览图 |
| DELETE | `/api/cache` | 清空预览缓存 |
| GET | `/api/status` | 当前ASS状态 + 字体列表 |

### FFmpeg 渲染核心（ffmpeg_render函数）

```python
async def ffmpeg_render(ass_path, time_s, w, h, out):
    frame_n = int(time_s)           # 帧号 = 秒数
    dur = max(frame_n + 10, 60)     # 至少60秒
    vf = f"ass={ass_path}:fontsdir={FONTS},select=eq(n\,{frame_n})"
    # _find_bg_image() 当前被禁用（返回None），回退到白色背景
    bg = _find_bg_image()
    if bg:
        cmd = ["ffmpeg","-y","-loop","1","-framerate","1","-i",str(bg),"-t",str(dur),
               "-vf",vf,"-frames:v","1","-update","1",str(out)]
    else:
        # 白色背景（CSS主题要求）
        cmd = ["ffmpeg","-y","-f","lavfi","-i",f"color=c=0xFFFFFF:s={w}x{h}:d={dur}:r=1",
               "-vf",vf,"-frames:v","1","-update","1",str(out)]
```

**等效命令（白色背景）：**
```bash
ffmpeg -y \
  -f lavfi -i "color=c=0xFFFFFF:s=1920x1080:d=65:r=1" \
  -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,54)" \
  -frames:v 1 -update 1 /app/data/previews/f_1920x1080_54.00.png
```

**等效命令（图片背景，动漫截图）：**
```bash
ffmpeg -y \
  -loop 1 -framerate 1 -i /app/data/uploads/1774868387546.png -t 65 \
  -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,54)" \
  -frames:v 1 -update 1 /app/data/previews/f_1920x1080_54.00.png
```

### FFmpeg 命令参数说明

| 参数 | 作用 |
|---|---|
| `-f lavfi -i "color=c=0x1a1a2e:s=WxH:d=D:r=1"` | libavfilter生成纯色视频源（深蓝背景，1fps） |
| `ass=path:fontsdir=dir` | libass滤镜加载ASS字幕，fontsdir指定字体搜索目录 |
| `select=eq(n\,N)` | 只保留第N帧（0-indexed），保持原始时间轴 |
| `-frames:v 1` | 只输出1帧 |
| `-update 1` | image2格式覆盖写入（单帧PNG必需） |

**为什么用 `select` 而不是 `-ss`？**
- `-ss` 在 `-i` 之前会做seek，滤镜看到的时间轴从0开始，字幕时间戳被偏移
- `select` 在滤镜链中选帧，保持原始时间轴，字幕在正确时刻出现

### 在图片上渲染字幕的方法

**方法1：两步法（colorkey overlay）**
```bash
# 步骤1：在透明背景上渲染字幕
ffmpeg -y -f lavfi -i "color=c=0x000000:s=1920x1080:d=65:r=1,format=rgba" \
  -vf "ass=subtitle.ass:fontsdir=/app/data/fonts,select=eq(n\,54)" \
  -frames:v 1 -update 1 _sub.png
# 步骤2：用colorkey叠加到背景图
ffmpeg -y -i background.png -i _sub.png \
  -filter_complex "[1:v]colorkey=0x000000:0.01:0.0[ck];[0:v][ck]overlay" \
  -frames:v 1 -update 1 output.png
```
⚠️ 此方法会把字幕描边（黑色）也key掉，效果不完美。

**方法2：直接用图片作为视频源（推荐）**
```bash
ffmpeg -y -loop 1 -framerate 1 -i background.png -t 65 \
  -vf "ass=subtitle.ass:fontsdir=/app/data/fonts,select=eq(n\,54)" \
  -frames:v 1 -update 1 output.png
```
- 图片循环生成1fps视频流，每帧 PTS = 帧号（秒）
- `select=eq(n\,54)` 选第55帧（PTS=54s），ASS根据时间戳渲染字幕
- 字幕直接合成在图片上，无colorkey问题

## 前端架构

### 状态管理（Composition API + 共享单例）

```
useAss()        → assData, serverReady, loading    [共享ref单例]
usePlayer()     → playing, currentTime, speed      [共享ref单例]
useFonts()      → fonts                            [共享ref单例]
```

### 双渲染模式（ScreenArea.vue）

| 模式 | 条件 | 渲染方式 | 精确度 |
|---|---|---|---|
| FFmpeg（服务端） | `serverReady=true` | 调用 `/api/render-frame` 获取PNG | 高（libass精确渲染） |
| Canvas（客户端） | `serverReady=false` | 使用 `canvas-renderer.ts` | 中（简化实现） |

**自动切换逻辑：**
- 上传ASS到服务器成功 → `serverReady=true` → 自动切FFmpeg模式
- 加载Demo → `serverReady=false` → 自动切Canvas模式
- `watch(serverReady)` 动态响应变化

### Canvas渲染器（canvas-renderer.ts）

简化实现，不支持：
- ASS override标签（{\pos}, {\an}, {\fs}等）
- 精确的排版计算
- 阴影（Shadow）

支持：
- 基本16色ASS颜色解析
- Bold/Italic/Underline/StrikeOut
- `\\N`/`\\n`硬换行 + CJK自动折行
- 9点对齐（Alignment 1-9）
- Primary/Outline描边（strokeText）

### 内置Demo ASS

`useAss.ts` 中内嵌了 `demoASS` 字符串，包含：
- 7种样式：Default, Notes, Character name, Top description, Speech bubble, Lyrics, Sign
- ~22条对话事件（中文动漫《放开那个女巫》台词）
- PlayResX=640, PlayResY=360

## 字体系统

### 容器内字体来源

| 来源 | 优先级 | 路径 | 字体 |
|---|---|---|---|
| **fontsdir**（用户上传） | 最高（标记=2） | `/app/data/fonts` | 用户通过Web上传的字体 |
| fontconfig（系统） | 最低（标记=0） | `/usr/share/fonts` | `fonts-noto-cjk` 安装的CJK字体 |

### libass 字体匹配日志

```
[ass] fontselect: (Noto Sans CJK SC Medium, 400, 0) -> NotoSansCJKsc-Medium, 0, NotoSansCJK-Medium.ttc
```
- 来源标记：`2`=fontsdir匹配，`0`=fontconfig
- TTC文件（字体集合）可被正确识别和提取

### 已安装系统字体（Dockerfile）

```dockerfile
RUN apt-get install -y fonts-noto-cjk fonts-noto-cjk-extra
```
包含：Noto Sans CJK SC/Bold/Medium/Regular（.ttc），覆盖中日韩字体。

### 当前data/fonts/目录字体（19个文件，~107MB）

| 文件 | 字体名 |
|---|---|
| `arialuni.ttf` | Arial Unicode MS Regular |
| `arial-unicode-ms-bold.ttf` | Arial Unicode MS Bold |
| `arial.ttf` | Arial Regular |
| `arialbd.ttf` | Arial Bold |
| `arialbi.ttf` | Arial Bold Italic |
| `tahoma.ttf` | Tahoma |
| `tahomaitalic.ttf` | Tahoma Italic |
| `times.ttf` | Times New Roman |
| `georgiab.ttf` | Georgia Bold |
| `trebuc.ttf` | Trebuchet MS Regular |
| `trebucbd.ttf` | Trebuchet MS Bold |
| `NotoSansCJK-Regular.ttc` | Noto Sans CJK SC Regular |
| `NotoSansCJK-Medium.ttc` | Noto Sans CJK SC Medium |
| `NotoSansCJK-Bold.ttc` | Noto Sans CJK SC Bold |
| `NotoSans-BoldItalic.ttf` | Noto Sans Bold Italic |
| `NotoSansThai.ttf` | Noto Sans Thai |
| `NotoSansThai-Bold.ttf` | Noto Sans Thai Bold |
| `AdobeArabic-Bold.otf` | Adobe Arabic Bold |
| `AdobeArabic-BoldItalic.otf` | Adobe Arabic Bold Italic |

## ASS 字幕格式关键知识

### 时间戳格式
```
H:MM:SS.cc  (时:分:秒.厘秒)
例: 0:00:54.00 = 54秒
```

### 颜色格式
```
&HAABBGGRR  (Alpha, Blue, Green, Red)
&H00FFFFFF  = 白色（不透明）
&H000000FF  = 红色（不透明）
&H00F5F5F5  = 浅灰白色
&H00252525  = 深灰色
```

### 字体大小与PlayResY的关系（用户公式）

用户Android端使用的标准化公式：
```
实际渲染字号 = ASS FontSize × (视频高度 / PlayResY)
```

用户反过来将标准化参数还原到ASS：
```
ASS值 = force_style值 × (PlayResY / 288)
# 288是用户端标准化常量
```

| force_style参数 | 用户值 | ×3.75 (1080/288) | ASS值 |
|---|---|---|---|
| FontSize | 21.333 | ×3.75 | 80 |
| Outline | 0.533 | ×3.75 | 2 |
| MarginV | 13.866 | ×3.75 | 52 |
| MarginR | 2.666 | ×3.75 | 10 |
| MarginL | 2.666 | ×3.75 | 10 |

### 思源黑体 vs Noto Sans CJK SC

- **思源黑体** (Source Han Sans / Source Han Sans SC) = Adobe版本
- **Noto Sans CJK SC** = Google版本（同一字体，不同命名）
- Docker中通过 `fonts-noto-cjk` 安装的是Noto版本
- ASS中Fontname写 `Noto Sans CJK SC Medium` 可精确匹配Medium字重
- TTC（字体集合）文件可被libass正确识别

## 已修复的Bug

### Bug 1: onDemo() 没有设置 serverReady = false

**文件**: `frontend/src/App.vue`

**问题**: 加载Demo时，`serverReady` 保持为 `true`（来自之前的服务器上传），导致前端误用FFmpeg渲染，但服务器端加载的是之前上传的ASS而非Demo ASS。表现为Demo的字体显示不正确（用的是服务器端Arial Unicode MS而非Demo中的字体）。

**修复**: `onDemo()` 中添加 `serverReady.value = false`

```typescript
function onDemo() {
  assData.value = parseAssLocal(demoASS)
  serverReady.value = false  // ← 添加此行
  showWelcome.value = false
}
```

### Bug 2: ScreenArea缺少对 serverReady 变化的响应

**文件**: `frontend/src/components/ScreenArea.vue`

**问题**: 之前只在 `assData` 变化时检查 `serverReady`，不会响应其动态变化。导致加载Demo后虽然serverReady变为false，但仍可能保持FFmpeg渲染模式。

**修复**: 添加 `watch(serverReady, ...)` 监听器

```typescript
watch(assData, () => {
  if (assData.value) {
    resize()
    serverRender.value = !!serverReady.value  // 改为强制赋值
    if (serverRender.value) drawServer(); else drawClient()
  }
}, { deep: true })

// ← 新增
watch(serverReady, (v) => {
  if (assData.value) {
    serverRender.value = !!v
    if (v) drawServer(); else drawClient()
  }
})
```

### Bug 3: 事件字段嵌套导致样式点击无反应

**文件**: `backend/main.py`

**问题**: 后端 `upload_ass` API 返回的 events 把原始字段包在 `"**ev"` 键下：
```python
# 旧代码（错误）
"events": [{"**ev": ev, "_s": ..., "_e": ..., "_t": ...}]
```
前端 `SideBar.vue` 访问 `e.Style` 得到 `undefined`（字段在 `e["**ev"].Style` 里），导致：
- 侧栏样式计数全部显示 0
- 点击样式名无反应（`renderStyleFirstEvent` 找不到事件）

**修复**: 用 `{**ev}` 展开平铺到顶层：
```python
# 新代码（正确）
"events": [{**ev, "_s": ..., "_e": ..., "_t": ...}]
```

### Bug 4: renderStyleFirstEvent 时间取整导致字幕不渲染

**文件**: `frontend/src/components/ScreenArea.vue`

**问题**: `Math.floor(ev._s)` 取整，如 OP - CN 第一个事件从 0.56s 开始，`floor(0.56)=0`。ffmpeg 1fps 源的 frame 0 对应 t=0s，该事件在 0s 还未开始，渲染出空帧。

**修复**: 使用事件中间时间点 `Math.ceil((ev._s + ev._e) / 2)`，确保选中的帧落在事件时间范围内。

### Bug 5: _find_bg_image 自动检测背景图

**文件**: `backend/main.py`

**问题**: `_find_bg_image()` 自动在 uploads/ 目录找图片作为 ffmpeg 渲染背景。用户要求的是 CSS 白色背景，不是修改渲染背景图。

**修复**: 将 `_bg_image` 设为 `None` 并保持，`_find_bg_image` 直接返回 `None`，ffmpeg 回退到白色纯色背景 `color=c=0xFFFFFF`。前端 CSS 全局改为白色主题。

## 已知限制与待改进

### 客户端Canvas渲染器限制
- 不支持ASS override标签（{\pos}, {\an}, {\fs}, {\c}等）
- 不支持Shadow
- CJK折行算法简化
- 字体匹配依赖浏览器，可能和FFmpeg结果不一致

### 性能
- FFmpeg每帧渲染耗时1-3秒（首次），之后缓存
- 大ASS文件（>1000行）前端解析可能卡顿
- 没有WebSocket实时通信，每次渲染都是HTTP请求

### 前端构建部署
- Docker构建使用缓存，代码修改后需要 `--no-cache` 重建或手动复制dist
- 可通过在容器外构建前端再 `docker cp` 加速：
  ```bash
  docker run --rm -v $(pwd)/frontend:/src -w /src node:20-alpine sh -c "npm install && npm run build"
  docker cp frontend/dist/. ass-preview-ass-preview-1:/app/frontend/dist/
  docker compose restart
  ```

## 用户需求记录

1. ✅ 上传ASS字幕文件预览渲染效果
2. ✅ 上传自定义字体文件
3. ✅ Demo模式（内置ASS示例）
4. ✅ 双渲染模式（FFmpeg服务端 / Canvas客户端）
5. ✅ 样式预览卡片
6. ✅ 时间轴事件可视化
7. ✅ 样式详情面板（23个参数 + 中文标签）
8. ✅ 拖放上传
9. ✅ 键盘快捷键（空格、方向键）
10. ✅ 思源黑体(Noto Sans CJK SC)渲染支持
11. ✅ 在动漫截图上渲染字幕（图片作为视频源）
12. ✅ 在动漫截图上渲染字幕（图片作为视频源）
13. ✅ 字体大小等比例缩放（PlayResY标准化公式）
14. ✅ 点击侧栏样式名直接渲染该样式第一个事件的预览图（无需时间轴）
15. ✅ 白色CSS主题（网页背景色，非ffmpeg渲染背景）
16. ✅ 事件数据扁平化（修复样式点击无反应）
17. ✅ 事件中间时间点选帧（修复时间取整导致空帧）

## 常用操作

### 启动/重启服务
```bash
cd /workspace/ass-preview
docker compose up -d       # 启动
docker compose restart      # 重启（⚠️ 会丢失内存中的current_ass状态）
docker compose build        # 构建（有缓存）
docker compose build --no-cache  # 强制重建（慢，约5-10分钟）
```

### 重建前端（快速）
```bash
docker run --rm -v /workspace/ass-preview/frontend:/src -w /src node:20-alpine sh -c "npm install && npm run build"
docker cp /workspace/ass-preview/frontend/dist/. ass-preview-ass-preview-1:/app/frontend/dist/
docker compose -f /workspace/ass-preview/docker-compose.yml restart
```

### 上传ASS到服务器
```bash
curl -X POST http://localhost:8900/api/upload-ass -F "file=@/path/to/file.ass"
```

### 检查渲染缓存
```bash
docker exec ass-preview-ass-preview-1 ls -lh /app/data/previews/
```

### 检查字体匹配
```bash
docker exec ass-preview-ass-preview-1 ffmpeg -v verbose -y \
  -f lavfi -i "color=c=0x000000:s=1920x1080:d=65:r=1" \
  -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,0)" \
  -frames:v 1 -update 1 /tmp/test.png 2>&1 | grep fontselect
```

### 验证字幕是否渲染到图片上
```python
# 像素级对比原图和渲染后图片
import subprocess
def get_pixels(path):
    return subprocess.run(
        ["ffmpeg","-y","-i",path,"-f","rawvideo","-pix_fmt","rgb24","-v","quiet","-","-frames:v","1"],
        capture_output=True
    ).stdout

px1 = get_pixels("original.png")
px2 = get_pixels("rendered.png")
diffs = sum(1 for a,b in zip(px1,px2) if a != b)
print(f"Difference: {100*diffs/len(px1):.3f}%")
# > 0.01% = 有字幕, ≈ 0% = 空帧
```

## 测试命令参考（自始至终使用过的所有命令）

以下是在开发过程中实际使用过的所有测试、调试、验证命令，按功能分类。所有涉及容器内路径的命令均通过 `docker exec` 执行。

### Docker 基础操作

```bash
# 启动/停止/重启
cd /workspace/ass-preview
docker compose up -d                          # 启动
docker compose down                           # 停止
docker compose restart                        # 重启（⚠️内存中current_ass丢失）
docker compose ps                             # 查看运行状态

# 构建
docker compose build                          # 增量构建
docker compose build --no-cache               # 完全重建（前端+后端，约5-10分钟）

# 快速重建前端（不重建后端）
docker run --rm -v /workspace/ass-preview/frontend:/src -w /src node:20-alpine sh -c "npm install && npm run build"
docker cp /workspace/ass-preview/frontend/dist/. ass-preview-ass-preview-1:/app/frontend/dist/
docker compose -f /workspace/ass-preview/docker-compose.yml restart

# 查看容器日志
docker logs ass-preview-ass-preview-1              # 实时日志
docker logs ass-preview-ass-preview-1 --tail 50    # 最后50行
docker logs ass-preview-ass-preview-1 2>&1 | grep -i "error\|traceback\|fontselect"  # 过滤错误和字体信息
```

### 容器内文件操作

```bash
# 查看文件
docker exec ass-preview-ass-preview-1 ls -lh /app/data/previews/
docker exec ass-preview-ass-preview-1 ls -lh /app/data/fonts/
docker exec ass-preview-ass-preview-1 ls -lh /app/data/uploads/
docker exec ass-preview-ass-preview-1 cat /app/data/uploads/current.ass

# 复制文件（主机→容器 / 容器→主机）
docker cp /path/to/local.ass ass-preview-ass-preview-1:/app/data/uploads/
docker cp ass-preview-ass-preview-1:/app/data/previews/result.png /workspace/

# 删除缓存
docker exec ass-preview-ass-preview-1 rm -f /app/data/previews/*
# 或通过API
curl -X DELETE http://localhost:8900/api/cache
```

### 字体检测与验证

```bash
# 列出容器内所有可用字体（fontconfig级别）
docker exec ass-preview-ass-preview-1 fc-list | sort

# 查找特定字体（如思源黑体）
docker exec ass-preview-ass-preview-1 fc-list | grep -i "noto sans cjk"
docker exec ass-preview-ass-preview-1 fc-list | grep -i "source han"
docker exec ass-preview-ass-preview-1 fc-list | grep -i "arial"

# 查看字体详细元数据（family, style, file）
docker exec ass-preview-ass-preview-1 fc-match "Noto Sans CJK SC Medium"
docker exec ass-preview-ass-preview-1 fc-match -s "Noto Sans CJK SC"  # 列出所有匹配

# 通过ffmpeg实际渲染查看libass字体匹配结果（最重要）
docker exec ass-preview-ass-preview-1 ffmpeg -v verbose -y \
  -f lavfi -i "color=c=0x000000:s=1920x1080:d=65:r=1" \
  -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,0)" \
  -frames:v 1 -update 1 /tmp/test.png 2>&1 | grep fontselect
# 输出示例: [ass] fontselect: (Noto Sans CJK SC Medium, 400) -> NotoSansCJKsc-Medium, 0, NotoSansCJK-Medium.ttc
# 来源标记: 2=fontsdir匹配, 0=fontconfig系统字体

# 查看fontsdir优先级（应在fontconfig之前）
docker exec ass-preview-ass-preview-1 sh -c 'ffmpeg -v verbose -y -f lavfi -i "color=c=black:s=320x240:d=10:r=1" -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,0)" -frames:v 1 /tmp/t.png 2>&1 | grep -E "fontselect|user_override"'

# 验证TTC字体文件被正确识别
docker exec ass-preview-ass-preview-1 python3 -c "
from fontTools.ttLib import TTCollection
tc = TTCollection('/app/data/fonts/NotoSansCJK-Medium.ttc')
for f in tc.fonts:
    name = f['name'].getDebugName(1)
    style = f['name'].getDebugName(2)
    if name: print(f'{name} - {style}')
"
```

### FFmpeg 渲染测试

#### 基本渲染（纯色背景 + ASS字幕）

```bash
# 最基本的渲染命令 - 1fps纯色源 + ass滤镜 + select选帧
docker exec ass-preview-ass-preview-1 ffmpeg -y \
  -f lavfi -i "color=c=0xFFFFFF:s=1920x1080:d=65:r=1" \
  -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,54)" \
  -frames:v 1 -update 1 /app/data/previews/test.png

# 不同时间点批量渲染
docker exec ass-preview-ass-preview-1 sh -c '
for T in 54 57 60 69 156 195 320 440 510 660 1009 1235 1310; do
  ffmpeg -y -f lavfi -i "color=c=0xFFFFFF:s=1920x1080:d=65:r=1" \
    -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,${T})" \
    -frames:v 1 -update 1 /app/data/previews/f_1920x1080_${T}.00.png 2>/dev/null
  echo "t=${T}s done: $(ls -lh /app/data/previews/f_1920x1080_${T}.00.png | awk '{print $5}')"
done
'
```

#### 图片背景渲染（动漫截图作为视频源）

```bash
# 方法1：直接用图片循环生成1fps视频流（推荐）
docker exec ass-preview-ass-preview-1 ffmpeg -y \
  -loop 1 -framerate 1 -i /app/data/uploads/1774868387546.png -t 65 \
  -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,54)" \
  -frames:v 1 -update 1 /app/data/previews/sh_54.png

# 批量渲染多帧（图片背景）
docker exec ass-preview-ass-preview-1 sh -c '
for T in 54 57 60 69 156 195 320 440 510 660 1009 1235 1310 1379 1395; do
  ffmpeg -y -loop 1 -framerate 1 -i /app/data/uploads/1774868387546.png -t 65 \
    -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,${T})" \
    -frames:v 1 -update 1 /app/data/previews/sh_${T}.png 2>/dev/null
  SIZE=$(ls -lh /app/data/previews/sh_${T}.png | awk "{print \$5}")
  echo "t=${T}s  size=${SIZE}"
done
'

# 方法2：两步法（colorkey overlay）— 已废弃，会把黑色描边也key掉
docker exec ass-preview-ass-preview-1 sh -c '
# 步骤1：在透明黑色背景渲染字幕
ffmpeg -y -f lavfi -i "color=c=0x000000:s=1920x1080:d=65:r=1,format=rgba" \
  -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,54)" \
  -frames:v 1 -update 1 /tmp/_sub.png
# 步骤2：colorkey叠加
ffmpeg -y -i /app/data/uploads/1774868387546.png -i /tmp/_sub.png \
  -filter_complex "[1:v]colorkey=0x000000:0.01:0.0[ck];[0:v][ck]overlay" \
  -frames:v 1 -update 1 /app/data/previews/overlay_54.png
'
```

#### 思源黑体专用渲染（用户指定参数）

```bash
# 创建测试用ASS（思源黑体 Medium + 用户公式参数）
docker exec ass-preview-ass-preview-1 sh -c 'cat > /app/data/uploads/test_sourcehan_hd.ass << "ASSEOF"
[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,Noto Sans CJK SC Medium,80,&H00F5F5F5,&H000000FF,&H00252525,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,10,10,52,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
Dialogue: 0,0:00:01.00,0:00:04.00,Default,,0,0,0,,思源黑体 Medium 渲染测试
Dialogue: 0,0:00:05.00,0:00:08.00,Default,,0,0,0,,冒险的结束 魔法与勇者的传说
Dialogue: 0,0:00:09.00,0:00:12.00,Default,,0,0,0,,Zoltraak 杀人魔法 𐇐𐇑𐇒
Dialogue: 0,0:00:13.00,0:00:16.00,Default,,0,0,0,,{\fad(300,300)}淡入淡出效果测试
ASSEOF'

# 渲染思源黑体测试（验证字体匹配 + 渲染）
docker exec ass-preview-ass-preview-1 ffmpeg -v verbose -y \
  -f lavfi -i "color=c=0x000000:s=1920x1080:d=20:r=1" \
  -vf "ass=/app/data/uploads/test_sourcehan_hd.ass:fontsdir=/app/data/fonts,select=eq(n\,2)" \
  -frames:v 1 -update 1 /app/data/previews/shan_test.png 2>&1 | grep fontselect
```

#### 1080p中文字幕内容渲染（思源黑体 + 用户样式）

```bash
# 批量渲染多帧1080p（中文字幕+思源黑体）
docker exec ass-preview-ass-preview-1 sh -c '
for T in 54 57 60 65 69 320 660 1310; do
  ffmpeg -y -loop 1 -framerate 1 -i /app/data/uploads/1774868387546.png -t 1400 \
    -vf "ass=/app/data/uploads/test_sourcehan_subtitle.ass:fontsdir=/app/data/fonts,select=eq(n\,${T})" \
    -frames:v 1 -update 1 /app/data/previews/sh_${T}.png 2>/dev/null
  SIZE=$(ls -lh /app/data/previews/sh_${T}.png | awk "{print \$5}")
  echo "t=${T}s  size=${SIZE}"
done
'
```

### 像素级验证（判断是否有字幕）

```bash
# 单帧对比：比较原图和渲染图，计算差异像素百分比
docker exec ass-preview-ass-preview-1 python3 -c "
import subprocess
BG = subprocess.run(['ffmpeg','-y','-i','/app/data/uploads/1774868387546.png','-f','rawvideo','-pix_fmt','rgb24','-v','quiet','-','-frames:v','1'], capture_output=True).stdout
for T in [54,57,60,69,156,195,320,440,510,660,1009,1235,1310,1379,1395]:
    px = subprocess.run(['ffmpeg','-y','-i',f'/app/data/previews/sh_{T}.png','-f','rawvideo','-pix_fmt','rgb24','-v','quiet','-','-frames:v','1'], capture_output=True).stdout
    diffs = sum(1 for a,b in zip(BG,px) if a != b)
    pct = 100*diffs/len(BG)
    if pct > 0.01:
        print(f't={T}s  diff={pct:.3f}%  HAS SUBTITLE')
    else:
        print(f't={T}s  diff={pct:.6f}%  empty')
"

# 单帧快速对比
docker exec ass-preview-ass-preview-1 python3 -c "
import subprocess
BG = subprocess.run(['ffmpeg','-y','-i','/app/data/uploads/1774868387546.png','-f','rawvideo','-pix_fmt','rgb24','-v','quiet','-','-frames:v','1'], capture_output=True).stdout
PX = subprocess.run(['ffmpeg','-y','-i','/app/data/previews/sh_54.png','-f','rawvideo','-pix_fmt','rgb24','-v','quiet','-','-frames:v','1'], capture_output=True).stdout
print(f'BG len={len(BG)}, PX len={len(PX)}')
diffs = sum(1 for a,b in zip(BG,PX) if a != b)
print(f'Different pixels: {diffs}/{len(BG)} = {100*diffs/len(BG):.3f}%')
# > 0.01% = 有字幕, ≈ 0% = 空帧
"
```

### API 测试（curl）

```bash
# 上传ASS文件
curl -X POST http://localhost:8900/api/upload-ass \
  -F "file=@/workspace/ass-preview/data/uploads/current.ass"

# 上传字体文件
curl -X POST http://localhost:8900/api/upload-font \
  -F "files=@/workspace/ass-preview/data/fonts/NotoSansCJK-Medium.ttc"

# 渲染指定时间帧
curl -o /tmp/test_render.png "http://localhost:8900/api/render-frame?time=54&width=1920&height=1080"

# 渲染样式预览
curl -o /tmp/style_preview.png "http://localhost:8900/api/render-style?style=Default&text=测试&width=960&height=540"

# 批量渲染所有样式
curl -X POST "http://localhost:8900/api/render-styles-batch?width=640&height=360"

# 查看状态
curl http://localhost:8900/api/status | python3 -m json.tool

# 列出字体
curl http://localhost:8900/api/fonts | python3 -m json.tool

# 清空缓存
curl -X DELETE http://localhost:8900/api/cache

# 查看上传ASS返回的完整JSON（含样式、事件、时间戳）
curl -X POST http://localhost:8900/api/upload-ass \
  -F "file=@/workspace/ass-preview/data/uploads/current.ass" | python3 -m json.tool | head -100

# 检查渲染结果文件大小（快速判断是否有字幕：>10KB通常有，6KB左右是空背景）
curl -sI "http://localhost:8900/api/render-frame?time=54&width=1920&height=1080" | grep -i content-length
```

### Shell脚本文件（项目根目录）

```bash
# render_test.sh — 两步法渲染脚本（colorkey overlay，已废弃）
# render_test2.sh — 直接渲染脚本（图片源 + select帧）
```

### 容器内Python脚本执行

```bash
# 解析ASS文件验证事件
docker exec ass-preview-ass-preview-1 python3 -c "
from main import parse_ass, t2s
p = parse_ass(open('/app/data/uploads/current.ass').read())
print(f'Styles: {len(p[\"styles\"])}')
print(f'Events: {len(p[\"events\"])}')
for s in p['styles']:
    evts = [e for e in p['events'] if e.get('Style')==s]
    print(f'  {s}: {len(evts)} events, font={p[\"styles\"][s][\"Fontname\"]}')
"

# 验证后端代码中API返回的event结构
docker exec ass-preview-ass-preview-1 python3 -c "
import json
from main import parse_ass
text = open('/app/data/uploads/current.ass').read()
p = parse_ass(text)
ev0 = p['events'][0]
print('Event keys:', list(ev0.keys()))
print('Style:', ev0.get('Style'))
print('Start:', ev0.get('Start'))
"

# 检查内存中的current_ass状态
docker exec ass-preview-ass-preview-1 python3 -c "
from main import current_ass
print('Has ASS:', bool(current_ass['text']))
print('Filename:', current_ass['filename'])
if current_ass['parsed']:
    p = current_ass['parsed']
    print(f'Styles: {len(p[\"styles\"])}, Events: {len(p[\"events\"])}')
"
```

### 调试技巧

```bash
# 查看ffmpeg完整命令输出（包括libass日志）
docker exec ass-preview-ass-preview-1 ffmpeg -v verbose -y \
  -f lavfi -i "color=c=0x000000:s=1920x1080:d=65:r=1" \
  -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,0)" \
  -frames:v 1 -update 1 /tmp/debug.png 2>&1 | tail -50

# 查看libass详细字体匹配过程
docker exec ass-preview-ass-preview-1 ffmpeg -v verbose -y \
  -f lavfi -i "color=c=black:s=320x240:d=10:r=1" \
  -vf "ass=/app/data/uploads/current.ass:fontsdir=/app/data/fonts,select=eq(n\,0)" \
  -frames:v 1 /tmp/t.png 2>&1 | grep -E "fontselect|user_override|Looking up"

# 检查ASS文件格式是否有效
docker exec ass-preview-ass-preview-1 python3 -c "
from main import parse_ass
p = parse_ass(open('/app/data/uploads/current.ass').read())
print('Valid ASS:', bool(p['styles']))
print('PlayRes:', p['playResX'], 'x', p['playResY'])
print('First event:', p['events'][0] if p['events'] else 'NONE')
"

# 检查容器内Python环境
docker exec ass-preview-ass-preview-1 python3 --version
docker exec ass-preview-ass-preview-1 pip list | grep -i "fastapi\|uvicorn\|aiofiles"
docker exec ass-preview-ass-preview-1 ffmpeg -version | head -1
```

## 当前测试数据

### ASS文件

| 文件 | 分辨率 | 样式数 | 事件数 | 字体 |
|---|---|---|---|---|
| `chinese_subtitle_new.ass` | 640×360 | 5 | ~170 | Arial Unicode MS Bold |
| `test_sourcehan_subtitle.ass` | 1920×1080 | 5 | ~170 | Noto Sans CJK SC Medium |
| `test_sourcehan_hd.ass` | 1920×1080 | 1 | 4 | Noto Sans CJK SC Medium |
| `[KitaujiSub] Sousou no Frieren - 01-04 TVSP.chs_jp.ass` | 1920×1080 | 12 | ~100+ | Source Han Sans SC/Serif SC/JP |

### 背景图
- `1774868387546.png`: 1920×1080 动漫截图（2.33MB）

### 渲染结果（动漫截图 + 思源黑体字幕）
| 时间 | 字幕内容 | 差异率 |
|---|---|---|
| t=54s | 殿下 黑帆回来了 | 0.722% |
| t=57s | 黑帆拦截了金穗城往狼心的商船队 | 1.663% |
| t=60s | 此次的收获非常可观 足够我们武装一整支部队 | 2.161% |
| t=69s | 能撑到那个时候已经很好了 | 1.358% |
| t=320s | 城墙的建设非常顺利 + 梵伯特先生说... | 1.526% |
| t=660s | 三成 + 如果要塞能以低于市场价三成... | 0.899% |
| t=1310s | 大家看 这是我从柳叶镇买来过冬的粮食 | 2.085% |

## 用户对话记录（原文一字不落）

以下是用户在整个开发过程中的所有发言，按时间顺序排列：

1. "挺好的现在网页上面会显示很多字体，然后我点 Sign Noto Sans SC · 48px  这个加载几秒后会有个图片https://5aa29tukto-8900.cnb.run/api/render-frame?time=62&width=960&height=540&_=1774859387307  但是没有字体啊好像是默认字体，还有就是另外几个都没有加载出来图片"

2. "Please resume the unfinished tasks."（多次，因任务中断）

3. "好的有个疑问是 https://5aa29tukto-8900.cnb.run/api/render-frame?time=62&width=960&height=540&_=1774859387307具体后端使用的是什么ffmpeg命令呢"

4. "这个命令是对一图片使用ass的意思，问题是它怎么知道使用的是ass里哪个字幕呢吗?，还有就是麻烦你应该下载一下思源黑体，应该在github开源的releases里面，然后按照下面构建 ffmpeg -i \"/storage/emulated/0/Android/output.mkv\" -vf \"subtitles=/storage/emulated/0/srt/ok.srt:fontsdir=/storage/emulated/0/srt/:force_style='FontName=SourceHanSansSC-Medium,FontSize=21.33333333333312,PrimaryColour=&H00F5F5F5,OutlineColour=&H00252525,Outline=0.533333333333328,MarginV=13.86666666666652,MarginR=2.66666666666664,MarginL=2.66666666666664'\" -c:v libx264 -crf 24 -c:a copy /storage/emulated/0/srt/测试.mkv  构建一个模拟的ass，然后输出图片后给我看一下能否成功了思源黑体，这样我觉得可以顺便测试fontdir到底你现在这样行不行还是说需要绝对路径"

5. "1920x1080渲染测试，现在分辨率太低了看不清，从/workspace/ass-preview/data/uploads/chinese_subtitle_new.ass  这个1920x1080的视频作为所有图片基底测试"

6. "很好，问题是我需要的是所有图片都基于 /workspace/ass-preview/data/uploads/1774868387546.png进行渲染 这样不是纯黑色方便观察这是动漫截图"

7. "非常好把自始自终这些开发作为下一个无当前记忆的ai的上下文理解系统写入作为skills或者agent"

8. "非常好，你这个docker exec ass-preview-ass-preview-1 sh -c '\npython3 -c \"\nimport subprocess\n\nBG = subprocess.run([\"ffmpeg\",\"-y\",\"-i\",\"/app/data/uploads/1774868387546.png\",\"-f\",\"rawvideo\",\"-pix_fmt\",\"rgb24\",\"-v\",\"quiet\",\"-\",\"-frames:v\",\"1\"], capture_output=True).stdout\n\nfor T in [54,57,60,69,156,195,320,440,510,660,1009,1235,1310,1379,1395]:\n    path = f\"/app/data/previews/sh_{T}.png\"\n    px = subprocess.run([\"ffmpeg\",\"-y\",\"-i\",path,\"-f\",\"rawvideo\",\"-pix_fmt\",\"rgb24\",\"-v\",\"quiet\",\"-\",\"-frames:v\",\"1\"], capture_output=True).stdout\n    diffs = sum(1 for a,b in zip(BG,px) if a != b)\n    pct = 100*diffs/len(BG)\n    if pct > 0.01:\n        print(f\"t={T}s  diff={pct:.3f}%  HAS SUBTITLE\")\n    else:\n        print(f\"t={T}s  diff={pct:.6f}%  empty\")\n\"\n'  是怎么实现有没有字幕的，是对比和原无字幕图片相似度吗，这个不重要你简单解释一下即可，还有就是过往的ffmpeg命令 fontsdir的路径是docker项目内部的路径，这个怎么对应的我的文件夹的"

9. "好的现在记录我所说过的所有话一字不落从始至终"

10. "挺好的不止这么多你看看在往前看你还知道我说过什么吗写入。还有就是网页端也需全部使用那个1920的动漫截图"

11. "挺好的啊问题是网页不要时间轴也可以啊，比如一个ass，多个字幕类型name...我点击每个，直接把它第一个出现该字幕的那个字幕渲染出图片就可以了啊...还有就是背景简单修改为白色即可"

12. "不是的不是修改图片bg_image我是说网页css背景颜色"

13. "好的，现在我加载了[KitaujiSub] Sousou no Frieren - 01-04 TVSP.chs_jp.ass这个字幕，问题是点击几个字幕name都没有反应啊...查看右侧图片发现时间都是0...你看看ass怎么回事呢"

14. "挺好的麻烦把你自始自终测试运行的命令也作为skills或者agents写入，比如docker各种exec还有ffmpeg渲染测试这种调调"
