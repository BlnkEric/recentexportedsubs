"""Config URI extraction (vless/vmess/trojan/ss/hysteria2/...) from text or HTML."""
from __future__ import annotations

import base64
import html
import re
from urllib.parse import unquote, urlparse

URI_RE = re.compile(
    r"(?:vless|vmess|trojan|ss|ssr|hysteria2|hy2|tuic|wireguard|warp|ssh)://[^\s\"'<>\\]+",
    re.I,
)
TAG_RE = re.compile(r"#(.{0,80})$")


def html_to_text(raw: str) -> str:
    """Turn a t.me/s/ preview page (or any HTML) into plain text."""
    s = raw
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|tr)>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t ]+", " ", s)
    return s


def extract(text: str) -> list[str]:
    """All config URIs found in a blob of text, deduplicated, order preserved."""
    if not text:
        return []
    if "<" in text and ">" in text:
        text = html_to_text(text)
    text = html.unescape(text or "")
    out, seen = [], set()
    for m in URI_RE.finditer(text):
        uri = m.group(0).rstrip(".,);]\"'")
        if uri in seen:
            continue
        seen.add(uri)
        out.append(uri)
    # base64 blocks (subscription payloads pasted as a single line)
    for line in text.splitlines():
        line = line.strip()
        if len(line) > 80 and re.fullmatch(r"[A-Za-z0-9+/=]+", line):
            try:
                dec = base64.b64decode(line + "=" * (-len(line) % 4)).decode("utf-8", "ignore")
            except Exception:
                continue
            if "://" in dec:
                for u in extract(dec):
                    if u not in seen:
                        seen.add(u)
                        out.append(u)
    return out


def identity(uri: str) -> tuple:
    """Server identity used for dedup — same node reposted with a new remark."""
    try:
        if uri.lower().startswith("vmess://"):
            pad = "=" * (-len(uri[8:]) % 4)
            raw = base64.b64decode(unquote(uri[8:]) + pad).decode("utf-8", "ignore")
            m = re.search(r'"(add)"\s*:\s*"([^"]+)"', raw)
            p = re.search(r'"(port)"\s*:\s*"?(\d+)"?', raw)
            i = re.search(r'"(id)"\s*:\s*"([^"]+)"', raw)
            return ("vmess", m and m.group(2), p and p.group(2), i and i.group(2))
        u = urlparse(uri)
        pw = u.password or ""
        return (u.scheme.lower(), u.hostname, u.port, u.username or "", pw[:12])
    except Exception:
        return ("raw", uri[:64])


def scheme(uri: str) -> str:
    return uri.split("://", 1)[0].lower()


def remark(uri: str) -> str:
    m = TAG_RE.search(uri)
    return unquote(m.group(1)).strip() if m else ""


def looks_like_vpn_config(uri: str) -> bool:
    return bool(URI_RE.fullmatch(uri.strip()))
