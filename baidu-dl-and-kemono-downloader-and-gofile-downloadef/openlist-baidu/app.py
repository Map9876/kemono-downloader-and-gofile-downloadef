"""
OpenList 百度网盘 OAuth 服务 - 自托管版
复刻 https://github.com/OpenListTeam/OpenList-APIPages 的百度网盘部分

核心设计：
- 回调地址从请求的 Host 头自动获取，无需配置域名
- AppKey/SecretKey 由用户在前端页面填写，服务器不存任何密钥
- 服务器预设参数为可选功能（部署者自己用时可配置）

百度网盘 OAuth2 流程:
1. 用户在前端填写自己的 AppKey/SecretKey
2. 访问 /baiduyun/requests → 重定向到百度授权页面
3. 用户授权后百度回调 /baiduyun/callback → 用 code 换取 token
4. /baiduyun/renewapi → 用 refresh_token 刷新 access_token
"""

import os
import json
import base64
import secrets
import urllib.parse
import urllib.request
import logging
from flask import Flask, request, redirect, jsonify, send_from_directory

app = Flask(__name__, static_folder='static')

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
log = logging.getLogger(__name__)

# ============================================================
# 配置 - 从环境变量或 .env 文件读取（均为可选）
# ============================================================

def load_env():
    """加载 .env 文件"""
    env_path = os.path.join(os.path.dirname(__file__), '.env')
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, _, val = line.partition('=')
                    os.environ.setdefault(key.strip(), val.strip())

load_env()

# 服务器预设参数（可选，仅当部署者自己也需要用时可配置）
BAIDUYUN_UID = os.environ.get('BAIDUYUN_UID', '')
BAIDUYUN_KEY = os.environ.get('BAIDUYUN_KEY', '')
BAIDUYUN_EXT = os.environ.get('BAIDUYUN_EXT', '')
SERVER_PORT = int(os.environ.get('SERVER_PORT', '3000'))

# 百度 OAuth2 端点
BAIDU_AUTH_URL = "https://openapi.baidu.com/oauth/2.0/authorize"
BAIDU_TOKEN_URL = "https://openapi.baidu.com/oauth/2.0/token"

# ============================================================
# 工具函数
# ============================================================

def encode_callback_data(data: dict) -> str:
    """将字典编码为 Base64，与 OpenList 前端兼容"""
    json_str = json.dumps(data, ensure_ascii=False)
    return base64.b64encode(json_str.encode('utf-8')).decode('ascii')


def show_error(error_msg: str, client_key: str = "") -> str:
    """生成错误重定向 URL"""
    message = (
        f"授权失败，请检查:\n"
        f"1、应用ID和应用机密是否正确\n"
        f"2、登录账号是否具有应用权限\n"
        f"3、回调地址是否包括上面地址\n"
        f"错误信息: {error_msg}"
    )
    callback_data = {
        "message_err": message,
        "client_key": client_key,
    }
    return "/#" + encode_callback_data(callback_data)


def get_callback_url_from_request() -> str:
    """从请求的 Host 头自动推断回调地址"""
    host = request.host  # 包含端口号，如 example.com:3000
    if not host:
        return ""
    # 如果是标准端口或已有反向代理，使用 https
    scheme = request.headers.get('X-Forwarded-Proto', 'https')
    return f"{scheme}://{host}/baiduyun/callback"


# ============================================================
# 百度网盘 OAuth 路由
# ============================================================

@app.route('/baiduyun/requests')
def baiduyun_requests():
    """
    登录申请 - 生成百度授权 URL 并返回给前端
    参数:
      - client_key: 用户的 AppKey（必填，除非 server_use=true）
      - secret_key: 用户的 SecretKey（必填，除非 server_use=true）
      - server_use: true=使用服务器预设参数（可选，默认 false）
      - driver_txt: baiduyun_go(验证登录) / baiduyun_ob(OOB手动登录)
    """
    server_use = request.args.get('server_use', 'false')
    client_key = request.args.get('client_key', '')
    secret_key = request.args.get('secret_key', '')
    driver_txt = request.args.get('driver_txt', 'baiduyun_go')

    if driver_txt == "baiduyun_ob":
        redirect_uri = "oob"
    else:
        redirect_uri = get_callback_url_from_request()

    if server_use == "true":
        actual_client_id = BAIDUYUN_KEY
        if not actual_client_id:
            return jsonify({"text": "服务器未配置预设参数，请取消勾选并填写你自己的 AppKey/SecretKey"}), 500
    else:
        if not client_key or not secret_key:
            return jsonify({"text": "参数缺少: AppKey 和 SecretKey 必填"}), 500
        actual_client_id = client_key

    # 生成随机 state 参数防止 CSRF
    random_state = secrets.token_urlsafe(48)

    # 构建授权 URL
    params = {
        'client_id': actual_client_id,
        'scope': 'basic,netdisk',
        'response_type': 'code',
        'redirect_uri': redirect_uri,
        'state': random_state,
    }
    auth_url = BAIDU_AUTH_URL + "?" + urllib.parse.urlencode(params)

    # 存储到 cookie（回调时需要）
    resp = jsonify({"text": auth_url, "callback_url": redirect_uri})
    resp.set_cookie('client_key', client_key, max_age=600, httponly=True, samesite='Lax')
    resp.set_cookie('secret_key', secret_key, max_age=600, httponly=True, samesite='Lax')
    resp.set_cookie('driver_txt', driver_txt, max_age=600, httponly=True, samesite='Lax')
    resp.set_cookie('server_use', server_use, max_age=600, httponly=True, samesite='Lax')
    resp.set_cookie('random_key', random_state, max_age=600, httponly=True, samesite='Lax')

    log.info(f"百度授权请求: server_use={server_use}, driver_txt={driver_txt}")
    return resp


@app.route('/baiduyun/callback')
def baiduyun_callback():
    """
    令牌申请 - 百度授权回调，用 code 换取 access_token 和 refresh_token
    """
    code = request.args.get('code')
    returned_state = request.args.get('state')
    server_oob = request.args.get('server_oob')
    error = request.args.get('error')
    error_description = request.args.get('error_description', '')

    if error:
        log.warning(f"百度授权错误: {error} - {error_description}")
        return redirect(show_error(f"{error}: {error_description}"))

    if not code:
        return redirect(show_error("未收到授权码"))

    # 读取 cookie
    server_use = request.cookies.get('server_use', 'false')
    driver_txt = request.cookies.get('driver_txt', 'baiduyun_go')
    random_key = request.cookies.get('random_key', '')

    # 验证 state 参数防止 CSRF（OOB 模式下跳过，因为用户手动提交授权码）
    if server_oob != "true":
        if not returned_state or not random_key or returned_state != random_key:
            log.warning(f"state 验证失败: returned={returned_state}, expected={random_key}")
            return redirect(show_error("state 验证失败，授权链接可能已被篡改或在其他浏览器打开。请重新获取授权。"))

    if server_oob == "true":
        # OOB 模式：从 query 参数获取
        client_key = request.args.get('client_key', '')
        secret_key = request.args.get('secret_key', '')
        server_use = "false"
        redirect_uri = "oob"
    elif server_use == "true":
        client_key = BAIDUYUN_KEY
        secret_key = BAIDUYUN_EXT
        redirect_uri = get_callback_url_from_request()
    else:
        client_key = request.cookies.get('client_key', '')
        secret_key = request.cookies.get('secret_key', '')
        redirect_uri = get_callback_url_from_request()

    if not client_key or not secret_key:
        return redirect(show_error("Cookie 缺少（可能已过期），请重新获取授权"))

    # 请求 token
    params = {
        'client_id': client_key,
        'client_secret': secret_key,
        'code': code,
        'grant_type': 'authorization_code',
        'redirect_uri': redirect_uri,
    }
    token_url = BAIDU_TOKEN_URL + "?" + urllib.parse.urlencode(params)

    log.info(f"请求百度 token: grant_type=authorization_code")

    try:
        req = urllib.request.Request(token_url, method='GET')
        req.add_header('User-Agent', 'OpenList-BaiduOAuth/1.0')
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        log.error(f"Token 请求失败: {e}")
        return redirect(show_error(str(e), client_key if server_use != "true" else ""))

    if 'error' in result:
        log.warning(f"百度 token 错误: {result}")
        return redirect(show_error(
            result.get('error_description', result.get('error', '未知错误')),
            client_key if server_use != "true" else ""
        ))

    # 清除 cookie 并重定向
    resp_redirect = redirect("/#" + encode_callback_data({
        "access_token": result.get("access_token", ""),
        "refresh_token": result.get("refresh_token", ""),
        "server_use": server_use,
        "client_key": "" if server_use == "true" else client_key,
        "secret_key": "" if server_use == "true" else secret_key,
        "driver_txt": driver_txt,
    }))
    resp_redirect.delete_cookie('client_key')
    resp_redirect.delete_cookie('secret_key')
    resp_redirect.delete_cookie('driver_txt')
    resp_redirect.delete_cookie('server_use')
    resp_redirect.delete_cookie('random_key')

    log.info("百度授权成功，已获取 token")
    return resp_redirect


@app.route('/baiduyun/renewapi')
def baiduyun_renewapi():
    """
    刷新令牌 - 用 refresh_token 获取新的 access_token
    参数:
      - refresh_ui: refresh_token（必填）
      - client_key: AppKey（必填，除非 server_use=true）
      - secret_key: SecretKey（必填，除非 server_use=true）
      - server_use: true/false（可选，默认 false）
    """
    refresh_token = request.args.get('refresh_ui')
    server_use = request.args.get('server_use', 'false')
    client_key = request.args.get('client_key', '')
    secret_key = request.args.get('secret_key', '')

    if not refresh_token:
        return jsonify({"text": "缺少刷新令牌"}), 500

    if server_use == "true":
        actual_client_id = BAIDUYUN_KEY
        actual_client_secret = BAIDUYUN_EXT
        if not actual_client_id:
            return jsonify({"text": "服务器未配置预设参数"}), 500
    else:
        if not client_key:
            return jsonify({"text": "缺少 AppKey 参数"}), 500
        actual_client_id = client_key
        actual_client_secret = secret_key

    params = {
        'client_id': actual_client_id,
        'client_secret': actual_client_secret,
        'grant_type': 'refresh_token',
        'refresh_token': refresh_token,
    }
    token_url = BAIDU_TOKEN_URL + "?" + urllib.parse.urlencode(params)

    log.info(f"刷新百度 token: server_use={server_use}")

    try:
        req = urllib.request.Request(token_url, method='GET')
        req.add_header('User-Agent', 'OpenList-BaiduOAuth/1.0')
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode('utf-8'))
    except Exception as e:
        log.error(f"刷新 token 失败: {e}")
        return jsonify({"text": str(e)}), 500

    if 'error' in result:
        return jsonify({"text": result.get('error_description', result.get('error', '未知错误'))}), 500

    return jsonify({
        "refresh_token": result.get("refresh_token", refresh_token),
        "access_token": result.get("access_token", ""),
    })


# ============================================================
# API: 动态获取回调地址（前端用）
# ============================================================

@app.route('/api/callback-url')
def api_callback_url():
    """返回当前域名的回调地址，供前端显示"""
    return jsonify({"callback_url": get_callback_url_from_request()})


# ============================================================
# 首页
# ============================================================

@app.route('/app')
def app_redirect():
    return redirect('/')


@app.route('/')
def index():
    return send_from_directory('static', 'index.html')


# ============================================================
# 启动
# ============================================================

if __name__ == '__main__':
    if BAIDUYUN_KEY and BAIDUYUN_EXT:
        log.info(f"服务器预设参数已配置，server_use=true 模式可用")
    else:
        log.info(f"服务器预设参数未配置，用户需在前端填写自己的 AppKey/SecretKey")
    log.info(f"启动服务: http://0.0.0.0:{SERVER_PORT}")
    log.info(f"回调地址将自动从请求的 Host 头推断")
    app.run(host='0.0.0.0', port=SERVER_PORT, debug=True)


# gunicorn 启动入口: gunicorn -w 4 -b 0.0.0.0:3000 app:app
