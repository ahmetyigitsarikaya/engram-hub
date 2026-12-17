#!/usr/bin/env python3
"""
IP-Pinned HTTP(S) Transport, SSRF Guard, ETag Cache, Version Compare & Safe ZIP Extraction
(`hub/backend/http_transport.py`).
"""

from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from installer_core import get_brain_dir, read_json_safe, write_json_clean

MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024           # 50 MB streaming download ceiling
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB safety ceiling
MAX_ZIP_FILE_COUNT = 2000                       # Max files extracted per archive
MAX_SINGLE_FILE_BYTES = 10 * 1024 * 1024        # 10 MB per extracted file
MAX_PATH_DEPTH = 16                             # Max nested folder depth
TRUSTED_GITHUB_TOKEN_HOSTS: Set[str] = {
    "api.github.com",
    "raw.githubusercontent.com",
    "codeload.github.com",
}


def _get_cache_path(home_dir: Optional[Path] = None) -> Path:
    return get_brain_dir(home_dir) / "cache" / "http_cache.json"


def _load_http_cache(home_dir: Optional[Path] = None) -> Dict[str, Any]:
    p = _get_cache_path(home_dir)
    return read_json_safe(p) if p.exists() else {}


def _save_http_cache(cache: Dict[str, Any], home_dir: Optional[Path] = None) -> None:
    write_json_clean(_get_cache_path(home_dir), cache, create_backup=False)


def _is_forbidden_ip(ip_str: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_str.split("%", 1)[0])
    except ValueError:
        return True
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def resolve_and_validate_url(
    url: str,
    *,
    allow_local_hosts: Optional[Set[str]] = None,
    require_https: bool = True,
    getaddrinfo_fn: Optional[Callable[..., Any]] = None,
) -> Tuple[str, Optional[str]]:
    """
    Strictly validate remote HTTP(S) URLs against SSRF, embedded credentials, and
    private/loopback/metadata IPs, returning `(url, pinned_ip)` so TCP connects
    directly to the validated IP while preserving Host + TLS SNI (SEC-15).
    """
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    allowed_local = {h.lower() for h in (allow_local_hosts or set())}
    is_explicit_local = host in allowed_local

    if parsed.username or parsed.password:
        raise ValueError("Credentials embedded in URL are not permitted.")
    if not host:
        raise ValueError(f"Invalid URL (missing hostname): {url}")
    if require_https and not is_explicit_local:
        if parsed.scheme != "https":
            raise ValueError(f"Only HTTPS URLs are permitted (got '{parsed.scheme}'): {url}")
    elif parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")

    if is_explicit_local:
        return url, None

    pinned_ip: Optional[str] = None
    try:
        ipaddress.ip_address(host)
        if _is_forbidden_ip(host):
            raise ValueError(f"Blocked private/loopback/metadata IP destination: {host}")
        pinned_ip = host
    except ValueError as ip_exc:
        if "Blocked private" in str(ip_exc):
            raise
        addr_lookup = getaddrinfo_fn or socket.getaddrinfo
        try:
            infos = addr_lookup(
                host,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
        except OSError as dns_exc:
            raise ValueError(f"Unable to resolve host '{host}': {dns_exc}") from dns_exc
        if not infos:
            raise ValueError(f"Unable to resolve host '{host}': no addresses returned")
        for info in infos:
            addr = info[4][0].split("%", 1)[0]
            if _is_forbidden_ip(addr):
                raise ValueError(f"Blocked destination '{host}' resolving to private/internal IP {addr}")
            if pinned_ip is None:
                pinned_ip = addr
    return url, pinned_ip


def validate_remote_url(
    url: str,
    *,
    allow_local_hosts: Optional[Set[str]] = None,
    require_https: bool = True,
    getaddrinfo_fn: Optional[Callable[..., Any]] = None,
) -> str:
    """Strictly validate remote HTTP(S) URLs against SSRF, credentials-in-URL, and private IPs."""
    validated_url, _ = resolve_and_validate_url(
        url,
        allow_local_hosts=allow_local_hosts,
        require_https=require_https,
        getaddrinfo_fn=getaddrinfo_fn,
    )
    return validated_url


def _configured_local_hosts(cfg: Optional[Dict[str, Any]]) -> Set[str]:
    hosts: Set[str] = set()
    if not cfg:
        return hosts
    for key in ("api_base", "raw_base"):
        val = str(cfg.get(key) or "")
        if val:
            h = (urllib.parse.urlparse(val).hostname or "").lower()
            if h in ("127.0.0.1", "localhost", "::1"):
                hosts.add(h)
    return hosts


def _make_pinned_http_class(base_cls, pinned_ip: Optional[str]):
    if not pinned_ip:
        return base_cls

    class _PinnedConn(base_cls):
        @staticmethod
        def _create_connection(address, *args, **kwargs):
            _, port = address
            return socket.create_connection((pinned_ip, port), *args, **kwargs)

    return _PinnedConn


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def __init__(self, pinned_ips: Dict[str, Optional[str]]) -> None:
        super().__init__()
        self._pinned_ips = pinned_ips

    def http_open(self, req):
        host_key = (urllib.parse.urlparse(req.full_url).hostname or "").lower()
        conn_cls = _make_pinned_http_class(http.client.HTTPConnection, self._pinned_ips.get(host_key))
        return self.do_open(conn_cls, req)


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, pinned_ips: Dict[str, Optional[str]]) -> None:
        super().__init__()
        self._pinned_ips = pinned_ips

    def https_open(self, req):
        host_key = (urllib.parse.urlparse(req.full_url).hostname or "").lower()
        conn_cls = _make_pinned_http_class(http.client.HTTPSConnection, self._pinned_ips.get(host_key))
        return self.do_open(conn_cls, req, context=self._context, check_hostname=self._check_hostname)


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(
        self,
        *,
        token_hosts: Set[str],
        allow_local_hosts: Set[str],
        pinned_ips: Dict[str, Optional[str]],
        getaddrinfo_fn: Optional[Callable[..., Any]] = None,
    ) -> None:
        self._token_hosts = token_hosts
        self._allow_local_hosts = allow_local_hosts
        self._pinned_ips = pinned_ips
        self._getaddrinfo_fn = getaddrinfo_fn

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        _, pinned_ip = resolve_and_validate_url(
            resolved,
            allow_local_hosts=self._allow_local_hosts,
            require_https=True,
            getaddrinfo_fn=self._getaddrinfo_fn,
        )
        new_host = (urllib.parse.urlparse(resolved).hostname or "").lower()
        if new_host:
            self._pinned_ips[new_host] = pinned_ip
        new_req = super().redirect_request(req, fp, code, msg, headers, resolved)
        if new_req is not None and new_host not in self._token_hosts:
            new_req.remove_header("Authorization")
            new_req.unredirected_hdrs.pop("Authorization", None)
        return new_req


def _read_bounded_response(resp, max_bytes: int) -> bytes:
    cl = resp.headers.get("Content-Length")
    if cl and cl.isdigit() and int(cl) > max_bytes:
        raise ValueError(f"Remote response exceeds maximum allowed size ({max_bytes} bytes).")

    chunks: List[bytes] = []
    total = 0
    while True:
        chunk = resp.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ValueError(f"Remote response exceeded streaming size ceiling ({max_bytes} bytes).")
        chunks.append(chunk)
    return b"".join(chunks)


def fetch_url_bytes(
    url: str,
    *,
    token: str = "",
    use_etag_cache: bool = False,
    home_dir: Optional[Path] = None,
    timeout: int = 20,
    max_bytes: int = MAX_DOWNLOAD_BYTES,
    allow_local_hosts: Optional[Set[str]] = None,
    trusted_token_hosts: Optional[Set[str]] = None,
    getaddrinfo_fn: Optional[Callable[..., Any]] = None,
    user_agent: str = "engram-hub",
) -> Tuple[bytes, Dict[str, Any]]:
    """
    Fetch bytes from an HTTP(S) URL with IP-pinned SSRF validation, host-scoped
    GitHub Bearer token attachment, redirect credential stripping, streaming
    byte ceiling, and optional ETag cache.
    """
    local_hosts = set(allow_local_hosts or set())
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    _, initial_ip = resolve_and_validate_url(
        url,
        allow_local_hosts=local_hosts,
        require_https=True,
        getaddrinfo_fn=getaddrinfo_fn,
    )
    pinned_ips: Dict[str, Optional[str]] = {host: initial_ip}

    token_hosts = set(TRUSTED_GITHUB_TOKEN_HOSTS)
    if trusted_token_hosts:
        token_hosts |= {h.lower() for h in trusted_token_hosts}

    headers = {
        "User-Agent": user_agent,
        "Accept": "application/vnd.github+json, application/octet-stream, */*",
    }
    if token.strip() and host in token_hosts:
        headers["Authorization"] = f"Bearer {token.strip()}"

    cache = _load_http_cache(home_dir) if use_etag_cache else {}
    cached_entry = cache.get(url) if use_etag_cache else None
    if cached_entry and cached_entry.get("etag"):
        headers["If-None-Match"] = cached_entry["etag"]

    req = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _PinnedHTTPHandler(pinned_ips),
        _PinnedHTTPSHandler(pinned_ips),
        _SafeRedirectHandler(
            token_hosts=token_hosts,
            allow_local_hosts=local_hosts,
            pinned_ips=pinned_ips,
            getaddrinfo_fn=getaddrinfo_fn,
        ),
    )
    try:
        with opener.open(req, timeout=timeout) as resp:
            data = _read_bounded_response(resp, max_bytes)
            etag = resp.headers.get("ETag", "")
            meta = {"status": resp.status, "etag": etag, "from_cache": False}
            if use_etag_cache and etag and len(data) <= 2 * 1024 * 1024:
                try:
                    cache[url] = {"etag": etag, "body": data.decode("utf-8")}
                    _save_http_cache(cache, home_dir)
                except UnicodeDecodeError:
                    pass
            return data, meta
    except urllib.error.HTTPError as exc:
        if exc.code == 304 and cached_entry and "body" in cached_entry:
            return cached_entry["body"].encode("utf-8"), {
                "status": 304,
                "etag": cached_entry.get("etag", ""),
                "from_cache": True,
            }
        raise


def parse_version_tuple(v: str) -> Tuple[int, ...]:
    cleaned = v.strip().lstrip("vV")
    nums = [int(x) for x in re.findall(r"\d+", cleaned)]
    return tuple(nums) if nums else (0, 0, 0)


def is_newer_version(remote: str, local: str) -> bool:
    r = parse_version_tuple(remote)
    l = parse_version_tuple(local)
    max_len = max(len(r), len(l))
    return (r + (0,) * (max_len - len(r))) > (l + (0,) * (max_len - len(l)))


def _detect_zip_top_prefix(zf: zipfile.ZipFile, strip_top_dir: bool) -> str:
    if not strip_top_dir:
        return ""
    names = [info.filename for info in zf.infolist() if not info.is_dir()]
    first_segments = {n.split("/", 1)[0] for n in names if "/" in n}
    return (next(iter(first_segments)) + "/") if len(first_segments) == 1 else ""


def _resolve_zip_member_rel(raw_name: str, top_prefix: str, sub_norm: str) -> str:
    rel = raw_name[len(top_prefix):] if (top_prefix and raw_name.startswith(top_prefix)) else raw_name
    if sub_norm:
        if rel == sub_norm:
            rel = Path(rel).name
        elif rel.startswith(sub_norm + "/"):
            rel = rel[len(sub_norm) + 1:]
        else:
            return ""
    return rel.lstrip("/")


def _stream_zip_member(
    zf: zipfile.ZipFile,
    info: zipfile.ZipInfo,
    target_path: Path,
    prior_bytes: int,
) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    written = 0
    with zf.open(info, "r") as src, open(target_path, "wb") as dst:
        while True:
            buf = src.read(65536)
            if not buf:
                break
            written += len(buf)
            if written > MAX_SINGLE_FILE_BYTES or (prior_bytes + written) > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise ValueError("Archive decompressed size exceeded safe streaming limit.")
            dst.write(buf)


def safe_extract_zip(
    zip_path: Path,
    dest_dir: Path,
    *,
    subpath: str = "",
    strip_top_dir: bool = True,
) -> List[str]:
    """
    Safely extract a zip archive (or a specific subpath) into dest_dir.
    Protects against zip-slip (`../`) and zip bombs.
    """
    dest_dir = dest_dir.resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)
    sub_norm = subpath.strip("/").replace("\\", "/")

    extracted: List[str] = []
    total_bytes = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        top_prefix = _detect_zip_top_prefix(zf, strip_top_dir)
        for info in zf.infolist():
            if info.is_dir():
                continue
            rel_clean = _resolve_zip_member_rel(info.filename.replace("\\", "/"), top_prefix, sub_norm)
            if not rel_clean:
                continue
            if len(Path(rel_clean).parts) > MAX_PATH_DEPTH:
                raise ValueError(f"Archive path exceeds maximum nesting depth ({MAX_PATH_DEPTH}): {rel_clean}")
            if len(extracted) >= MAX_ZIP_FILE_COUNT:
                raise ValueError(f"Archive exceeds maximum safe file count ({MAX_ZIP_FILE_COUNT}).")
            if info.file_size > MAX_SINGLE_FILE_BYTES:
                raise ValueError(f"Single file exceeds maximum safe size (10 MB): {rel_clean}")

            target_path = (dest_dir / rel_clean).resolve()
            if not target_path.is_relative_to(dest_dir):
                raise ValueError(f"Zip-slip path traversal blocked: {info.filename}")
            if total_bytes + info.file_size > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise ValueError("Archive exceeds maximum safe uncompressed size limit (100 MB).")

            _stream_zip_member(zf, info, target_path, total_bytes)
            total_bytes += info.file_size
            extracted.append(rel_clean)

    if not extracted:
        raise ValueError(f"No files found in archive" + (f" matching subpath '{sub_norm}'" if sub_norm else ""))
    return extracted
