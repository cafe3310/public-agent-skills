#!/usr/bin/env python3
"""
hamster_pipeline.py
电子仓鼠窝 (Cyber Hamster Den) 核心数据流水线：
1. init-and-migrate: 初始化仓鼠窝 {01-ingest,02-db,03-result}（默认 ~/workspace/hamster-den），
   扫描或迁移历史已下载内容并在 02-db/url_registry.json 登记为已完成。
2. scan: 增量扫描 01-ingest/ 中的新文件或变更文件（兼容 X JSON、Discord JSON、Obsidian Inbox Log & Clipper Markdown），
   基于 02-db/ 去重并输出 02-db/pending_queue.yaml。
3. process: 消费 02-db/pending_queue.yaml，下载原图/视频、拉取 GitHub README / arXiv 摘要 / 网页正文并本地化配图，
   在 03-result/ 生成自包含的 Post 目录与文档，实时更新 02-db/。
4. prune-inbox: 对照 02-db/url_registry.json，扫描 Obsidian 📮Inbox 中已归档进 hamster-den 的条目，
   默认 dry-run 输出待清理列表，传 --apply 后执行移除或块级裁剪。
"""

import argparse
import concurrent.futures
import datetime
import hashlib
import html
import http.client
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Set, Tuple
try:
    import yaml
except ImportError:
    yaml = None


def dump_queue_file(data: Any, filepath: str) -> None:
    tmp_path = f"{filepath}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        if yaml is not None:
            yaml.dump(data, f, allow_unicode=True, sort_keys=False)
        else:
            # JSON 是合法的 YAML 1.2 子集，零第三方依赖兜底
            json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, filepath)


def load_queue_file(filepath: str) -> Any:
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read().strip()
    if not content:
        return []
    if yaml is not None:
        return yaml.safe_load(content)
    return json.loads(content)


# ---------------------------------------------------------------------------
# 常量与基础工具
# ---------------------------------------------------------------------------

DEFAULT_DEN_ROOT = "~/workspace/hamster-den"


def get_default_den_root() -> str:
    return os.environ.get("HAMSTER_DEN_ROOT") or DEFAULT_DEN_ROOT


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp", ".avif"}
VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".m4v"}
AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".flac", ".ogg"}

TRACKING_PARAMS = {
    "s", "t", "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "ref_src", "ref_url", "feature", "si", "igshid", "fbclid", "gclid",
}

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def now_str() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def file_sha256(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def text_sha256(text: str) -> str:
    return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:16]


def sanitize_filename(name: str, max_len: int = 80) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|\r\n\t]+', " ", str(name)).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:max_len].strip() or "untitled"


def _strip_url_wrappers(raw_url: str) -> str:
    if not raw_url:
        return ""
    u = raw_url.strip().strip("`").strip("<>").strip()
    # 移除末尾不小心粘上的中文标点、省略号或括号
    u = re.sub(r"[，。；！）\)>\]】…]+$", "", u)
    return u.strip()


def extract_valid_url(raw_text: str) -> str:
    """仅当输入为合法 HTTP(S) URL 或无协议头的裸域名路径时返回规范化 URL，否则返回空字符串。"""
    u = _strip_url_wrappers(raw_text)
    if not u or any(ch.isspace() for ch in u) or "…" in u:
        return ""
    if u.startswith(("http://", "https://")):
        return canonicalize_url(u)
    if re.match(r"^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/[^\s]*)?$", u):
        return canonicalize_url("https://" + u)
    return ""


def canonicalize_url(raw_url: str) -> str:
    if not raw_url:
        return ""
    u = _strip_url_wrappers(raw_url)
    if not u.startswith(("http://", "https://")):
        if re.match(r"^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/[^\s]*)?$", u) and not any(ch.isspace() for ch in u):
            u = "https://" + u
        else:
            return u

    try:
        parsed = urllib.parse.urlparse(u)
    except Exception:
        return u

    scheme = "https"
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    if netloc in ("twitter.com", "mobile.twitter.com", "fxtwitter.com", "vxtwitter.com"):
        netloc = "x.com"

    path = parsed.path
    # 针对 X 推文链接，统一归并为 https://x.com/<user>/status/<id> 或 https://x.com/i/status/<id>
    x_match = re.match(r"^/([^/]+)/status/(\d+)", path)
    if netloc == "x.com" and x_match:
        user, status_id = x_match.groups()
        return f"https://x.com/{user}/status/{status_id}"

    if netloc == "youtu.be":
        vid = path.lstrip("/").split("/")[0]
        if vid:
            return f"https://youtube.com/watch?v={vid}"

    # 剥离 tracking query 参数
    query_pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
    filtered_q = [(k, v) for k, v in query_pairs if k.lower() not in TRACKING_PARAMS]
    new_query = urllib.parse.urlencode(filtered_q)

    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    return urllib.parse.urlunparse((scheme, netloc, path, "", new_query, ""))


def extract_x_status_id(url: str) -> Optional[str]:
    m = re.search(r"(?:x\.com|twitter\.com)/[^/]+/status/(\d+)", url)
    return m.group(1) if m else None


def classify_url_type(url: str) -> str:
    if not url:
        return "note"
    c = canonicalize_url(url)
    parsed = urllib.parse.urlparse(c)
    host = parsed.netloc.lower()
    if host == "x.com":
        return "x"
    if host == "github.com":
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and ("blob" not in parts):
            return "github"
        return "web"
    if host == "arxiv.org":
        return "arxiv"
    if any(h in host for h in ("youtube.com", "bilibili.com", "b23.tv", "vimeo.com")):
        return "video"
    return "web"


def format_hour_stamp(raw_time: str) -> str:
    """将各种时间字符串统一转换为 YYYY-MM-DD-HH 格式。"""
    if not raw_time:
        return datetime.datetime.now().strftime("%Y-%m-%d-%H")
    s = str(raw_time).strip()

    # 1. 匹配 2026-11-07 19:46:58 +08:00 或 ISO 2026-10-14T10:49:05.517Z
    m_iso = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})[T\s,]+(\d{1,2}):(\d{2})", s)
    if m_iso:
        y, mo, d, h, mi = (int(x) for x in m_iso.groups())
        if y > 1970:
            # 如果是 UTC Z 时间（如 Discord），转为东八区 (+8)
            if s.endswith("Z"):
                try:
                    dt = datetime.datetime(y, mo, d, h, mi, tzinfo=datetime.timezone.utc)
                    dt_local = dt.astimezone(datetime.timezone(datetime.timedelta(hours=8)))
                    return dt_local.strftime("%Y-%m-%d-%H")
                except Exception:
                    pass
            return f"{y:04d}-{mo:02d}-{d:02d}-{h:02d}"

    # 2. 匹配仅有日期的 2025-07-20
    m_date = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", s)
    if m_date:
        y, mo, d = (int(x) for x in m_date.groups())
        if y > 1970:
            return f"{y:04d}-{mo:02d}-{d:02d}-00"

    return datetime.datetime.now().strftime("%Y-%m-%d-%H")


# ---------------------------------------------------------------------------
# 数据库读写 (02-db/)
# ---------------------------------------------------------------------------

class HamsterDB:
    def __init__(self, den_root: str):
        self.den_root = os.path.abspath(os.path.expanduser(den_root))
        self.ingest_dir = os.path.join(self.den_root, "01-ingest")
        self.db_dir = os.path.join(self.den_root, "02-db")
        self.result_dir = os.path.join(self.den_root, "03-result")

        self.processed_files_path = os.path.join(self.db_dir, "processed_files.json")
        self.url_registry_path = os.path.join(self.db_dir, "url_registry.json")
        self.pending_queue_path = os.path.join(self.db_dir, "pending_queue.yaml")
        self.progress_journal_path = os.path.join(self.db_dir, "progress.jsonl")

        os.makedirs(self.ingest_dir, exist_ok=True)
        os.makedirs(self.db_dir, exist_ok=True)
        os.makedirs(self.result_dir, exist_ok=True)

        self.processed_files: Dict[str, Dict[str, Any]] = self._load_json(self.processed_files_path, {})
        self.url_registry: Dict[str, Dict[str, Any]] = self._load_json(self.url_registry_path, {})
        # 辅助索引：x_status_id -> canonical_url Key
        self.status_id_index: Dict[str, str] = {}
        self._rebuild_status_index()

    def _load_json(self, path: str, default: Any) -> Any:
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return default
        return default

    def _rebuild_status_index(self) -> None:
        self.status_id_index.clear()
        for key in self.url_registry:
            sid = extract_x_status_id(key)
            if sid:
                self.status_id_index[sid] = key
            elif key.startswith("x_status:"):
                self.status_id_index[key.split(":", 1)[1]] = key

    def lookup_key(self, canonical_u: str) -> Optional[str]:
        if canonical_u in self.url_registry:
            return canonical_u
        sid = extract_x_status_id(canonical_u)
        if sid and sid in self.status_id_index:
            return self.status_id_index[sid]
        return None

    def register_completed(
        self,
        key: str,
        folder_name: str,
        source_platform: str,
        title: str = "",
        extra_source: Optional[str] = None,
    ) -> None:
        existing_key = self.lookup_key(key) or key
        entry = self.url_registry.get(existing_key, {})
        sources = set(entry.get("sources", []))
        if source_platform:
            sources.add(source_platform)
        if extra_source:
            sources.add(extra_source)

        self.url_registry[existing_key] = {
            "status": "completed",
            "folder_name": folder_name,
            "title": title or entry.get("title", ""),
            "sources": sorted(list(sources)),
            "updated_at": now_str(),
        }
        sid = extract_x_status_id(existing_key)
        if sid:
            self.status_id_index[sid] = existing_key

    def save(self) -> None:
        pf_tmp = f"{self.processed_files_path}.tmp"
        with open(pf_tmp, "w", encoding="utf-8") as f:
            json.dump(self.processed_files, f, ensure_ascii=False, indent=2)
        os.replace(pf_tmp, self.processed_files_path)

        ur_tmp = f"{self.url_registry_path}.tmp"
        with open(ur_tmp, "w", encoding="utf-8") as f:
            json.dump(self.url_registry, f, ensure_ascii=False, indent=2)
        os.replace(ur_tmp, self.url_registry_path)

    def append_journal(self, record: Dict[str, Any]) -> None:
        with open(self.progress_journal_path, "a", encoding="utf-8") as jf:
            jf.write(json.dumps(record, ensure_ascii=False) + "\n")
            jf.flush()

    def replay_journal_onto_queue(self, queue: List[Dict[str, Any]]) -> int:
        if not os.path.isfile(self.progress_journal_path):
            return 0
        q_by_key: Dict[str, Dict[str, Any]] = {
            x["key"]: x for x in queue if isinstance(x, dict) and x.get("key")
        }
        replayed = 0
        try:
            with open(self.progress_journal_path, "r", encoding="utf-8") as jf:
                for line in jf:
                    s = line.strip()
                    if not s:
                        continue
                    try:
                        rec = json.loads(s)
                    except Exception:
                        continue
                    key = rec.get("key")
                    status = rec.get("status")
                    folder_name = rec.get("folder_name", "")
                    if not key or not status:
                        continue
                    if key in q_by_key:
                        q_by_key[key]["status"] = status
                        if folder_name:
                            q_by_key[key]["result_folder"] = folder_name
                        if rec.get("error"):
                            q_by_key[key]["error"] = rec["error"]
                    if status == "completed" and folder_name:
                        self.register_completed(
                            key=key,
                            folder_name=folder_name,
                            source_platform=rec.get("source_platform", ""),
                            title=rec.get("title", ""),
                        )
                    replayed += 1
        except Exception:
            pass
        return replayed

    def clear_journal(self) -> None:
        if os.path.isfile(self.progress_journal_path):
            try:
                os.remove(self.progress_journal_path)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# 1. 初始化与历史迁移 (init-and-migrate)
# ---------------------------------------------------------------------------

def split_raw_frontmatter(md_text: str) -> Tuple[str, str]:
    """返回 (含分隔符的原始 frontmatter 头, 正文)。无 frontmatter 时前者为空串。"""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", md_text, re.DOTALL)
    if m:
        return md_text[:m.end()], md_text[m.end():]
    return "", md_text


def parse_frontmatter(md_text: str) -> Tuple[Dict[str, str], str]:
    fm: Dict[str, str] = {}
    raw_header, body = split_raw_frontmatter(md_text)
    if raw_header:
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n", raw_header, re.DOTALL)
        if m:
            for line in m.group(1).splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    fm[k.strip()] = v.strip().strip('"').strip("'")
    return fm, body


def scan_and_register_result_folder(db: HamsterDB, folder_path: str) -> Optional[str]:
    folder_name = os.path.basename(folder_path.rstrip("/"))
    if not os.path.isdir(folder_path):
        return None

    files = os.listdir(folder_path)
    md_file = None
    json_file = None
    for f in files:
        if f.endswith(".md"):
            if f.startswith(folder_name) or md_file is None:
                md_file = f
        elif f == "metadata.info.json" or f.endswith(".json"):
            json_file = f

    source_url = ""
    title = folder_name
    if md_file:
        try:
            with open(os.path.join(folder_path, md_file), "r", encoding="utf-8") as mf:
                content = mf.read()
            fm, body = parse_frontmatter(content)
            source_url = fm.get("source") or fm.get("source_url") or ""
            title = fm.get("title") or title
            if not source_url:
                m_orig = re.search(r"\*\*Original URL\*\*:\s*(https?://[^\s\n]+)", body)
                if m_orig:
                    source_url = m_orig.group(1)
        except Exception:
            pass

    if not source_url and json_file:
        try:
            with open(os.path.join(folder_path, json_file), "r", encoding="utf-8") as jf:
                meta = json.load(jf)
            source_url = meta.get("webpage_url") or meta.get("url") or ""
            if title == folder_name:
                title = meta.get("title") or title
        except Exception:
            pass

    # 如果从文件夹名能提取出 19 位推文 ID 兜底
    key = canonicalize_url(source_url) if source_url else ""
    if not key:
        m_id = re.search(r"(\d{18,20})$", folder_name)
        if m_id:
            key = f"x_status:{m_id.group(1)}"
        else:
            key = f"folder:{folder_name}"

    db.register_completed(
        key=key,
        folder_name=folder_name,
        source_platform="legacy_inbox",
        title=title,
    )
    return key


def cmd_init_and_migrate(args: argparse.Namespace) -> None:
    db = HamsterDB(args.den_root)
    migrated_count = 0

    if args.migrate_from and os.path.isdir(args.migrate_from):
        src_root = os.path.abspath(os.path.expanduser(args.migrate_from))
        for item in sorted(os.listdir(src_root)):
            src_item_path = os.path.join(src_root, item)
            if not os.path.isdir(src_item_path) or item.startswith("."):
                continue
            dest_item_path = os.path.join(db.result_dir, item)
            if not os.path.exists(dest_item_path):
                shutil.move(src_item_path, dest_item_path)
                migrated_count += 1

    # 扫描 03-result 下所有目录并写入 02-db/url_registry.json
    registered_count = 0
    for item in sorted(os.listdir(db.result_dir)):
        item_path = os.path.join(db.result_dir, item)
        if os.path.isdir(item_path) and not item.startswith("."):
            if scan_and_register_result_folder(db, item_path):
                registered_count += 1

    db.save()
    print(json.dumps({
        "status": "ok",
        "den_root": db.den_root,
        "migrated_folders": migrated_count,
        "total_registered_in_02_db": len(db.url_registry),
        "result_folders_scanned": registered_count,
    }, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# 2. 解析 01-ingest 的三种数据源 (scan)
# ---------------------------------------------------------------------------

def parse_x_export_json(filepath: str, rel_source: str) -> List[Dict[str, Any]]:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        return []

    # 先按 id 建立索引，识别同一批里的自回复（如作者在下一条推文补充提示词）
    by_id: Dict[str, Dict[str, Any]] = {}
    reply_children: Dict[str, List[Dict[str, Any]]] = {}
    for row in data:
        if isinstance(row, dict) and row.get("id"):
            tid = str(row["id"])
            by_id[tid] = row

    merged_child_ids: Set[str] = set()
    for tid, row in by_id.items():
        parent_id = str(row.get("in_reply_to") or "")
        if parent_id and parent_id in by_id:
            if row.get("screen_name") == by_id[parent_id].get("screen_name"):
                reply_children.setdefault(parent_id, []).append(row)
                merged_child_ids.add(tid)

    items: List[Dict[str, Any]] = []
    for row in data:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        tid = str(row["id"])
        if tid in merged_child_ids:
            continue

        screen_name = row.get("screen_name") or "unknown"
        name = row.get("name") or screen_name
        raw_url = row.get("url") or f"https://x.com/{screen_name}/status/{tid}"
        c_url = canonicalize_url(raw_url)
        full_text = html.unescape(row.get("full_text") or "")

        media_list = list(row.get("media") or [])
        # 如果有同作者的自回复线程（例如在回复里发了提示词），合并正文和媒体
        if tid in reply_children:
            for child in reply_children[tid]:
                child_text = html.unescape(child.get("full_text") or "")
                if child_text:
                    full_text = f"{full_text}\n\n---\n**[同作者补充回复 ({child.get('id')})]**\n{child_text}"
                for cm in (child.get("media") or []):
                    media_list.append(cm)

        # 清理文本末尾仅用于挂载图片/视频的 t.co 短链
        media_tco_urls = {m.get("url") for m in media_list if isinstance(m, dict) and m.get("url")}
        clean_text = full_text
        for mu in media_tco_urls:
            clean_text = clean_text.replace(mu, "").strip()

        # 生成简短标题
        first_line = clean_text.splitlines()[0].strip() if clean_text else ""
        short_title = sanitize_filename(f"{name} (@{screen_name}) - {first_line}" if first_line else f"{name} (@{screen_name}) {tid}", max_len=60)

        direct_media = []
        for idx, m in enumerate(media_list, start=1):
            if not isinstance(m, dict):
                continue
            orig = m.get("original") or m.get("thumbnail")
            mtype = m.get("type", "photo")
            if orig:
                direct_media.append({
                    "url": orig,
                    "type": "video" if mtype in ("video", "animated_gif") else "image",
                    "index": idx,
                })

        items.append({
            "key": c_url,
            "url": c_url,
            "target_type": "x",
            "source_platform": "x_export",
            "source_file": rel_source,
            "item_id": tid,
            "category": "X喜欢",
            "timestamp_hour": format_hour_stamp(row.get("created_at", "")),
            "created_at": row.get("created_at", ""),
            "author": f"{name} (@{screen_name})",
            "title": short_title,
            "content": clean_text,
            "user_note": "",
            "direct_media": direct_media,
            "raw_metadata": row,
        })

    return items


def parse_discord_export_json(filepath: str, rel_source: str) -> List[Dict[str, Any]]:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
        return []

    messages = data["messages"]
    url_pattern = re.compile(r"https?://[^\s<>\"\'\)\]]+")

    # 第一遍：将消息解析为中间列表，支持「先发链接、5 分钟内紧跟纯文字锐评」自动合并
    parsed_msgs: List[Dict[str, Any]] = []
    for msg in messages:
        if not isinstance(msg, dict) or msg.get("isSystem"):
            continue
        content = (msg.get("content") or "").strip()
        attachments = msg.get("attachments") or []
        embeds = msg.get("embeds") or []
        ts_str = msg.get("timestamp") or ""

        urls = url_pattern.findall(content)
        # 剥离 URL 后的文字作为 user_note
        note_text = content
        for u in urls:
            note_text = note_text.replace(u, "")
        note_text = note_text.strip()

        # 解析时间戳用于计算相邻消息间隔
        dt_val = None
        if ts_str:
            try:
                dt_val = datetime.datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            except Exception:
                dt_val = None

        # 如果当前消息「无 URL、无附件」，且上一条消息有 URL，且时间间隔 <= 300 秒，则合并为上一条的 user_note
        if not urls and not attachments and note_text and parsed_msgs:
            prev = parsed_msgs[-1]
            if prev["urls"] and prev["dt"] and dt_val:
                diff_sec = abs((dt_val - prev["dt"]).total_seconds())
                if diff_sec <= 300:
                    if prev["user_note"]:
                        prev["user_note"] += f"\n{note_text}"
                    else:
                        prev["user_note"] = note_text
                    continue

        parsed_msgs.append({
            "msg": msg,
            "urls": urls,
            "user_note": note_text,
            "attachments": attachments,
            "embeds": embeds,
            "ts_str": ts_str,
            "dt": dt_val,
        })

    items: List[Dict[str, Any]] = []
    for pm in parsed_msgs:
        msg = pm["msg"]
        msg_id = str(msg.get("id", ""))
        urls = pm["urls"]
        user_note = pm["user_note"]
        embeds = pm["embeds"]
        attachments = pm["attachments"]
        hour_stamp = format_hour_stamp(pm["ts_str"])

        # 建立 embed preview 图片映射
        embed_map: Dict[str, Dict[str, Any]] = {}
        for emb in embeds:
            if isinstance(emb, dict) and emb.get("url"):
                embed_map[canonicalize_url(emb["url"])] = emb

        if urls:
            # 一条消息里有多个链接时，拆分为独立的仓鼠项目，共享 user_note
            for idx, raw_u in enumerate(urls, start=1):
                c_url = canonicalize_url(raw_u)
                t_type = classify_url_type(c_url)
                emb = embed_map.get(c_url) or (embeds[0] if len(embeds) == 1 and isinstance(embeds[0], dict) else {})

                direct_media = []
                emb_img = emb.get("imageUrl") or emb.get("thumbnailUrl") if isinstance(emb, dict) else ""
                # 排除无意义的固定占位图（如 arxiv 通用 logo，除非没有别的）
                if emb_img and "arxiv-logo" not in emb_img and "jf.x.com/images/media-preview" not in emb_img:
                    direct_media.append({
                        "url": emb_img,
                        "type": "image",
                        "role": "og_cover",
                        "index": 1,
                    })
                for att_i, att in enumerate(attachments, start=1):
                    att_url = att.get("url") if isinstance(att, dict) else ""
                    if att_url:
                        direct_media.append({
                            "url": att_url,
                            "type": "image",
                            "role": "attachment",
                            "index": att_i + 1,
                        })

                sid = extract_x_status_id(c_url)
                if sid:
                    slug_id = sid
                else:
                    p_u = urllib.parse.urlparse(c_url)
                    host_clean = p_u.netloc.lower()
                    if host_clean.startswith("www."):
                        host_clean = host_clean[4:]
                    path_clean = urllib.parse.unquote(p_u.path.strip("/")).replace("/", "-")
                    if host_clean == "github.com":
                        slug_id = sanitize_filename(path_clean, max_len=45)
                    elif path_clean:
                        slug_id = sanitize_filename(f"{host_clean}-{path_clean}", max_len=45)
                    else:
                        slug_id = sanitize_filename(host_clean, max_len=45)

                items.append({
                    "key": c_url,
                    "url": c_url,
                    "target_type": t_type,
                    "source_platform": "discord",
                    "source_file": rel_source,
                    "item_id": slug_id,
                    "category": "Discord",
                    "timestamp_hour": hour_stamp,
                    "created_at": pm["ts_str"],
                    "author": (msg.get("author") or {}).get("username", "cafe3310"),
                    "title": (emb.get("title") if isinstance(emb, dict) else "") or slug_id,
                    "content": (emb.get("description") if isinstance(emb, dict) else "") or "",
                    "user_note": user_note,
                    "direct_media": direct_media,
                    "raw_metadata": msg,
                })
        elif attachments or user_note:
            # 纯文字或纯本地图片消息
            key = f"discord_msg:{msg_id}"
            direct_media = []
            for att_i, att in enumerate(attachments, start=1):
                att_url = att.get("url") if isinstance(att, dict) else ""
                if att_url:
                    direct_media.append({
                        "url": att_url,
                        "type": "image",
                        "role": "attachment",
                        "index": att_i,
                    })
            items.append({
                "key": key,
                "url": "",
                "target_type": "note",
                "source_platform": "discord",
                "source_file": rel_source,
                "item_id": msg_id,
                "category": "Discord",
                "timestamp_hour": hour_stamp,
                "created_at": pm["ts_str"],
                "author": (msg.get("author") or {}).get("username", "cafe3310"),
                "title": sanitize_filename(user_note[:40] if user_note else f"Discord-{msg_id}", max_len=50),
                "content": user_note,
                "user_note": "",
                "direct_media": direct_media,
                "raw_metadata": msg,
            })

    return items


_URL_RE = re.compile(r"https?://[^\s<>\"\'\)\]`]+")


_NOTE_HEADER_RE = re.compile(r"^[-*]\s*Note\b")
_TS_HEADER_RE = re.compile(r"^(?:\*\*)?0001-01-01T\d{2}:\d{2}:\d{2}[^*\n]*(?:\*\*)?\s*$")
_SOURCE_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?[Ss]ource:\s*(.*)$")


def split_inbox_blocks(body: str) -> List[str]:
    """按顶级条目边界切分每日 Inbox 日志，保留提示词正文中内嵌的 `---` 分隔线。"""
    lines = body.splitlines()
    chunks: List[List[str]] = []
    cur: List[str] = []

    def next_nonempty_line(start_idx: int) -> str:
        for j in range(start_idx, len(lines)):
            s = lines[j].strip()
            if s:
                return s
        return ""

    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()

        if _NOTE_HEADER_RE.match(s) or _TS_HEADER_RE.match(s):
            if cur and any(x.strip() for x in cur):
                chunks.append(cur)
                cur = []
            cur.append(line)
            i += 1
            continue

        if s == "---":
            nxt = next_nonempty_line(i + 1)
            cur_nonempty = [l.strip() for l in cur if l.strip()]
            first_cur = cur_nonempty[0] if cur_nonempty else ""
            cur_is_structured = bool(first_cur) and (
                bool(_NOTE_HEADER_RE.match(first_cur))
                or (
                    bool(_TS_HEADER_RE.match(first_cur))
                    and any(_SOURCE_LINE_RE.match(l) for l in cur_nonempty[1:6])
                )
            )
            nxt_is_entry_start = bool(
                not nxt
                or _NOTE_HEADER_RE.match(nxt)
                or _TS_HEADER_RE.match(nxt)
                or nxt.startswith("![[")
                or re.match(r"^https?://", nxt)
                or re.match(r"^\[.*\]\(https?://", nxt)
                or re.match(r"^[Ss]ource:", nxt)
            )
            if cur_is_structured:
                should_split = nxt_is_entry_start
            else:
                is_prompt_section = bool(re.match(r"^(?:#{1,6}\s+|工作流程|读者与风格|```)", nxt))
                has_prompt_heading = any(
                    re.search(r"^(?:#{1,6}\s+|工作流程|读者与风格)", l.strip())
                    for l in cur
                )
                should_split = nxt_is_entry_start or (
                    not is_prompt_section and len(cur) > 0 and not has_prompt_heading
                )

            if should_split:
                if cur and any(x.strip() for x in cur):
                    chunks.append(cur)
                    cur = []
                i += 1
                continue

        cur.append(line)
        i += 1

    if cur and any(x.strip() for x in cur):
        chunks.append(cur)

    cleaned: List[str] = []
    for ch in chunks:
        while ch and ch[-1].strip() in ("", "---"):
            ch.pop()
        while ch and ch[0].strip() in ("", "---"):
            ch.pop(0)
        if ch:
            cleaned.append("\n".join(ch))
    return cleaned


def extract_inbox_block(raw_block: str, filename_base: str, b_idx: int) -> Optional[Dict[str, Any]]:
    """解析每日 Inbox Log 单个顶级块，提取 Note/time/source 结构标记、规范化 URL、正文与本地嵌入。"""
    block = raw_block.strip()
    if not block:
        return None

    marker_cat = "Inbox"
    m_marker = re.search(r"#Marker-(?:待下载-|下载中-|已下载-|收集-)?([^\s\n]+)", block)
    if m_marker:
        marker_cat = m_marker.group(1).split("-")[0] or "Inbox"

    has_note_header = False
    has_time_field = False
    has_source_field = False
    block_time_raw = filename_base
    source_raw_parts: List[str] = []
    legacy_source_raw = ""

    lines = block.splitlines()
    clean_lines: List[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        sline = line.strip()

        if _NOTE_HEADER_RE.match(sline):
            has_note_header = True
            i += 1
            continue

        m_time = re.match(r"^\s*[-*]\s*time:\s*`?\s*([^`\n]+?)\s*`?\s*$", line)
        if m_time:
            has_time_field = True
            block_time_raw = m_time.group(1).strip()
            i += 1
            continue

        m_note_src = re.match(r"^\s*[-*]\s*[Ss]ource:\s*(.*)$", line)
        if m_note_src:
            has_source_field = True
            rest = m_note_src.group(1).strip()
            if rest.startswith("`") and rest.count("`") == 1:
                source_raw_parts.append(rest[1:])
                i += 1
                while i < len(lines):
                    nxt_line = lines[i]
                    if "`" in nxt_line:
                        before_bt = nxt_line.split("`", 1)[0]
                        if before_bt.strip():
                            source_raw_parts.append(before_bt)
                        i += 1
                        break
                    source_raw_parts.append(nxt_line)
                    i += 1
                continue
            source_raw_parts.append(rest.strip("`").strip())
            i += 1
            continue

        if _TS_HEADER_RE.match(sline):
            i += 1
            continue

        m_legacy_src = re.match(r"^\s*[Ss]ource:\s*(.*)$", line)
        if m_legacy_src:
            legacy_source_raw = m_legacy_src.group(1).strip()
            i += 1
            continue

        clean_lines.append(line)
        i += 1

    hour_stamp = format_hour_stamp(block_time_raw)
    clean_body = "\n".join(clean_lines).strip()
    local_embeds = re.findall(r"!\[\[([^\]]+)\]\]", clean_body)

    source_raw = "\n".join(source_raw_parts).strip() or legacy_source_raw
    explicit_source = extract_valid_url(source_raw)

    body_urls: List[str] = []
    for raw_u in _URL_RE.findall(clean_body):
        cu = extract_valid_url(raw_u)
        if cu and cu not in body_urls:
            body_urls.append(cu)

    source_inline_urls: List[str] = []
    for raw_u in _URL_RE.findall(source_raw):
        cu = extract_valid_url(raw_u)
        if cu and cu not in source_inline_urls:
            source_inline_urls.append(cu)

    urls: List[str] = []
    for cand in ([explicit_source] if explicit_source else []) + body_urls + source_inline_urls:
        if cand and cand not in urls:
            urls.append(cand)

    return {
        "raw_block": block,
        "is_note_format": has_note_header and has_time_field and has_source_field,
        "marker_cat": marker_cat,
        "block_time_raw": block_time_raw,
        "hour_stamp": hour_stamp,
        "clean_body": clean_body,
        "local_embeds": local_embeds,
        "explicit_source": explicit_source,
        "urls": urls,
        "note_key": f"inbox_note:{text_sha256(clean_body or str(local_embeds))}" if (clean_body or local_embeds) else "",
        "b_idx": b_idx,
    }


def parse_obsidian_markdown(filepath: str, rel_source: str) -> List[Dict[str, Any]]:
    with open(filepath, "r", encoding="utf-8") as f:
        text = f.read()

    fm, body = parse_frontmatter(text)
    filename_base = os.path.splitext(os.path.basename(filepath))[0]

    # 情况 A：单篇 Web Clipper 剪藏文章（Frontmatter 中直接带有 source / url）
    fm_source = fm.get("source") or fm.get("url") or fm.get("source_url")
    if fm_source:
        c_url = canonicalize_url(fm_source)
        created_str = fm.get("date created") or fm.get("created") or filename_base
        hour_stamp = format_hour_stamp(created_str)
        title = fm.get("title") or filename_base
        md_imgs = re.findall(r"!\[[^\]]*\]\((https?://[^\s\)]+)\)", body)
        local_embeds = re.findall(r"!\[\[([^\]]+)\]\]", body)
        direct_media = [{"url": u, "type": "image", "role": "inline", "index": i + 1} for i, u in enumerate(md_imgs)]
        return [{
            "key": c_url,
            "url": c_url,
            "target_type": "clipped_article",
            "source_platform": "obsidian_clip",
            "source_file": rel_source,
            "item_id": sanitize_filename(title, max_len=45),
            "category": "剪藏",
            "timestamp_hour": hour_stamp,
            "created_at": created_str,
            "author": fm.get("author", ""),
            "title": title,
            "content": body.strip(),
            "user_note": "",
            "direct_media": direct_media,
            "local_embeds": local_embeds,
        }]

    # 情况 B：每日 Inbox Log（仅识别带有效 URL 的 Note / time / source 结构化条目，跳过纯文字/图片随笔）
    blocks = split_inbox_blocks(body)
    items: List[Dict[str, Any]] = []

    for b_idx, raw_block in enumerate(blocks, start=1):
        parsed = extract_inbox_block(raw_block, filename_base, b_idx)
        if not parsed or not parsed["is_note_format"]:
            continue

        urls = parsed["urls"]
        if not urls:
            continue

        clean_body = parsed["clean_body"]
        local_embeds = parsed["local_embeds"]
        primary_u = urls[0]
        t_type = classify_url_type(primary_u)
        sid = extract_x_status_id(primary_u)
        item_id = sid or sanitize_filename(
            urllib.parse.urlparse(primary_u).path.strip("/").replace("/", "-") or f"{filename_base}-{b_idx}",
            max_len=40,
        )
        note_or_body = clean_body
        if note_or_body and extract_valid_url(note_or_body.strip()) in urls:
            note_or_body = ""
        items.append({
            "key": primary_u,
            "url": primary_u,
            "target_type": t_type,
            "source_platform": "obsidian_inbox",
            "source_file": rel_source,
            "item_id": item_id,
            "category": parsed["marker_cat"],
            "timestamp_hour": parsed["hour_stamp"],
            "created_at": parsed["block_time_raw"],
            "author": "",
            "title": sanitize_filename(note_or_body.splitlines()[0][:40] if note_or_body else item_id, max_len=50),
            "content": note_or_body,
            "user_note": "",
            "direct_media": [],
            "local_embeds": local_embeds,
        })

    return items


def detect_and_parse_ingest_file(filepath: str, rel_source: str) -> List[Dict[str, Any]]:
    ext = os.path.splitext(filepath)[1].lower()
    if ext == ".json":
        with open(filepath, "r", encoding="utf-8") as f:
            head = f.read(2048).lstrip()
        if head.startswith("["):
            return parse_x_export_json(filepath, rel_source)
        elif head.startswith("{"):
            return parse_discord_export_json(filepath, rel_source)
    elif ext == ".md":
        return parse_obsidian_markdown(filepath, rel_source)
    return []


def cmd_scan(args: argparse.Namespace) -> None:
    db = HamsterDB(args.den_root)

    # 加载现有 pending_queue 中尚未完成的项（含 pending / partial / failed）
    existing_queue: List[Dict[str, Any]] = []
    if os.path.isfile(db.pending_queue_path) and not args.reset_queue:
        try:
            loaded = load_queue_file(db.pending_queue_path)
            if isinstance(loaded, list):
                db.replay_journal_onto_queue(loaded)
                db.clear_journal()
                existing_queue = [
                    x for x in loaded
                    if isinstance(x, dict) and x.get("status") in ("pending", "partial", "failed")
                ]
        except Exception:
            existing_queue = []

    queued_by_key: Dict[str, Dict[str, Any]] = {x["key"]: x for x in existing_queue if x.get("key")}

    new_files_scanned = 0
    skipped_unchanged_files = 0
    already_completed_hits = 0
    newly_queued_count = 0
    merged_in_queue_count = 0

    for root, dirs, files in os.walk(db.ingest_dir):
        dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
        for fname in sorted(files):
            if fname.startswith(".") or not fname.lower().endswith((".json", ".md")):
                continue
            fpath = os.path.join(root, fname)
            rel_path = os.path.relpath(fpath, db.ingest_dir)
            f_hash = file_sha256(fpath)

            prev_rec = db.processed_files.get(rel_path)
            if prev_rec and prev_rec.get("sha256") == f_hash and not args.force_rescan:
                skipped_unchanged_files += 1
                continue

            new_files_scanned += 1
            parsed_items = detect_and_parse_ingest_file(fpath, rel_path)

            for item in parsed_items:
                key = item["key"]
                existing_db_key = db.lookup_key(key)
                if existing_db_key and db.url_registry[existing_db_key].get("status") == "completed":
                    already_completed_hits += 1
                    # 如果新来源（如 Discord）补充了 user_note，记录到已有注册信息中
                    if item.get("user_note"):
                        db.url_registry[existing_db_key]["user_note"] = item["user_note"]
                    sources = set(db.url_registry[existing_db_key].get("sources", []))
                    sources.add(item["source_platform"])
                    db.url_registry[existing_db_key]["sources"] = sorted(list(sources))
                    continue

                # 检查是否已在本次待处理队列中（如同一条推文既在 X Likes 里，又在 Discord 里）
                sid = extract_x_status_id(key)
                match_q_key = key if key in queued_by_key else None
                if not match_q_key and sid:
                    for qk in queued_by_key:
                        if extract_x_status_id(qk) == sid:
                            match_q_key = qk
                            break

                if match_q_key:
                    q_item = queued_by_key[match_q_key]
                    merged_in_queue_count += 1
                    # 合并优势字段：X Export 有高清 direct_media 和完整正文；Discord 有 user_note
                    if item.get("user_note") and not q_item.get("user_note"):
                        q_item["user_note"] = item["user_note"]
                    if item["source_platform"] == "x_export":
                        q_item["direct_media"] = item.get("direct_media") or q_item.get("direct_media")
                        q_item["content"] = item.get("content") or q_item.get("content")
                        q_item["author"] = item.get("author") or q_item.get("author")
                        q_item["title"] = item.get("title") or q_item.get("title")
                        q_item["raw_metadata"] = item.get("raw_metadata") or q_item.get("raw_metadata")
                    elif len(item.get("content", "")) > len(q_item.get("content", "")):
                        q_item["content"] = item["content"]
                    continue

                item["status"] = "pending"
                queued_by_key[key] = item
                newly_queued_count += 1

            # 在 scan 阶段标记该文件已扫描入队
            db.processed_files[rel_path] = {
                "sha256": f_hash,
                "scanned_at": now_str(),
                "extracted_items": len(parsed_items),
            }

    final_queue = list(queued_by_key.values())
    dump_queue_file(final_queue, db.pending_queue_path)

    db.save()

    # 按类型统计待处理队列
    by_type: Dict[str, int] = {}
    for x in final_queue:
        t = x.get("target_type", "unknown")
        by_type[t] = by_type.get(t, 0) + 1

    print(json.dumps({
        "status": "ok",
        "new_or_changed_files_scanned": new_files_scanned,
        "skipped_unchanged_files": skipped_unchanged_files,
        "already_in_02_db_skipped": already_completed_hits,
        "merged_cross_platform_duplicates": merged_in_queue_count,
        "newly_queued_items": newly_queued_count,
        "total_pending_in_queue": len(final_queue),
        "pending_by_type": by_type,
        "queue_file": db.pending_queue_path,
    }, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# 3. 内容与多媒体本地化引擎 (process)
# ---------------------------------------------------------------------------

BACKOFF_DELAYS = (2, 4, 8, 16)
_CLI_SCRAPE_SEMAPHORE = threading.Semaphore(1)


def urlopen_with_retry(
    req: urllib.request.Request,
    timeout: int = 25,
) -> Tuple[bytes, Dict[str, str], str]:
    """发起 HTTP 请求；遇到 429/5xx 限流或瞬时网络抖动时按 2-4-8-16s 指数退避等待后重试。"""
    last_err: Optional[Exception] = None
    for attempt in range(len(BACKOFF_DELAYS) + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                headers = {k.lower(): v for k, v in resp.headers.items()}
                final_url = resp.geturl()
                return data, headers, final_url
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (429, 500, 502, 503, 504) and attempt < len(BACKOFF_DELAYS):
                wait_s = BACKOFF_DELAYS[attempt]
                print(
                    f"  [RateLimit {e.code}] {req.full_url} 触发限流/服务端异常，等待 {wait_s}s 后第 {attempt + 1} 次重试...",
                    file=sys.stderr,
                    flush=True,
                )
                time.sleep(wait_s)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
            last_err = e
            if attempt < len(BACKOFF_DELAYS):
                wait_s = BACKOFF_DELAYS[attempt]
                print(
                    f"  [NetRetry] {req.full_url} 网络异常 ({e})，等待 {wait_s}s 后第 {attempt + 1} 次重试...",
                    file=sys.stderr,
                    flush=True,
                )
                time.sleep(wait_s)
                continue
            raise
        except Exception as e:
            last_err = e
            raise
    if last_err:
        raise last_err
    raise RuntimeError("urlopen_with_retry failed")


def safe_iri_to_uri(url: str) -> str:
    """将可能包含中文或非 ASCII 字符的 URL 安全编码为标准 URI，避免 urllib 抛出 UnicodeEncodeError。"""
    try:
        p = urllib.parse.urlsplit(url)
        path = urllib.parse.quote(urllib.parse.unquote(p.path), safe="/:@!$&'()*+,;=-._~")
        query = urllib.parse.quote_plus(urllib.parse.unquote_plus(p.query), safe="=&:@!$'()*+,;-._~")
        return urllib.parse.urlunsplit((p.scheme, p.netloc, path, query, p.fragment))
    except Exception:
        return url


def _find_existing_downloaded_file(dest_path: str) -> Optional[str]:
    """检查目标文件（或同前缀不同自适应扩展名的已完成文件）是否已存在且非空。"""
    if os.path.isfile(dest_path) and os.path.getsize(dest_path) > 0:
        return dest_path
    parent_dir = os.path.dirname(dest_path)
    base_name = os.path.splitext(os.path.basename(dest_path))[0]
    if not os.path.isdir(parent_dir):
        return None
    for fname in os.listdir(parent_dir):
        if fname.endswith(".part"):
            continue
        f_base, f_ext = os.path.splitext(fname)
        if f_base == base_name and f_ext.lower() in (IMAGE_EXTS | VIDEO_EXTS):
            full_p = os.path.join(parent_dir, fname)
            if os.path.isfile(full_p) and os.path.getsize(full_p) > 0:
                return full_p
    return None


def http_download_ex(
    url: str,
    dest_path: str,
    referer: Optional[str] = None,
    timeout: int = 35,
) -> Tuple[Optional[str], str]:
    """
    支持文件级跳过、.part 字节级断点续传 (Range) 与 2-4-8-16s 指数退避重试的下载器。
    返回 (saved_path, status_tag)，其中 status_tag 可为:
      - "cached": 已存在非空成品文件，直接跳过
      - "ok": 下载成功
      - "http_404" / "http_403" / "http_410": 远端媒体永久失效
      - "transient_error": 网络超时、连接中断或限流重试耗尽
    """
    existing = _find_existing_downloaded_file(dest_path)
    if existing:
        return existing, "cached"

    part_path = f"{dest_path}.part"
    safe_url = safe_iri_to_uri(url)

    for attempt in range(len(BACKOFF_DELAYS) + 1):
        existing_bytes = os.path.getsize(part_path) if os.path.isfile(part_path) else 0
        headers = {"User-Agent": USER_AGENT}
        if referer:
            headers["Referer"] = safe_iri_to_uri(referer)
        if existing_bytes > 0:
            headers["Range"] = f"bytes={existing_bytes}-"

        req = urllib.request.Request(safe_url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = getattr(resp, "status", 200) or 200
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                ctype = (resp_headers.get("content-type") or "").split(";")[0].strip().lower()

                mode = "ab" if (status_code == 206 and existing_bytes > 0) else "wb"
                with open(part_path, mode) as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)

            base, ext = os.path.splitext(dest_path)
            if not ext or ext.lower() not in (IMAGE_EXTS | VIDEO_EXTS):
                ext_map = {
                    "image/jpeg": ".jpg",
                    "image/png": ".png",
                    "image/webp": ".webp",
                    "image/gif": ".gif",
                    "image/svg+xml": ".svg",
                    "video/mp4": ".mp4",
                    "video/webm": ".webm",
                }
                ext = ext_map.get(ctype, ext or ".jpg")
                dest_path = base + ext

            if os.path.isfile(part_path) and os.path.getsize(part_path) > 0:
                os.replace(part_path, dest_path)
                return dest_path, "ok"
        except urllib.error.HTTPError as e:
            if e.code == 416 and os.path.isfile(part_path):
                # Range 越界，清理残留 .part 重新下载
                try:
                    os.remove(part_path)
                except Exception:
                    pass
                continue
            if e.code in (403, 404, 410):
                print(f"  [MediaGone {e.code}] 远端媒体已失效 {url}", file=sys.stderr)
                return None, f"http_{e.code}"
            if e.code in (429, 500, 502, 503, 504) and attempt < len(BACKOFF_DELAYS):
                wait_s = BACKOFF_DELAYS[attempt]
                print(
                    f"  [RateLimit {e.code}] 下载触发限流/服务端异常 {url}，等待 {wait_s}s 后第 {attempt + 1} 次断点续传...",
                    file=sys.stderr,
                    flush=True,
                )
                time.sleep(wait_s)
                continue
            print(f"  [Warn] HTTP 下载失败 ({e.code}) {url}: {e}", file=sys.stderr)
            return None, f"http_{e.code}"
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException) as e:
            if attempt < len(BACKOFF_DELAYS):
                wait_s = BACKOFF_DELAYS[attempt]
                cur_part = os.path.getsize(part_path) if os.path.isfile(part_path) else 0
                print(
                    f"  [NetResume] 下载中断 ({e}) {url} (已存 {cur_part} B)，等待 {wait_s}s 后第 {attempt + 1} 次续传...",
                    file=sys.stderr,
                    flush=True,
                )
                time.sleep(wait_s)
                continue
            print(f"  [Warn] HTTP 下载重试耗尽 {url}: {e}", file=sys.stderr)
            return None, "transient_error"
        except Exception as e:
            print(f"  [Warn] HTTP 下载异常 {url}: {e}", file=sys.stderr)
            return None, "transient_error"

    return None, "transient_error"


def http_download(url: str, dest_path: str, referer: Optional[str] = None, timeout: int = 35) -> Optional[str]:
    """兼容包装函数：成功返回本地路径，失败返回 None。"""
    saved, _ = http_download_ex(url, dest_path, referer=referer, timeout=timeout)
    return saved


def expand_tco_links_in_text(text: str) -> str:
    if not text or "https://t.co/" not in text:
        return text
    tco_urls = set(re.findall(r"https://t\.co/[A-Za-z0-9]+", text))
    for tco in tco_urls:
        try:
            req = urllib.request.Request(tco, headers={"User-Agent": USER_AGENT}, method="HEAD")
            with urllib.request.urlopen(req, timeout=10) as resp:
                real_url = resp.geturl()
            if real_url and real_url != tco:
                text = text.replace(tco, real_url)
        except Exception:
            pass
    return text


def fetch_github_repo_details(url: str, target_dir: str) -> Dict[str, Any]:
    """拉取 GitHub 仓库元数据与 README.md，并将 README 中的图片本地化至 target_dir。"""
    parsed = urllib.parse.urlparse(canonicalize_url(url))
    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        return {}
    owner, repo = parts[0], parts[1]

    info: Dict[str, Any] = {
        "owner": owner,
        "repo": repo,
        "full_name": f"{owner}/{repo}",
        "description": "",
        "stars": None,
        "language": "",
        "topics": [],
        "default_branch": "main",
        "readme_md": "",
        "downloaded_images": [],
    }

    # 1. 请求 GitHub API 获取仓库信息
    api_url = f"https://api.github.com/repos/{owner}/{repo}"
    try:
        req = urllib.request.Request(api_url, headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"})
        raw_api, _, _ = urlopen_with_retry(req, timeout=15)
        meta = json.loads(raw_api.decode("utf-8"))
        info["description"] = meta.get("description") or ""
        info["stars"] = meta.get("stargazers_count")
        info["language"] = meta.get("language") or ""
        info["topics"] = meta.get("topics") or []
        info["default_branch"] = meta.get("default_branch") or "main"
        with open(os.path.join(target_dir, "metadata.info.json"), "w", encoding="utf-8") as jf:
            json.dump({
                "title": f"{owner}/{repo}: {info['description']}" if info["description"] else f"{owner}/{repo}",
                "description": info["description"],
                "uploader": owner,
                "like_count": info["stars"],
                "webpage_url": url,
                "github_meta": meta,
            }, jf, ensure_ascii=False, indent=2)
    except Exception:
        pass

    # 2. 拉取 README.md
    branch_candidates = [info["default_branch"], "main", "master"]
    readme_text = ""
    used_branch = info["default_branch"]
    for br in branch_candidates:
        for rname in ("README.md", "readme.md", "README.MD"):
            raw_u = f"https://raw.githubusercontent.com/{owner}/{repo}/{br}/{rname}"
            try:
                req = urllib.request.Request(raw_u, headers={"User-Agent": USER_AGENT})
                raw_readme, _, _ = urlopen_with_retry(req, timeout=15)
                readme_text = raw_readme.decode("utf-8", errors="replace")
                if readme_text:
                    used_branch = br
                    break
            except Exception:
                continue
        if readme_text:
            break

    if not readme_text:
        return info

    # 3. 本地化 README 中的图片（排除 shields.io 等小徽章，只下载实质配图，最多 12 张）
    raw_base = f"https://raw.githubusercontent.com/{owner}/{repo}/{used_branch}/"

    def resolve_gh_img_url(raw_img: str) -> str:
        u = raw_img.strip()
        if u.startswith(("http://", "https://")):
            m_blob = re.match(r"^https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$", u)
            if m_blob:
                o, r, b, p = m_blob.groups()
                return f"https://raw.githubusercontent.com/{o}/{r}/{b}/{p}"
            return u
        return urllib.parse.urljoin(raw_base, u.lstrip("/"))

    # 收集 Markdown 图片 ![alt](src) 与 HTML <img src="...">
    img_candidates: List[Tuple[str, str]] = []
    for m in re.finditer(r"!\[[^\]]*\]\(([^\s\)]+)(?:\s+\"[^\"]*\")?\)", readme_text):
        orig_ref = m.group(1)
        img_candidates.append((m.group(0), orig_ref))
    for m in re.finditer(r"<img[^>]+src=[\"']([^\"']+)[\"'][^>]*>", readme_text, re.IGNORECASE):
        orig_ref = m.group(1)
        img_candidates.append((m.group(0), orig_ref))

    img_counter = 1
    replaced_map: Dict[str, str] = {}
    for full_token, orig_ref in img_candidates:
        if img_counter > 12:
            break
        if orig_ref in replaced_map:
            continue
        full_img_url = resolve_gh_img_url(orig_ref)
        if any(skip in full_img_url.lower() for skip in ("shields.io", "badge", "travis-ci", "codecov.io", "star-history.com")):
            continue
        parsed_img = urllib.parse.urlparse(full_img_url)
        ext = os.path.splitext(parsed_img.path)[1].lower()
        if ext not in IMAGE_EXTS:
            ext = ".png"
        dest_p = os.path.join(target_dir, f"readme_{img_counter:02d}{ext}")
        saved_p = http_download(full_img_url, dest_p, referer=url)
        if saved_p:
            fname = os.path.basename(saved_p)
            info["downloaded_images"].append(fname)
            replaced_map[full_token] = f"![[{fname}]]"
            img_counter += 1

    for token, embed_str in replaced_map.items():
        readme_text = readme_text.replace(token, embed_str)

    info["readme_md"] = readme_text
    return info


def fetch_arxiv_details(url: str, target_dir: str) -> Dict[str, Any]:
    """通过 arXiv API 或摘要页 HTML 提取论文标题、作者、日期与完整摘要。"""
    m = re.search(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5}(?:v\d+)?)", url)
    arxiv_id = m.group(1) if m else ""
    info: Dict[str, Any] = {
        "arxiv_id": arxiv_id,
        "title": "",
        "authors": [],
        "published": "",
        "summary": "",
    }
    if not arxiv_id:
        return info

    # 1. 尝试官方 export.arxiv.org Atom API
    api_url = f"http://export.arxiv.org/api/query?id_list={arxiv_id}"
    try:
        req = urllib.request.Request(api_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        entry = root.find("atom:entry", ns)
        if entry is not None:
            t_el = entry.find("atom:title", ns)
            s_el = entry.find("atom:summary", ns)
            p_el = entry.find("atom:published", ns)
            if t_el is not None and t_el.text:
                info["title"] = re.sub(r"\s+", " ", t_el.text).strip()
            if s_el is not None and s_el.text:
                info["summary"] = s_el.text.strip()
            if p_el is not None and p_el.text:
                info["published"] = p_el.text[:10]
            for a_el in entry.findall("atom:author/atom:name", ns):
                if a_el.text:
                    info["authors"].append(a_el.text.strip())
    except Exception:
        pass

    # 2. 若 API 未返回标题（例如远期或特殊编号），回退抓取 abs 页面 meta 标签
    if not info["title"]:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as resp:
                page_html = resp.read().decode("utf-8", errors="replace")
            m_t = re.search(r'<meta\s+name="citation_title"\s+content="([^"]+)"', page_html)
            if m_t:
                info["title"] = html.unescape(m_t.group(1)).strip()
            m_abs = re.search(r'<meta\s+name="citation_abstract"\s+content="([^"]+)"', page_html, re.DOTALL)
            if m_abs:
                info["summary"] = html.unescape(m_abs.group(1)).strip()
            authors = re.findall(r'<meta\s+name="citation_author"\s+content="([^"]+)"', page_html)
            if authors:
                info["authors"] = [html.unescape(a) for a in authors]
        except Exception:
            pass

    if info["title"] or info["summary"]:
        with open(os.path.join(target_dir, "metadata.info.json"), "w", encoding="utf-8") as jf:
            json.dump({
                "title": info["title"] or f"arXiv:{arxiv_id}",
                "description": info["summary"],
                "uploader": ", ".join(info["authors"][:5]),
                "webpage_url": url,
                "arxiv_meta": info,
            }, jf, ensure_ascii=False, indent=2)

    return info


def fetch_web_page_details(url: str, target_dir: str) -> Dict[str, Any]:
    """提取通用网页或个人网站标题、简介、OG 封面图与正文 Markdown，并本地化文内图片。"""
    info: Dict[str, Any] = {
        "title": "",
        "description": "",
        "og_image": "",
        "body_md": "",
        "downloaded_images": [],
    }

    # 1. 先抓取原始 HTML 解析 <title>、meta description 与 og:image
    html_path = os.path.join(target_dir, "_temp_page.html")
    page_html = ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw_bytes = resp.read()
            page_html = raw_bytes.decode("utf-8", errors="replace")
            with open(html_path, "wb") as hf:
                hf.write(raw_bytes)
    except Exception:
        pass

    if page_html:
        m_title = re.search(r"<title[^>]*>(.*?)</title>", page_html, re.IGNORECASE | re.DOTALL)
        if m_title:
            info["title"] = html.unescape(re.sub(r"\s+", " ", m_title.group(1))).strip()

        for pat in (
            r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:description["\']',
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']description["\']',
        ):
            m_desc = re.search(pat, page_html, re.IGNORECASE)
            if m_desc:
                info["description"] = html.unescape(m_desc.group(1)).strip()
                break

        for pat in (
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
            r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',
        ):
            m_og = re.search(pat, page_html, re.IGNORECASE)
            if m_og:
                og_u = html.unescape(m_og.group(1)).strip()
                info["og_image"] = urllib.parse.urljoin(url, og_u)
                break

    # 2. 尝试通过 markdown-new 或 pandoc 提取网页正文
    md_text = ""
    md_new_candidates = [
        os.path.expanduser("~/.gemini/config/skills/markdown-new/scripts/markdown_convert.py"),
        os.path.expanduser("~/.agents/skills/markdown-new/scripts/markdown_convert.py"),
    ]
    md_new_script = next((c for c in md_new_candidates if os.path.isfile(c)), None)
    temp_md = os.path.join(target_dir, "_temp_article.md")

    if md_new_script:
        proc = subprocess.run(
            [sys.executable, md_new_script, "convert", "--url", url, "--retain-images", "-o", temp_md],
            capture_output=True,
            text=True,
            timeout=35,
        )
        if proc.returncode == 0 and os.path.isfile(temp_md):
            with open(temp_md, "r", encoding="utf-8") as f:
                md_text = f.read().strip()

    if not md_text and os.path.isfile(html_path):
        subprocess.run(
            ["pandoc", "-f", "html", "-t", "gfm-raw_html", html_path, "-o", temp_md],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if os.path.isfile(temp_md):
            with open(temp_md, "r", encoding="utf-8") as f:
                md_text = f.read().strip()

    # 清理临时文件
    for tp in (html_path, temp_md):
        if os.path.isfile(tp):
            try:
                os.remove(tp)
            except Exception:
                pass

    # 3. 本地化正文中的远程图片（最多前 12 张）
    if md_text:
        img_Counter = 1
        url_map: Dict[str, str] = {}
        for m in re.finditer(r"!\[[^\]]*\]\((https?://[^\s\)]+)\)", md_text):
            if img_Counter > 12:
                break
            img_u = m.group(1).strip()
            if img_u in url_map:
                continue
            ext = os.path.splitext(urllib.parse.urlparse(img_u).path)[1].lower()
            if ext not in IMAGE_EXTS:
                ext = ".jpg"
            saved = http_download(img_u, os.path.join(target_dir, f"web_img_{img_Counter:02d}{ext}"), referer=url)
            if saved:
                fname = os.path.basename(saved)
                info["downloaded_images"].append(fname)
                url_map[img_u] = f"![[{fname}]]"
                img_Counter += 1

        for orig_u, embed_s in url_map.items():
            md_text = re.sub(r"!\[[^\]]*\]\(" + re.escape(orig_u) + r"\)", embed_s, md_text)

    info["body_md"] = md_text
    with open(os.path.join(target_dir, "metadata.info.json"), "w", encoding="utf-8") as jf:
        json.dump({
            "title": info["title"] or url,
            "description": info["description"] or (md_text[:300] if md_text else ""),
            "uploader": urllib.parse.urlparse(url).netloc,
            "webpage_url": url,
        }, jf, ensure_ascii=False, indent=2)

    return info


def run_cli_with_429_backoff(cmd: List[str], timeout: int = 90) -> subprocess.CompletedProcess:
    """运行 yt-dlp / gallery-dl 命令；若输出包含 429 Too Many Requests，按 2-4-8-16s 等待后重试。"""
    last_proc = None
    for attempt in range(len(BACKOFF_DELAYS) + 1):
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        last_proc = proc
        combined_out = f"{proc.stdout or ''}\n{proc.stderr or ''}"
        if proc.returncode != 0 and ("429" in combined_out or "Too Many Requests" in combined_out):
            if attempt < len(BACKOFF_DELAYS):
                wait_s = BACKOFF_DELAYS[attempt]
                print(
                    f"  [CLI RateLimit 429] {cmd[0]} 触发 429，等待 {wait_s}s 后第 {attempt + 1} 次重试...",
                    file=sys.stderr,
                    flush=True,
                )
                time.sleep(wait_s)
                continue
        return proc
    return last_proc  # type: ignore


def fetch_x_via_fxtwitter(url: str, target_dir: str) -> Tuple[str, str, Dict[str, Any]]:
    """通过 api.fxtwitter.com 快速获取单条 X 推文正文、作者与高清原图/视频直链并下载。"""
    m = re.search(r"(?:x\.com|twitter\.com)/([^/]+)/status/(\d+)", url)
    if not m:
        return "", "", {}
    user, sid = m.groups()
    api_url = f"https://api.fxtwitter.com/{user}/status/{sid}"
    try:
        req = urllib.request.Request(api_url, headers={"User-Agent": USER_AGENT})
        raw_bytes, _, _ = urlopen_with_retry(req, timeout=20)
        payload = json.loads(raw_bytes.decode("utf-8"))
        tweet = payload.get("tweet")
        if not isinstance(tweet, dict):
            return "", "", {}

        author_obj = tweet.get("author") or {}
        screen_name = author_obj.get("screen_name") or user
        author_name = author_obj.get("name") or screen_name
        text = tweet.get("text") or ""
        first_line = text.splitlines()[0].strip() if text else ""
        title = sanitize_filename(
            f"{author_name} (@{screen_name}) - {first_line}" if first_line else f"{author_name} (@{screen_name}) {sid}",
            max_len=60,
        )

        media_all = (tweet.get("media") or {}).get("all") or []
        for idx, m_item in enumerate(media_all, start=1):
            if not isinstance(m_item, dict):
                continue
            m_url = m_item.get("url") or ""
            if not m_url:
                continue
            m_type = m_item.get("type", "photo")
            if m_type in ("video", "gif"):
                dest_p = os.path.join(target_dir, f"{sid}_{idx:02d}.mp4")
            else:
                ext = os.path.splitext(urllib.parse.urlparse(m_url).path)[1].lower()
                if ext not in IMAGE_EXTS:
                    ext = ".jpg"
                dest_p = os.path.join(target_dir, f"{sid}_{idx:02d}{ext}")
            http_download_ex(m_url, dest_p, referer=url, timeout=60)

        meta = {
            "id": sid,
            "title": title,
            "description": text,
            "uploader": f"{author_name} (@{screen_name})",
            "like_count": tweet.get("likes"),
            "repost_count": tweet.get("retweets"),
            "webpage_url": url,
            "fxtwitter": tweet,
        }
        with open(os.path.join(target_dir, "metadata.info.json"), "w", encoding="utf-8") as jf:
            json.dump(meta, jf, ensure_ascii=False, indent=2)
        return title, text, meta
    except Exception:
        return "", "", {}


def fetch_x_or_video_via_cli(url: str, target_dir: str) -> Tuple[str, str, Dict[str, Any]]:
    """当 X 链接或视频链接来自 Discord/Inbox（无现成媒体直链）时，优先用 FxTwitter API，回退调用 yt-dlp + gallery-dl。"""
    if classify_url_type(url) == "x":
        if not extract_x_status_id(url):
            # 非单条推文链接（例如 https://x.com/hashtag/...）
            parsed_path = urllib.parse.unquote(urllib.parse.urlparse(url).path.strip("/"))
            meta_non_status = {"webpage_url": url, "title": f"X - {parsed_path}", "description": url}
            with open(os.path.join(target_dir, "metadata.info.json"), "w", encoding="utf-8") as jf:
                json.dump(meta_non_status, jf, ensure_ascii=False, indent=2)
            return f"X - {parsed_path}", url, meta_non_status

        fx_title, fx_desc, fx_meta = fetch_x_via_fxtwitter(url, target_dir)
        if fx_meta:
            return fx_title, fx_desc, fx_meta

    meta: Dict[str, Any] = {}
    with _CLI_SCRAPE_SEMAPHORE:
        # 1. yt-dlp 获取 info.json
        run_cli_with_429_backoff(
            [
                "yt-dlp", "--write-info-json", "--skip-download",
                "--ignore-no-formats-error", "--no-playlist",
                "-o", os.path.join(target_dir, "metadata"), url,
            ],
            timeout=45,
        )
        # 2. yt-dlp 下载视频（带上 --continue 断点续传）
        run_cli_with_429_backoff(
            [
                "yt-dlp", "--continue", "--no-playlist", "-f", "bestvideo+bestaudio/best",
                "-o", os.path.join(target_dir, "%(id)s.%(ext)s"), url,
            ],
            timeout=300,
        )
        # 3. 如果是 X，再用 gallery-dl 抓取原图与文本元数据（加上 -d . 避免创建 twitter/user 子目录）
        if classify_url_type(url) == "x":
            run_cli_with_429_backoff(
                [
                    "gallery-dl", "--write-metadata",
                    "--filter", "type != 'video' and extension not in ('mp4', 'mkv', 'webm', 'mov')",
                    "-D", target_dir, "-d", ".", url,
                ],
                timeout=60,
            )
            # 倘若 gallery-dl 仍生成了子目录，将其中的文件平铺移到 target_dir 根目录
            for sub_root, _, sub_files in os.walk(target_dir):
                if os.path.abspath(sub_root) == os.path.abspath(target_dir):
                    continue
                for sf in sub_files:
                    src_f = os.path.join(sub_root, sf)
                    dst_f = os.path.join(target_dir, sf)
                    if not os.path.exists(dst_f):
                        shutil.move(src_f, dst_f)

    title = ""
    desc = ""
    for f in sorted(os.listdir(target_dir)):
        if f.endswith(".json"):
            try:
                with open(os.path.join(target_dir, f), "r", encoding="utf-8") as jf:
                    data = json.load(jf)
                if not meta:
                    meta = data
                if not desc:
                    desc = data.get("content") or data.get("description") or ""
                if not title:
                    uploader = data.get("uploader") or (data.get("author", {}).get("name") if isinstance(data.get("author"), dict) else "")
                    title = data.get("title") or (f"{uploader} - {desc[:36]}" if uploader else desc[:36])
            except Exception:
                pass

    # 确保存在标准 metadata.info.json
    std_meta_path = os.path.join(target_dir, "metadata.info.json")
    if meta and not os.path.isfile(std_meta_path):
        with open(std_meta_path, "w", encoding="utf-8") as jf:
            json.dump(meta, jf, ensure_ascii=False, indent=2)

    return title, desc, meta


def copy_obsidian_local_embeds(embeds: List[str], vault_root: str, target_dir: str) -> List[str]:
    copied: List[str] = []
    if not embeds or not vault_root:
        return copied
    candidate_dirs = [
        os.path.join(vault_root, "_attachments"),
        os.path.join(vault_root, "cafe3310", "_attachments"),
        os.path.join(vault_root, "cafe3310", "📮Inbox", "_attachments"),
    ]
    for emb in embeds:
        clean_name = emb.split("|")[0].strip()
        basename = os.path.basename(clean_name)
        for cdir in candidate_dirs:
            src_p = os.path.join(cdir, basename)
            if os.path.isfile(src_p):
                dest_p = os.path.join(target_dir, basename)
                if not os.path.exists(dest_p):
                    shutil.copy2(src_p, dest_p)
                copied.append(basename)
                break
    return copied


def process_single_queue_item(
    item: Dict[str, Any],
    db: HamsterDB,
    vault_root: str,
    expand_tco: bool = False,
) -> Tuple[str, str]:
    """
    执行单条仓鼠项目的下载与文档生成。
    返回 (item_status, folder_name)，其中 item_status 取值为 "completed" | "partial" | "failed"。
    """
    target_type = item.get("target_type", "web")
    category = sanitize_filename(item.get("category") or "未分类", max_len=20)
    hour_stamp = item.get("timestamp_hour") or datetime.datetime.now().strftime("%Y-%m-%d-%H")
    item_id = sanitize_filename(item.get("item_id") or text_sha256(item.get("key", "")), max_len=45)

    folder_name = f"[{hour_stamp}] {category} {item_id}"
    target_dir = os.path.join(db.result_dir, folder_name)
    os.makedirs(target_dir, exist_ok=True)

    url = item.get("url", "")
    title = item.get("title") or item_id
    content_body = item.get("content") or ""
    user_note = item.get("user_note") or ""
    author = item.get("author") or ""

    # 1. 下载队列自带的 direct_media (如 X 导出自带的最高清原图/视频，或 Discord 的 OG 图/附件)
    direct_media = item.get("direct_media") or []
    media_ok_count = 0
    perm_gone_urls: List[str] = []
    transient_fail_urls: List[str] = []

    for idx, dm in enumerate(direct_media, start=1):
        m_url = dm.get("url", "")
        if not m_url:
            continue
        m_type = dm.get("type", "image")
        role = dm.get("role", "media")
        parsed_m = urllib.parse.urlparse(m_url)
        ext = os.path.splitext(parsed_m.path)[1].lower()
        if not ext:
            fmt_q = dict(urllib.parse.parse_qsl(parsed_m.query)).get("format", "")
            if fmt_q:
                ext = f".{fmt_q.lower()}"
        if m_type == "video" and ext not in VIDEO_EXTS:
            ext = ".mp4"
        elif m_type == "image" and ext not in IMAGE_EXTS:
            ext = ".jpg"

        prefix = "og_cover" if role == "og_cover" else f"{item_id}_{idx:02d}"
        dest_file = os.path.join(target_dir, f"{prefix}{ext}")
        saved_p, dl_tag = http_download_ex(m_url, dest_file, referer=url or None)
        if saved_p:
            media_ok_count += 1
        elif dl_tag in ("http_403", "http_404", "http_410"):
            perm_gone_urls.append(m_url)
        else:
            transient_fail_urls.append(m_url)

    # 2. 拷贝 Obsidian 本地图片引用 (若有)
    if item.get("local_embeds"):
        copy_obsidian_local_embeds(item["local_embeds"], vault_root, target_dir)

    cli_scrape_incomplete = False
    # 3. 按目标类型补充抓取正文与媒体
    if target_type == "x":
        if item.get("source_platform") == "x_export":
            # X 导出已自带正文与原图/视频直链，按需展开 t.co 并写入 metadata.info.json
            if expand_tco:
                content_body = expand_tco_links_in_text(content_body)
            raw_meta = item.get("raw_metadata") or {}
            with open(os.path.join(target_dir, "metadata.info.json"), "w", encoding="utf-8") as jf:
                json.dump({
                    "id": item.get("item_id"),
                    "title": title,
                    "description": content_body,
                    "uploader": author,
                    "like_count": raw_meta.get("favorite_count"),
                    "repost_count": raw_meta.get("retweet_count"),
                    "webpage_url": url,
                    "x_export": raw_meta,
                }, jf, ensure_ascii=False, indent=2)
        else:
            # 来自 Discord 或 Inbox 的 X 链接：调用 yt-dlp / gallery-dl
            cli_title, cli_desc, cli_meta = fetch_x_or_video_via_cli(url, target_dir)
            if cli_title and (title == item_id or not title):
                title = cli_title
            if cli_desc and not content_body:
                content_body = cli_desc
            fetched_media = [
                f for f in os.listdir(target_dir)
                if os.path.splitext(f)[1].lower() in (IMAGE_EXTS | VIDEO_EXTS) and not f.endswith(".part")
            ]
            if not content_body and not fetched_media and not cli_meta and not user_note:
                return "failed", folder_name
            if not cli_meta and not fetched_media:
                cli_scrape_incomplete = True

    elif target_type == "video":
        cli_title, cli_desc, _ = fetch_x_or_video_via_cli(url, target_dir)
        if cli_title:
            title = cli_title
        if cli_desc and not content_body:
            content_body = cli_desc

    elif target_type == "github":
        gh_info = fetch_github_repo_details(url, target_dir)
        if gh_info.get("full_name"):
            desc_part = f" - {gh_info['description']}" if gh_info.get("description") else ""
            title = f"{gh_info['full_name']}{desc_part}"[:80]
            author = gh_info.get("owner", author)
            header_lines = []
            if gh_info.get("description"):
                header_lines.append(f"> {gh_info['description']}")
            meta_badges = []
            if gh_info.get("language"):
                meta_badges.append(f"Language: {gh_info['language']}")
            if gh_info.get("stars") is not None:
                meta_badges.append(f"Stars: {gh_info['stars']}")
            if gh_info.get("topics"):
                meta_badges.append(f"Topics: {', '.join(gh_info['topics'])}")
            if meta_badges:
                header_lines.append(" | ".join(meta_badges))
            readme_part = gh_info.get("readme_md", "")
            content_body = "\n\n".join(filter(None, ["\n".join(header_lines), readme_part]))

    elif target_type == "arxiv":
        ax_info = fetch_arxiv_details(url, target_dir)
        if ax_info.get("title"):
            title = f"[arXiv:{ax_info['arxiv_id']}] {ax_info['title']}"[:90]
        if ax_info.get("authors"):
            author = ", ".join(ax_info["authors"][:5])
        if ax_info.get("summary"):
            content_body = f"### Abstract\n\n{ax_info['summary']}"

    elif target_type == "web":
        web_info = fetch_web_page_details(url, target_dir)
        if web_info.get("title"):
            title = web_info["title"][:80]
        # 如果此前没有下载到 og_cover，且网页自带 og:image，则补下封面图
        existing_imgs = [f for f in os.listdir(target_dir) if os.path.splitext(f)[1].lower() in IMAGE_EXTS]
        if not existing_imgs and web_info.get("og_image"):
            http_download(web_info["og_image"], os.path.join(target_dir, "og_cover.jpg"), referer=url)
        parts = []
        if web_info.get("description"):
            parts.append(f"> {web_info['description']}")
        if web_info.get("body_md"):
            parts.append(web_info["body_md"])
        if parts:
            content_body = "\n\n".join(parts)

    elif target_type == "clipped_article":
        # 将剪藏文章内的远程图片替换为本地已下载的文件名
        all_imgs = sorted([f for f in os.listdir(target_dir) if os.path.splitext(f)[1].lower() in IMAGE_EXTS])
        for idx, dm in enumerate(direct_media):
            orig_u = dm.get("url", "")
            prefix = f"{item_id}_{idx + 1:02d}"
            matched = next((f for f in all_imgs if f.startswith(prefix)), None)
            if orig_u and matched:
                content_body = content_body.replace(orig_u, matched)

    # 4. 汇总目录下所有已下载的视频与图片，生成统一的 Markdown 主文档
    all_files = sorted(os.listdir(target_dir))
    video_files = [f for f in all_files if os.path.splitext(f)[1].lower() in VIDEO_EXTS and not f.endswith(".part")]
    image_files = [f for f in all_files if os.path.splitext(f)[1].lower() in IMAGE_EXTS and not f.endswith(".part")]

    md_filename = f"{folder_name}.md"
    md_path = os.path.join(target_dir, md_filename)

    clean_title = title.replace("\n", " ").replace('"', "'").strip()
    with open(md_path, "w", encoding="utf-8") as mf:
        mf.write("---\n")
        mf.write(f"source: {url}\n")
        mf.write(f"source_platform: {item.get('source_platform', '')}\n")
        mf.write(f"collected_at: {now_str()}\n")
        mf.write(f"title: \"{clean_title}\"\n")
        if author:
            mf.write(f"author: \"{author.replace('\"', '')}\"\n")
        mf.write("---\n\n")
        mf.write(f"# {clean_title}\n\n")

        if user_note:
            mf.write("## 个人附言\n\n")
            mf.write(f"{user_note}\n\n")

        if video_files:
            mf.write("### Video\n")
            for vf in video_files:
                mf.write(f"![[{vf}]]\n")
            mf.write("\n")

        # 避免将已经在 README 或正文中内嵌过的图片重复在顶部堆叠，仅展示非内嵌主图
        top_images = [img for img in image_files if not img.startswith(("readme_", "web_img_"))]
        if top_images:
            mf.write("### Media\n")
            for img in top_images:
                mf.write(f"![[{img}]]\n")
            mf.write("\n")

        if perm_gone_urls:
            mf.write("> [注] 原链接部分远端媒体已失效 (404/403)：\n")
            for gu in perm_gone_urls:
                mf.write(f"> - {gu}\n")
            mf.write("\n")

        mf.write("## Metadata\n\n")
        if url:
            mf.write(f"**Original URL**: {url}\n")
        if author:
            mf.write(f"**Author**: {author}\n")
        mf.write("**Description**:\n\n")
        if user_note and content_body:
            mf.write(f"[附言] {user_note}\n\n{content_body}\n")
        elif user_note:
            mf.write(f"{user_note}\n")
        else:
            mf.write(f"{content_body}\n")

    if transient_fail_urls or cli_scrape_incomplete:
        if video_files or image_files or content_body or user_note:
            return "partial", folder_name
        return "failed", folder_name

    return "completed", folder_name


def cmd_process(args: argparse.Namespace) -> None:
    db = HamsterDB(args.den_root)
    if not os.path.isfile(db.pending_queue_path):
        print(json.dumps({"status": "empty", "message": "未找到 pending_queue.yaml，请先运行 scan。"}, ensure_ascii=False))
        return

    queue = load_queue_file(db.pending_queue_path) or []
    # 启动时先回放上次可能因中断未合并的 progress.jsonl 日志
    replayed = db.replay_journal_onto_queue(queue)
    if replayed > 0:
        print(f"[Resume] 已从 progress.jsonl 恢复 {replayed} 条上次中断前的进度记录。", flush=True)
        db.save()
        dump_queue_file(queue, db.pending_queue_path)
        db.clear_journal()

    target_statuses = {"pending", "partial", "failed"} if args.retry_failed else {"pending"}
    candidates = [
        item for item in queue
        if isinstance(item, dict) and item.get("status") in target_statuses
    ]
    limit = min(args.limit, len(candidates)) if args.limit else len(candidates)
    work_items = candidates[:limit]

    if not work_items:
        print(json.dumps({
            "status": "ok",
            "processed_in_run": 0,
            "message": "没有符合条件的待处理条目。",
            "total_completed_in_02_db": len(db.url_registry),
        }, ensure_ascii=False, indent=2))
        return

    state_lock = threading.Lock()
    processed = 0
    succeeded = 0
    partial_count = 0
    failed = 0
    since_last_checkpoint = 0
    checkpoint_every = max(1, args.checkpoint_every)
    stop_requested = False

    def flush_checkpoint() -> None:
        nonlocal since_last_checkpoint
        db.save()
        dump_queue_file(queue, db.pending_queue_path)
        db.clear_journal()
        since_last_checkpoint = 0

    def handle_sig(signum: int, _frame: Any) -> None:
        nonlocal stop_requested
        stop_requested = True
        print(f"\n[Signal {signum}] 收到中断信号，正在安全刷盘保存进度...", file=sys.stderr, flush=True)

    old_sigint = signal.signal(signal.SIGINT, handle_sig)
    old_sigterm = signal.signal(signal.SIGTERM, handle_sig)

    def worker_fn(idx_and_item: Tuple[int, Dict[str, Any]]) -> None:
        nonlocal processed, succeeded, partial_count, failed, since_last_checkpoint
        idx, item = idx_and_item
        if stop_requested:
            return
        key = item.get("key", "")
        t_type = item.get("target_type", "")
        print(f"[{idx}/{limit}] 正在处理 ({t_type}): {key} ...", flush=True)
        err_msg = ""
        try:
            item_status, folder_name = process_single_queue_item(
                item,
                db,
                args.vault_root or "",
                expand_tco=bool(args.expand_tco),
            )
        except Exception as e:
            print(f"  [Error] 处理失败 {key}: {e}", file=sys.stderr, flush=True)
            item_status = "failed"
            folder_name = ""
            err_msg = str(e)

        with state_lock:
            processed += 1
            item["status"] = item_status
            if folder_name:
                item["result_folder"] = folder_name
            if err_msg:
                item["error"] = err_msg
            elif "error" in item and item_status == "completed":
                del item["error"]

            if item_status == "completed":
                db.register_completed(
                    key=key,
                    folder_name=folder_name,
                    source_platform=item.get("source_platform", ""),
                    title=item.get("title", ""),
                )
                succeeded += 1
            elif item_status == "partial":
                partial_count += 1
            else:
                failed += 1

            # 实时追加单行进度日志，避免每次重写 6.8MB YAML
            db.append_journal({
                "key": key,
                "status": item_status,
                "folder_name": folder_name,
                "source_platform": item.get("source_platform", ""),
                "title": item.get("title", ""),
                "error": err_msg,
                "updated_at": now_str(),
            })
            since_last_checkpoint += 1
            if since_last_checkpoint >= checkpoint_every:
                flush_checkpoint()
                print(
                    f"  [Checkpoint] 已完成 {processed}/{limit} (成功 {succeeded}, 部分 {partial_count}, 失败 {failed})，已同步 02-db。",
                    flush=True,
                )

    try:
        workers = max(1, int(args.workers or 1))
        if workers == 1:
            for pair in enumerate(work_items, start=1):
                if stop_requested:
                    break
                worker_fn(pair)
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                futures = [executor.submit(worker_fn, pair) for pair in enumerate(work_items, start=1)]
                for fut in concurrent.futures.as_completed(futures):
                    if stop_requested:
                        break
                    try:
                        fut.result()
                    except Exception as exc:
                        print(f"  [WorkerError] {exc}", file=sys.stderr)
    finally:
        with state_lock:
            flush_checkpoint()
        signal.signal(signal.SIGINT, old_sigint)
        signal.signal(signal.SIGTERM, old_sigterm)

    remaining_pending = sum(1 for x in queue if isinstance(x, dict) and x.get("status") == "pending")
    remaining_partial = sum(1 for x in queue if isinstance(x, dict) and x.get("status") == "partial")
    remaining_failed = sum(1 for x in queue if isinstance(x, dict) and x.get("status") == "failed")
    print(json.dumps({
        "status": "interrupted" if stop_requested else "ok",
        "processed_in_run": processed,
        "succeeded": succeeded,
        "partial": partial_count,
        "failed": failed,
        "remaining_pending": remaining_pending,
        "remaining_partial": remaining_partial,
        "remaining_failed": remaining_failed,
        "total_completed_in_02_db": len(db.url_registry),
    }, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# 4. 清理 Obsidian 📮Inbox 中已进入 hamster-den 的条目 (prune-inbox)
# ---------------------------------------------------------------------------

def lookup_completed_in_den(db: HamsterDB, key_or_url: str) -> Optional[Tuple[str, str]]:
    """若 URL 或条目键已在 02-db/url_registry.json 中登记为 completed，返回 (db_key, folder_name)。"""
    if not key_or_url:
        return None
    db_key = db.lookup_key(key_or_url)
    if not db_key:
        return None
    entry = db.url_registry.get(db_key) or {}
    if entry.get("status") == "completed":
        return db_key, entry.get("folder_name", "")
    return None


def _collect_local_embed_basenames(text: str) -> Set[str]:
    names: Set[str] = set()
    for emb in re.findall(r"!\[\[([^\]]+)\]\]", text):
        clean_name = emb.split("|")[0].strip()
        base = os.path.basename(clean_name)
        if base:
            names.add(base)
    return names


def _classify_inbox_block(db: HamsterDB, parsed: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """判断单个 Inbox 块是否已完整归档进 hamster-den，是则返回 (matched_key, folder_name)。"""
    explicit = parsed.get("explicit_source") or ""
    urls = parsed.get("urls") or []
    note_key = parsed.get("note_key") or ""

    if explicit:
        return lookup_completed_in_den(db, explicit)
    if parsed.get("is_note_format") and urls:
        return lookup_completed_in_den(db, urls[0])
    if urls:
        matches: List[Tuple[str, str]] = []
        for u in urls:
            res = lookup_completed_in_den(db, u)
            if not res:
                return None
            matches.append(res)
        return matches[0]
    if note_key:
        return lookup_completed_in_den(db, note_key)
    return None


def cmd_prune_inbox(args: argparse.Namespace) -> None:
    db = HamsterDB(args.den_root)
    vault_root = os.path.abspath(os.path.expanduser(args.vault_root)) if args.vault_root else ""
    if args.inbox_dir:
        inbox_dir = os.path.abspath(os.path.expanduser(args.inbox_dir))
    elif vault_root:
        inbox_dir = os.path.join(vault_root, "cafe3310", "📮Inbox")
    else:
        print(json.dumps({"status": "error", "message": "请提供 --inbox-dir 或 --vault-root。"}, ensure_ascii=False))
        sys.exit(1)

    if not os.path.isdir(inbox_dir):
        print(json.dumps({"status": "error", "message": f"Inbox 目录不存在: {inbox_dir}"}, ensure_ascii=False))
        sys.exit(1)

    delete_files: List[Dict[str, Any]] = []
    prune_files: List[Dict[str, Any]] = []
    delete_manifests: List[Dict[str, Any]] = []
    kept_embed_refs: Set[str] = set()
    candidate_removed_embeds: Set[str] = set()
    planned_rewrites: Dict[str, str] = {}
    planned_deletions: List[str] = []

    skip_dirs = {"_attachments", "📮下载内容"}
    if not args.include_manifests:
        skip_dirs.add("📮下载列表")

    for root, dirs, files in os.walk(inbox_dir):
        dirs[:] = [d for d in sorted(dirs) if not d.startswith(".") and d not in skip_dirs]
        rel_dir = os.path.relpath(root, inbox_dir)
        in_manifest_dir = (rel_dir == "📮下载列表" or rel_dir.startswith("📮下载列表" + os.sep))

        for fname in sorted(files):
            if fname.startswith(".") or not fname.lower().endswith(".md"):
                continue
            fpath = os.path.join(root, fname)
            rel_path = os.path.relpath(fpath, inbox_dir)
            with open(fpath, "r", encoding="utf-8") as f:
                text = f.read()

            if in_manifest_dir:
                urls = re.findall(r"^\s*url:\s*(\S+)\s*$", text, re.MULTILINE)
                c_urls = [canonicalize_url(u) for u in urls if u.strip()]
                if c_urls and all(lookup_completed_in_den(db, cu) for cu in c_urls):
                    delete_manifests.append({"file": rel_path, "url_count": len(c_urls)})
                    planned_deletions.append(fpath)
                else:
                    kept_embed_refs.update(_collect_local_embed_basenames(text))
                continue

            fm, _ = parse_frontmatter(text)
            raw_fm, body = split_raw_frontmatter(text)
            filename_base = os.path.splitext(fname)[0]

            fm_source = fm.get("source") or fm.get("url") or fm.get("source_url")
            if fm_source:
                c_url = canonicalize_url(fm_source)
                hit = lookup_completed_in_den(db, c_url)
                if hit:
                    delete_files.append({
                        "file": rel_path,
                        "kind": "clipped_article",
                        "matched": [{"url": hit[0], "folder_name": hit[1]}],
                    })
                    candidate_removed_embeds.update(_collect_local_embed_basenames(text))
                    planned_deletions.append(fpath)
                else:
                    kept_embed_refs.update(_collect_local_embed_basenames(text))
                continue

            raw_blocks = split_inbox_blocks(body)
            kept_raw_blocks: List[str] = []
            removed_entries: List[Dict[str, Any]] = []

            for b_idx, raw_block in enumerate(raw_blocks, start=1):
                parsed = extract_inbox_block(raw_block, filename_base, b_idx)
                if not parsed:
                    continue
                hit = _classify_inbox_block(db, parsed)
                if hit:
                    preview = re.sub(r"\s+", " ", parsed["clean_body"]).strip()[:80]
                    removed_entries.append({
                        "block_index": b_idx,
                        "key": hit[0],
                        "folder_name": hit[1],
                        "preview": preview,
                    })
                    candidate_removed_embeds.update(_collect_local_embed_basenames(parsed["raw_block"]))
                else:
                    kept_raw_blocks.append(parsed["raw_block"])
                    kept_embed_refs.update(_collect_local_embed_basenames(parsed["raw_block"]))

            if not removed_entries:
                continue

            if not kept_raw_blocks:
                delete_files.append({
                    "file": rel_path,
                    "kind": "daily_log",
                    "matched_count": len(removed_entries),
                    "matched": removed_entries,
                })
                planned_deletions.append(fpath)
            else:
                new_body = "\n\n---\n\n".join(kept_raw_blocks) + "\n"
                new_text = f"{raw_fm}{new_body}" if raw_fm else new_body
                prune_files.append({
                    "file": rel_path,
                    "removed_blocks_count": len(removed_entries),
                    "kept_blocks_count": len(kept_raw_blocks),
                    "removed_blocks": removed_entries,
                })
                planned_rewrites[fpath] = new_text

    # 若传入 --vault-root，则同步扫描 vault 内 Inbox 之外的笔记，避免误删被其他笔记引用的附件
    if vault_root and os.path.isdir(vault_root):
        for vroot, vdirs, vfiles in os.walk(vault_root):
            vdirs[:] = [d for d in vdirs if not d.startswith(".")]
            if os.path.abspath(vroot).startswith(inbox_dir):
                continue
            for vf in vfiles:
                if vf.endswith(".md"):
                    try:
                        with open(os.path.join(vroot, vf), "r", encoding="utf-8", errors="ignore") as f:
                            kept_embed_refs.update(_collect_local_embed_basenames(f.read()))
                    except OSError:
                        pass

    att_dir = os.path.join(inbox_dir, "_attachments")
    delete_attachments: List[str] = []
    if os.path.isdir(att_dir):
        for base in sorted(candidate_removed_embeds - kept_embed_refs):
            ap = os.path.join(att_dir, base)
            if os.path.isfile(ap):
                delete_attachments.append(os.path.relpath(ap, inbox_dir))
                planned_deletions.append(ap)

    if args.apply:
        for fpath, new_text in planned_rewrites.items():
            with open(fpath, "w", encoding="utf-8") as f:
                f.write(new_text)
        for fpath in planned_deletions:
            if os.path.isfile(fpath):
                os.remove(fpath)

    report = {
        "status": "applied" if args.apply else "dry_run",
        "den_root": db.den_root,
        "inbox_dir": inbox_dir,
        "summary": {
            "delete_files_count": len(delete_files),
            "prune_files_count": len(prune_files),
            "removed_blocks_in_pruned_files": sum(x["removed_blocks_count"] for x in prune_files),
            "delete_manifests_count": len(delete_manifests),
            "delete_attachments_count": len(delete_attachments),
        },
        "delete_files": delete_files,
        "prune_files": prune_files,
        "delete_manifests": delete_manifests,
        "delete_attachments": delete_attachments,
    }

    if args.report_json:
        rpath = os.path.abspath(os.path.expanduser(args.report_json))
        with open(rpath, "w", encoding="utf-8") as rf:
            json.dump(report, rf, ensure_ascii=False, indent=2)

    print(json.dumps(report, ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="电子仓鼠窝 (Cyber Hamster Den) 流水线工具")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # 1. init-and-migrate
    p_init = subparsers.add_parser("init-and-migrate", help="初始化 01/02/03 目录并迁移登记历史已下载目录")
    p_init.add_argument("--den-root", default=get_default_den_root(), help="hamster-den 根目录路径（默认 ~/workspace/hamster-den）")
    p_init.add_argument("--migrate-from", help="可选：待合并迁移的历史下载内容目录（如 cafe3310/📮Inbox/📮下载内容）")

    # 2. scan
    p_scan = subparsers.add_parser("scan", help="扫描 01-ingest 新增文件，去重后生成 02-db/pending_queue.yaml")
    p_scan.add_argument("--den-root", default=get_default_den_root(), help="hamster-den 根目录路径（默认 ~/workspace/hamster-den）")
    p_scan.add_argument("--force-rescan", action="store_true", help="忽略文件哈希水位线，强制重新扫描所有文件")
    p_scan.add_argument("--reset-queue", action="store_true", help="清空旧的待处理队列重新生成")

    # 3. process
    p_proc = subparsers.add_parser("process", help="执行 02-db/pending_queue.yaml 中的下载与内容本地化任务，输出到 03-result/")
    p_proc.add_argument("--den-root", default=get_default_den_root(), help="hamster-den 根目录路径（默认 ~/workspace/hamster-den）")
    p_proc.add_argument("--vault-root", help="可选：Obsidian 仓库根目录（仅用于查找 Inbox 日志内嵌的本地附件图片）")
    p_proc.add_argument("--limit", type=int, help="单次最多处理的条目数（不传则处理全部）")
    p_proc.add_argument("--workers", type=int, default=4, help="并发下载线程数（默认 4）")
    p_proc.add_argument("--retry-failed", action="store_true", help="同时重试队列中状态为 failed 和 partial 的条目")
    p_proc.add_argument("--checkpoint-every", type=int, default=25, help="每处理多少条全量刷盘一次 pending_queue.yaml（默认 25，单条实时写 progress.jsonl）")
    p_proc.add_argument("--expand-tco", action="store_true", help="对 X 导出正文中的 t.co 短链发起 HEAD 请求展开（大批量建议关闭以提速）")

    # 4. prune-inbox
    p_prune = subparsers.add_parser("prune-inbox", help="检查并移除 Obsidian 📮Inbox 中已归档进 hamster-den 的条目（默认 dry-run）")
    p_prune.add_argument("--den-root", default=get_default_den_root(), help="hamster-den 根目录路径（默认 ~/workspace/hamster-den）")
    p_prune.add_argument("--inbox-dir", help="Obsidian 📮Inbox 目录路径（默认从 --vault-root 推导）")
    p_prune.add_argument("--vault-root", help="Obsidian 仓库根目录（用于推导 Inbox 路径并检查跨库附件引用）")
    p_prune.add_argument("--include-manifests", action="store_true", help="同时检查 📮下载列表/ 中所有 URL 均已入库的旧整理清单")
    p_prune.add_argument("--report-json", help="可选：将完整待清理/已清理报告保存为 JSON 文件")
    p_prune.add_argument("--apply", action="store_true", help="实际执行删除与裁剪（不传则仅 dry-run 预览）")

    args = parser.parse_args()
    if args.command == "init-and-migrate":
        cmd_init_and_migrate(args)
    elif args.command == "scan":
        cmd_scan(args)
    elif args.command == "process":
        cmd_process(args)
    elif args.command == "prune-inbox":
        cmd_prune_inbox(args)


if __name__ == "__main__":
    main()
