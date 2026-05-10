import express from "express";
import { v4 as uuidv4 } from "uuid";
import crypto from "crypto";
import QRCode from "qrcode";

const app = express();
app.use(express.json());
app.use(express.static("public"));

const BASE_URL = "https://ilinkai.weixin.qq.com";

// ====== 会话存储 ======
// 每个 sessionId 对应一个扫码登录后的会话
const sessions = new Map(); // sessionId -> { botToken, botBaseUrl, getUpdatesBuf, createdAt, lastActivity, userAgent }

// ====== 认证中间件 ======
function authMiddleware(req, res, next) {
  const token =
    req.headers["authorization"]?.replace("Bearer ", "") ||
    req.query.token ||
    "";
  if (!token || !sessions.has(token)) {
    return res.status(401).json({ error: "未授权访问", code: "UNAUTHORIZED" });
  }
  const session = sessions.get(token);
  // 更新最后活动时间
  session.lastActivity = Date.now();
  req.session = session;
  req.sessionId = token;
  next();
}

// ====== 工具函数 ======
function makeHeaders(token) {
  const uin = BigInt(Math.floor(Math.random() * 0xffffffff)).toString();
  return {
    "Content-Type": "application/json",
    AuthorizationType: "ilink_bot_token",
    "X-WECHAT-UIN": Buffer.from(uin).toString("base64"),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };
}

async function apiPost(path, body, token, baseUrl) {
  const url = `${baseUrl || BASE_URL}/${path}`;
  const res = await fetch(url, {
    method: "POST",
    headers: makeHeaders(token),
    body: JSON.stringify(body),
  });
  return res.json();
}

// ====== API 路由 ======

// 1. 获取二维码 —— 返回给前端展示
app.get("/api/qrcode", async (req, res) => {
  try {
    const data = await fetch(
      `${BASE_URL}/ilink/bot/get_bot_qrcode?bot_type=3`
    ).then((r) => r.json());

    // 生成一个临时 qrcodeSessionId 用于轮询
    const qrcodeSessionId = uuidv4();

    // 将微信链接生成 QR Code 图片 data URI
    const qrUrl = data.qrcode_img_content || data.qrcode;
    let qrDataUri = "";
    if (qrUrl) {
      try {
        qrDataUri = await QRCode.toDataURL(qrUrl, {
          width: 300,
          margin: 2,
          color: { dark: "#000000", light: "#ffffff" },
        });
      } catch (e2) {
        console.error("QR Code 生成失败:", e2.message);
      }
    }

    sessions.set(qrcodeSessionId, {
      qrcode: data.qrcode,
      qrcodeImgContent: data.qrcode_img_content,
      botToken: null,
      botBaseUrl: BASE_URL,
      getUpdatesBuf: "",
      createdAt: Date.now(),
      lastActivity: Date.now(),
      status: "waiting", // waiting | confirmed
    });

    res.json({
      success: true,
      qrcodeSessionId,
      qrcodeImgContent: data.qrcode_img_content,
      qrDataUri, // 生成的二维码图片 data URI，前端直接用 <img> 展示
      qrcode: data.qrcode,
      timestamp: Date.now(),
    });
  } catch (e) {
    res.status(500).json({
      success: false,
      error: e.message,
      timestamp: Date.now(),
    });
  }
});

// 2. 轮询二维码扫码状态 —— 前端定时调用
app.get("/api/qrcode-status", async (req, res) => {
  const { qrcodeSessionId } = req.query;
  if (!qrcodeSessionId || !sessions.has(qrcodeSessionId)) {
    return res.status(400).json({
      error: "无效的 qrcodeSessionId",
      timestamp: Date.now(),
    });
  }

  const session = sessions.get(qrcodeSessionId);

  if (session.status === "confirmed") {
    return res.json({
      success: true,
      status: "confirmed",
      token: qrcodeSessionId, // 前端后续用此 token 访问消息
      timestamp: Date.now(),
    });
  }

  try {
    const statusData = await fetch(
      `${BASE_URL}/ilink/bot/get_qrcode_status?qrcode=${session.qrcode}`
    ).then((r) => r.json());

    if (statusData.status === "confirmed") {
      // 扫码确认，存储 botToken
      session.botToken = statusData.bot_token;
      session.botBaseUrl = statusData.baseurl || BASE_URL;
      session.status = "confirmed";
      session.loginTime = Date.now();
      session.lastActivity = Date.now();

      return res.json({
        success: true,
        status: "confirmed",
        token: qrcodeSessionId,
        timestamp: Date.now(),
      });
    }

    res.json({
      success: true,
      status: statusData.status || "waiting",
      timestamp: Date.now(),
    });
  } catch (e) {
    res.status(500).json({
      success: false,
      error: e.message,
      timestamp: Date.now(),
    });
  }
});

// 3. 获取消息 —— 需要认证
app.get("/api/messages", authMiddleware, async (req, res) => {
  const session = req.session;
  try {
    const result = await apiPost(
      "ilink/bot/getupdates",
      {
        get_updates_buf: session.getUpdatesBuf,
        base_info: { channel_version: "1.0.2" },
      },
      session.botToken,
      session.botBaseUrl
    );

    session.getUpdatesBuf = result.get_updates_buf ?? session.getUpdatesBuf;

    const messages = (result.msgs || [])
      .filter((msg) => msg.message_type === 1)
      .map((msg) => {
        const item = msg.item_list?.[0];
        let type = "unknown";
        let content = null;

        if (item?.text_item) {
          type = "text";
          content = item.text_item.text;
        } else if (item?.image_item) {
          type = "image";
          content = item.image_item;
        } else if (item?.voice_item) {
          type = "voice";
          content = item.voice_item;
        } else if (item?.video_item) {
          type = "video";
          content = item.video_item;
        } else if (item?.file_item) {
          type = "file";
          content = item.file_item;
        } else if (item?.link_item) {
          type = "link";
          content = item.link_item;
        }

        return {
          msgId: msg.msg_id ?? crypto.randomUUID(),
          fromUserId: msg.from_user_id,
          contextToken: msg.context_token,
          type,
          content,
          rawItem: item || null,
          serverTime: msg.create_time ?? null,
          receivedAt: Date.now(),
        };
      });

    res.json({
      success: true,
      messages,
      totalMessages: messages.length,
      sessionId: req.sessionId,
      loginTime: session.loginTime,
      connectionRemaining: session.loginTime
        ? Math.max(
            0,
            session.loginTime + 24 * 3600 * 1000 - Date.now()
          )
        : null,
      timestamp: Date.now(),
    });
  } catch (e) {
    res.status(500).json({
      success: false,
      error: e.message,
      timestamp: Date.now(),
    });
  }
});

// 4. 发送消息 —— 需要认证
app.post("/api/send", authMiddleware, async (req, res) => {
  const { toUserId, contextToken, text } = req.body;
  if (!toUserId || !contextToken || !text) {
    return res.status(400).json({
      error: "缺少 toUserId, contextToken 或 text",
      timestamp: Date.now(),
    });
  }

  const session = req.session;
  try {
    // 先获取 typing ticket
    if (!session.typingTickets) session.typingTickets = {};
    if (!session.typingTickets[toUserId]) {
      const cfg = await apiPost(
        "ilink/bot/getconfig",
        {
          ilink_user_id: toUserId,
          context_token: contextToken,
          base_info: { channel_version: "1.0.2" },
        },
        session.botToken,
        session.botBaseUrl
      );
      session.typingTickets[toUserId] = cfg.typing_ticket || "";
    }

    const typingTicket = session.typingTickets[toUserId];

    // 显示正在输入
    if (typingTicket) {
      await apiPost(
        "ilink/bot/sendtyping",
        {
          ilink_user_id: toUserId,
          typing_ticket: typingTicket,
          status: 1,
        },
        session.botToken,
        session.botBaseUrl
      );
    }

    const clientId = `openclaw-web-${Math.floor(Math.random() * 0xffffffff)
      .toString(16)
      .padStart(8, "0")}`;

    await apiPost(
      "ilink/bot/sendmessage",
      {
        msg: {
          from_user_id: "",
          to_user_id: toUserId,
          client_id: clientId,
          message_type: 2,
          message_state: 2,
          context_token: contextToken,
          item_list: [{ type: 1, text_item: { text } }],
        },
        base_info: { channel_version: "1.0.2" },
      },
      session.botToken,
      session.botBaseUrl
    );

    // 取消正在输入
    if (typingTicket) {
      await apiPost(
        "ilink/bot/sendtyping",
        {
          ilink_user_id: toUserId,
          typing_ticket: typingTicket,
          status: 2,
        },
        session.botToken,
        session.botBaseUrl
      );
    }

    res.json({
      success: true,
      sentAt: Date.now(),
      timestamp: Date.now(),
    });
  } catch (e) {
    res.status(500).json({
      success: false,
      error: e.message,
      timestamp: Date.now(),
    });
  }
});

// 5. 连接状态 —— 需要认证
app.get("/api/status", authMiddleware, (req, res) => {
  const session = req.session;
  const remaining = session.loginTime
    ? Math.max(0, session.loginTime + 24 * 3600 * 1000 - Date.now())
    : null;

  res.json({
    success: true,
    status: session.status,
    loginTime: session.loginTime,
    connectionRemaining: remaining,
    connectionRemainingHuman: remaining
      ? `${Math.floor(remaining / 3600000)}小时${Math.floor((remaining % 3600000) / 60000)}分钟`
      : null,
    sessionId: req.sessionId,
    createdAt: session.createdAt,
    lastActivity: session.lastActivity,
    timestamp: Date.now(),
  });
});

// 6. 登出
app.post("/api/logout", authMiddleware, (req, res) => {
  sessions.delete(req.sessionId);
  res.json({ success: true, timestamp: Date.now() });
});

// ====== 清理过期会话（10分钟检查一次） ======
setInterval(() => {
  const now = Date.now();
  for (const [id, session] of sessions) {
    // 超过 30 分钟无活动，清理
    if (now - session.lastActivity > 30 * 60 * 1000) {
      sessions.delete(id);
    }
  }
}, 10 * 60 * 1000);

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => {
  console.log(`微信 ClawBot Web 服务已启动: http://localhost:${PORT}`);
});
