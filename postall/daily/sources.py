"""Content sources: where daily candidates come from.

A SourceAdapter yields candidate items {id, title, url, published, channel}. Two
built-ins ship:

  - youtube_rss : watch a list of YouTube channels via their RSS feed (no API key
                  / quota). Falls back to scraping the channel's /videos page when
                  the feed endpoint is rate-limited (YouTube throttles the feed
                  endpoint from datacenter IPs while the /videos page still loads).
  - manual      : a static list of URLs you drop in config/a file — the zero-dep
                  option that always works, good for "I saw this, write about it".

Pick the adapter with config["source"]["adapter"]; see examples/config.example.json.
Already-seen ids are tracked in <data_dir>/seen.json so the same item is not
resurfaced endlessly.
"""
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

from .common import data_path, load_json, save_json_atomic

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
_RSS = "https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
_VIDEOS_PAGE = "https://www.youtube.com/channel/{cid}/videos"
_NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}


class SourceAdapter:
    def __init__(self, cfg):
        self.cfg = cfg
        self.source_cfg = cfg.get("source", {})

    def fetch_candidates(self):
        """Return a list of {id, title, url, published, channel} dicts."""
        raise NotImplementedError


class ManualURLSource(SourceAdapter):
    """Candidates from config["source"]["items"] = [{url, title?, published?}] or a
    newline file at config["source"]["items_file"] (one URL per line)."""

    def fetch_candidates(self):
        items = list(self.source_cfg.get("items", []))
        path = self.source_cfg.get("items_file")
        if path:
            try:
                with open(path, encoding="utf-8") as f:
                    for line in f:
                        u = line.strip()
                        if u and not u.startswith("#"):
                            items.append({"url": u})
            except OSError:
                pass
        out = []
        for it in items:
            url = it.get("url", "")
            if not url:
                continue
            out.append({
                "id": it.get("id") or url,
                "title": it.get("title", url),
                "url": url,
                "published": it.get("published", ""),
                "channel": it.get("channel", "manual"),
            })
        return out


class YouTubeRSSSource(SourceAdapter):
    """Candidates from a watched channel list: config["source"]["channels"] =
    [{id: "<channel_id>", name: "..."}]. recent_days bounds how far back to look."""

    def fetch_candidates(self):
        channels = self.source_cfg.get("channels", [])
        recent_days = self.source_cfg.get("recent_days", 21)
        seen = set(load_json(data_path("seen.json"), []))
        cutoff = datetime.now(timezone.utc) - timedelta(days=recent_days)
        out, errors = [], 0
        for ch in channels:
            cid = ch.get("id")
            if not cid:
                continue
            entries = self._fetch_channel(cid)
            if entries is None:
                errors += 1
                continue
            for e in entries:
                if e["id"] in seen:
                    continue
                if not self._recent(e.get("published"), cutoff):
                    continue
                out.append(e)
        if out:
            seen |= {e["id"] for e in out}
            save_json_atomic(data_path("seen.json"), sorted(seen))
        return out

    def _fetch_channel(self, cid):
        try:
            req = urllib.request.Request(_RSS.format(cid=cid), headers=UA)
            with urllib.request.urlopen(req, timeout=15) as r:
                return self._parse_feed(r.read())
        except Exception:
            pass
        # fallback: scrape /videos page
        try:
            req = urllib.request.Request(_VIDEOS_PAGE.format(cid=cid), headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                return self._parse_videos_page(r.read().decode("utf-8", "replace"))
        except Exception:
            return None

    @staticmethod
    def _parse_feed(xml_bytes):
        out = []
        root = ET.fromstring(xml_bytes)
        for e in root.findall("a:entry", _NS):
            vid = e.findtext("yt:videoId", namespaces=_NS)
            if not vid:
                continue
            author = e.find("a:author/a:name", _NS)
            out.append({
                "id": vid,
                "title": e.findtext("a:title", namespaces=_NS) or "",
                "url": "https://youtu.be/%s" % vid,
                "published": e.findtext("a:published", namespaces=_NS) or "",
                "channel": author.text if author is not None else "",
            })
        return out

    @staticmethod
    def _parse_videos_page(html):
        m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});</script>", html)
        if not m:
            return []
        data = json.loads(m.group(1))
        lockups = []

        def walk(o):
            if isinstance(o, dict):
                if isinstance(o.get("lockupViewModel"), dict):
                    lockups.append(o["lockupViewModel"])
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(data)
        out, seen = [], set()
        for L in lockups:
            vid = L.get("contentId", "")
            if not vid or len(vid) != 11 or vid in seen:
                continue
            seen.add(vid)
            md = L.get("metadata", {}).get("lockupMetadataViewModel", {})
            title = (md.get("title", {}) or {}).get("content", "")
            out.append({
                "id": vid, "title": title,
                "url": "https://youtu.be/%s" % vid,
                "published": "", "channel": "",
            })
        return out

    @staticmethod
    def _recent(published_iso, cutoff):
        if not published_iso:
            return True  # unknown date from the fallback -> keep, let scoring handle it
        try:
            pub = datetime.fromisoformat(published_iso.replace("Z", "+00:00"))
            return pub >= cutoff
        except (ValueError, TypeError):
            return True


_ADAPTERS = {"manual": ManualURLSource, "youtube_rss": YouTubeRSSSource}


def get_source(cfg):
    name = cfg.get("source", {}).get("adapter", "manual")
    cls = _ADAPTERS.get(name, ManualURLSource)
    return cls(cfg)
