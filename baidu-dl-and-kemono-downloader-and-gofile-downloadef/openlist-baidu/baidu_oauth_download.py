#!/usr/bin/env python3
"""
百度网盘文件下载器 - 使用开放平台 OAuth access_token
支持: 自有网盘文件下载 / 分享链接下载

用法:
  # 列出网盘文件
  python3 baidu_oauth_download.py <access_token> ls [目录路径]

  # 下载网盘文件
  python3 baidu_oauth_download.py <access_token> dl <文件路径> [保存目录]

  # 下载分享链接
  python3 baidu_oauth_download.py <access_token> share <分享链接> [保存目录]

示例:
  python3 baidu_oauth_download.py "121.xxx" ls /
  python3 baidu_oauth_download.py "121.xxx" dl "/文件.apk" ./downloads
  python3 baidu_oauth_download.py "121.xxx" share "https://pan.baidu.com/s/xxx?pwd=xxxx" ./downloads
"""

import re
import sys
import os
import time
import json
import urllib.parse
import urllib.request

SAVE_DIR = "./baidu_downloads"


def fmt_size(b):
    if not b: return "0B"
    for u in ['B','KB','MB','GB']:
        if abs(b) < 1024: return f"{b:.1f}{u}"
        b /= 1024
    return f"{b:.1f}TB"


def api_get(url, params=None):
    """GET 请求百度 API"""
    if params is None:
        params = {}
    qs = urllib.parse.urlencode(params)
    full = f"{url}?{qs}" if qs else url
    req = urllib.request.Request(full, method='GET')
    req.add_header('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0')
    req.add_header('Referer', 'https://pan.baidu.com/')
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode('utf-8'))


def api_post(url, data):
    """POST 请求百度 API"""
    body = urllib.parse.urlencode(data).encode('utf-8')
    req = urllib.request.Request(url, data=body, method='POST')
    req.add_header('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0')
    req.add_header('Content-Type', 'application/x-www-form-urlencoded')
    req.add_header('Referer', 'https://pan.baidu.com/')
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode('utf-8'))


def check_token(token):
    """验证 access_token 并返回用户信息"""
    try:
        d = api_get("https://pan.baidu.com/rest/2.0/xpan/nas", {
            'method': 'uinfo',
            'access_token': token,
        })
        if d.get('errno') == 0 or 'baidu_name' in d:
            print(f"用户: {d.get('baidu_name', '?')} ({d.get('uk', '?')})")
            return True
        else:
            print(f"access_token 无效: {d}")
            return False
    except Exception as e:
        print(f"验证失败: {e}")
        return False


def list_files(token, dir_path="/"):
    """列出网盘文件"""
    d = api_get("https://pan.baidu.com/rest/2.0/xpan/file", {
        'method': 'list',
        'access_token': token,
        'dir': dir_path,
        'num': 100,
        'order': 'time',
        'desc': 1,
    })
    
    if d.get('errno', -1) != 0:
        print(f"获取文件列表失败: {d}")
        return []
    
    items = d.get('list', [])
    files = [f for f in items if f.get('is_dir') != 1]
    dirs = [f for f in items if f.get('is_dir') == 1]
    total_sz = sum(f.get('size', 0) for f in files)
    
    print(f"目录: {dir_path}  文件:{len(files)} 目录:{len(dirs)} 总大小:{fmt_size(total_sz)}")
    for f in items:
        t = "D" if f.get('is_dir') == 1 else "F"
        sz = fmt_size(f.get('size', 0))
        name = f.get('server_filename', f.get('path', '?'))
        print(f"  [{t}] {name:<45} {sz:>10}")
    
    return items


def download_file(token, remote_path, save_dir=SAVE_DIR, display_name=None):
    """通过 PCS API 下载文件"""
    enc_path = urllib.parse.quote(remote_path)
    name = display_name or os.path.basename(remote_path)
    
    # 先获取文件信息（获取准确大小）
    try:
        info = api_get("https://pan.baidu.com/rest/2.0/xpan/file", {
            'method': 'filemanager',
            'access_token': token,
            'opera': 'download',
            'list': json.dumps([{"path": remote_path}]),
        })
        if info.get('errno') == 0 and info.get('list'):
            dlink = info['list'][0].get('dlink', '')
            if dlink:
                dlink = f"{dlink}&access_token={token}"
            else:
                dlink = None
            fsize = info['list'][0].get('size', 0)
        else:
            dlink = None
            fsize = 0
    except:
        dlink = None
        fsize = 0
    
    # 如果 filemanager 失败，用 PCS 直接下载
    if not dlink:
        dlink = f"https://d.pcs.baidu.com/rest/2.0/pcs/file?method=download&access_token={token}&path={enc_path}"
    
    os.makedirs(save_dir, exist_ok=True)
    out = os.path.join(save_dir, name)
    
    # 断点续传
    resume_pos = 0
    mode = 'wb'
    if os.path.exists(out) and 0 < os.path.getsize(out) < (fsize or float('inf')):
        resume_pos = os.path.getsize(out)
        mode = 'ab'
    
    headers = {}
    if resume_pos > 0:
        headers['Range'] = f"bytes={resume_pos}-"
    
    req = urllib.request.Request(dlink, headers=headers)
    req.add_header('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0')
    req.add_header('Referer', 'https://pan.baidu.com/')
    
    print(f"下载: {name}")
    if resume_pos > 0:
        print(f"  续传: 已有 {fmt_size(resume_pos)}")
    
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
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
            
            with open(out, mode) as f:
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


def share_download(token, share_url, pwd="", save_dir=SAVE_DIR):
    """下载分享链接文件"""
    # 解析分享链接
    m = re.search(r'/s/([a-zA-Z0-9_-]+)', share_url)
    surl = m.group(1) if m else None
    if not surl:
        print(f"无法解析分享链接: {share_url}")
        return False
    
    if not pwd:
        m2 = re.search(r'[?&]pwd=([a-zA-Z0-9]+)', share_url)
        pwd = m2.group(1) if m2 else ""
    
    print(f"分享链接: surl={surl}  pwd={pwd or '(无)'}")
    
    # 验证分享
    print("[1/3] 验证分享链接...")
    result = api_post("https://pan.baidu.com/rest/2.0/xpan/share/setpwdverify", {
        'access_token': token,
        'surl': surl,
        'pwd': pwd,
    })
    
    shareid = result.get('shareid', '')
    uk = result.get('uk', '')
    sekey = result.get('sekey', '')
    
    if not shareid or shareid == -1:
        errno = result.get('errno', -1)
        print(f"  分享验证失败: errno={errno}")
        print("  可能原因: 链接已过期 / 需要登录的分享 / 提取码错误")
        return False
    
    print(f"  shareid={shareid}  uk={uk}")
    
    # 获取文件列表
    print("[2/3] 获取文件列表...")
    params = {
        'access_token': token,
        'shareid': shareid,
        'uk': uk,
        'dir': '/',
        'page': 1,
        'num': 100,
        'order': 'time',
        'desc': 1,
    }
    if sekey:
        params['sekey'] = sekey
    
    result = api_get("https://pan.baidu.com/rest/2.0/xpan/share/wxlist", params)
    
    file_list = result.get('list', [])
    if not file_list:
        # 旧接口
        result = api_get("https://pan.baidu.com/rest/2.0/xpan/share/list", params)
        file_list = result.get('list', [])
    
    if not file_list:
        errno = result.get('errno', -1)
        print(f"  未找到文件 (errno={errno})")
        return False
    
    files = [f for f in file_list if f.get('is_dir') != 1]
    total_sz = sum(f.get('size', 0) for f in files)
    print(f"  文件: {len(files)}  总大小: {fmt_size(total_sz)}")
    for f in file_list:
        t = "D" if f.get('is_dir') == 1 else "F"
        sz = fmt_size(f.get('size', 0))
        name = f.get('server_filename', f.get('path', '?'))
        print(f"    [{t}] {name:<45} {sz:>10}")
    
    if not files:
        print("  无可下载文件")
        return False
    
    # 获取下载地址
    print("[3/3] 获取下载地址并下载...")
    fs_ids = [f['fs_id'] for f in files]
    
    dl_params = {
        'access_token': token,
        'shareid': shareid,
        'uk': uk,
        'fid_list': json.dumps(fs_ids),
    }
    if sekey:
        dl_params['sekey'] = sekey
    
    dl_result = api_get("https://pan.baidu.com/rest/2.0/xpan/share/download", dl_params)
    
    dlink_list = dl_result.get('list', [])
    if not dlink_list:
        # 尝试转存后下载
        errno = dl_result.get('errno', -1)
        print(f"  直接下载失败 (errno={errno})，尝试转存...")
        return share_transfer_download(token, shareid, uk, sekey, files, save_dir)
    
    # 下载
    ok = fail = 0
    for i, f in enumerate(files):
        dlink_info = None
        for d in dlink_list:
            if d.get('fs_id') == f['fs_id']:
                dlink_info = d
                break
        
        if not dlink_info or not dlink_info.get('dlink'):
            print(f"  ({i+1}/{len(files)}) {f['server_filename']} - 无下载地址")
            fail += 1
            continue
        
        dlink = f"{dlink_info['dlink']}&access_token={token}"
        if download_file(token, f['path'], save_dir, f['server_filename']):
            ok += 1
        else:
            fail += 1
    
    print(f"\n结果: {ok} 成功 / {fail} 失败")
    return ok > 0


def share_transfer_download(token, shareid, uk, sekey, files, save_dir):
    """转存分享文件后下载"""
    dest = "/来自：分享下载"
    file_paths = [f.get('path', f.get('server_filename', '')) for f in files]
    
    result = api_post("https://pan.baidu.com/rest/2.0/xpan/share/save", {
        'access_token': token,
        'shareid': shareid,
        'from': uk,
        'sekey': sekey or '',
        'path': dest,
        'list': json.dumps(file_paths),
    })
    
    if result.get('errno') == 0 or 'fs_id_list' in result:
        print("  转存成功!")
        ok = 0
        for f in files:
            name = f.get('server_filename', f.get('path', 'unknown'))
            remote_path = f"{dest}/{name}"
            if download_file(token, remote_path, save_dir, name):
                ok += 1
        return ok > 0
    else:
        print(f"  转存失败: {result}")
        return False


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    
    token = sys.argv[1].strip()
    cmd = sys.argv[2].strip().lower()
    
    if not check_token(token):
        sys.exit(1)
    
    if cmd == 'ls':
        dir_path = sys.argv[3] if len(sys.argv) > 3 else '/'
        list_files(token, dir_path)
    
    elif cmd == 'dl':
        if len(sys.argv) < 4:
            print("请指定文件路径: dl <文件路径> [保存目录]")
            sys.exit(1)
        remote_path = sys.argv[3]
        save = sys.argv[4] if len(sys.argv) > 4 else SAVE_DIR
        download_file(token, remote_path, save)
    
    elif cmd == 'share':
        if len(sys.argv) < 4:
            print("请指定分享链接: share <链接> [保存目录]")
            sys.exit(1)
        share_url = sys.argv[3]
        save = sys.argv[4] if len(sys.argv) > 4 else SAVE_DIR
        share_download(token, share_url, save_dir=save)
    
    else:
        print(f"未知命令: {cmd}")
        print("可用命令: ls / dl / share")
        sys.exit(1)


if __name__ == "__main__":
    main()
