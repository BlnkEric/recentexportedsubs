"""Config health testing.

Stage 1  TCP connect             -> fast reachability, ms or -1
Stage 2  real delay through Xray -> actual HTTP 204 via the node, ms or -1

Stage 2 packs N nodes into ONE xray process (one socks inbound per node plus a
routing rule per inbound), so a batch of 20 configs costs a single spawn.
Nodes whose scheme Xray cannot speak (hysteria2, tuic, warp, ...) fall back to
the TCP result and are flagged `tcp_only`.
"""
from __future__ import annotations

import base64
import json
import re
import socket
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import config as C
from .extract import identity, scheme

TCP_ONLY = {"hysteria2", "hy2", "tuic", "wireguard", "warp", "ssh", "ssr"}
BASE_PORT = 19100
BATCH = 16


# --------------------------------------------------------------- stage 1 --
def tcp_ping(host: str, port: int, timeout: float = C.TCP_TIMEOUT) -> int:
    start = time.time()
    try:
        with socket.create_connection((host, int(port)), timeout):
            return int((time.time() - start) * 1000)
    except Exception:
        return -1


def tcp_ping_uri(uri: str) -> int:
    try:
        if scheme(uri) == "vmess":
            add, port = _vmess_add_port(uri)
        else:
            u = urlparse(uri)
            add, port = u.hostname, u.port
        if not add or not port:
            return -1
        return tcp_ping(add, port)
    except Exception:
        return -1


def _vmess_add_port(uri: str) -> tuple[str, int]:
    raw = base64.b64decode(unquote(uri[8:]) + "=" * (-len(uri[8:]) % 4)).decode("utf-8", "ignore")
    j = json.loads(raw)
    return j.get("add"), int(j.get("port", 0))


# ---------------------------------------------------------- xray configs --
def _stream(u: urlparse, q: dict) -> dict:
    def g(k: str, default: str = "") -> str:
        v = q.get(k, [""])
        return v[0] if isinstance(v, list) else str(v)

    net = g("type", "tcp") or "tcp"
    security = g("security", "") or ""
    stream: dict = {"network": net}

    if security == "reality":
        stream["security"] = "reality"
        stream["realitySettings"] = {
            "serverName": g("sni") or g("host"),
            "fingerprint": g("fp", "chrome") or "chrome",
            "publicKey": g("pbk"),
            "shortId": g("sid"),
            "spiderX": g("spx", "/"),
        }
    elif security == "tls":
        stream["security"] = "tls"
        stream["tlsSettings"] = {
            "serverName": g("sni") or g("host") or u.hostname,
            "fingerprint": g("fp", "chrome") or "chrome",
            "allowInsecure": True,
            **({"alpn": [a for a in g("alpn").split(",") if a]} if g("alpn") else {}),
        }

    if net == "ws":
        stream["wsSettings"] = {
            "path": g("path", "/") or "/",
            "headers": {"Host": g("host")} if g("host") else {},
        }
    elif net == "grpc":
        stream["grpcSettings"] = {"serviceName": g("serviceName"), "multiMode": g("mode") == "multi"}
    elif net == "http" or net == "httpupgrade":
        stream["httpSettings"] = {"path": g("path", "/") or "/", "host": [g("host")]}
    elif net == "tcp" and g("headerType") == "http":
        stream["tcpSettings"] = {
            "header": {"type": "http",
                       "request": {"path": [g("path", "/") or "/"],
                                   "headers": {"Host": [g("host")]}}}
        }
    return stream


def build_outbound(uri: str) -> dict | None:
    """URI -> xray outbound object. Returns None when the scheme is unsupported."""
    s = scheme(uri)
    try:
        if s in TCP_ONLY:
            return None
        u = urlparse(uri)
        q = parse_qs(u.query)

        if s == "vless":
            return {
                "protocol": "vless",
                "settings": {"vnext": [{
                    "address": u.hostname, "port": u.port,
                    "users": [{"id": u.username, "encryption": "none",
                               "flow": (q.get("flow") or [""])[0]}],
                }]},
                "streamSettings": _stream(u, q),
            }

        if s == "trojan":
            sec = (q.get("security") or ["tls"])[0]
            q = dict(q, security=[sec])
            return {
                "protocol": "trojan",
                "settings": {"servers": [{"address": u.hostname, "port": u.port,
                                          "password": unquote(u.username or "")}]},
                "streamSettings": _stream(u, q),
            }

        if s in ("ss", "shadowsocks"):
            return _ss_outbound(uri, u, q)

        if s == "vmess":
            raw = base64.b64decode(unquote(uri[8:]) + "=" * (-len(uri[8:]) % 4)).decode("utf-8", "ignore")
            j = json.loads(raw)
            net = j.get("net") or "tcp"
            q = {"type": [net], "sni": [j.get("sni") or j.get("host") or ""],
                 "host": [j.get("host") or ""], "path": [j.get("path") or "/"],
                 "fp": [j.get("fp") or "chrome"]}
            if (j.get("tls") or "") == "tls":
                q["security"] = ["tls"]
            from urllib.parse import urlparse as _up
            class _U:  # tiny shim so _stream() can read hostname
                hostname = j.get("add")
            stream = _stream(_U(), q)
            return {
                "protocol": "vmess",
                "settings": {"vnext": [{
                    "address": j.get("add"), "port": int(j.get("port")),
                    "users": [{"id": j.get("id"), "alterId": int(j.get("aid") or 0),
                               "security": j.get("scy") or "auto"}],
                }]},
                "streamSettings": stream,
            }
        return None
    except Exception:
        return None


def _ss_outbound(uri: str, u: urlparse, q: dict) -> dict | None:
    """ss://BASE64(method:password)@host:port  or  ss://BASE64(method:password@host:port)"""
    body = uri.split("://", 1)[1].split("#", 1)[0].split("?", 1)[0]
    if "@" in body:                                    # userinfo is base64/plain, host is plain
        head, _, tail = body.rpartition("@")
        try:
            if ":" in unquote(head):
                method, password = unquote(head).split(":", 1)
            else:
                dec = base64.b64decode(head + "=" * (-len(head) % 4)).decode("utf-8", "ignore")
                method, password = dec.split(":", 1)
        except Exception:
            return None
        host, _, port = unquote(tail).rpartition(":")
    else:                                              # whole thing is base64
        try:
            dec = base64.b64decode(body + "=" * (-len(body) % 4)).decode("utf-8", "ignore")
            creds, _, rest = dec.rpartition("@")
            method, _, password = creds.partition(":")
            host, _, port = rest.rpartition(":")
        except Exception:
            return None
    try:
        return {"protocol": "shadowsocks",
                "settings": {"servers": [{"address": host, "port": int(port),
                                          "method": method, "password": password}]}}
    except Exception:
        return None


def free_port(offset: int) -> int:
    return BASE_PORT + offset


# --------------------------------------------------------------- stage 2 --
def _curl(port: int) -> tuple[int, bool]:
    try:
        p = subprocess.run(
            ["curl", "-s", "-o", "/dev/null", "-m", str(int(C.REAL_TIMEOUT)),
             "-w", "%{http_code} %{time_total}",
             "--socks5-hostname", f"127.0.0.1:{port}", C.TEST_URL],
            capture_output=True, text=True, timeout=C.REAL_TIMEOUT + 3)
        code, _, total = p.stdout.partition(" ")
        ms = int(float(total or 0) * 1000)
        return (ms, True) if code.strip() == "204" else (-1, False)
    except Exception:
        return -1, False


def _wait_ports(ports: list[int], deadline: float = 4.0) -> bool:
    end = time.time() + deadline
    todo = set(ports)
    while todo and time.time() < end:
        for p in list(todo):
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.2)
                if s.connect_ex(("127.0.0.1", p)) == 0:
                    todo.discard(p)
        if todo:
            time.sleep(0.1)
    return not todo


def real_batch(uris: list[str]) -> dict[str, int]:
    """Real-delay test a batch of URIs with one xray process."""
    built: list[tuple[str, dict]] = []
    results: dict[str, int] = {}
    for uri in uris:
        ob = build_outbound(uri)
        if ob is None:
            results[uri] = tcp_ping_uri(uri)   # scheme xray cannot run: TCP answer
        else:
            built.append((uri, ob))
    if not built:
        return results

    inbounds, rules, outbounds = [], [], []
    ports: dict[str, int] = {}
    for i, (uri, ob) in enumerate(built):
        port = free_port(i)
        ports[uri] = port
        tag = f"in{i}"
        inbounds.append({"tag": tag, "listen": "127.0.0.1", "listen_port": port,
                         "protocol": "socks", "settings": {"udp": True}})
        rules.append({"inboundTag": [tag], "outboundTag": f"out{i}"})
        ob = dict(ob); ob["tag"] = f"out{i}"
        outbounds.append(ob)

    cfg = {"log": {"loglevel": "warning"},
           "inbounds": inbounds, "outbounds": outbounds,
           "routing": {"domainStrategy": "AsIs", "rules": rules}}

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(cfg, fh)
        path = fh.name

    proc = subprocess.Popen([str(C.XRAY_BIN), "run", "-c", path],
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        if not _wait_ports(list(ports.values())):
            return {u: tcp_ping_uri(u) for u in uris}
        with ThreadPoolExecutor(max_workers=C.TEST_WORKERS) as ex:
            futs = {ex.submit(_curl, p): u for u, p in ports.items()}
            for f, u in futs.items():
                ms, ok = f.result()
                results[u] = ms if ok else -1
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
        try:
            Path(path).unlink()
        except Exception:
            pass
    return results


def test_all(uris: list[str], real: bool = True) -> dict[str, int]:
    """TCP pre-filter (parallel), then real delay in batches for the reachable."""
    unique = list(dict.fromkeys(uris))
    out: dict[str, int] = {}

    with ThreadPoolExecutor(max_workers=32) as ex:
        for uri, ms in zip(unique, ex.map(tcp_ping_uri, unique)):
            out[uri] = ms
    reachable = [u for u in unique if out[u] >= 0]

    if real and reachable:
        for i in range(0, len(reachable), BATCH):
            out.update(real_batch(reachable[i:i + BATCH]))
    return out


def ping_is_working(ms: int) -> bool:
    return ms >= 0
