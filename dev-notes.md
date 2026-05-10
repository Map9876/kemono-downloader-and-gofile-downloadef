# 开发文档

## 原始需求描述

@tencent-weixin/openclaw-weixin是微信给出一个二维码扫码之后就可以在微信聊天中添加一个clawBOT的对话框的js项目。暂且不管他是怎么实现与OpenClaw关联的，直接实现一个网页，展示出二维码后轮训检查是否链接连接后直接打印微信用户发送给clawbot的信息即可，可能包括图片等等。这个后续等项目实现完整完成之后，我发送各种图片公众号音频等等消息后你再开发即可，注意只有该浏览器扫码登陆后的用户，浏览器可以看到消息，防止jwt 消息完全不作为可访问，返回的消息api响应比如可能有  /api/ Response 的也追加多个时间，用户等参数以及服务端进行 cookie localstorage 等的token 验证等等。 下面是项目 https://raw.githubusercontent.com/SiverKing/weixin-ClawBot-API/refs/heads/main/bot.js  还有 文档 https://cloud.tencent.com/developer/article/2646635这个不重要。把我上述原话写入开发文档一字不落

## 项目架构

### 技术栈
- 后端: Node.js + Express (ESM)
- 前端: 原生 HTML/CSS/JS
- 认证: 服务端 Session Token + localStorage 持久化

### API 接口

| 接口 | 方法 | 认证 | 说明 |
|------|------|------|------|
| `/api/qrcode` | GET | 无 | 获取二维码及临时会话 ID |
| `/api/qrcode-status` | GET | 无 | 轮询扫码状态 (query: qrcodeSessionId) |
| `/api/messages` | GET | Bearer Token | 轮询获取新消息 |
| `/api/send` | POST | Bearer Token | 发送回复消息 |
| `/api/status` | GET | Bearer Token | 获取连接状态与剩余时间 |
| `/api/logout` | POST | Bearer Token | 断开连接并清除会话 |

### 认证机制
- 二维码扫码确认后，服务端生成唯一 `qrcodeSessionId` 作为 token
- 前端将 token 存储在 `localStorage`，后续请求通过 `Authorization: Bearer <token>` 携带
- 服务端中间件校验 token 是否存在于内存 sessions Map 中
- 30 分钟无活动自动清理会话
- 未认证请求返回 401

### 消息响应格式
所有 `/api/` 响应均包含 `timestamp` 字段（毫秒时间戳），消息对象包含:
- `msgId`: 消息唯一 ID
- `fromUserId`: 发送者 ID
- `contextToken`: 上下文 token
- `type`: 消息类型 (text/image/voice/video/file/link/unknown)
- `content`: 消息内容
- `serverTime`: 服务端时间
- `receivedAt`: 接收时间戳

### 微信 iLink API 协议
- 基础 URL: `https://ilinkai.weixin.qq.com`
- 获取二维码: `GET /ilink/bot/get_bot_qrcode?bot_type=3`
- 检查扫码: `GET /ilink/bot/get_qrcode_status?qrcode=<qrcode>`
- 获取消息: `POST /ilink/bot/getupdates`
- 发送消息: `POST /ilink/bot/sendmessage`
- 获取配置: `POST /ilink/bot/getconfig`
- 输入状态: `POST /ilink/bot/sendtyping`
- Headers: `AuthorizationType: ilink_bot_token`, `X-WECHAT-UIN: <base64>`, `Authorization: Bearer <bot_token>`

### 会话有效期
- 微信 bot 会话有效期为 24 小时
- 到期需重新扫码连接
- 当前版本暂未实现自动重连（后续可加）

## 启动方式

```bash
npm install
npm start
# 访问 http://localhost:3000
```
