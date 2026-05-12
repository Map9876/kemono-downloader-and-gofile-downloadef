#!/usr/bin/env python3
"""
百度网盘 BDUSS Cookie 方式下载器 - 使用网页端API免费转存+下载
基于 BaiduPCS-Go (https://github.com/qjfoidnh/BaiduPCS-Go) 逆向实现

支持:
  - 扫码登录获取 BDUSS + STOKEN
  - 分享链接转存 (免费, 网页端 /share/transfer 接口)
  - locatedownload 下载 (伪装安卓客户端, 获取CDN直链)
  - PCS 下载 (备选)

BDUSS/STOKEN 读取优先级 (高→低):
  1. 命令行参数
  2. 环境变量 BAIDU_BDUSS / BAIDU_STOKEN
  3. 配置文件 ~/.baidu_cookies.json

用法:
  # 扫码登录 (自动保存到配置文件)
  python3 baidu_bduss_download.py login

  # 使用已保存的凭据，无需再传 BDUSS/STOKEN
  python3 baidu_bduss_download.py ls [目录路径]
  python3 baidu_bduss_download.py dl <文件路径> [保存目录]
  python3 baidu_bduss_download.py transfer <分享链接> [提取码]
  python3 baidu_bduss_download.py share <分享链接> [提取码] [保存目录]

  # 也可以显式传入 BDUSS/STOKEN
  python3 baidu_bduss_download.py --bduss <bduss> --stoken <stoken> ls /
  python3 baidu_bduss_download.py --bduss <bduss> --stoken <stoken> share "https://pan.baidu.com/s/1xxx" abcd

  # 环境变量方式
  export BAIDU_BDUSS="xxx"
  export BAIDU_STOKEN="xxx"
  python3 baidu_bduss_download.py ls /

示例:
  python3 baidu_bduss_download.py login
  python3 baidu_bduss_download.py ls /
  python3 baidu_bduss_download.py transfer "https://pan.baidu.com/s/1xxx" abcd
  python3 baidu_bduss_download.py share "https://pan.baidu.com/s/1xxx?pwd=abcd" abcd ./downloads
"""

import re
import sys
import os
import time
import json
import hashlib
import urllib.parse
import urllib.request
import http.cookiejar
import ssl

SAVE_DIR = "./baidu_downloads"
PAN_APP_ID = "250528"
DOT_BAIDU_COM = ".baidu.com"
PAN_BAIDU_COM = "pan.baidu.com"
PCS_BAIDU_COM = "pcs.baidu.com"
SALT = "ebrcUYiuxaZv2XGu7KIYKxUrqfnOfpDF"  # locatedownload 签名 salt
COOKIE_FILE = os.path.join(os.path.expanduser("~"), ".baidu_cookies.json")


def load_cookies():
    """从配置文件读取 BDUSS/STOKEN"""
    if not os.path.exists(COOKIE_FILE):
        return {}
    try:
        with open(COOKIE_FILE, 'r') as f:
            return json.load(f)
    except Exception:
        return {}


def save_cookies(bduss, stoken, uid=0, uk=0):
    """保存 BDUSS/STOKEN 到配置文件"""
    data = {"bduss": bduss, "stoken": stoken, "uid": uid, "uk": uk, "saved_at": time.time()}
    try:
        with open(COOKIE_FILE, 'w') as f:
            json.dump(data, f)
        os.chmod(COOKIE_FILE, 0o600)  # 仅所有者可读写
    except Exception as e:
        print(f"警告: 保存配置文件失败: {e}")


def resolve_credentials(bduss_arg=None, stoken_arg=None):
    """按优先级获取 BDUSS/STOKEN: 命令行参数 > 环境变量 > 配置文件"""
    bduss = bduss_arg or os.environ.get("BAIDU_BDUSS", "")
    stoken = stoken_arg or os.environ.get("BAIDU_STOKEN", "")

    if not bduss:
        saved = load_cookies()
        bduss = saved.get("bduss", "")
        stoken = stoken or saved.get("stoken", "")

    if not bduss:
        print("错误: 未找到 BDUSS，请先登录或设置凭据:")
        print("  方式1: python3 baidu_bduss_download.py login")
        print("  方式2: export BAIDU_BDUSS=xxx  BAIDU_STOKEN=xxx")
        print("  方式3: python3 baidu_bduss_download.py --bduss xxx --stoken xxx ...")
        sys.exit(1)

    return bduss, stoken

# 忽略 SSL 验证错误
ssl_ctx = ssl.create_default_context()
ssl_ctx.check_hostname = False
ssl_ctx.verify_mode = ssl.CERT_NONE


def fmt_size(b):
    if not b:
        return "0B"
    for u in ['B', 'KB', 'MB', 'GB']:
        if abs(b) < 1024:
            return f"{b:.1f}{u}"
        b /= 1024
    return f"{b:.1f}TB"


class BaiduCookieClient:
    """基于 BDUSS Cookie 的百度网盘客户端"""

    def __init__(self, bduss, stoken=""):
        self.bduss = bduss
        self.stoken = stoken
        self.uid = 0
        self.uk = 0

        # 创建 CookieJar
        self.cookie_jar = http.cookiejar.CookieJar()
        # 添加 BDUSS Cookie
        self.cookie_jar.set_cookie(
            http.cookiejar.Cookie(
                version=0, name='BDUSS', value=bduss,
                port=None, port_specified=False,
                domain=DOT_BAIDU_COM, domain_specified=True, domain_initial_dot=True,
                path='/', path_specified=True,
                secure=False, expires=None, discard=True,
                comment=None, comment_url=None, rest={}, rfc2109=False
            )
        )
        # 添加 STOKEN Cookie
        if stoken:
            self.cookie_jar.set_cookie(
                http.cookiejar.Cookie(
                    version=0, name='STOKEN', value=stoken,
                    port=None, port_specified=False,
                    domain=DOT_BAIDU_COM, domain_specified=True, domain_initial_dot=True,
                    path='/', path_specified=True,
                    secure=False, expires=None, discard=True,
                    comment=None, comment_url=None, rest={}, rfc2109=False
                )
            )

        # 创建 OpenerDirector
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie_jar),
            urllib.request.HTTPSHandler(context=ssl_ctx)
        )

    def _request(self, url, method='GET', data=None, headers=None, timeout=30):
        """发送 HTTP 请求，自动带 Cookie"""
        if headers is None:
            headers = {}
        headers.setdefault('User-Agent',
                           'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/76.0.3809.100 Safari/537.36')
        headers.setdefault('Referer', 'https://pan.baidu.com/disk/home')

        if data and isinstance(data, dict):
            body = urllib.parse.urlencode(data).encode('utf-8')
            headers.setdefault('Content-Type', 'application/x-www-form-urlencoded')
        elif data and isinstance(data, bytes):
            body = data
        else:
            body = None

        req = urllib.request.Request(url, data=body, method=method)
        for k, v in headers.items():
            req.add_header(k, v)

        try:
            with self.opener.open(req, timeout=timeout) as resp:
                return resp.read().decode('utf-8', errors='replace')
        except urllib.error.HTTPError as e:
            return e.read().decode('utf-8', errors='replace')
        except Exception as e:
            return json.dumps({"error": str(e)})

    def _get_cookie_value(self, name):
        for cookie in self.cookie_jar:
            if cookie.name == name:
                return cookie.value
        return ""

    def update_cookies(self, reverse=True):
        """去除重名 Cookies，同名只保留最新的 (UpdatePCSCookies)"""
        cookies_map = {}
        for cookie in self.cookie_jar:
            cookies_map[cookie.name] = cookie.value

        # 清空后重新设置
        new_jar = http.cookiejar.CookieJar()
        for name, value in cookies_map.items():
            new_jar.set_cookie(
                http.cookiejar.Cookie(
                    version=0, name=name, value=value,
                    port=None, port_specified=False,
                    domain=DOT_BAIDU_COM, domain_specified=True, domain_initial_dot=True,
                    path='/', path_specified=True,
                    secure=False, expires=None, discard=True,
                    comment=None, comment_url=None, rest={}, rfc2109=False
                )
            )
        self.cookie_jar = new_jar
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cookie_jar),
            urllib.request.HTTPSHandler(context=ssl_ctx)
        )

    # ========== 用户信息 ==========

    def get_user_info(self):
        """获取用户信息"""
        url = f"https://pan.baidu.com/api/user/getinfo?need_selfinfo=1"
        text = self._request(url)
        try:
            data = json.loads(text)
            if 'records' in data and data['records']:
                self.uk = data['records'][0].get('uk', 0)
                print(f"用户 UK: {self.uk}")
            return data
        except:
            print(f"获取用户信息失败: {text[:200]}")
            return None

    def get_uid_from_bduss(self):
        """通过 tieba API 获取 UID (用于 locatedownload 签名)"""
        url = "https://tieba.baidu.com/dc/common/tbs"
        text = self._request(url)
        try:
            data = json.loads(text)
            # 尝试从贴吧 API 获取
        except:
            pass

        # 备选：用 passport API
        url2 = "https://passport.baidu.com/v2/api/getlogin"
        text2 = self._request(url2)
        uid_match = re.search(r'"uid"\s*:\s*"?(\d+)"?', text2)
        if uid_match:
            self.uid = int(uid_match.group(1))
            return self.uid

        # 再试另一种方式
        url3 = "https://pan.baidu.com/disk/main"
        text3 = self._request(url3)
        uid_match2 = re.search(r'"uk"\s*:\s*(\d+)', text3)
        if uid_match2:
            self.uk = int(uid_match2.group(1))

        uid_match3 = re.search(r'"uid"\s*:\s*(\d+)', text3)
        if uid_match3:
            self.uid = int(uid_match3.group(1))

        return self.uid

    # ========== 转存相关 (6步流程) ==========

    def access_share_page(self, feature_str, first=True):
        """Step 1/4: 访问分享页面，提取 bdstoken/uk/shareid"""
        headers = {
            'Referer': 'https://pan.baidu.com/disk/home' if first else f'https://pan.baidu.com/share/init?surl={feature_str[1:]}',
        }
        url = f"https://pan.baidu.com/s/{feature_str}"
        text = self._request(url, headers=headers)

        if 'platform-non-found' in text:
            return {"ErrMsg": "分享链接已失效"}
        if 'error-404' in text:
            return {"ErrMsg": "页面不存在"}

        # 提取 {....loginstate...} 数据块
        m = re.search(r'(\{.+?loginstate.+?\})\);', text, re.DOTALL)
        if not m:
            return {"ErrMsg": "请确认登录参数中已经包含了网盘STOKEN"}

        try:
            info = json.loads(m.group(1))
        except json.JSONDecodeError:
            return {"ErrMsg": "解析分享页面数据失败"}

        return {
            "ErrMsg": "0",
            "bdstoken": info.get('bdstoken', ''),
            "uk": str(info.get('uk', '')),
            "share_uk": str(info.get('share_uk', '')),
            "shareid": str(info.get('shareid', '')),
        }

    def post_share_verify(self, feature_str, shareid, share_uk, bdstoken, pwd):
        """Step 2: 验证提取码"""
        verify_url = f"https://pan.baidu.com/share/verify?shareid={shareid}&uk={share_uk}&time={int(time.time() * 1000)}&clienttype=1"
        data = {
            'pwd': pwd,
            'vcode': 'null',
            'vcode_str': 'null',
            'bdstoken': bdstoken,
        }
        headers = {
            'Referer': f'https://pan.baidu.com/s/{feature_str}',
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        }
        text = self._request(verify_url, method='POST', data=data, headers=headers)
        try:
            result = json.loads(text)
            errno = result.get('errno', -1)
            if errno == 0:
                return {"ErrMsg": "0", "randsk": result.get('randsk', '')}
            elif errno == -9:
                return {"ErrMsg": "提取码错误"}
            else:
                return {"ErrMsg": f"验证失败, errno={errno}"}
        except:
            return {"ErrMsg": f"验证请求失败: {text[:200]}"}

    def extract_share_info(self, feature_str, shareid, share_uk, bdstoken):
        """Step 5: 获取分享文件列表和 fs_id"""
        list_url = (f"https://pan.baidu.com/share/list?"
                    f"app_id={PAN_APP_ID}&channel=chunlei&clienttype=0&web=5"
                    f"&bdstoken={bdstoken}&root=1"
                    f"&shorturl={feature_str[1:]}")
        headers = {
            'Referer': f'https://pan.baidu.com/s/{feature_str}',
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        }
        text = self._request(list_url, headers=headers)
        try:
            result = json.loads(text)
            errno = result.get('errno', -1)
            if errno != 0:
                if errno == 8001:
                    return {"ErrMsg": "已触发验证, 请稍后再试"}
                return {"ErrMsg": f"获取文件列表失败, errno={errno}"}

            file_list = result.get('list', [])
            fs_ids = [str(f['fs_id']) for f in file_list]
            fs_id_str = '[' + ','.join(fs_ids) + ']'

            # 构建转存 URL
            transfer_url = (f"https://pan.baidu.com/share/transfer?"
                            f"app_id={PAN_APP_ID}&channel=chunlei&clienttype=0&web=1"
                            f"&shareid={shareid}&from={share_uk}&bdstoken={bdstoken}")

            return {
                "ErrMsg": "success",
                "shareid": shareid,
                "from": share_uk,
                "bdstoken": bdstoken,
                "fs_id": fs_id_str,
                "shareUrl": transfer_url,
                "item_num": str(len(file_list)),
                "file_list": file_list,
            }
        except:
            return {"ErrMsg": f"解析文件列表失败: {text[:200]}"}

    def do_transfer(self, share_url, fs_id, dest_path, referer):
        """Step 6: 执行转存 POST /share/transfer"""
        data = {
            'fsidlist': fs_id,
            'path': dest_path,
        }
        headers = {
            'Referer': referer,
            'Content-Type': 'application/x-www-form-urlencoded',
        }
        text = self._request(share_url, method='POST', data=data, headers=headers)
        try:
            result = json.loads(text)
            errno = result.get('errno', -1)
            if errno == 0:
                info = result.get('info', [])
                filenames = [os.path.basename(item.get('path', '')) for item in info]
                return {
                    "ErrNo": "0",
                    "filenames": ','.join(filenames),
                    "filename": filenames[0] if filenames else 'unknown',
                }
            elif errno == 12:
                info = result.get('info', [{}])
                item_errno = info[0].get('errno', 0) if info else 0
                if item_errno == -30:
                    fname = os.path.basename(info[0].get('path', '')) if info else ''
                    return {"ErrNo": "9", "ErrMsg": f"当前目录下已有同名文件: {fname}"}
                return {"ErrNo": "3", "ErrMsg": f"转存失败, item_errno={item_errno}"}
            elif errno == 4:
                return {"ErrNo": "4", "ErrMsg": "文件重复（已在网盘中存在）"}
            else:
                return {"ErrNo": "3", "ErrMsg": f"转存失败, errno={errno}"}
        except:
            return {"ErrNo": "-1", "ErrMsg": f"转存请求失败: {text[:200]}"}

    def transfer_share(self, share_url, pwd="", dest_path="/来自：分享下载"):
        """完整转存流程 (6步)"""
        # 解析分享链接
        m = re.search(r'/s/([a-zA-Z0-9_-]+)', share_url)
        if not m:
            print(f"无法解析分享链接: {share_url}")
            return None
        feature_str = m.group(1)

        if not pwd:
            m2 = re.search(r'[?&]pwd=([a-zA-Z0-9]+)', share_url)
            pwd = m2.group(1) if m2 else ""

        print(f"分享链接: surl={feature_str}  pwd={pwd or '(无)'}")

        # Step 1: 访问分享页面
        print("[1/6] 访问分享页面...")
        tokens = self.access_share_page(feature_str, first=True)
        if tokens["ErrMsg"] != "0":
            print(f"  失败: {tokens['ErrMsg']}")
            return None
        print(f"  bdstoken={tokens['bdstoken'][:20]}... shareid={tokens['shareid']} uk={tokens['share_uk']}")

        # Step 2: 验证提取码
        print("[2/6] 验证提取码...")
        verify_result = self.post_share_verify(
            feature_str, tokens['shareid'], tokens['share_uk'],
            tokens['bdstoken'], pwd
        )
        if verify_result["ErrMsg"] != "0":
            print(f"  失败: {verify_result['ErrMsg']}")
            return None
        print(f"  验证成功, randsk={verify_result.get('randsk', '')[:20]}...")

        # Step 3: 更新 Cookies
        print("[3/6] 更新 Cookies...")
        self.update_cookies(reverse=True)

        # Step 4: 再次访问分享页面
        print("[4/6] 再次访问分享页面...")
        tokens = self.access_share_page(feature_str, first=False)
        if tokens["ErrMsg"] != "0":
            print(f"  失败: {tokens['ErrMsg']}")
            return None
        print(f"  更新后 bdstoken={tokens['bdstoken'][:20]}... shareid={tokens['shareid']}")

        # Step 5: 获取文件列表
        print("[5/6] 获取分享文件列表...")
        share_info = self.extract_share_info(
            feature_str, tokens['shareid'], tokens['share_uk'], tokens['bdstoken']
        )
        if share_info["ErrMsg"] != "success":
            print(f"  失败: {share_info['ErrMsg']}")
            return None

        file_list = share_info.get('file_list', [])
        files = [f for f in file_list if f.get('is_dir') != 1]
        dirs = [f for f in file_list if f.get('is_dir') == 1]
        total_sz = sum(f.get('size', 0) for f in files)
        print(f"  文件: {len(files)}  目录: {len(dirs)}  总大小: {fmt_size(total_sz)}")
        for f in file_list:
            t = "D" if f.get('is_dir') == 1 else "F"
            sz = fmt_size(f.get('size', 0))
            name = f.get('server_filename', f.get('path', '?'))
            print(f"    [{t}] {name:<50} {sz:>10}")

        # Step 6: 转存
        print(f"[6/6] 转存到 {dest_path}...")
        self.update_cookies(reverse=True)
        referer = f"https://pan.baidu.com/s/{feature_str}"
        result = self.do_transfer(share_info['shareUrl'], share_info['fs_id'], dest_path, referer)

        if result["ErrNo"] == "0":
            print(f"  转存成功! 文件: {result.get('filenames', '')}")
            return share_info
        elif result["ErrNo"] == "4":
            print(f"  文件已存在（重复），无需重新转存")
            return share_info
        else:
            print(f"  转存失败: {result.get('ErrMsg', '未知错误')}")
            return None

    # ========== 下载相关 ==========

    def _dev_uid(self):
        """计算 devuid (MD5(BDUSS).upper() + '|0')"""
        md5_hex = hashlib.md5(self.bduss.encode()).hexdigest().upper()
        return md5_hex + "|0"

    def _locate_download_sign(self):
        """计算 locatedownload 签名"""
        t = int(time.time())
        duid = self._dev_uid()

        # rand = SHA1( SHA1(bduss)hex + uid_str + salt + time_str + devuid )
        bduss_sha1 = hashlib.sha1(self.bduss.encode()).hexdigest()
        uid_str = str(self.uid)
        rand_input = bduss_sha1 + uid_str + SALT + str(t) + duid
        rand = hashlib.sha1(rand_input.encode()).hexdigest()

        return {
            "time": str(t),
            "rand": rand,
            "devuid": duid,
            "cuid": duid,
        }

    def locate_download(self, pcs_path):
        """获取 CDN 下载直链 (locatedownload, 伪装安卓客户端)"""
        if not self.uid:
            self.get_uid_from_bduss()

        sign = self._locate_download_sign()

        url = (f"https://pcs.baidu.com/rest/2.0/pcs/file?"
               f"method=locatedownload"
               f"&app_id={PAN_APP_ID}"
               f"&path={urllib.parse.quote(pcs_path)}"
               f"&ver=4.0"
               f"&clienttype=17"  # 安卓客户端
               f"&channel=0"
               f"&ant=1&check_blue=1&es=1&esl=1"
               f"&apn_id=1_0&freeisp=0&queryfree=0&use=0"
               f"&time={sign['time']}&rand={sign['rand']}"
               f"&devuid={urllib.parse.quote(sign['devuid'])}"
               f"&cuid={urllib.parse.quote(sign['cuid'])}")

        headers = {
            'User-Agent': 'netdisk;P2SP;3.0.0.8;netdisk;11.12.3;ANG-AN00;android-android;10.0;JSbridge4.4.0;jointBridge;1.1.0;',
        }

        text = self._request(url, method='POST', headers=headers, timeout=30)
        try:
            result = json.loads(text)
            urls = result.get('urls', [])
            if urls:
                # 返回第一个非加密链接
                for u in urls:
                    if u.get('encrypt') == 0:
                        download_url = u['url'].replace('http://', 'https://')
                        return download_url
                # 如果全部加密，返回第一个
                return urls[0]['url'].replace('http://', 'https://')
            else:
                print(f"  locatedownload 未返回下载链接: {text[:200]}")
                return None
        except:
            print(f"  locatedownload 解析失败: {text[:200]}")
            return None

    def pcs_download_url(self, pcs_path):
        """获取 PCS 下载 URL (备选)"""
        return (f"https://d.pcs.baidu.com/rest/2.0/pcs/file?"
                f"method=download"
                f"&app_id={PAN_APP_ID}"
                f"&path={urllib.parse.quote(pcs_path)}")

    def list_files(self, dir_path="/"):
        """列出网盘文件"""
        url = (f"https://pcs.baidu.com/rest/2.0/pcs/file?"
               f"method=list"
               f"&app_id={PAN_APP_ID}"
               f"&path={urllib.parse.quote(dir_path)}"
               f"&by=time&order=desc")
        text = self._request(url)
        try:
            result = json.loads(text)
            items = result.get('list', [])
            if not items:
                errno = result.get('errno', -1)
                if errno != 0:
                    print(f"获取文件列表失败: errno={errno}, {text[:200]}")
                    return []
                print(f"目录为空: {dir_path}")
                return []

            files = [f for f in items if f.get('isdir') != 1]
            dirs = [f for f in items if f.get('isdir') == 1]
            total_sz = sum(f.get('size', 0) for f in files)
            print(f"目录: {dir_path}  文件:{len(files)} 目录:{len(dirs)} 总大小:{fmt_size(total_sz)}")
            for f in items:
                t = "D" if f.get('isdir') == 1 else "F"
                sz = fmt_size(f.get('size', 0))
                name = f.get('server_filename', f.get('path', '?'))
                print(f"  [{t}] {name:<50} {sz:>10}")
            return items
        except:
            print(f"解析文件列表失败: {text[:200]}")
            return []

    def download_file(self, remote_path, save_dir=SAVE_DIR, display_name=None):
        """下载文件：优先 locatedownload，失败则用 PCS 下载"""
        name = display_name or os.path.basename(remote_path)
        os.makedirs(save_dir, exist_ok=True)
        out = os.path.join(save_dir, name)

        # 优先使用 locatedownload
        print(f"下载: {name}")
        print(f"  尝试 locatedownload (CDN直链)...")
        cdn_url = self.locate_download(remote_path)

        if cdn_url:
            print(f"  获取到CDN直链: {cdn_url[:80]}...")
            return self._do_download(cdn_url, out, remote_path)
        else:
            print(f"  locatedownload 失败，尝试 PCS 下载...")
            pcs_url = self.pcs_download_url(remote_path)
            return self._do_download(pcs_url, out, remote_path)

    def _do_download(self, download_url, out_path, remote_path, fsize=0):
        """执行下载（带进度条和断点续传）"""
        # 先尝试获取文件大小
        if not fsize:
            try:
                meta_url = (f"https://pcs.baidu.com/rest/2.0/pcs/file?"
                            f"method=meta"
                            f"&app_id={PAN_APP_ID}"
                            f"&path={urllib.parse.quote(remote_path)}")
                meta_text = self._request(meta_url)
                meta = json.loads(meta_text)
                if meta.get('list') and meta['list'][0].get('size'):
                    fsize = meta['list'][0]['size']
            except:
                pass

        # 断点续传
        resume_pos = 0
        mode = 'wb'
        if os.path.exists(out_path) and 0 < os.path.getsize(out_path) < (fsize or float('inf')):
            resume_pos = os.path.getsize(out_path)
            mode = 'ab'

        headers = {}
        if resume_pos > 0:
            headers['Range'] = f"bytes={resume_pos}-"

        req = urllib.request.Request(download_url, headers=headers)
        req.add_header('User-Agent',
                       'netdisk;P2SP;3.0.0.8;netdisk;11.12.3;ANG-AN00;android-android;10.0;JSbridge4.4.0;jointBridge;1.1.0;')
        req.add_header('Referer', 'https://pan.baidu.com/')

        if resume_pos > 0:
            print(f"  续传: 已有 {fmt_size(resume_pos)}")

        try:
            with self.opener.open(req, timeout=120) as resp:
                cl = int(resp.headers.get('Content-Length', str(fsize or 0)))
                if resp.status == 206:
                    total = int(resp.headers.get('Content-Range', '').split('/')[-1]) or cl
                else:
                    total = cl if cl > 0 else fsize

                if resume_pos > 0 and resp.status == 200:
                    resume_pos = 0
                    mode = 'wb'

                dl = resume_pos
                t0 = time.time()
                last_t = t0
                last_dl = dl

                with open(out_path, mode) as f:
                    while True:
                        ck = resp.read(64 * 1024)
                        if not ck:
                            break
                        f.write(ck)
                        dl += len(ck)

                        now = time.time()
                        dt = now - last_t
                        if dt >= 0.5:
                            inst = (dl - last_dl) / (dt + 0.001)
                            last_t = now
                            last_dl = dl
                        else:
                            inst = dl / (now - t0 + 0.001)

                        avg = dl / (now - t0 + 0.001)
                        pct = dl / max(total, 1) * 100
                        bl = int(30 * dl / max(total, 1))
                        bar = '=' * bl + '-' * (30 - bl)
                        sys.stdout.write(
                            f"\r  [{bar}] {pct:5.1f}% "
                            f"{fmt_size(dl)}/{fmt_size(total)} "
                            f"{fmt_size(inst)}/s (avg {fmt_size(avg)}/s)"
                        )
                        sys.stdout.flush()

                elapsed = time.time() - t0
                avg = dl / max(elapsed, 0.001)
                print(f"\n  完成! {elapsed:.1f}s, 平均 {fmt_size(avg)}/s")
                return True

        except KeyboardInterrupt:
            print(f"\n  中断 (已保存 {fmt_size(dl)})")
            return False
        except Exception as e:
            print(f"\n  下载失败: {e}")
            return False


# ========== 扫码登录 ==========

def qr_login():
    """扫码登录获取 BDUSS + STOKEN"""
    print("=== 百度网盘扫码登录 ===")
    print("正在获取二维码...")

    # Step 1: 获取二维码
    url = "https://passport.baidu.com/v2/api/getqrcode?lp=pc"
    req = urllib.request.Request(url)
    req.add_header('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0')
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
        data = json.loads(resp.read().decode('utf-8'))

    sign = data.get('sign', '')
    imgurl = data.get('imgurl', '')
    if not sign:
        print("获取二维码失败")
        return None

    print(f"\n请用百度APP扫描以下二维码链接:")
    print(f"  {imgurl}")
    print(f"\n或在终端中打开: https://api.qrserver.com/v1/create-qr-code/?size=300x300&data={urllib.parse.quote(imgurl)}")
    print(f"\n等待扫码...")

    # Step 2: 轮询扫码状态
    last_status = ""
    while True:
        poll_url = f"https://passport.baidu.com/channel/unicast?channel_id={sign}&callback=a"
        req = urllib.request.Request(poll_url)
        req.add_header('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0')
        try:
            with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
                text = resp.read().decode('utf-8')
        except:
            time.sleep(2)
            continue

        errno_match = re.search(r'"errno":([\-0-9]+)(?:,|})', text)
        if not errno_match:
            time.sleep(2)
            continue

        errno = int(errno_match.group(1))
        if errno == 1:
            if last_status != "waiting":
                print("  等待扫码...")
                last_status = "waiting"
            time.sleep(2)
        elif errno == 0:
            try:
                channel_v_match = re.search(r'"channel_v":"(.*)"}\)', text)
                if channel_v_match:
                    channel_v_str = channel_v_match.group(1).replace('\\\\', '')
                    channel_v = json.loads(channel_v_str)
                    if channel_v.get('status'):
                        if last_status != "scanned":
                            print("  已扫码，等待确认...")
                            last_status = "scanned"
                        time.sleep(2)
                    else:
                        # 已确认
                        bduss_temp = channel_v.get('v', '')
                        break
                else:
                    time.sleep(2)
            except:
                time.sleep(2)
        else:
            print(f"二维码已过期或无效 (errno={errno})")
            return None

    # Step 3: 用临时 bduss 获取完整信息
    print("已确认，正在获取登录信息...")
    login_url = f"https://passport.baidu.com/v3/login/main/qrbdusslogin?bduss={bduss_temp}"
    req = urllib.request.Request(login_url)
    req.add_header('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0')
    with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
        text = resp.read().decode('utf-8')
        text = text.replace("'", '"').replace('\\&', '&')

    try:
        login_data = json.loads(text)
    except:
        print(f"解析登录数据失败: {text[:200]}")
        return None

    if login_data.get('code') != '110000':
        print(f"登录失败: {login_data}")
        return None

    session = login_data.get('data', {}).get('session', {})
    user = login_data.get('data', {}).get('user', {})

    bduss = session.get('bduss', '')
    stoken = session.get('stoken', '')

    print(f"\n登录成功!")
    print(f"  用户: {user.get('displayName', '?')} ({user.get('username', '?')})")
    print(f"  UID: {user.get('userId', '?')}")
    print(f"  BDUSS: {bduss[:20]}...{bduss[-10:]}")
    print(f"  STOKEN: {stoken[:20]}...{stoken[-10:]}")

    # 自动保存到配置文件
    save_cookies(bduss, stoken, uid=int(user.get('userId', 0)))
    print(f"  已保存到 {COOKIE_FILE}")

    print(f"\n使用方法 (无需再传 BDUSS/STOKEN):")
    print(f'  python3 baidu_bduss_download.py ls /')
    print(f'  python3 baidu_bduss_download.py share "https://pan.baidu.com/s/xxx" abcd')

    return {"bduss": bduss, "stoken": stoken, "userId": user.get('userId', 0)}


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    # 解析参数：支持 --bduss/--stoken 选项 + 命令
    bduss_arg = ""
    stoken_arg = ""
    args = sys.argv[1:]
    parsed = []

    i = 0
    while i < len(args):
        if args[i] == '--bduss' and i + 1 < len(args):
            bduss_arg = args[i + 1]
            i += 2
        elif args[i] == '--stoken' and i + 1 < len(args):
            stoken_arg = args[i + 1]
            i += 2
        else:
            parsed.append(args[i])
            i += 1

    if not parsed:
        print(__doc__)
        sys.exit(1)

    cmd = parsed[0].strip()

    # 扫码登录
    if cmd == 'login':
        qr_login()
        return

    # 获取凭据
    bduss, stoken = resolve_credentials(bduss_arg or None, stoken_arg or None)

    # 命令
    command = cmd.lower()

    # 为简写用法偏移参数索引：parsed[0]=command, parsed[1:]=命令参数
    client = BaiduCookieClient(bduss, stoken)

    # 先获取用户信息
    print("验证登录...")
    client.get_uid_from_bduss()
    if client.uid:
        print(f"  UID: {client.uid}")
    if client.uk:
        print(f"  UK: {client.uk}")

    if command == 'ls':
        dir_path = parsed[1] if len(parsed) > 1 else '/'
        client.list_files(dir_path)

    elif command == 'dl':
        if len(parsed) < 2:
            print("请指定文件路径: dl <文件路径> [保存目录]")
            sys.exit(1)
        remote_path = parsed[1]
        save = parsed[2] if len(parsed) > 2 else SAVE_DIR
        client.download_file(remote_path, save)

    elif command == 'transfer':
        if len(parsed) < 2:
            print("请指定分享链接: transfer <链接> [提取码] [目标路径]")
            sys.exit(1)
        share_url = parsed[1]
        pwd = parsed[2] if len(parsed) > 2 else ""
        dest = parsed[3] if len(parsed) > 3 else "/来自：分享下载"
        client.transfer_share(share_url, pwd, dest)

    elif command == 'share':
        """转存+下载一步到位"""
        if len(parsed) < 2:
            print("请指定分享链接: share <链接> [提取码] [保存目录]")
            sys.exit(1)
        share_url = parsed[1]
        pwd = parsed[2] if len(parsed) > 2 else ""
        save = parsed[3] if len(parsed) > 3 else SAVE_DIR
        dest = "/来自：分享下载"

        # 转存
        share_info = client.transfer_share(share_url, pwd, dest)
        if not share_info:
            print("转存失败，无法下载")
            sys.exit(1)

        # 下载
        file_list = share_info.get('file_list', [])
        files = [f for f in file_list if f.get('is_dir') != 1]

        if not files:
            print("无文件可下载")
            sys.exit(1)

        print(f"\n开始下载 {len(files)} 个文件...")
        ok = fail = 0
        for i, f in enumerate(files):
            name = f.get('server_filename', f.get('path', 'unknown'))
            remote_path = f"{dest}/{name}"
            print(f"\n--- ({i + 1}/{len(files)}) {name} ---")
            if client.download_file(remote_path, save, name):
                ok += 1
            else:
                fail += 1

        print(f"\n下载完成: {ok} 成功 / {fail} 失败")

    else:
        print(f"未知命令: {command}")
        print("可用命令: login | ls | dl | transfer | share")
        sys.exit(1)


if __name__ == "__main__":
    main()
