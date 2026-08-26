#!/usr/bin/env python3
"""Self-contained, conservative Xianyu HTTP backend.

The backend deliberately implements only the small surface the plugin needs:
session verification and serial search. Browser login lives in browser_login.py
and is always completed manually by the user on Xianyu's official page.
"""

from __future__ import annotations

import asyncio
import hashlib
import http.cookiejar
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Optional


APP_KEY = "34839810"
BASE_URL = "https://h5api.m.goofish.com/h5/{api}/1.0/"
HOME_URL = "https://www.goofish.com/"
LOGIN_USER_API = "mtop.taobao.idlemessage.pc.loginuser.get"
SEARCH_API = "mtop.taobao.idlemtopsearch.pc.search"
BOOTSTRAP_API = "mtop.gaia.nodejs.gaia.idle.data.gw.v2.index.get"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)
ALLOWED_COOKIE_DOMAINS = ("goofish.com", "taobao.com", "tmall.com")
LOGIN_COOKIE_NAMES = {"unb", "cookie2"}
PLAYWRIGHT_VERSION = "1.55.0"


class BackendError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def default_state_dir() -> Path:
    configured = os.environ.get("XIANYU_STATE_DIR")
    if configured:
        return Path(configured).expanduser()
    if os.name == "nt":
        root = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if root:
            return Path(root) / "best-value-xianyu"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "best-value-xianyu"
    root = os.environ.get("XDG_DATA_HOME")
    return (
        Path(root).expanduser() / "best-value-xianyu"
        if root
        else Path.home() / ".local" / "share" / "best-value-xianyu"
    )


def secure_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        path.chmod(0o700)


def secure_write_json(path: Path, payload: Dict[str, Any]) -> None:
    """Atomically write private runtime state without exposing credentials."""
    secure_directory(path.parent)
    descriptor, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    temporary = Path(temporary_name)
    try:
        if os.name != "nt":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        if os.name != "nt":
            path.chmod(0o600)
    except Exception:
        try:
            os.close(descriptor)
        except OSError:
            pass
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
        raise


def secure_read_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    if path.is_symlink():
        raise BackendError("unsafe_session", "refusing to read a symlinked Xianyu session")
    try:
        stat = path.stat()
        if os.name != "nt":
            if stat.st_uid != os.getuid():
                raise BackendError("unsafe_session", "Xianyu session is not owned by this user")
            if stat.st_mode & 0o077:
                path.chmod(0o600)
        payload = json.loads(path.read_text(encoding="utf-8"))
    except BackendError:
        raise
    except (OSError, json.JSONDecodeError) as exc:
        raise BackendError("invalid_session", "cannot read the local Xianyu session") from exc
    if not isinstance(payload, dict):
        raise BackendError("invalid_session", "local Xianyu session must be a JSON object")
    return payload


def _cookie_pairs(value: Any) -> Dict[str, str]:
    if isinstance(value, dict):
        return {
            str(name): str(cookie)
            for name, cookie in value.items()
            if str(name).strip() and str(cookie).strip()
        }
    result: Dict[str, str] = {}
    if isinstance(value, str):
        for part in value.split(";"):
            if "=" not in part:
                continue
            name, cookie = part.split("=", 1)
            if name.strip() and cookie.strip():
                result[name.strip()] = cookie.strip()
    return result


def _safe_cookie_domain(value: Any) -> str:
    domain = str(value or ".goofish.com").strip().lower()
    host = domain.lstrip(".")
    if any(host == allowed or host.endswith(f".{allowed}") for allowed in ALLOWED_COOKIE_DOMAINS):
        return domain
    return ".goofish.com"


def _cookie_domain_allowed(value: Any) -> bool:
    host = str(value or "").strip().lower().lstrip(".")
    return bool(host) and any(
        host == allowed or host.endswith(f".{allowed}") for allowed in ALLOWED_COOKIE_DOMAINS
    )


def normalized_saved_cookies(payload: Optional[Dict[str, Any]]) -> list:
    if not payload:
        return []
    raw = payload.get("cookies")
    if isinstance(raw, list):
        result = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            value = str(item.get("value") or "").strip()
            if not name or not value:
                continue
            if item.get("domain") and not _cookie_domain_allowed(item.get("domain")):
                continue
            result.append(
                {
                    "name": name,
                    "value": value,
                    "domain": _safe_cookie_domain(item.get("domain")),
                    "path": str(item.get("path") or "/"),
                    "secure": bool(item.get("secure", True)),
                }
            )
        return result
    return [
        {"name": name, "value": value, "domain": ".goofish.com", "path": "/", "secure": True}
        for name, value in _cookie_pairs(raw).items()
    ]


def save_browser_cookies(path: Path, cookies: Iterable[Dict[str, Any]]) -> int:
    selected = []
    seen = set()
    for raw in cookies:
        name = str(raw.get("name") or "").strip()
        value = str(raw.get("value") or "").strip()
        if not _cookie_domain_allowed(raw.get("domain")):
            continue
        domain = _safe_cookie_domain(raw.get("domain"))
        if not name or not value:
            continue
        key = (name, domain, str(raw.get("path") or "/"))
        if key in seen:
            continue
        seen.add(key)
        selected.append(
            {
                "name": name,
                "value": value,
                "domain": domain,
                "path": str(raw.get("path") or "/"),
                "secure": bool(raw.get("secure", True)),
            }
        )
    secure_write_json(
        path,
        {
            "version": 1,
            "saved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "cookies": selected,
        },
    )
    return len(selected)


def _jar_cookie(item: Dict[str, Any]) -> http.cookiejar.Cookie:
    domain = _safe_cookie_domain(item.get("domain"))
    return http.cookiejar.Cookie(
        version=0,
        name=str(item["name"]),
        value=str(item["value"]),
        port=None,
        port_specified=False,
        domain=domain,
        domain_specified=True,
        domain_initial_dot=domain.startswith("."),
        path=str(item.get("path") or "/"),
        path_specified=True,
        secure=bool(item.get("secure", True)),
        expires=None,
        discard=True,
        comment=None,
        comment_url=None,
        rest={},
        rfc2109=False,
    )


def _deep_get(value: Any, *keys: str, default: Any = None) -> Any:
    current = value
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return default
        current = current[key]
    return current


def _ret_values(payload: Dict[str, Any]) -> list:
    raw = payload.get("ret") or []
    return raw if isinstance(raw, list) else [raw]


def _ret_success(payload: Dict[str, Any]) -> bool:
    return any(str(item).upper().startswith("SUCCESS") for item in _ret_values(payload))


def _ret_error(payload: Dict[str, Any]) -> BackendError:
    text = " | ".join(str(item) for item in _ret_values(payload))[:500]
    lowered = text.casefold()
    if any(term in lowered for term in ("validate", "captcha", "challenge", "risk", "rgv587", "核身", "验证")):
        return BackendError("challenge_required", "Xianyu requires interactive verification")
    if any(term in lowered for term in ("traffic", "rate", "频繁", "429")):
        return BackendError("rate_limited", "Xianyu temporarily limited this request")
    if any(term in lowered for term in ("session", "login", "登录", "cookie")):
        return BackendError("login_expired", "Xianyu login expired; sign in again through the official page")
    return BackendError("source_error", f"Xianyu request failed: {text or 'unknown response'}")


class BuiltinXianyuBackend:
    def __init__(self, state_dir: Optional[Path] = None):
        self.state_dir = (state_dir or default_state_dir()).expanduser()
        self.session_path = self.state_dir / "session.json"
        self.runtime_dir = self.state_dir / "runtime"
        self.jar: http.cookiejar.CookieJar
        self.opener: urllib.request.OpenerDirector
        self.initialized = False
        self._reset_transport()

    def _reset_transport(self) -> None:
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.initialized = False

    def _set_cookie(self, item: Dict[str, Any]) -> None:
        self.jar.set_cookie(_jar_cookie(item))

    def _cookie_value(self, name: str) -> str:
        fallback = ""
        for cookie in self.jar:
            if cookie.name != name or not cookie.value:
                continue
            if (cookie.domain or "").lstrip(".").endswith("goofish.com"):
                return cookie.value
            fallback = fallback or cookie.value
        return fallback

    def _session_cookies(self) -> list:
        return [
            {
                "name": cookie.name,
                "value": cookie.value,
                "domain": _safe_cookie_domain(cookie.domain),
                "path": cookie.path or "/",
                "secure": bool(cookie.secure),
            }
            for cookie in self.jar
            if cookie.name and cookie.value
        ]

    def _save(self) -> None:
        save_browser_cookies(self.session_path, self._session_cookies())

    def _migrate_legacy_session(self) -> None:
        if self.session_path.exists():
            return
        configured = os.environ.get("XIANYU_LEGACY_SESSION_PATH")
        candidates = []
        if configured:
            candidates.append(Path(configured).expanduser())
        for candidate in candidates:
            if not candidate.is_file() or candidate.is_symlink():
                continue
            try:
                payload = json.loads(candidate.read_text(encoding="utf-8"))
                cookies = normalized_saved_cookies(payload)
            except (OSError, json.JSONDecodeError):
                continue
            if cookies:
                save_browser_cookies(self.session_path, cookies)
                return

    def _load(self) -> None:
        self._migrate_legacy_session()
        payload = secure_read_json(self.session_path)
        for item in normalized_saved_cookies(payload):
            self._set_cookie(item)

    def _request_json(
        self,
        method: str,
        url: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        form: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if params:
            query = urllib.parse.urlencode(params)
            url = f"{url}{'&' if '?' in url else '?'}{query}"
        data = urllib.parse.urlencode(form).encode("utf-8") if form is not None else None
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Referer": HOME_URL,
        }
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=25) as response:
                final_url = str(response.geturl()).casefold()
                if any(marker in final_url for marker in ("/punish", "captcha", "x5sec")):
                    raise BackendError("challenge_required", "Xianyu requires interactive verification")
                body = response.read(5_000_001)
                if len(body) > 5_000_000:
                    raise BackendError("source_error", "Xianyu response exceeded the safety limit")
        except BackendError:
            raise
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise BackendError("rate_limited", "Xianyu temporarily limited this request") from exc
            if exc.code in (401, 403):
                raise BackendError("login_expired", "Xianyu login expired or requires verification") from exc
            raise BackendError("source_error", f"Xianyu returned HTTP {exc.code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise BackendError("source_error", "cannot reach Xianyu") from exc
        try:
            decoded = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BackendError("source_error", "Xianyu returned an invalid response") from exc
        if not isinstance(decoded, dict):
            raise BackendError("source_error", "Xianyu returned an unexpected response")
        return decoded

    def _raw_mtop(self, api: str, payload: Dict[str, Any], token: str, *, spm_cnt: str, spm_pre: str = "") -> Dict[str, Any]:
        timestamp = int(time.time() * 1000)
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        sign = hashlib.md5(f"{token}&{timestamp}&{APP_KEY}&{data}".encode("utf-8")).hexdigest()
        params: Dict[str, Any] = {
            "jsv": "2.7.2",
            "appKey": APP_KEY,
            "t": timestamp,
            "sign": sign,
            "v": "1.0",
            "type": "originaljson",
            "accountSite": "xianyu",
            "dataType": "json",
            "timeout": 20000,
            "api": api,
            "sessionOption": "AutoLoginOnly",
            "spm_cnt": spm_cnt,
        }
        if spm_pre:
            params["spm_pre"] = spm_pre
        return self._request_json(
            "POST",
            BASE_URL.format(api=api),
            params=params,
            form={"data": data},
        )

    def _prime_token(self) -> None:
        if not self._cookie_value("_m_h5_tk"):
            try:
                self._request_json("GET", HOME_URL)
            except BackendError as exc:
                if exc.code != "source_error":
                    raise
        if self._cookie_value("_m_h5_tk"):
            return
        payload = {
            "piUrl": "https://h5.m.goofish.com/wow/moyu/moyu-project/xy-site/pages/announcement"
        }
        self._raw_mtop(
            BOOTSTRAP_API,
            payload,
            "undefined",
            spm_cnt="a21ybx.home.0.0",
        )
        if not self._cookie_value("_m_h5_tk"):
            raise BackendError("source_error", "Xianyu did not issue a request token")

    def _refresh_token(self) -> None:
        expired = [cookie for cookie in self.jar if cookie.name in {"_m_h5_tk", "_m_h5_tk_enc"}]
        for cookie in expired:
            try:
                self.jar.clear(cookie.domain, cookie.path, cookie.name)
            except KeyError:
                pass
        self._prime_token()

    def _mtop(
        self,
        api: str,
        payload: Optional[Dict[str, Any]] = None,
        *,
        spm_cnt: str,
        spm_pre: str = "",
        retry_token: bool = True,
    ) -> Dict[str, Any]:
        self._prime_token()
        token = self._cookie_value("_m_h5_tk").split("_", 1)[0]
        result = self._raw_mtop(api, payload or {}, token, spm_cnt=spm_cnt, spm_pre=spm_pre)
        if _ret_success(result):
            self._save()
            return result
        ret_text = " ".join(str(item).upper() for item in _ret_values(result))
        if retry_token and "TOKEN" in ret_text:
            self._refresh_token()
            return self._mtop(
                api,
                payload,
                spm_cnt=spm_cnt,
                spm_pre=spm_pre,
                retry_token=False,
            )
        raise _ret_error(result)

    def _initialize_sync(self) -> None:
        if self.initialized:
            return
        secure_directory(self.state_dir)
        self._load()
        self.initialized = True

    async def initialize(self) -> None:
        await asyncio.to_thread(self._initialize_sync)

    def _has_login_cookies(self) -> bool:
        return all(self._cookie_value(name) for name in LOGIN_COOKIE_NAMES)

    def _clear_login(self) -> None:
        anonymous = {"_m_h5_tk", "_m_h5_tk_enc", "cna"}
        preserved = [item for item in self._session_cookies() if item["name"] in anonymous]
        self._reset_transport()
        for item in preserved:
            self._set_cookie(item)
        self.initialized = True
        self._save()

    def _probe_login_sync(self) -> Dict[str, Any]:
        self._initialize_sync()
        if not self._has_login_cookies():
            return {
                "logged_in": False,
                "login_expired": False,
                "hint": "未登录。请明确要求 Codex 打开闲鱼官方登录页，然后用闲鱼 App 扫码。",
            }
        try:
            self._mtop(LOGIN_USER_API, {}, spm_cnt="a21ybx.im.0.0")
        except BackendError as exc:
            if exc.code in {"login_required", "login_expired"}:
                self._clear_login()
                return {
                    "logged_in": False,
                    "login_expired": True,
                    "hint": "闲鱼登录已失效，请重新打开官方登录页扫码。",
                }
            raise
        return {"logged_in": True, "login_expired": False, "hint": ""}

    async def probe_login(self) -> Dict[str, Any]:
        return await asyncio.to_thread(self._probe_login_sync)

    def filters(self, arguments: Dict[str, Any]) -> Dict[str, Any]:
        return {
            key: arguments.get(key)
            for key in ("sort", "min_price", "max_price", "province", "city", "publish_days")
            if arguments.get(key) is not None
        }

    @staticmethod
    def _search_payload(keyword: str, page: int, filters: Dict[str, Any]) -> Dict[str, Any]:
        order = {
            "newest": ("create", "desc"),
            "price_asc": ("price", "asc"),
            "price_desc": ("price", "desc"),
            "default": ("", ""),
        }
        sort_field, sort_value = order[filters.get("sort", "newest")]
        constraints = []
        minimum = filters.get("min_price")
        maximum = filters.get("max_price")
        if minimum is not None or maximum is not None:
            constraints.append(f"priceRange:{minimum or 0},{maximum if maximum is not None else 99999999}")
        if filters.get("publish_days") is not None:
            constraints.append(f"publishDays:{filters['publish_days']}")
        province = str(filters.get("province") or "").strip()
        city = str(filters.get("city") or "").strip()
        extra = "{}"
        if province or city:
            extra = json.dumps(
                {
                    "divisionList": [{"province": province, "city": city}],
                    "excludeMultiPlacesSellers": "0",
                    "extraDivision": "",
                },
                ensure_ascii=False,
                separators=(",", ":"),
            )
        return {
            "pageNumber": page,
            "keyword": keyword,
            "fromFilter": filters.get("sort", "newest") != "default" or bool(constraints or province or city),
            "rowsPerPage": 30,
            "sortValue": sort_value,
            "sortField": sort_field,
            "customDistance": "",
            "gps": "",
            "propValueStr": {"searchFilter": (";".join(constraints) + ";") if constraints else ""},
            "customGps": "",
            "searchReqFromPage": "pcSearch",
            "extraFilterValue": extra,
            "userPositionJson": "{}",
        }

    @staticmethod
    def _item_url(value: Any) -> str:
        text = str(value or "").strip()
        if text.startswith("fleamarket://"):
            parsed = urllib.parse.urlsplit(text)
            identifier = urllib.parse.parse_qs(parsed.query).get("id", [""])[0]
            return f"https://www.goofish.com/item?id={identifier}" if identifier else ""
        return text

    @staticmethod
    def _parse_results(payload: Dict[str, Any]) -> list:
        if "NoneOfResult" in str(payload):
            return []
        raw_items = _deep_get(payload, "data", "resultList", default=[])
        if not isinstance(raw_items, list):
            return []
        results = []
        for raw in raw_items:
            content = _deep_get(raw, "data", "item", "main", "exContent", default={})
            click = _deep_get(raw, "data", "item", "main", "clickParam", "args", default={})
            target = _deep_get(raw, "data", "item", "main", "targetUrl", default="")
            if not isinstance(content, dict):
                continue
            price_parts = content.get("price") or []
            if isinstance(price_parts, list):
                price = "".join(
                    str(part.get("text") or "") for part in price_parts if isinstance(part, dict)
                ).replace("当前价", "").strip()
            else:
                price = str(price_parts or "").strip()
            published = click.get("publishTime") if isinstance(click, dict) else None
            published_at = "未知时间"
            if str(published or "").isdigit():
                published_at = datetime.fromtimestamp(int(published) / 1000).strftime("%Y-%m-%d %H:%M")
            results.append(
                {
                    "商品标题": str(content.get("title") or "未知标题"),
                    "当前售价": price or "价格异常",
                    "发货地区": str(content.get("area") or "地区未知"),
                    "商品链接": BuiltinXianyuBackend._item_url(target),
                    "发布时间": published_at,
                }
            )
        return results

    def _search_page_sync(self, keyword: str, page: int, filters: Dict[str, Any]) -> list:
        self._initialize_sync()
        payload = self._search_payload(keyword, page, filters)
        response = self._mtop(
            SEARCH_API,
            payload,
            spm_cnt="a21ybx.search.0.0",
            spm_pre="a21ybx.search.searchInput.0",
        )
        return self._parse_results(response)

    async def search_page(self, keyword: str, page: int, filters: Dict[str, Any]) -> list:
        return await asyncio.to_thread(self._search_page_sync, keyword, page, filters)

    def _managed_python(self) -> Path:
        return self.runtime_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    def _ensure_login_runtime(self) -> Path:
        secure_directory(self.runtime_dir)
        python = self._managed_python()
        if not python.is_file():
            completed = subprocess.run(
                [sys.executable, "-m", "venv", str(self.runtime_dir)],
                text=True,
                capture_output=True,
                timeout=120,
                check=False,
            )
            if completed.returncode != 0:
                raise BackendError("setup_required", "could not create the private login runtime")
        probe = subprocess.run(
            [str(python), "-c", "import playwright"],
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        if probe.returncode != 0:
            installed = subprocess.run(
                [
                    str(python),
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "--quiet",
                    f"playwright=={PLAYWRIGHT_VERSION}",
                ],
                text=True,
                capture_output=True,
                timeout=240,
                check=False,
            )
            if installed.returncode != 0:
                raise BackendError(
                    "setup_required",
                    "could not install the private browser-login dependency",
                )
        return python

    def _login_sync(self, timeout: int) -> Dict[str, Any]:
        python = self._ensure_login_runtime()
        helper = Path(__file__).with_name("browser_login.py")
        try:
            completed = subprocess.run(
                [
                    str(python),
                    str(helper),
                    "--session-path",
                    str(self.session_path),
                    "--timeout",
                    str(timeout),
                ],
                text=True,
                capture_output=True,
                timeout=timeout + 45,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BackendError("login_timeout", "Xianyu login timed out") from exc
        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        try:
            payload = json.loads(lines[-1]) if lines else {}
        except json.JSONDecodeError:
            payload = {}
        if completed.returncode != 0 or not payload.get("logged_in"):
            code = str(payload.get("code") or "login_required")
            message = str(payload.get("message") or "Xianyu login was not completed")
            raise BackendError(code, message[:300])
        self._reset_transport()
        return {
            "status": "success",
            "source": "xianyu",
            "logged_in": True,
            "hint": "已通过闲鱼官方页面完成扫码登录。",
        }

    async def login(self, timeout: int = 180) -> Dict[str, Any]:
        return await asyncio.to_thread(self._login_sync, timeout)
