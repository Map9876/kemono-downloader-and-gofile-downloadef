#!/usr/bin/env python3
"""
百度网盘分享链接下载器 v2 — 无需登录
支持新版百度网盘接口

用法:
  python3 baidu_pan_download.py "https://pan.baidu.com/s/xxx?pwd=xxxx"
"""

import re
import sys
import os
import time
import json
from pathlib import Path

try:
    import requests
except ImportError:
    os.system(f'{sys.executable} -m pip install requests --break-system-packages -q')
    import requests


class BaiduPanDownloaderV2:
    """无需登录的百度网盘分享链接下载器 v2"""
    
    def __init__(self, share_url: str, pwd: str = ""):
        self.share_url = share_url.strip()
        self.pwd = pwd.strip()
        self.s = requests.Session()
        
        self.UA = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        )
        self.s.headers.update({
            "User-Agent": self.UA,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": "https://pan.baidu.com/",
            "Origin": "https://pan.baidu.com",
        })
        self.surl = None
        self.shareid = None
        self.uk = None
        self.bdstoken = None
        self.share_uk = None

    def _parse_link(self):
        m = re.search(r'/s/([a-zA-Z0-9_-]+)', self.share_url)
        if m:
            self.surl = m.group(1)
            return True
        print(f"[ERROR] 无法解析链接: {self.share_url}")
        return False

    def _visit_page(self):
        """访问分享页, 提取关键参数"""
        print("[1/4] 访问分享页面...")
        url = f"https://pan.baidu.com/s/{self.surl}"
        
        r = self.s.get(url, timeout=20)
        text = r.text
        
        # === 方法1: 从HTML中提取 ===
        # 新版百度网盘可能把数据放在 script 标签或 meta 标签中
        all_scripts = re.findall(r'<script[^>]*>([\s\S]*?)</script>', text)
        
        combined = text + "\n".join(all_scripts)
        
        # 尝试多种模式提取
        patterns = [
            (r'"shareid"\s*:\s*"?(\d+)"?', 'shareid'),
            (r'"uk"\s*:\s*"?(\d+)"?', 'uk'),
            (r'"bdstoken"\s*:\s*"([^"]*)"', 'bdstoken'),
            (r'"share_uk"\s*:\s*"?(\d+)"?', 'share_uk'),
            (r'shareid\s*=\s*(\d+)', 'shareid'),
            (r'uk\s*=\s*(\d+)', 'uk'),
            (r'bdstoken\s*=\s*["\']([^"\']+)["\']', 'bdstoken'),
            (r'window\.shareid\s*=\s*["\']?(\d+)', 'shareid'),
            (r'window\.uk\s*=\s*["\']?(\d+)', 'uk'),
        ]
        
        found_keys = set()
        for pattern, key in patterns:
            m = re.search(pattern, combined)
            if m and not getattr(self, key, None):
                setattr(self, key, m.group(1))
                found_keys.add(key)

        # === 方法2: 从cookie中获取BDCLNT等 ===
        # cookie中可能有 bdstoken
        bd_cookie = self.s.cookies.get_dict().get("BDCLNT", "")
        if bd_cookie and not self.bdstoken:
            self.bdstoken = bd_cookie
            
        print(f"  surl={self.surl}")
        print(f"  shareid={self.shareid}  uk={self.uk}  bdstoken={self.bdstoken}")
        
        return bool(self.shareid and self.uk)

    def _verify_pwd(self):
        """验证提取码"""
        if not self.pwd:
            print("[INFO] 无需验证码")
            return True
        
        print(f"[2/4] 验证提取码: {self.pwd}")
        
        # 新版验证接口
        url = f"https://pan.baidu.com/share/verify?surl={self.surl}"
        
        payload = {
            "pwd": self.pwd,
            "vcode": "",
            "vcode_str": "",
        }
        
        headers = {
            "Referer": f"https://pan.baidu.com/s/{self.surl}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        
        try:
            r = self.s.post(url, data=payload, headers=headers, timeout=15)
            
            # 可能返回JSON也可能不是
            content_type = r.headers.get("Content-Type", "")
            if "json" in content_type:
                result = r.json()
                errno = result.get("errno", -1)
            else:
                # 尝试从响应体解析
                try:
                    result = r.json()
                    errno = result.get("errno", -1)
                except:
                    print(f"  响应非JSON格式: {r.text[:200]}")
                    # 检查是否成功 (可能通过cookie判断)
                    errno = 0 if "errno" not in r.text else -1
            
            err_map = {
                0: "成功",
                -12: "验证码错误!",
                -62: "链接已失效!",
                -9: "文件已删除!",
                2: "参数错误!",
                105: "需要额外验证(可能是风控)",
                -4: "需要图形验证码",
            }
            
            msg = err_map.get(errno, f"未知错误({errno})")
            
            if errno == 0:
                print("  ✓ 验证成功!")
                return True
            elif errno in (-12,):
                print(f"  ✗ {msg}")
                return False
            elif errno == 105:
                print(f"  ⚠ 错误码{errno}, 尝试继续...")
                # 有时候105只是警告, 可以继续尝试获取文件列表
                return True
            else:
                print(f"  ✗ {msg}")
                print(f"  完整响应: {r.text[:300]}")
                return False
                
        except Exception as e:
            print(f"  异常: {e}")
            return False

    def _get_file_list(self) -> list:
        """获取文件列表"""
        print("[3/4] 获取文件列表...")
        
        url = "https://pan.baidu.com/share/list"
        params = {
            "channel": "share",
            "web": "1",
            "channel_id": "",
            "app_id": "250528",
            "clienttype": "0",
            "surl": self.surl,
            "page": "1",
            "num": "100",
            "dir": "/",
            "order": "time",
            "desc": "1",
        }
        
        if self.shareid:
            params["shareid"] = self.shareid
        if self.uk:
            params["uk"] = self.uk
        if self.bdstoken:
            params["bdstoken"] = self.bdstoken
        if self.share_uk:
            params["share_uk"] = self.share_uk
        
        try:
            r = self.s.get(url, params=params, timeout=15,
                          headers={"Referer": f"https://pan.baidu.com/s/{self.surl}"})
            
            result = r.json()
            errno = result.get("errno", -1)
            
            if errno != 0:
                print(f"  获取文件列表失败! errno={errno}")
                
                # 打印调试信息
                print(f"  响应片段: {str(result)[:400]}")
                print("\n  可能的原因:")
                print("  - 百度网盘更新了接口结构")
                print("  - 需要额外的验证步骤")
                print("  - 链接已过期或被删除")
                return []
            
            file_list = result.get("list", [])
            
            if not file_list:
                print("  空文件列表")
                return []
            
            files = [f for f in file_list if f.get("is_dir") != 1]
            dirs = [f for f in file_list if f.get("is_dir") == 1]
            total_sz = sum(f.get("size", 0) for f in files)
            
            print(f"  文件:{len(files)} 目录:{len(dirs)} 总大小:{fmt_size(total_sz)}")
            for f in file_list:
                t = "📁" if f.get("is_dir")==1 else "📄"
                sz = fmt_size(f.get("size",0)) if f.get("is_dir")!=1 else "-"
                print(f"    {t} {f['server_filename']:<35} {sz:>10}")
            
            return file_list
            
        except Exception as e:
            print(f"  异常: {e}")
            return []

    def _get_dlink(self, fs_id: int) -> str:
        """获取直链"""
        url = "https://pan.baiduShare.com/share/download"
        data = {
            "fs_id_list": json.dumps([fs_id]),
            "surl": self.surl,
        }
        if self.bdstoken:
            data["bdsttoken"] = self.bdstoken
        if self.shareid:
            data["shareid"] = self.shareid
        if self.uk:
            data["uk"] = self.uk
            
        hdrs = {"Referer": "https://pan.baidu.com/", 
                "Content-Type": "application/x-www-form-urlencoded"}
        
        try:
            r = self.s.post(url, data=data, headers=hdrs, timeout=15)
            res = r.json()
            if res.get("errno") == 0:
                dlink = res.get("dlink", "")
                # 处理可能的相对URL
                if dlink.startswith("//"):
                    dlink = "https:" + dlink
                return dlink
            print(f"    获取链接失败 errno={res.get('errno')}: {res.get('errmsg','')}")
            return ""
        except Exception as e:
            print(f"    链接异常: {e}")
            return ""

    def _download_one(self, name, dlink, size) -> bool:
        """下载单个文件"""
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        resume_pos = 0
        mode = 'wb'
        if path.exists() and path.stat().st_size > 0 and path.stat().st_size < size:
            resume_pos = path.stat().st_size
            mode = 'ab'
        
        hdrs = {}
        if resume_pos > 0:
            hdrs["Range"] = f"bytes={resume_pos}-"
        
        try:
            r = self.s.get(dlink, stream=True, headers=hdrs, timeout=30)
            
            total = size
            if r.status_code == 206 and "Content-Range" in r.headers:
                cr = r.headers["Content-Range"]
                total = int(cr.split("/")[-1])
            elif "Content-Length" in r.headers:
                cl = int(r.headers["Content-Length"])
                if mode == 'ab':
                    total = resume_pos + cl
                else:
                    total = cl
                    
            dl = resume_pos
            chunk = 32 * 1024
            t0 = time.time()
            
            with open(path, mode) as f:
                for ck in r.iter_content(chunk_size=chunk):
                    if ck:
                        f.write(ck)
                        dl += len(ck)
                        el = time.time() - t0 + 0.001
                        spd = dl / el
                        pct = dl / max(total, 1) * 100
                        bl = int(25 * dl / max(total, 1))
                        bar = '=' * bl + '-' * (25 - bl)
                        sys.stdout.write(
                            f"\r    [{bar}] {pct:5.1f}% {fmt_size(dl)}/{fmt_size(total)} {fmt_size(spd)}/s")
                        sys.stdout.flush()
                        
            el = time.time() - t0
            avg = dl / max(el, 0.001)
            print(f"\n  ✓ 完成 ({el:.0f}s, 平均{fmt_size(avg)}/s)")
            return True
            
        except KeyboardInterrupt:
            print(f"\n  ⚠ 中断 (已保存{fmt_size(dl)})")
            return False
        except Exception as e:
            print(f"\n  ✗ {e}")
            return False

    def run(self, out_dir="./baidu_downloads"):
        """执行完整流程"""
        os.makedirs(out_dir, exist_ok=True)
        cwd = os.getcwd()
        
        try:
            if not self._parse_link(): return False
            if not self._visit_page(): 
                print("\n提示: 接口可能已更新, 可尝试:")
                print("  方案A: 用浏览器打开链接手动下载")
                print("  方案B: 使用 BaiduPCS-Py 等CLI工具")
                print("  方案C: 使用浏览器F12抓包获取cookies后填入脚本")
                return False
            if not self._verify_pwd(): return False
                
            flist = self._get_file_list()
            if not flist: return False
            
            files = [f for f in flist if f.get("is_dir") != 1]
            if not files:
                print("\n无可下载文件")
                return False
                
            os.chdir(out_dir)
            print(f"\n[4/4] 下载到 {out_dir}/")
            
            ok = fail = 0
            for i, f in enumerate(files):
                nm = f["server_filename"]
                fs = f["fs_id"]
                sz = f.get("size", 0)
                print(f"\n  ({i+1}/{len(files)}) {nm}")
                
                dl = self._get_dlink(fs)
                if not dl:
                    fail += 1
                    continue
                if self._download_one(nm, dl, sz):
                    ok += 1
                else:
                    fail += 1
                time.sleep(0.8)
                
            print(f"\n{'='*45}\n结果: {ok} 成功 / {fail} 失败\n")
            return ok > 0
            
        finally:
            os.chdir(cwd)


def fmt_size(b):
    if not b: return "0B"
    for u in ['B','KB','MB','GB']:
        if abs(b) < 1024: return f"{b:.1f}{u}"
        b /= 1024
    return f"{b:.1f}TB"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        print("""
用法:
  python3 baidu_pan_download.py "分享链接" [保存目录]

示例:
  python3 baidu_pan_download.py "https://pan.baidu.com/s/xxx?pwd=xxxx"

注意:
  - 非会员限速约 50~200 KB/s
  - 如遇验证码拦截需手动处理
""")
        sys.exit(1)
    
    url = sys.argv[1]
    pwd_m = re.search(r'[?&]pwd=([^&]+)', url)
    pwd = pwd_m.group(1) if pwd_m else (sys.argv[2] if len(sys.argv)>2 else "")
    out = sys.argv[-1] if len(sys.argv) > (3 if pwd else 2) else "./baidu_downloads"
    
    d = BaiduPanDownloaderV2(url, pwd)
    ok = d.run(out)
    sys.exit(0 if ok else 1)
