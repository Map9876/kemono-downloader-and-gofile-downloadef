#!/usr/bin/env python3
"""组合方式: 网页验证分享 + OAuth下载"""
import requests, json, sys, os, time, re

TOKEN = '121.dee938d853061abfcb6af196cebc94f4.Y_AYrZLD-56KCqTY2UXVZEE-uFOP2VR0-xCIczn.iabEZA'
SHARE_URL = 'https://pan.baidu.com/s/1LNGrZkN4JnlmdCFIkyAiSQ'
PWD = '1145'
SAVE_DIR = './baidu_downloads'

def fmt_size(b):
    if not b: return "0B"
    for u in ['B','KB','MB','GB']:
        if abs(b) < 1024: return f"{b:.1f}{u}"
        b /= 1024
    return f"{b:.1f}TB"

s = requests.Session()
s.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": "https://pan.baidu.com/",
    "Origin": "https://pan.baidu.com",
})

# Step 1: Parse surl
m = re.search(r'/s/([a-zA-Z0-9_-]+)', SHARE_URL)
surl = m.group(1)
print(f"[1] surl={surl}")

# Step 2: Visit share page
print("[2] 访问分享页面...")
r = s.get(f"https://pan.baidu.com/s/{surl}", timeout=20)
text = r.text

# Extract shareid, uk, bdstoken from HTML
shareid = uk = bdstoken = share_uk = None
patterns = [
    (r'"shareid"\s*:\s*"?(\d+)"?', 'shareid'),
    (r'"uk"\s*:\s*"?(\d+)"?', 'uk'),
    (r'"bdstoken"\s*:\s*"([^"]*)"', 'bdstoken'),
    (r'"share_uk"\s*:\s*"?(\d+)"?', 'share_uk'),
]
combined = text + "\n".join(re.findall(r'<script[^>]*>([\s\S]*?)</script>', text))
for pattern, key in patterns:
    m2 = re.search(pattern, combined)
    if m2:
        locals_dict = locals()
        exec(f"{key} = m2.group(1)")

print(f"  shareid={shareid}  uk={uk}  bdstoken={bdstoken}  share_uk={share_uk}")

# Also check cookies
print(f"  cookies: {dict(s.cookies)}")

# Step 3: Verify pwd
print(f"[3] 验证提取码: {PWD}")
verify_url = f"https://pan.baidu.com/share/verify?surl={surl}"
r = s.post(verify_url, data={
    "pwd": PWD, "vcode": "", "vcode_str": "",
}, headers={
    "Referer": f"https://pan.baidu.com/s/{surl}",
    "Content-Type": "application/x-www-form-urlencoded",
}, timeout=15)
print(f"  status={r.status_code}")
try:
    vresult = r.json()
    print(f"  响应: {json.dumps(vresult, ensure_ascii=False)[:200]}")
except:
    print(f"  响应(非JSON): {r.text[:200]}")

# Step 4: Try to get file list via web API
print("[4] 获取文件列表...")
params = {
    "channel": "share",
    "web": "1",
    "app_id": "250528",
    "clienttype": "0",
    "surl": surl,
    "page": "1",
    "num": "100",
    "dir": "/",
    "order": "time",
    "desc": "1",
}
if shareid: params["shareid"] = shareid
if uk: params["uk"] = uk
if bdstoken: params["bdstoken"] = bdstoken
if share_uk: params["share_uk"] = share_uk

# Try multiple endpoints
for endpoint_name, endpoint_url in [
    ("share/list", "https://pan.baidu.com/share/list"),
    ("share/tplconfig", "https://pan.baidu.com/share/tplconfig"),
]:
    print(f"\n  尝试 {endpoint_name}...")
    try:
        r = s.get(endpoint_url, params=params, timeout=15,
                  headers={"Referer": f"https://pan.baidu.com/s/{surl}"})
        result = r.json()
        errno = result.get("errno", -1)
        print(f"  errno={errno}")
        
        if errno == 0:
            flist = result.get("list", [])
            if flist:
                print(f"  找到 {len(flist)} 个项目!")
                files = [f for f in flist if f.get("is_dir") != 1]
                for f in flist:
                    t = "D" if f.get("is_dir") == 1 else "F"
                    sz = fmt_size(f.get("size", 0))
                    name = f.get("server_filename", f.get("path", "?"))
                    fs_id = f.get("fs_id", "?")
                    print(f"    [{t}] {name} {sz} (fs_id={fs_id})")
                
                # Step 5: Try to get download links via OAuth
                if files:
                    print(f"\n[5] 尝试获取下载链接...")
                    fs_ids = [f['fs_id'] for f in files]
                    
                    dl_params = {
                        'access_token': TOKEN,
                        'shareid': shareid,
                        'uk': uk or '0',
                        'fid_list': json.dumps(fs_ids),
                    }
                    
                    dl_url = f"https://pan.baidu.com/rest/2.0/xpan/share/download?{ '&'.join(f'{k}={v}' for k,v in dl_params.items()) }"
                    # Actually use requests properly
                    r2 = s.get("https://pan.baidu.com/rest/2.0/xpan/share/download", 
                              params=dl_params, timeout=15)
                    dl_result = r2.json()
                    print(f"  下载接口: {json.dumps(dl_result, ensure_ascii=False)[:300]}")
                    
                    if dl_result.get('list'):
                        for d in dl_result['list']:
                            dlink = d.get('dlink', '')
                            if dlink:
                                print(f"  获取到下载链接!")
                                # Download using the dlink with token
                                full_dlink = f"{dlink}&access_token={TOKEN}"
                                print(f"  下载链接(前100字符): {full_dlink[:100]}...")
                                
                                # Download file
                                fname = None
                                for f in files:
                                    if f.get('fs_id') == d.get('fs_id'):
                                        fname = f.get('server_filename', 'download')
                                        break
                                if not fname:
                                    fname = 'download'
                                
                                os.makedirs(SAVE_DIR, exist_ok=True)
                                out = os.path.join(SAVE_DIR, fname)
                                
                                print(f"  下载: {fname}")
                                r3 = s.get(full_dlink, stream=True, timeout=120,
                                          headers={"User-Agent": "Mozilla/5.0"})
                                total = int(r3.headers.get('Content-Length', 0))
                                dl = 0
                                t0 = time.time()
                                with open(out, 'wb') as f:
                                    for chunk in r3.iter_content(64*1024):
                                        if chunk:
                                            f.write(chunk)
                                            dl += len(chunk)
                                            if total > 0:
                                                pct = dl/total*100
                                                bar = '='*int(30*pct/100) + '-'*(30-int(30*pct/100))
                                                sys.stdout.write(f"\r  [{bar}] {pct:5.1f}% {fmt_size(dl)}/{fmt_size(total)}")
                                                sys.stdout.flush()
                                
                                elapsed = time.time() - t0
                                print(f"\n  完成! {elapsed:.1f}s, 大小: {fmt_size(dl)}")
                break
        else:
            print(f"  响应: {json.dumps(result, ensure_ascii=False)[:300]}")
    except Exception as e:
        print(f"  错误: {e}")
