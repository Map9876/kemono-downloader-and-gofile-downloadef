#!/usr/bin/env python3
"""
Web interface for japanese-asmr-parser — Audio file management and splitting.

Usage:
    cd /workspace/test/japanese-asmr-parser/web
    pip install -r requirements.txt
    python app.py
    # Open http://localhost:5000
"""

import os
import sys
import json
import re
import uuid
import shutil
import threading
import subprocess
from pathlib import Path
from datetime import datetime

from flask import Flask, render_template, request, jsonify, send_from_directory

# ---------------------------------------------------------------------------
# Path setup
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# If asmr-toolkit is pip-installed (recommended), no sys.path hack needed.
# Fallback: for dev without install, add source paths.
try:
    import asmr.duration_parser  # noqa: F401 — test if installed
except ImportError:
    PARSER_SRC = PROJECT_ROOT / "src"
    ASMR_PARENT = PROJECT_ROOT.parent
    sys.path.insert(0, str(PARSER_SRC))
    sys.path.insert(0, str(ASMR_PARENT))

DOWNLOADS_DIR = str(PROJECT_ROOT / "downloads")
AUDIO_EXTENSIONS = {".m4a", ".mp3", ".ogg", ".flac", ".wav", ".aac", ".wma"}

app = Flask(__name__)

# In-memory task storage
tasks: dict[str, dict] = {}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _rj_from_name(name: str) -> str | None:
    """Extract RJ number from a filename stem."""
    m = re.search(r"(RJ\d{6,10})", name, re.IGNORECASE)
    return m.group(1).upper() if m else None


def _read_meta(audio_stem: str, parent: Path) -> dict | None:
    """Read .meta.json for an audio file if it exists."""
    meta_path = parent / f"{audio_stem}.meta.json"
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None


def _find_split_dir(audio_stem: str, rj_number: str | None, parent: Path) -> str | None:
    """Find the split-output directory for an audio file, if any."""
    # 1) Exact name match
    candidate = parent / audio_stem
    if candidate.is_dir() and any(candidate.iterdir()):
        return str(candidate)
    # 2) Strip trailing .0, .1 etc. (download index suffix)
    base_stem = re.sub(r'\.\d+$', '', audio_stem)
    if base_stem != audio_stem:
        candidate = parent / base_stem
        if candidate.is_dir() and any(candidate.iterdir()):
            return str(candidate)
    # 3) RJ-based folder
    if rj_number:
        for d in parent.iterdir():
            if d.is_dir() and rj_number in d.name and any(d.iterdir()):
                return str(d)
    # 4) Fuzzy: check if any directory name is a prefix of the audio stem
    for d in parent.iterdir():
        if d.is_dir() and (audio_stem.startswith(d.name) or d.name.startswith(base_stem)) and any(d.iterdir()):
            return str(d)
    return None


def _list_split_files(split_dir: str) -> list[str]:
    """Return sorted list of audio filenames inside a split directory."""
    p = Path(split_dir)
    if not p.exists():
        return []
    return sorted(
        f.name for f in p.iterdir()
        if f.is_file() and f.suffix.lower() in AUDIO_EXTENSIONS
    )


def _get_audio_duration(filepath: str) -> float | None:
    """Get audio duration in seconds using ffprobe."""
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", filepath],
            capture_output=True, text=True, timeout=10,
        )
        return float(result.stdout.strip())
    except Exception:
        return None


def _parse_manual_durations(text: str) -> dict:
    """Parse simple manual duration input.

    Supported formats (one per line):
      - 3:01
      - 3:01 标题
      - Track00_标题朗读 (02:51)
    """
    chapters = []
    for i, line in enumerate(text.strip().splitlines()):
        line = line.strip()
        if not line:
            continue

        # Try Track+duration format first
        m = re.match(r'(?:Track\d+(?:-\d+)?)[_\s]*(.*?)[\s(]*\((\d{1,2}:\d{2}(?::\d{2})?)\)', line)
        if m:
            title = m.group(1).strip().rstrip('_').strip() or f"Track {i+1}"
            duration = m.group(2)
            chapters.append({
                "index": i + 1,
                "original_id": f"Track{i:02d}",
                "title": title,
                "duration": duration,
            })
            continue

        # Try "duration title" or just "duration"
        m = re.match(r'(\d{1,2}:\d{2}(?::\d{2})?)\s+(.*)', line)
        if m:
            duration = m.group(1)
            title = m.group(2).strip() or f"Track {i+1}"
            chapters.append({
                "index": i + 1,
                "original_id": f"Track{i:02d}",
                "title": title,
                "duration": duration,
            })
            continue

        # Just duration
        m = re.match(r'(\d{1,2}:\d{2}(?::\d{2})?)', line)
        if m:
            duration = m.group(1)
            chapters.append({
                "index": i + 1,
                "original_id": f"Track{i:02d}",
                "title": f"Track {i+1}",
                "duration": duration,
            })
            continue

    return {
        "language": "",
        "total_duration": "",
        "translation_note": "(手动输入)",
        "chapters": chapters,
    }


# ---------------------------------------------------------------------------
# Core scan
# ---------------------------------------------------------------------------


def scan_downloads() -> list[dict]:
    """Scan downloads directory and return file info list."""
    files: list[dict] = []
    dl = Path(DOWNLOADS_DIR)
    if not dl.exists():
        dl.mkdir(parents=True, exist_ok=True)
        return files

    for f in sorted(dl.iterdir()):
        if not f.is_file():
            continue
        if f.suffix.lower() not in AUDIO_EXTENSIONS:
            continue

        name = f.stem
        rj_number = _rj_from_name(name)
        meta = _read_meta(name, f.parent)
        split_dir = _find_split_dir(name, rj_number, f.parent)
        is_split = split_dir is not None
        split_files = _list_split_files(split_dir) if split_dir else []

        # Try to get RJ from meta or split dir name
        if not rj_number and meta and meta.get("rj_number"):
            rj_number = meta["rj_number"]
        if not rj_number and split_dir:
            rj_number = _rj_from_name(Path(split_dir).name)
        # Try to get title from meta
        title = meta.get("title", name) if meta else name
        if title == name:
            # Try to clean up title by removing .0.copy etc.
            title = re.sub(r'\.\d+(\.copy)?$', '', name)

        files.append({
            "filename": f.name,
            "path": str(f),
            "name": name,
            "rj_number": rj_number,
            "title": title,
            "size_mb": round(f.stat().st_size / 1024 / 1024, 2),
            "modified": datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            "has_meta": meta is not None,
            "meta": meta,
            "is_split": is_split,
            "split_dir": split_dir,
            "split_count": len(split_files),
            "split_files": split_files,
        })

    return files


# ---------------------------------------------------------------------------
# Background split
# ---------------------------------------------------------------------------


def do_split(task_id: str, audio_path: str, durations: list[str],
             output_dir: str, chapter_titles: list[str] | None,
             rj_number: str | None, title: str):
    """Execute split in a background thread."""
    try:
        from asmr.audio_splitter import split_mp3 as _split_mp3
        from asmr.duration_parser import generate_filename

        tasks[task_id]["status"] = "running"
        tasks[task_id]["progress"] = "分割中..."

        output_files = _split_mp3(
            input_file=audio_path,
            durations=durations,
            output_dir=output_dir,
            prefix="track",
            use_ffmpeg_cli=True,
        )

        # Rename with chapter titles if provided
        if chapter_titles and len(chapter_titles) == len(output_files):
            renamed = []
            for idx, (old_path, ch_title) in enumerate(zip(output_files, chapter_titles)):
                ch = {"index": idx + 1, "original_id": f"Track{idx:02d}", "title": ch_title}
                new_base = generate_filename(ch)
                old = Path(old_path)
                new_path = old.parent / f"{new_base}{old.suffix}"
                try:
                    old.rename(new_path)
                    renamed.append(str(new_path))
                except Exception:
                    renamed.append(old_path)
            output_files = renamed

        # Save metadata
        audio_name = Path(audio_path).stem
        meta_path = Path(audio_path).parent / f"{audio_name}.meta.json"
        meta = {
            "rj_number": rj_number,
            "title": title or audio_name,
            "split_time": datetime.now().isoformat(),
            "durations": durations,
            "chapters": chapter_titles or [],
            "output_dir": output_dir,
            "output_files": [Path(p).name for p in output_files],
        }
        with open(meta_path, "w", encoding="utf-8") as mf:
            json.dump(meta, mf, ensure_ascii=False, indent=2)

        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = f"完成! 已生成 {len(output_files)} 个文件"
        tasks[task_id]["output_files"] = output_files

    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["progress"] = f"失败: {e}"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/files")
def list_files():
    return jsonify(scan_downloads())


@app.route("/api/extract", methods=["POST"])
def extract():
    """Extract chapters from pasted text."""
    data = request.json or {}
    text = data.get("text", "")
    method = data.get("method", "regex")  # regex | ai | manual
    api_key = data.get("api_key", "")
    model = data.get("model", "")
    api_type = data.get("api_type", "")  # "cnb.cool" | "" (openrouter)

    if not text.strip():
        return jsonify({"error": "请输入文本"}), 400

    if method == "ai":
        # If api_type is cnb.cool, let _resolve_api_config handle everything
        if api_type in ("cnb", "cnb.cool"):
            try:
                from asmr.duration_parser import extract_chapters
                result = extract_chapters(text, api_key=api_key, model=model or None, api_type=api_type)
            except Exception as e:
                return jsonify({"error": f"AI 提取失败: {e}"}), 500
        else:
            # Legacy OpenRouter path
            if not api_key:
                api_key = os.environ.get("OPENROUTER_API_KEY", "")
            if not api_key:
                return jsonify({"error": "AI 提取需要 API Key，请设置 OPENROUTER_API_KEY 环境变量或在页面中输入"}), 400
            try:
                from asmr.duration_parser import extract_chapters
                result = extract_chapters(text, api_key=api_key, model=model or "xiaomi/mimo-v2-pro")
            except Exception as e:
                return jsonify({"error": f"AI 提取失败: {e}"}), 500

    elif method == "manual":
        result = _parse_manual_durations(text)

    else:  # regex
        try:
            from asmr.duration_parser import extract_chapters_dry
            result = extract_chapters_dry(text)
        except Exception as e:
            return jsonify({"error": f"正则提取失败: {e}"}), 500

    return jsonify(result)


@app.route("/api/split", methods=["POST"])
def split():
    """Start a background split task."""
    data = request.json or {}
    audio_path = data.get("audio_path", "")
    durations = data.get("durations", [])
    chapter_titles = data.get("chapter_titles", [])
    rj_number = data.get("rj_number", "")
    title = data.get("title", "")

    if not audio_path or not Path(audio_path).exists():
        return jsonify({"error": "音频文件不存在"}), 400
    if not durations:
        return jsonify({"error": "未提供时长列表"}), 400

    # Determine output directory
    audio_dir = Path(audio_path).parent
    audio_name = Path(audio_path).stem

    if rj_number:
        dir_name = f"{rj_number}_{title}" if title else rj_number
    else:
        dir_name = audio_name

    output_dir = str(audio_dir / dir_name)

    # Dedup protection
    if Path(output_dir).exists() and any(Path(output_dir).iterdir()):
        return jsonify({"error": "已存在分割输出! 请先删除旧输出文件夹。"}), 400

    # Create task
    task_id = uuid.uuid4().hex[:8]
    tasks[task_id] = {
        "id": task_id,
        "status": "pending",
        "progress": "排队中",
        "audio_path": audio_path,
        "rj_number": rj_number,
        "title": title,
        "created": datetime.now().isoformat(),
    }

    thread = threading.Thread(
        target=do_split,
        args=(task_id, audio_path, durations, output_dir, chapter_titles, rj_number, title),
        daemon=True,
    )
    thread.start()

    return jsonify({"task_id": task_id, "status": "started"})


@app.route("/api/task/<task_id>")
def task_status(task_id):
    if task_id not in tasks:
        return jsonify({"error": "任务不存在"}), 404
    return jsonify(tasks[task_id])


@app.route("/api/delete-split", methods=["POST"])
def delete_split():
    """Delete split output directory and its meta.json."""
    data = request.json or {}
    split_dir = data.get("split_dir", "")
    audio_path = data.get("audio_path", "")

    if not split_dir or not Path(split_dir).exists():
        return jsonify({"error": "目录不存在"}), 400

    try:
        shutil.rmtree(split_dir)
    except Exception as e:
        return jsonify({"error": f"删除失败: {e}"}), 500

    # Also remove meta.json
    if audio_path:
        meta_path = Path(audio_path).parent / f"{Path(audio_path).stem}.meta.json"
        if meta_path.exists():
            meta_path.unlink()

    return jsonify({"status": "deleted"})


@app.route("/api/audio-info", methods=["POST"])
def audio_info():
    """Get audio file duration via ffprobe."""
    data = request.json or {}
    filepath = data.get("path", "")
    if not filepath or not Path(filepath).exists():
        return jsonify({"error": "文件不存在"}), 400

    duration = _get_audio_duration(filepath)
    return jsonify({"duration": duration})


@app.route("/downloads/<path:filename>")
def serve_download(filename):
    return send_from_directory(DOWNLOADS_DIR, filename)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print(f"Downloads dir: {DOWNLOADS_DIR}")
    print(f"Starting server at http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
