# -*- coding: utf-8 -*-
# ==============================================================================
#  @XIRUSMODZ BR RANK GLORY — Pure Flask API (Zero Web UI, Unlimited Requests)
#  Endpoints: /launch, /data, /stop, /start, /restart, /pause, /resume, /all
# ==============================================================================
import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

import asyncio
import atexit
import base64
import gzip
import json
import re
import secrets
import sys
import threading
import time
import uuid
import warnings
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple

try:
    import fcntl
except ImportError:
    fcntl = None

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
else:
    try:
        import resource
        _soft_fd, _hard_fd = resource.getrlimit(resource.RLIMIT_NOFILE)
        _target_fd = min(65535, _hard_fd) if _hard_fd and _hard_fd > 0 else 65535
        if _soft_fd < _target_fd:
            resource.setrlimit(resource.RLIMIT_NOFILE, (_target_fd, _hard_fd))
    except Exception:
        pass

warnings.filterwarnings("ignore")
try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass

import httpx
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from flask import Flask, Response, jsonify, request, stream_with_context

import br_engine
import infoClan_pb2
from guest_generator import AccountGenerator
from squad_pool import SquadWorkerPool

# ==================== FIXED CONFIGURATION ====================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
API_HOST = os.environ.get("HOST", "0.0.0.0")
API_PORT = int(os.environ.get("PORT", 25573))

# Fixed Bio & Guest Prefix (pre-configured, applied automatically to all bots)
FIXED_BIO_PREFIX = os.environ.get("FIXED_BIO_PREFIX", "@XIRUSMODZ").strip()
FIXED_GUEST_PREFIX = os.environ.get("FIXED_GUEST_PREFIX", "xɪʀᴜꜱᴍᴏᴅᴢ").strip() or "xɪʀᴜꜱᴍᴏᴅᴢ"

# Strict 1 active target at a time; all others wait in FIFO queue
MAX_CONCURRENT_TARGETS = 1

# Auto-complete after 5 consecutive "no match found" timeouts (after waiting for active matches to finish)
NO_MATCH_AUTO_COMPLETE_LIMIT = max(1, int(os.environ.get("NO_MATCH_LIMIT", "5") or 5))
MAX_DRAIN_WAIT_SECONDS = int(os.environ.get("MAX_DRAIN_WAIT_SECONDS", "1800") or 1800)

# Match engine capacity
MAX_CONCURRENT_PER_MEMBER = int(os.environ.get("MAX_CONCURRENT_PER_MEMBER", "250") or 250)
MAX_CONCURRENT_MATCHES = int(os.environ.get("MAX_CONCURRENT_MATCHES", "2000") or 2000)

# Data storage paths
TEAMS_DIR = os.path.join(CURRENT_DIR, "teams")
TICKETS_FILE = os.path.join(CURRENT_DIR, "tickets.json")
CLAN_HISTORY_FILE = os.path.join(CURRENT_DIR, "clan_history.json")
TOKEN_CACHE_FILE = os.path.join(CURRENT_DIR, "token_cache.json")
os.makedirs(TEAMS_DIR, exist_ok=True)

TOKEN_CACHE_TTL = 21600
_CLAN_CACHE_TTL = 6.0
_CLAN_MATCH_REFRESH_COOLDOWN = 12.0
_DEFAULT_CLAN_API_JWT = os.getenv("FF_JWT", "")

# ==================== AES & REGION HELPERS ====================
def _unwrap_aes_cfg() -> Tuple[bytes, bytes]:
    import hashlib as _hl, hmac as _hm, zlib as _zl
    from Crypto.Cipher import AES as _AE
    _sa = bytes((139, 25, 228, 113, 3, 200, 93, 162, 71, 144, 30, 191, 100, 58, 213, 12))
    _sb = bytes((47, 122, 145, 68, 189, 8, 230, 83, 193, 23, 136, 110, 169, 48, 245, 114))
    _mk = _hl.pbkdf2_hmac("sha256", _sa, _sb, 23, dklen=48)
    _wk, _wi, _mk2 = _mk[:16], _mk[16:32], _mk[32:48]
    _om = _hl.sha256(_wi + _sa).digest() + _hl.sha256(_sb + _wk).digest()
    _enc = bytes((14, 165, 252, 210, 84, 117, 244, 12, 172, 16, 77, 151, 82, 252, 14, 169, 168, 93, 37, 163, 254, 221, 255, 39)) + bytes((117, 251, 58, 181, 124, 51, 61, 174, 62, 69, 18, 192, 239, 67, 91, 159, 89, 254, 120, 167, 238, 254, 62, 196))
    _p = _AE.new(_wk, _AE.MODE_CBC, _wi).decrypt(bytes(b ^ _om[i % len(_om)] for i, b in enumerate(_enc)))
    _ks = _hm.new(_mk2, _sb + _sa, _hl.sha512).digest()
    _l4 = _zl.decompress(bytes(b ^ _ks[i % len(_ks)] for i, b in enumerate(_p[1:1 + _p[0]])))
    _pm = (19, 3, 27, 8, 14, 30, 1, 22, 11, 25, 6, 17, 0, 29, 13, 24, 5, 20, 9, 31, 15, 2, 26, 12, 28, 7, 18, 4, 21, 10, 16, 23)
    _out = bytearray(32)
    for i, pos in enumerate(_pm):
        v = _l4[i] ^ ((i * 29 + 17) & 0xFF)
        r = (i * 3 + 5) & 7
        _out[pos] = ((v >> r) | (v << (8 - r))) & 0xFF
    return bytes(_out[:16]), bytes(_out[16:])


AES_KEY, AES_IV = _unwrap_aes_cfg()
del _unwrap_aes_cfg

REGION_CLIENT_URLS = {
    "IND": "https://clientbp.freefireind.in",
    "BR": "https://client.us.freefiremobile.com",
    "US": "https://client.us.freefiremobile.com",
    "NA": "https://client.us.freefiremobile.com",
    "SAC": "https://client.us.freefiremobile.com",
    "SG": "https://client.us.freefiremobile.com",
}

SUPPORTED_REGIONS = (
    "IND", "BD", "ID", "SG", "PK", "VN", "TH", "BR", "ME",
    "NA", "US", "TW", "RU", "SAC", "CIS", "EU", "LK",
)

REGION_ALIAS = {
    "IN": "IND",
    "INDIA": "IND",
    "BANGLADESH": "BD",
    "NEPAL": "BD",
    "INDONESIA": "ID",
    "SINGAPORE": "SG",
    "PAKISTAN": "PK",
    "VIETNAM": "VN",
    "THAILAND": "TH",
    "BRAZIL": "BR",
    "MIDDLE EAST": "ME",
    "MENA": "ME",
    "EUROPE": "EU",
    "RUSSIA": "CIS",
    "TAIWAN": "TW",
    "SRILANKA": "LK",
    "SRI LANKA": "LK",
    "NORTH AMERICA": "NA",
    "LATAM": "SAC",
}


def _normalize_region(raw: Any) -> Tuple[Optional[str], Optional[str]]:
    if raw is None or str(raw).strip() == "":
        return "IND", None
    r = str(raw).strip().upper()
    mapped = REGION_ALIAS.get(r, r)
    if mapped not in SUPPORTED_REGIONS:
        return None, f"Unsupported region '{raw}'. Supported regions: {', '.join(SUPPORTED_REGIONS)}"
    return mapped, None


def _default_client_url(region: str = "IND") -> str:
    return REGION_CLIENT_URLS.get(str(region or "IND").upper(), "https://clientbp.ppmainecoonghj.com")


def _normalize_server_url(url: Optional[str], region: str = "IND") -> str:
    reg = str(region or "IND").upper()
    u = str(url or "").strip().rstrip("/")
    if reg == "IND":
        if not u or "client.ind.freefiremobile.com" in u or "ppmainecoonghj.com" in u:
            return "https://clientbp.freefireind.in"
    return u or _default_client_url(reg)


def _fmt_ts(ts: Optional[float]) -> Optional[str]:
    if not ts:
        return None
    try:
        ist = timezone(timedelta(hours=5, minutes=30))
        return datetime.fromtimestamp(float(ts), tz=ist).strftime("%Y-%m-%d %H:%M:%S IST")
    except Exception:
        return None


# ==================== HTTP CLIENT & ATOMIC JSON ====================
_HTTP_CLIENT: Optional[httpx.AsyncClient] = None
_FILE_IO_LOCK = threading.Lock()


def _get_http_client() -> httpx.AsyncClient:
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed:
        lim = httpx.Limits(max_connections=80, max_keepalive_connections=25)
        try:
            tr = httpx.AsyncHTTPTransport(verify=False, local_address="0.0.0.0", retries=1)
            _HTTP_CLIENT = httpx.AsyncClient(timeout=15.0, verify=False, limits=lim, transport=tr)
        except Exception:
            _HTTP_CLIENT = httpx.AsyncClient(timeout=15.0, verify=False, limits=lim)
    return _HTTP_CLIENT


def _atomic_write_json(path: str, data: Any, indent: Optional[int] = 2) -> None:
    with _FILE_IO_LOCK:
        try:
            tmp = f"{path}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                if indent is not None:
                    json.dump(data, f, ensure_ascii=False, indent=indent, default=str)
                else:
                    json.dump(data, f, ensure_ascii=False, separators=(",", ":"), default=str)
            os.replace(tmp, path)
        except Exception:
            pass


def _read_json(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


# ==================== PROTOBUF & BIO HELPERS ====================
def encode_varint(n: int) -> bytes:
    if n < 0:
        return b""
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            break
    return bytes(out)


def create_proto(fields: Dict[Any, Any]) -> bytes:
    buf = bytearray()
    for field_num, value in fields.items():
        fn = int(field_num)
        if isinstance(value, int):
            buf.extend(encode_varint((fn << 3) | 0))
            buf.extend(encode_varint(value))
        elif isinstance(value, str):
            enc = value.encode("utf-8")
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(enc)))
            buf.extend(enc)
        elif isinstance(value, (bytes, bytearray)):
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(value)))
            buf.extend(value)
        elif isinstance(value, dict):
            sub = create_proto(value)
            buf.extend(encode_varint((fn << 3) | 2))
            buf.extend(encode_varint(len(sub)))
            buf.extend(sub)
    return bytes(buf)


def _bio_encrypt(bio: str) -> bytes:
    payload = {2: 1, 5: "", 6: "", 8: str(bio), 11: "", 12: "", 16: ""}
    raw = create_proto(payload)
    return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(raw, AES.block_size))


async def update_bio(token: str, user_bio: str, region: str = "IND", server_url: Optional[str] = None) -> dict:
    if not token or not user_bio:
        return {"ok": False, "error": "token and bio required"}
    try:
        base_url = _normalize_server_url(server_url, region).rstrip("/")
        host = base_url.replace("https://", "").replace("http://", "").split("/")[0]
        enc_body = _bio_encrypt(user_bio)
        hdrs = {
            "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "X-GA-SV": str(int(time.time())),
            "Authorization": f"Bearer {token}",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Unity-Version": "2022.3.47f1",
            "Content-Length": str(len(enc_body)),
            "Host": host,
        }
        hc = _get_http_client()
        resp = await hc.post(f"{base_url}/UpdateSocialBasicInfo", headers=hdrs, content=enc_body, timeout=20.0)
        if resp.status_code == 200:
            return {"ok": True}
        return {"ok": False, "error": f"HTTP {resp.status_code}"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _create_clan_payload(clan_id: str) -> Optional[bytes]:
    try:
        raw = encode_varint(0x08) + encode_varint(int(clan_id))
        return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(raw, AES.block_size))
    except Exception:
        return None


def _build_clan_headers(jwt_token: str, host: str, server_time: int = 0) -> Dict[str, str]:
    return {
        "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/x-www-form-urlencoded",
        "X-GA": "v1 1",
        "X-GA-SV": str(int(server_time or time.time())),
        "ReleaseVersion": "OB56",
        "X-Unity-Version": "2022.3.47f1",
        "Host": host,
    }


async def join_clan(jwt_token: str, clan_id: str, region: str = "IND", server_url: Optional[str] = None, server_time: int = 0) -> Tuple[bool, str]:
    try:
        reg = str(region or "IND").upper()
        payload = _create_clan_payload(clan_id)
        if not payload:
            return False, "Payload construction failed"
        primary = _normalize_server_url(server_url, reg)
        urls = [primary]
        reg_def = _default_client_url(reg)
        if reg_def and reg_def not in urls:
            urls.append(reg_def)
        if reg == "IND" and "https://client.ind.freefiremobile.com" not in urls:
            urls.append("https://client.ind.freefiremobile.com")

        hc = _get_http_client()
        last_err = ""
        for burl in urls:
            host = burl.replace("https://", "").replace("http://", "").split("/")[0]
            url = f"{burl.rstrip('/')}/RequestJoinClan"
            hdrs = _build_clan_headers(jwt_token, host, server_time)
            for att in range(2):
                try:
                    resp = await hc.post(url, headers=hdrs, content=payload, timeout=15.0)
                    body_err = br_engine._decode_clan_error_text(resp.content)
                    if resp.status_code == 200 and not any(k in body_err.upper() for k in ("BR_CLAN_", "NF_CLAN_", "ERR_")):
                        return True, ""
                    err_msg = body_err or f"HTTP {resp.status_code}"
                    last_err = err_msg
                    if "ALREADY_IN" in err_msg.upper():
                        return True, err_msg
                    if resp.status_code == 400 and br_engine._clan_is_permanent_err(err_msg):
                        return False, err_msg
                    if resp.status_code < 500:
                        break
                except Exception as exc:
                    last_err = f"{type(exc).__name__}: {str(exc).strip()}".rstrip(": ")
                if att == 0:
                    await asyncio.sleep(0.5)
        return False, last_err or "RequestJoinClan unreachable"
    except Exception as e:
        return False, str(e)


# ==================== CLAN PROTOBUF DECODER (LIVE GLORY) ====================
_CLAN_IST = timezone(timedelta(hours=5, minutes=30))
_CLAN_ROLE_MAP = {1: "member", 2: "officer", 3: "leader", 4: "acting_leader"}
_CLAN_GENDER_MAP = {1: "male", 2: "female"}
_CLAN_VALID_FIRST_BYTES = {
    0x08, 0x0A, 0x10, 0x12, 0x18, 0x1A, 0x20, 0x22, 0x28, 0x2A,
    0x30, 0x32, 0x38, 0x3A, 0x40, 0x42, 0x48, 0x4A, 0x50, 0x52,
    0x58, 0x5A, 0x60, 0x62, 0x68, 0x6A, 0x70, 0x72, 0x78, 0x7A,
}


def _read_varint_pb(data: bytes, pos: int) -> Tuple[int, int]:
    shift = 0
    result = 0
    while True:
        if pos >= len(data):
            raise IndexError("varint overflow")
        b = data[pos]
        pos += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            break
        shift += 7
        if shift > 63:
            raise ValueError("varint too long")
    return result, pos


def _try_parse_nested_pb(raw: bytes, depth: int, max_depth: int):
    if len(raw) < 2 or raw[0] not in _CLAN_VALID_FIRST_BYTES:
        return None
    if all(0x20 <= b < 0x7F for b in raw):
        return None
    try:
        parsed = _parse_clan_protobuf(raw, depth + 1, max_depth, strict=True)
        if isinstance(parsed, dict) and parsed:
            return parsed
    except Exception:
        return None
    return None


def _parse_clan_protobuf(data: bytes, depth: int = 0, max_depth: int = 8, strict: bool = False):
    if depth > max_depth:
        return None if strict else data.hex()
    result: Dict[str, Any] = {}
    pos = 0
    n = len(data)
    while pos < n:
        try:
            tag, pos = _read_varint_pb(data, pos)
        except (IndexError, ValueError):
            if strict:
                return None
            return data.hex() if depth == 0 else result
        field_num = tag >> 3
        wire_type = tag & 0x07
        if field_num <= 0 or wire_type not in (0, 1, 2, 5):
            return None if strict else result
        key = str(field_num)
        try:
            if wire_type == 0:
                val, pos = _read_varint_pb(data, pos)
            elif wire_type == 1:
                if pos + 8 > n:
                    return None if strict else result
                val = int.from_bytes(data[pos:pos + 8], "little")
                pos += 8
            elif wire_type == 2:
                length, pos = _read_varint_pb(data, pos)
                if length < 0 or pos + length > n:
                    return None if strict else result
                raw = data[pos:pos + length]
                pos += length
                nested = _try_parse_nested_pb(raw, depth, max_depth)
                if nested is not None:
                    val = nested
                else:
                    try:
                        s = raw.decode("utf-8")
                        val = s if s.isprintable() else raw.hex()
                    except UnicodeDecodeError:
                        val = raw.hex()
            elif wire_type == 5:
                if pos + 4 > n:
                    return None if strict else result
                val = int.from_bytes(data[pos:pos + 4], "little")
                pos += 4
            else:
                return None if strict else result
        except (IndexError, ValueError):
            return None if strict else result
        if key in result:
            if not isinstance(result[key], list):
                result[key] = [result[key]]
            result[key].append(val)
        else:
            result[key] = val
    if strict and pos != n:
        return None
    return result


def _fix_clan_nickname(raw: Any) -> Any:
    if not isinstance(raw, str):
        return raw
    try:
        return raw.encode("latin-1").decode("utf-8", "replace")
    except Exception:
        return raw


def _decode_clan_member_entry(m: Any) -> Optional[dict]:
    if not isinstance(m, dict):
        return None
    inner = m.get("1")
    if isinstance(inner, list):
        inner = inner[0] if inner else None
    if not isinstance(inner, dict):
        return None
    uid = inner.get("1")
    if isinstance(uid, list):
        uid = uid[0] if uid else None
    if not uid:
        return None
    role = m.get("4")
    if isinstance(role, list):
        role = role[0] if role else None
    total_glory = m.get("11")
    if isinstance(total_glory, list):
        total_glory = total_glory[0] if total_glory else None
    weekly_glory = m.get("10")
    if isinstance(weekly_glory, list):
        weekly_glory = weekly_glory[0] if weekly_glory else None
    return {
        "nickname": _fix_clan_nickname(inner.get("3")),
        "uid": uid,
        "level": inner.get("6"),
        "exp": inner.get("7"),
        "clan_role": _CLAN_ROLE_MAP.get(role, f"role_{role}") if role is not None else None,
        "weekly_glory": int(weekly_glory or 0),
        "total_glory": int(total_glory or 0),
    }


def _extract_member_glory_maps(raw_bytes: bytes) -> Tuple[Dict[str, int], Dict[str, int], Dict[str, dict]]:
    weekly_map: Dict[str, int] = {}
    total_map: Dict[str, int] = {}
    details_map: Dict[str, dict] = {}
    if not raw_bytes or len(raw_bytes) < 4:
        return weekly_map, total_map, details_map
    body = raw_bytes
    if body[:2] == b"\x1f\x8b":
        try:
            body = gzip.decompress(body)
        except OSError:
            pass
    for off in (0, 64, 48, 32, 16):
        if len(body) <= off + 3:
            continue
        parsed = _parse_clan_protobuf(body[off:])
        if not isinstance(parsed, dict) or not parsed:
            continue
        root = parsed.get("1")
        if isinstance(root, dict):
            root = [root]
        if not isinstance(root, list):
            root = []
        for item in root:
            mem = _decode_clan_member_entry(item)
            if not mem:
                continue
            muid = str(mem.get("uid") or "").strip()
            if not muid or muid == "0":
                continue
            wg = int(mem.get("weekly_glory") or 0)
            tg = int(mem.get("total_glory") or 0)
            weekly_map[muid] = wg if wg > 0 else tg
            total_map[muid] = tg if tg > 0 else wg
            details_map[muid] = mem
        if weekly_map:
            return weekly_map, total_map, details_map

    # Fallback via infoClan_pb2
    for off in (0, 64, 48, 32, 16):
        if len(body) <= off + 4:
            continue
        try:
            pb = infoClan_pb2.GuildInfoResponse()
            pb.ParseFromString(body[off:])
            if pb.members:
                for m in pb.members:
                    muid = str(getattr(m.basicInfo, "uid", 0) or 0)
                    if muid and muid != "0":
                        wg = int(getattr(m, "weeklyActivity", 0) or getattr(m, "contribution", 0) or 0)
                        tg = int(getattr(m, "totalActivity", 0) or wg)
                        weekly_map[muid] = wg if wg > 0 else tg
                        total_map[muid] = tg
                if weekly_map:
                    return weekly_map, total_map, details_map
        except Exception:
            pass
    return weekly_map, total_map, details_map


def _extract_guild_main_info(raw_bytes: bytes, cid: str, default_region: str) -> Optional[Tuple[Dict[str, Any], Dict[str, int]]]:
    if not raw_bytes or len(raw_bytes) < 10:
        return None
    for off in (0, 64, 48, 32, 16):
        if len(raw_bytes) <= off + 6:
            continue
        try:
            resp_pb = infoClan_pb2.GuildInfoResponse()
            resp_pb.ParseFromString(raw_bytes[off:])
            gi = resp_pb.guildInfo
            if gi and (gi.clanName or gi.clanId):
                info = {
                    "clan_id": str(gi.clanId or cid),
                    "clan_name": str(gi.clanName or f"Guild {cid}"),
                    "captain_uid": int(gi.captainUid or 0),
                    "level": int(gi.clanLevel or 1),
                    "capacity": int(gi.capacity or 55),
                    "member_count": int(gi.memberNum or 0),
                    "approval_method": int(getattr(gi, "approvalMethod", 0) or 0),
                    "slogan": str(gi.slogan or gi.description or ""),
                    "region": str(gi.region or default_region or "IND"),
                    "honor_points": int(gi.honorPoints or 0),
                    "total_glory": int(gi.totalActivity or 0),
                    "weekly_glory": int(gi.weeklyActivity or 0),
                }
                m_map: Dict[str, int] = {}
                for m in getattr(resp_pb, "members", []) or []:
                    muid = str(getattr(m.basicInfo, "uid", 0) or 0)
                    if muid and muid != "0":
                        m_map[muid] = int(getattr(m, "weeklyActivity", 0) or getattr(m, "contribution", 0) or getattr(m, "totalActivity", 0) or 0)
                return info, m_map
        except Exception:
            pass
    return None


# ==================== BOT STATE & TICKET STORE ====================
class BotState:
    def __init__(self):
        self.accounts: Dict[str, dict] = {}
        self.account_credentials: Dict[str, dict] = {}
        self.account_workers: Dict[str, asyncio.Task] = {}
        self.auth_to_game_id: Dict[str, str] = {}
        self.game_to_auth_id: Dict[str, str] = {}
        self.writers: Dict[str, list] = {}
        self.logs: List[dict] = []
        self._log_lock = threading.RLock()
        self._log_cond = threading.Condition(self._log_lock)
        self._log_seq = 0
        self.paused: set = set()
        self.start_time = time.time()
        self.day_key = datetime.now().strftime("%Y-%m-%d")
        self.total_matches = 0
        self.matches_started = 0
        self.matches_completed_today = 0
        self.matches_started_today = 0
        self.total_exp_gained = 0
        self.on_match_complete_cb = None
        self.on_no_match_cb = None
        self.on_match_found_cb = None
        self.guild_join_feedback: Dict[str, dict] = {}

    def _roll_daily_counters(self):
        today = datetime.now().strftime("%Y-%m-%d")
        if today != self.day_key:
            self.day_key = today
            self.matches_completed_today = 0
            self.matches_started_today = 0

    def record_join_feedback(self, clan_id: str, ok: bool, err: str = "", reset: bool = False):
        cid = str(clan_id or "").strip()
        if not cid or not cid.isdigit():
            return
        if reset or cid not in self.guild_join_feedback:
            self.guild_join_feedback[cid] = {"ok": 0, "fail": 0, "errors": [], "updated_at": time.time()}
        rec = self.guild_join_feedback[cid]
        rec["updated_at"] = time.time()
        if ok:
            rec["ok"] = int(rec.get("ok", 0)) + 1
            rec["errors"] = [e for e in (rec.get("errors") or []) if br_engine._clan_is_permanent_err(e)]
        else:
            rec["fail"] = int(rec.get("fail", 0)) + 1
            ec = str(err or "").strip()
            if ec and ec not in rec["errors"]:
                rec["errors"].append(ec)

    def log(self, msg: str, level: str = "info", ticket: Optional[str] = None):
        try:
            text = str(msg)
            now_t = time.time()
            t = datetime.fromtimestamp(now_t, tz=_CLAN_IST).strftime("%H:%M:%S IST")
            lvl = str(level or "info").lower()
            tkt = str(ticket).strip().upper() if ticket else None
            if not tkt:
                tm = re.search(r"TKT-[A-F0-9]{6,12}", text)
                if tm:
                    tkt = tm.group(0)
            with self._log_cond:
                self._log_seq += 1
                entry = {
                    "id": self._log_seq,
                    "t": now_t,
                    "time": t,
                    "level": lvl,
                    "ticket": tkt,
                    "message": text,
                }
                self.logs.append(entry)
                if len(self.logs) > 1000:
                    self.logs = self.logs[-1000:]
                self._log_cond.notify_all()
            if "rejected join:" in text:
                m = re.search(r"Guild\s+(\d+)\s+rejected join:\s*(.+)$", text)
                if m:
                    self.record_join_feedback(m.group(1), False, m.group(2))
            elif "Joined / requested Guild" in text:
                m = re.search(r"Guild\s+(\d+)", text)
                if m:
                    self.record_join_feedback(m.group(1), True)
            print(f"[{t}] [@XIRUSMODZ-{lvl.upper()}] {text}", flush=True)
        except Exception:
            pass

    def get_logs(self, after_id: int = 0, limit: int = 200, ticket: Optional[str] = None) -> Tuple[List[dict], int]:
        tkt_filter = str(ticket).strip().upper() if ticket else None
        lim = max(1, min(1000, int(limit or 200)))
        with self._log_lock:
            last_id = self._log_seq
            rows = [r for r in self.logs if r["id"] > after_id]
            if tkt_filter:
                rows = [r for r in rows if r.get("ticket") == tkt_filter or tkt_filter in r.get("message", "")]
            if after_id <= 0 and len(rows) > lim:
                rows = rows[-lim:]
            elif len(rows) > lim:
                rows = rows[:lim]
            return [dict(r) for r in rows], last_id

    def wait_for_logs(self, after_id: int, timeout: float = 15.0, ticket: Optional[str] = None) -> Tuple[List[dict], int]:
        tkt_filter = str(ticket).strip().upper() if ticket else None
        deadline = time.time() + max(0.5, float(timeout))
        with self._log_cond:
            while True:
                rows = [r for r in self.logs if r["id"] > after_id]
                if tkt_filter:
                    rows = [r for r in rows if r.get("ticket") == tkt_filter or tkt_filter in r.get("message", "")]
                if rows:
                    return [dict(r) for r in rows], self._log_seq
                rem = deadline - time.time()
                if rem <= 0:
                    return [], self._log_seq
                self._log_cond.wait(timeout=min(rem, 2.0))

    def _resolve_uid(self, uid: Any) -> str:
        s = str(uid)
        if s in self.accounts:
            return s
        m1 = self.auth_to_game_id.get(s)
        if m1 and m1 in self.accounts:
            return m1
        m2 = self.game_to_auth_id.get(s)
        if m2 and m2 in self.accounts:
            return m2
        return m1 or s

    def get_account(self, uid: Any) -> dict:
        if not uid:
            return {}
        return self.accounts.get(self._resolve_uid(uid), {})

    def register_account(self, uid, nickname, region="IND", level=1, exp=0,
                         likes=0, token=None, auth_uid=None, group_id=None, clan_id=None):
        uid = str(uid)
        auth_s = str(auth_uid) if auth_uid else None
        existing = dict(self.accounts.get(uid, {}))
        if auth_s and auth_s != uid and auth_s in self.accounts:
            old_rec = self.accounts.pop(auth_s)
            for k, v in old_rec.items():
                existing.setdefault(k, v)
        if auth_s:
            self.auth_to_game_id[auth_s] = uid
            self.game_to_auth_id[uid] = auth_s
            if auth_s in self.paused:
                self.paused.add(uid)
        prev_status = existing.get("status")
        cur_status = prev_status if prev_status in ("PAUSED", "IN_MATCH", "SEARCHING", "IN_TEAM", "DRAINING") else "ONLINE"
        self.accounts[uid] = {
            "uid": uid,
            "account_id": uid,
            "nickname": nickname,
            "region": region,
            "level": level,
            "exp": exp,
            "likes": likes,
            "token": token or existing.get("token"),
            "auth_uid": auth_s or existing.get("auth_uid"),
            "group_id": group_id or existing.get("group_id"),
            "clan_id": clan_id or existing.get("clan_id"),
            "status": cur_status,
            "current_exp": exp,
            "initial_exp": existing.get("initial_exp", exp),
            "gained_exp": existing.get("gained_exp", 0),
            "matches": existing.get("matches", 0),
            "matches_played": existing.get("matches", 0),
            "active_matches": existing.get("active_matches", 0),
            "last_match_time": existing.get("last_match_time", "Ready"),
            "is_paused": (cur_status == "PAUSED"),
            "updated_at": time.time(),
        }

    def update_status(self, uid, status, matches=None):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            self.accounts[key]["status"] = status
            if matches is not None:
                self.accounts[key]["active_matches"] = int(matches)
            self.accounts[key]["is_paused"] = (status == "PAUSED")
            self.accounts[key]["updated_at"] = time.time()

    def update_exp(self, uid, exp, level=None):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            a = self.accounts[key]
            old = a.get("current_exp", 0)
            if exp > old:
                diff = exp - old
                a["gained_exp"] = a.get("gained_exp", 0) + diff
                self.total_exp_gained += diff
            a["current_exp"] = exp
            a["exp"] = exp
            if level:
                a["level"] = level
            a["updated_at"] = time.time()

    def increment_match(self, uid):
        self._roll_daily_counters()
        self.total_matches += 1
        self.matches_completed_today += 1
        key = self._resolve_uid(uid)
        if key in self.accounts:
            m = self.accounts[key].get("matches", 0) + 1
            self.accounts[key]["matches"] = m
            self.accounts[key]["matches_played"] = m
            self.accounts[key]["last_match_time"] = datetime.now().strftime("%H:%M:%S")
            self.accounts[key]["updated_at"] = time.time()

    def increment_match_started(self):
        self._roll_daily_counters()
        self.matches_started += 1
        self.matches_started_today += 1

    def report_no_match(self, group_id: str, streak: int, draining: bool = False):
        if self.on_no_match_cb:
            try:
                self.on_no_match_cb(str(group_id), int(streak), bool(draining))
            except Exception:
                pass

    def report_match_found(self, group_id: str):
        if self.on_match_found_cb:
            try:
                self.on_match_found_cb(str(group_id))
            except Exception:
                pass

    def is_paused(self, uid: str) -> bool:
        s = str(uid)
        key = self._resolve_uid(s)
        alt = self.game_to_auth_id.get(key)
        return (s in self.paused) or (key in self.paused) or (bool(alt) and alt in self.paused)

    def toggle_pause(self, uid: str, state: Optional[bool] = None) -> bool:
        s = str(uid)
        key = self._resolve_uid(s)
        alt = self.game_to_auth_id.get(key)
        if state is None:
            state = not self.is_paused(s)
        targets = {x for x in (s, key, alt) if x}
        if state:
            self.paused.update(targets)
            self.update_status(key, "PAUSED")
        else:
            self.paused.difference_update(targets)
            self.update_status(key, "ONLINE")
        return state

    def register_writer(self, uid, w):
        self.writers.setdefault(str(uid), []).append(w)

    def unregister_writer(self, uid, w):
        try:
            self.writers.get(str(uid), []).remove(w)
        except Exception:
            pass

    def close_writers_for_account(self, uid):
        for w in list(self.writers.get(str(uid), [])):
            try:
                w.close()
            except Exception:
                pass
        self.writers[str(uid)] = []


bot_state = BotState()
br_engine.set_bot_state(bot_state)
squad_pool = SquadWorkerPool()

# ==================== PERSISTENT TICKET & QUEUE MANAGER ====================
_tickets_lock = threading.RLock()
_tickets: Dict[str, dict] = {}
_ticket_queue: List[str] = []
_active_ticket_id: Optional[str] = None
_drain_tasks: Dict[str, asyncio.Task] = {}
_launch_tasks: Dict[str, asyncio.Task] = {}

_clan_info_cache: Dict[str, dict] = {}
_clan_match_refresh_ts: Dict[str, float] = {}


def _load_tickets_store():
    global _tickets, _ticket_queue, _active_ticket_id
    raw = _read_json(TICKETS_FILE, {})
    if isinstance(raw, dict):
        tmap = raw.get("tickets")
        qlist = raw.get("queue")
        if isinstance(tmap, dict):
            _tickets = tmap
        if isinstance(qlist, list):
            _ticket_queue = [str(x) for x in qlist if str(x) in _tickets]
        # Clean up interrupted runtime states after server restart
        for tid, rec in _tickets.items():
            st = str(rec.get("status") or "").lower()
            if st in ("initializing", "running", "draining", "paused"):
                rec["status"] = "stopped"
                rec["is_draining"] = False
                if not rec.get("stopped_at"):
                    rec["stopped_at"] = time.time()
                rec["completion_reason"] = rec.get("completion_reason") or "server_restarted"
        _active_ticket_id = None


def _save_tickets_store():
    with _tickets_lock:
        payload = {
            "active_ticket": _active_ticket_id,
            "queue": list(_ticket_queue),
            "tickets": _tickets,
            "updated_at": time.time(),
        }
    _atomic_write_json(TICKETS_FILE, payload, indent=2)


def _new_ticket_id() -> str:
    while True:
        tid = "TKT-" + secrets.token_hex(4).upper()
        if tid not in _tickets:
            return tid


def _save_team_file(ticket_id: str, guild_id: str, region: str, accounts: List[dict]):
    path = os.path.join(TEAMS_DIR, f"group_{ticket_id}.json")
    data = {
        "ticket": ticket_id,
        "group_id": ticket_id,
        "clan_id": str(guild_id),
        "region": str(region).upper(),
        "created_at": time.time(),
        "accounts": accounts,
    }
    _atomic_write_json(path, data, indent=2)


def _load_clan_history() -> dict:
    d = _read_json(CLAN_HISTORY_FILE, {})
    return d if isinstance(d, dict) else {}


def _save_clan_history(data: dict) -> None:
    _atomic_write_json(CLAN_HISTORY_FILE, data, indent=None)


# ==================== LIVE GARENA CLAN GLORY FETCHER ====================
def _jwt_is_fresh(tok: str, server_time: Any = None, cached_at: Any = None) -> Tuple[bool, str]:
    try:
        parts = str(tok).split(".")
        if len(parts) < 2:
            return False, ""
        p = parts[1] + "=" * ((4 - len(parts[1]) % 4) % 4)
        claims = json.loads(base64.urlsafe_b64decode(p))
        exp = float(claims.get("exp") or 0)
        jreg = str(claims.get("lock_region") or claims.get("noti_region") or "").upper()
        try:
            st = float(server_time or 0)
            ca = float(cached_at or 0)
            if exp and st > 0 and ca > 0:
                est_now = st + max(0.0, time.time() - ca)
                if exp < est_now + 15:
                    return False, jreg
        except Exception:
            pass
        return True, jreg
    except Exception:
        return True, ""


def _pick_clan_auth_candidates(region: str = "IND", clan_id: Optional[str] = None, ticket_id: Optional[str] = None) -> List[Tuple[str, str, int]]:
    reg = str(region or "IND").upper()
    target_cid = str(clan_id or "").strip()
    default_url = _default_client_url(reg)
    raw_items = []

    # Prioritize tokens from the target ticket itself first
    if ticket_id and ticket_id in _tickets:
        trec = _tickets[ticket_id]
        treg = str(trec.get("region") or reg).upper()
        tcat = trec.get("started_at") or trec.get("created_at")
        for a in (trec.get("accounts") or []):
            tok = a.get("jwt_token") or a.get("token")
            if tok:
                raw_items.append((0, str(tok), treg, str(a.get("server_url") or ""), a.get("server_time"), tcat, str(trec.get("guild_id") or "")))

    for prio, src in enumerate((
        list(bot_state.account_credentials.values()),
        list(bot_state.accounts.values()),
    ), start=1):
        for item in src:
            if isinstance(item, dict):
                tok = item.get("token") or item.get("jwt_token")
                if tok:
                    raw_items.append((
                        prio,
                        str(tok),
                        str(item.get("region") or "").upper(),
                        str(item.get("server_url") or ""),
                        item.get("server_time"),
                        item.get("cached_at") or item.get("updated_at"),
                        str(item.get("clan_id") or "").strip(),
                    ))

    # Also check token_cache.json & other tickets
    tc = _read_json(TOKEN_CACHE_FILE, {})
    if isinstance(tc, dict):
        for item in tc.values():
            if isinstance(item, dict) and item.get("token"):
                raw_items.append((
                    3,
                    str(item["token"]),
                    str(item.get("region") or "").upper(),
                    str(item.get("server_url") or ""),
                    item.get("server_time"),
                    item.get("cached_at"),
                    "",
                ))

    for tid, trec in list(_tickets.items()):
        if tid == ticket_id:
            continue
        treg = str(trec.get("region") or "").upper()
        tcid = str(trec.get("guild_id") or "")
        for a in (trec.get("accounts") or []):
            tok = a.get("jwt_token") or a.get("token")
            if tok:
                raw_items.append((
                    4,
                    str(tok),
                    treg,
                    str(a.get("server_url") or ""),
                    a.get("server_time"),
                    trec.get("started_at"),
                    tcid,
                ))

    same_clan, same_region, fallback = [], [], []
    seen = set()
    for _prio, tok, ireg, isrv, st, ca, icid in raw_items:
        ok, jreg = _jwt_is_fresh(tok, server_time=st, cached_at=ca)
        eff_reg = jreg or ireg or reg
        eff_url = _normalize_server_url(isrv or _default_client_url(eff_reg), eff_reg)
        key = (tok, eff_url)
        if key in seen:
            continue
        seen.add(key)
        entry = (tok, _normalize_server_url(isrv or default_url, reg) if eff_reg == reg else eff_url, int(st) if st and str(st).isdigit() else 0)
        if target_cid and icid == target_cid and ok:
            same_clan.append(entry)
        elif ok and eff_reg == reg:
            same_region.append(entry)
        elif target_cid and icid == target_cid:
            same_region.append(entry)
        else:
            fallback.append(entry)

    if _DEFAULT_CLAN_API_JWT:
        def_url = _normalize_server_url(os.getenv("FF_BASE_URL", _default_client_url("IND")), "IND")
        if (_DEFAULT_CLAN_API_JWT, def_url) not in seen:
            fallback.append((_DEFAULT_CLAN_API_JWT, def_url, int(time.time())))

    return same_clan + same_region + fallback


async def fetch_clan_info_live(clan_id: str, region: str = "IND", force: bool = False, ticket_id: Optional[str] = None) -> dict:
    cid = str(clan_id or "").strip()
    if not cid or not cid.isdigit():
        return {"ok": False, "clan_id": cid, "clan_name": f"Guild {cid}", "sync_ok": False}

    now = time.time()
    cached = _clan_info_cache.get(cid)
    if not force and cached and (now - cached.get("ts", 0)) < _CLAN_CACHE_TTL:
        return cached["data"]

    hist = _load_clan_history()
    ch = hist.setdefault(cid, {
        "last_info": {},
        "member_glory": {},
        "member_total_glory": {},
        "member_details": {},
        "last_sync_ok": False,
        "last_sync_at": 0,
    })

    info_res: Dict[str, Any] = {}
    member_glory_map: Dict[str, int] = {}
    member_total_map: Dict[str, int] = {}
    member_details_map: Dict[str, dict] = {}
    sync_ok = False

    cands = _pick_clan_auth_candidates(region, clan_id=cid, ticket_id=ticket_id)
    if cands:
        try:
            req_msg = infoClan_pb2.GuildReq()
            req_msg.guildId = int(cid)
            req_msg.garena = 1
            payload_main = AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(req_msg.SerializeToString(), AES.block_size))
            payload_members = AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(create_proto({1: int(cid)}), AES.block_size))
            hc = _get_http_client()
            for tok, base_url, srv_t in cands[:12]:
                host = base_url.replace("https://", "").replace("http://", "").split("/")[0]
                hdrs = _build_clan_headers(tok, host, srv_t if srv_t > 0 else int(now))
                try:
                    if not info_res:
                        r = await hc.post(f"{base_url}/GetClanMainPageInfo", headers=hdrs, content=payload_main)
                        if r.status_code == 200 and r.content and len(r.content) >= 10:
                            parsed = _extract_guild_main_info(r.content, cid, region)
                            if parsed:
                                info_res, m_map = parsed
                                for k, v in m_map.items():
                                    member_glory_map.setdefault(k, v)
                                sync_ok = True
                        elif r.status_code in (400, 404):
                            err_txt = br_engine._decode_clan_error_text(r.content)
                            if "NOT_FOUND" in err_txt.upper() or r.status_code == 404:
                                bot_state.record_join_feedback(cid, False, err_txt or "NF_CLAN_CLAN_NOT_FOUND")
                                break
                    if not member_details_map:
                        try:
                            rm = await hc.post(f"{base_url}/GetClanMembers", headers=hdrs, content=payload_members)
                            if rm.status_code == 200 and rm.content and len(rm.content) >= 4:
                                w_map, t_map, d_map = _extract_member_glory_maps(rm.content)
                                if w_map or d_map:
                                    member_glory_map.update(w_map)
                                    member_total_map.update(t_map)
                                    member_details_map.update(d_map)
                                    sync_ok = True
                        except Exception:
                            pass
                    if info_res and member_details_map:
                        break
                except Exception:
                    continue
        except Exception:
            pass

    if sync_ok:
        ch["last_sync_ok"] = True
        ch["last_sync_at"] = int(now)

    if not info_res:
        info_res = dict(ch.get("last_info") or {})
        info_res.setdefault("clan_id", cid)
        info_res.setdefault("clan_name", f"Guild {cid}")
        info_res.setdefault("captain_uid", 0)
        info_res.setdefault("level", 1)
        info_res.setdefault("capacity", 55)
        info_res.setdefault("member_count", 0)
        info_res.setdefault("approval_method", 0)
        info_res.setdefault("slogan", "")
        info_res.setdefault("region", str(region or "IND").upper())
        info_res.setdefault("honor_points", 0)
        info_res.setdefault("total_glory", 0)
        info_res.setdefault("weekly_glory", 0)

    if member_glory_map:
        ch["member_glory"] = member_glory_map
    if member_total_map:
        ch["member_total_glory"] = member_total_map
    if member_details_map:
        ch["member_details"] = member_details_map
    if sync_ok or not ch.get("last_info"):
        ch["last_info"] = info_res
    hist[cid] = ch
    _save_clan_history(hist)

    out = {
        "ok": True,
        **info_res,
        "member_glory": ch.get("member_glory", {}),
        "member_total_glory": ch.get("member_total_glory", {}),
        "member_details": ch.get("member_details", {}),
        "sync_ok": bool(sync_ok or ch.get("last_sync_ok", False)),
        "updated_at": int(ch.get("last_sync_at") or 0),
    }
    _clan_info_cache[cid] = {
        "ts": now if sync_ok else (now - _CLAN_CACHE_TTL + 2.0),
        "data": out,
    }
    return out


# ==================== GLORY & TICKET METRICS BUILDER ====================
def _bot_candidate_ids(acc: dict, live: Optional[dict] = None) -> List[str]:
    auid = str(acc.get("uid") or "").strip()
    aid = str(acc.get("account_id") or "").strip()
    l_aid = str((live or {}).get("account_id") or "").strip()
    l_uid = str((live or {}).get("uid") or "").strip()
    mapped = str(bot_state.auth_to_game_id.get(auid) or "").strip() if auid else ""
    out: List[str] = []
    for x in (aid, l_aid, l_uid, mapped, auid):
        if x and x != "0" and x not in out:
            out.append(x)
    return out


def _capture_ticket_baseline(ticket_id: str, clan_data: dict) -> None:
    with _tickets_lock:
        trec = _tickets.get(ticket_id)
        if not trec:
            return
        cur_w = int(clan_data.get("weekly_glory") or 0)
        cur_t = int(clan_data.get("total_glory") or 0)
        if not trec.get("baseline_locked") and clan_data.get("sync_ok"):
            trec["before_glory"] = cur_w
            trec["guild_total_glory_before"] = cur_t
            trec["clan_name"] = str(clan_data.get("clan_name") or trec.get("clan_name") or f"Guild {trec['guild_id']}")
            trec["baseline_locked"] = True
        w_map = clan_data.get("member_glory") or {}
        t_map = clan_data.get("member_total_glory") or {}
        d_map = clan_data.get("member_details") or {}
        bb = trec.setdefault("bot_baselines", {})
        for acc in (trec.get("accounts") or []):
            auid = str(acc.get("uid") or "").strip()
            cands = _bot_candidate_ids(acc, bot_state.get_account(auid) if auid else None)
            if not cands:
                continue
            key = cands[0]
            if key in bb:
                continue
            found = next((c for c in cands if c in d_map or c in w_map or c in t_map), None)
            if found:
                det = d_map.get(found) or {}
                pre_w = int(det.get("weekly_glory") if det.get("weekly_glory") is not None else (w_map.get(found) or 0))
                pre_t = int(det.get("total_glory") if det.get("total_glory") is not None else (t_map.get(found) or 0))
                bb[key] = {"weekly": pre_w, "total": pre_t}
            else:
                bb[key] = {"weekly": 0, "total": 0}
    _save_tickets_store()


def _get_ticket_active_matches(ticket_id: str) -> int:
    trec = _tickets.get(ticket_id)
    if not trec:
        return 0
    active_list = []
    for a in (trec.get("accounts") or []):
        auid = str(a.get("uid") or "")
        aid = str(a.get("account_id") or auid)
        live = bot_state.get_account(auid) or bot_state.get_account(aid)
        active_list.append(int(live.get("active_matches") or 0))
    return max(active_list) if active_list else 0


def _build_ticket_data(ticket_id: str, clan_data: Optional[dict] = None) -> Optional[dict]:
    with _tickets_lock:
        trec = _tickets.get(ticket_id)
        if not trec:
            return None
        trec_copy = dict(trec)
        q_pos = (_ticket_queue.index(ticket_id) + 1) if ticket_id in _ticket_queue else None

    status = str(trec_copy.get("status") or "queued").lower()

    # If ticket is already completed/stopped and has a frozen snapshot (and no live refresh passed), return frozen snapshot cleanly
    if status in ("completed", "stopped", "failed") and isinstance(trec_copy.get("final_snapshot"), dict) and clan_data is None:
        snap = dict(trec_copy["final_snapshot"])
        snap["status"] = status
        snap["queue_position"] = q_pos
        return snap

    cid = str(trec_copy.get("guild_id") or "")
    reg = str(trec_copy.get("region") or "IND").upper()
    if clan_data is None:
        cached = _clan_info_cache.get(cid)
        if cached:
            clan_data = cached.get("data") or {}
        else:
            ch = _load_clan_history().get(cid, {})
            li = dict(ch.get("last_info") or {})
            clan_data = {
                **li,
                "member_glory": ch.get("member_glory", {}),
                "member_total_glory": ch.get("member_total_glory", {}),
                "member_details": ch.get("member_details", {}),
                "sync_ok": bool(ch.get("last_sync_ok", False)),
                "updated_at": int(ch.get("last_sync_at") or 0),
            }

    w_map = clan_data.get("member_glory") or {}
    t_map = clan_data.get("member_total_glory") or {}
    d_map = clan_data.get("member_details") or {}
    bb = trec_copy.get("bot_baselines") or {}

    bots_out: List[dict] = []
    seen_ids = set()
    bots_current_glory = 0
    total_glory_given = 0
    active_list = []
    played_list = []
    total_exp_gained = 0
    alive_bots = 0

    for a in (trec_copy.get("accounts") or []):
        auid = str(a.get("uid") or "").strip()
        aid = str(a.get("account_id") or "").strip()
        live = bot_state.get_account(auid) or bot_state.get_account(aid)
        cands = _bot_candidate_ids(a, live)
        primary_id = cands[0] if cands else (aid or auid)
        matched_id = next((c for c in cands if c in d_map or c in w_map or c in t_map), None)
        in_guild = matched_id is not None

        if in_guild:
            det = d_map.get(matched_id) or {}
            cur_w = int(det.get("weekly_glory") if det.get("weekly_glory") is not None else (w_map.get(matched_id) or 0))
            cur_t = int(det.get("total_glory") if det.get("total_glory") is not None else (t_map.get(matched_id) or 0))
            cur_glory = cur_w if cur_w > 0 else cur_t

            base = None
            for k in (primary_id, matched_id, *cands):
                if k in bb and isinstance(bb[k], dict):
                    base = bb[k]
                    break
            base_w = int((base or {}).get("weekly") or 0)
            base_t = int((base or {}).get("total") or 0)
            if cur_w >= base_w and (cur_w > 0 or cur_t == 0):
                gained = cur_w - base_w
            elif cur_t >= base_t:
                gained = cur_t - base_t
            else:
                gained = cur_w
            gained = max(0, int(gained))
            before_b = max(0, cur_glory - gained)
        else:
            cur_w = 0
            cur_t = 0
            cur_glory = 0
            gained = 0
            before_b = 0

        uniq = matched_id or primary_id
        if uniq and uniq not in seen_ids:
            seen_ids.add(uniq)
            bots_current_glory += cur_glory
            total_glory_given += gained

        st = str(live.get("status") or ("OFFLINE" if status in ("completed", "stopped", "failed") else "CONNECTING")).upper()
        paused = bool(live.get("is_paused") or st == "PAUSED")
        am = int(live.get("active_matches") or 0)
        mp = int(live.get("matches_played") or live.get("matches") or 0)
        gx = int(live.get("gained_exp") or 0)
        if not paused and any(k in st for k in ("ONLINE", "IN_MATCH", "SEARCHING", "IN_TEAM", "JOINING", "CONNECTING", "DRAINING")):
            alive_bots += 1
        active_list.append(am)
        played_list.append(mp)
        total_exp_gained += gx

        bots_out.append({
            "uid": str(live.get("uid") or matched_id or primary_id),
            "auth_uid": auid,
            "nickname": str(live.get("nickname") or a.get("nickname") or FIXED_GUEST_PREFIX),
            "status": st,
            "is_paused": paused,
            "in_guild": in_guild,
            "level": int(live.get("level") or a.get("level") or 2),
            "exp": int(live.get("exp") or a.get("exp") or 48),
            "gained_exp": gx,
            "active_matches": am,
            "matches_played": mp,
            "before_glory": before_b,
            "after_glory": cur_glory,
            "glory_given": gained,
            "weekly_glory": cur_w,
            "total_glory": cur_t,
            "last_match_time": live.get("last_match_time") or "Ready",
        })

    cur_guild_w = int(clan_data.get("weekly_glory") or 0)
    cur_guild_t = int(clan_data.get("total_glory") or 0)
    before_w = int(trec_copy.get("before_glory") or 0)
    before_t = int(trec_copy.get("guild_total_glory_before") or 0)
    if before_w <= 0 and cur_guild_w > 0:
        before_w = max(0, cur_guild_w - total_glory_given)
    if before_t <= 0 and cur_guild_t > 0:
        before_t = max(0, cur_guild_t - total_glory_given)

    active_matches = max(active_list) if active_list else 0
    matches_played = max(played_list) if played_list else 0

    started_at = trec_copy.get("started_at")
    ended_at = trec_copy.get("completed_at") or trec_copy.get("stopped_at")
    uptime_sec = int(max(0.0, (ended_at or time.time()) - started_at)) if started_at else 0

    fb = bot_state.guild_join_feedback.get(cid) or {}
    join_errors = list(fb.get("errors") or [])

    return {
        "ok": True,
        "ticket": ticket_id,
        "status": status,
        "stage": trec_copy.get("stage") or status,
        "queue_position": q_pos,
        "mode": trec_copy.get("mode", "generate"),
        "bio_prefix": FIXED_BIO_PREFIX,
        "name_template": FIXED_GUEST_PREFIX,
        "completion_reason": trec_copy.get("completion_reason"),
        "guild": {
            "guild_id": cid,
            "clan_name": str(clan_data.get("clan_name") or trec_copy.get("clan_name") or f"Guild {cid}"),
            "region": reg,
            "level": int(clan_data.get("level") or 1),
            "member_count": int(clan_data.get("member_count") or 0),
            "capacity": int(clan_data.get("capacity") or 55),
            "approval_method": int(clan_data.get("approval_method") or 0),
            "sync_ok": bool(clan_data.get("sync_ok", False)),
            "join_errors": join_errors,
        },
        "glory": {
            "before_glory": before_w,
            "after_glory": cur_guild_w,
            "guild_diff": max(0, cur_guild_w - before_w) if cur_guild_w >= before_w else 0,
            "total_glory_given": total_glory_given,
            "bots_current_glory": bots_current_glory,
            "guild_total_glory_before": before_t,
            "guild_total_glory_after": cur_guild_t,
        },
        "matches": {
            "active_matches": active_matches,
            "matches_played": matches_played,
            "consecutive_no_match": int(trec_copy.get("consecutive_no_match") or 0),
            "no_match_limit": NO_MATCH_AUTO_COMPLETE_LIMIT,
            "is_draining": bool(trec_copy.get("is_draining", False)),
        },
        "bots_summary": {
            "requested_count": int(trec_copy.get("count") or len(bots_out)),
            "total_bots": len(bots_out),
            "alive_bots": alive_bots,
            "in_guild_bots": sum(1 for b in bots_out if b.get("in_guild")),
            "total_exp_gained": total_exp_gained,
        },
        "bots": bots_out,
        "timing": {
            "created_at": _fmt_ts(trec_copy.get("created_at")),
            "started_at": _fmt_ts(started_at),
            "draining_at": _fmt_ts(trec_copy.get("draining_at")),
            "completed_at": _fmt_ts(trec_copy.get("completed_at")),
            "stopped_at": _fmt_ts(trec_copy.get("stopped_at")),
            "uptime_seconds": uptime_sec,
        },
        "last_error": trec_copy.get("last_error"),
        "recent_logs": bot_state.get_logs(after_id=0, limit=15, ticket=ticket_id)[0],
    }


# ==================== TICKET LIFECYCLE & ENGINE CONTROL ====================
async def _stop_ticket_workers(ticket_id: str):
    trec = _tickets.get(ticket_id)
    if not trec:
        return
    accs = trec.get("accounts") or []

    dt = _drain_tasks.pop(ticket_id, None)
    if dt and not dt.done():
        dt.cancel()

    lt = _launch_tasks.pop(ticket_id, None)
    if lt and not lt.done() and lt is not asyncio.current_task():
        lt.cancel()

    try:
        squad_pool.stop_squad(ticket_id, accs)
    except Exception:
        pass
    try:
        br_engine._team_states.pop(ticket_id, None)
    except Exception:
        pass

    for a in accs:
        uid = str(a.get("uid") or "")
        aid = str(a.get("account_id") or "")
        for k in {uid, aid, bot_state.auth_to_game_id.get(uid), bot_state.game_to_auth_id.get(aid)}:
            if not k:
                continue
            try:
                br_engine.cancel_matches_for_uid(k)
            except Exception:
                pass
            task = bot_state.account_workers.pop(k, None)
            if task and not task.done():
                task.cancel()
        target_id = aid or uid
        if target_id:
            bot_state.update_status(target_id, "OFFLINE", 0)
        if uid and uid != target_id:
            bot_state.update_status(uid, "OFFLINE", 0)


async def _finalize_ticket(ticket_id: str, final_status: str, reason: str):
    global _active_ticket_id
    trec = _tickets.get(ticket_id)
    if not trec:
        return

    # Refresh live guild glory BEFORE freezing snapshot
    cid = str(trec.get("guild_id") or "")
    reg = str(trec.get("region") or "IND").upper()
    clan_data = None
    if cid.isdigit():
        try:
            clan_data = await fetch_clan_info_live(cid, region=reg, force=True, ticket_id=ticket_id)
        except Exception:
            clan_data = None

    await _stop_ticket_workers(ticket_id)

    now = time.time()
    with _tickets_lock:
        trec["status"] = final_status
        trec["is_draining"] = False
        trec["completion_reason"] = reason
        if final_status == "completed":
            trec["completed_at"] = now
        else:
            trec["stopped_at"] = now
        if _active_ticket_id == ticket_id:
            _active_ticket_id = None

    snap = _build_ticket_data(ticket_id, clan_data=clan_data)
    with _tickets_lock:
        if snap:
            snap["status"] = final_status
            snap["completion_reason"] = reason
            trec["final_snapshot"] = snap
    _save_tickets_store()
    bot_state.log(f"[TICKET {ticket_id}] Finalized -> {final_status.upper()} ({reason})", "success")

    # Auto-launch next queued target
    await _process_ticket_queue()


async def _drain_and_complete_ticket(ticket_id: str):
    """Wait until all active UDP matches finish, fetch final glory, mark completed, and advance queue."""
    try:
        t0 = time.time()
        bot_state.log(f"[DRAIN {ticket_id}] 5 consecutive no-match reached. Waiting for all active matches to finish...", "warning")
        # Give IPC a moment to sync latest active_matches
        await asyncio.sleep(2.5)
        while True:
            trec = _tickets.get(ticket_id)
            if not trec or trec.get("status") != "draining":
                return
            active_m = _get_ticket_active_matches(ticket_id)
            if active_m <= 0:
                # Double-check after 3s to confirm zero active matches
                await asyncio.sleep(3.0)
                if _get_ticket_active_matches(ticket_id) <= 0:
                    break
            if (time.time() - t0) >= MAX_DRAIN_WAIT_SECONDS:
                bot_state.log(f"[DRAIN {ticket_id}] Max drain wait ({MAX_DRAIN_WAIT_SECONDS}s) reached, finalizing.", "warning")
                break
            await asyncio.sleep(2.0)

        # Let Garena settle final match glory before last ClanInfo fetch
        await asyncio.sleep(5.0)
        trec = _tickets.get(ticket_id)
        if not trec or trec.get("status") != "draining":
            return
        await _finalize_ticket(
            ticket_id,
            "completed",
            f"{NO_MATCH_AUTO_COMPLETE_LIMIT} consecutive no match found - all active matches completed",
        )
    except asyncio.CancelledError:
        pass
    except Exception as e:
        bot_state.log(f"[DRAIN {ticket_id}] Error: {e}", "error")
    finally:
        if _drain_tasks.get(ticket_id) is asyncio.current_task():
            _drain_tasks.pop(ticket_id, None)


def _handle_no_match_event(group_id: str, streak: int, draining: bool):
    tid = str(group_id or "").strip()
    if tid not in _tickets:
        return
    start_drain = False
    with _tickets_lock:
        trec = _tickets[tid]
        trec["consecutive_no_match"] = int(streak)
        if draining and trec.get("status") == "running" and not trec.get("is_draining"):
            trec["is_draining"] = True
            trec["status"] = "draining"
            trec["draining_at"] = time.time()
            start_drain = True
    _save_tickets_store()
    if start_drain and _engine_loop is not None:
        if tid not in _drain_tasks or _drain_tasks[tid].done():
            _drain_tasks[tid] = _engine_loop.create_task(_drain_and_complete_ticket(tid))


def _handle_match_found_event(group_id: str):
    tid = str(group_id or "").strip()
    if tid not in _tickets:
        return
    with _tickets_lock:
        trec = _tickets[tid]
        if trec.get("consecutive_no_match"):
            trec["consecutive_no_match"] = 0
            _save_tickets_store()


async def _fast_refresh_clan_for_uid(uid: str):
    try:
        acc = bot_state.get_account(uid)
        cid = str(acc.get("clan_id") or "")
        gid = str(acc.get("group_id") or "")
        reg = str(acc.get("region") or "IND").upper()
        if cid and cid.isdigit():
            now = time.time()
            if now - _clan_match_refresh_ts.get(cid, 0.0) < _CLAN_MATCH_REFRESH_COOLDOWN:
                return
            _clan_match_refresh_ts[cid] = now
            await fetch_clan_info_live(cid, region=reg, force=True, ticket_id=gid or None)
    except Exception:
        pass


bot_state.on_match_complete_cb = _fast_refresh_clan_for_uid
bot_state.on_no_match_cb = _handle_no_match_event
bot_state.on_match_found_cb = _handle_match_found_event


def _spawn_workers_for_ticket(ticket_id: str, pool_cached_entries: Optional[List[dict]] = None):
    trec = _tickets.get(ticket_id)
    if not trec:
        return
    cid = str(trec["guild_id"])
    reg = str(trec["region"]).upper()
    accs = trec.get("accounts") or []
    pool_accounts = []

    for a in accs:
        uid_s = str(a["uid"])
        acc_id_s = str(a.get("account_id") or uid_s)
        nick_s = str(a.get("nickname") or FIXED_GUEST_PREFIX)
        lvl_i = int(a.get("level", 2) or 2)
        exp_i = int(a.get("exp", 48) or 48)
        tok_s = a.get("jwt_token") or a.get("token")
        pwd_s = str(a.get("password") or "")
        bot_state.paused.discard(uid_s)
        bot_state.paused.discard(acc_id_s)
        bot_state.register_account(
            uid=acc_id_s,
            nickname=nick_s,
            region=reg,
            level=lvl_i,
            exp=exp_i,
            likes=0,
            token=tok_s,
            auth_uid=uid_s,
            group_id=ticket_id,
            clan_id=cid,
        )
        bot_state.update_status(acc_id_s, "CONNECTING", 0)
        pool_accounts.append({
            "uid": uid_s,
            "account_id": acc_id_s,
            "password": pwd_s,
            "nickname": nick_s,
            "level": lvl_i,
            "exp": exp_i,
            "token": tok_s,
        })
        if not squad_pool._started and pwd_s:
            task = asyncio.create_task(br_engine.account_loop_guest(
                uid_s, pwd_s, region_override=reg, clan_override=cid, group_id=ticket_id
            ))
            bot_state.account_workers[uid_s] = task

    if squad_pool._started and pool_accounts:
        wid = squad_pool.start_squad(ticket_id, cid, reg, pool_accounts, pool_cached_entries or [])
        bot_state.log(f"[TICKET {ticket_id}] Assigned {len(pool_accounts)} bots to core worker #{wid}", "success")


async def _run_ticket_launch(ticket_id: str):
    global _active_ticket_id
    trec = _tickets.get(ticket_id)
    if not trec:
        return

    cid = str(trec["guild_id"])
    reg = str(trec["region"]).upper()
    count = int(trec.get("count") or 4)
    mode = str(trec.get("mode") or "generate").lower()

    def _set_stage(stage_msg: str):
        with _tickets_lock:
            trec["stage"] = str(stage_msg)

    with _tickets_lock:
        trec["status"] = "initializing"
        trec["stage"] = "Starting initialization..."
        trec["started_at"] = time.time()
        trec["completed_at"] = None
        trec["stopped_at"] = None
        trec["draining_at"] = None
        trec["is_draining"] = False
        trec["consecutive_no_match"] = 0
        trec["completion_reason"] = None
        trec["last_error"] = None
        trec["final_snapshot"] = None
    _save_tickets_store()

    try:
        # 1. If accounts already exist (e.g., /start on a previously created ticket), reuse them!
        existing_accs = trec.get("accounts") or []
        pool_cached_entries: List[dict] = []

        if existing_accs and trec.get("accounts_ready"):
            bot_state.log(f"[TICKET {ticket_id}] Starting existing {len(existing_accs)} bots for guild {cid} ({reg})", "info")
            pre_clan = await fetch_clan_info_live(cid, region=reg, force=True, ticket_id=ticket_id)
            _capture_ticket_baseline(ticket_id, pre_clan)
            _spawn_workers_for_ticket(ticket_id)
            with _tickets_lock:
                trec["status"] = "running"
            _save_tickets_store()
            return

        loop = asyncio.get_running_loop()
        resolved_accounts: List[dict] = []

        if mode == "custom":
            custom_in = trec.get("custom_accounts") or []
            bot_state.log(f"[TICKET {ticket_id}] Logging in {len(custom_in)} custom accounts ({reg})...", "info")

            async def _login_one(item: dict):
                u = str(item.get("uid") or "").strip()
                p = str(item.get("password") or "").strip()
                ad = None
                try:
                    ad = await br_engine.process_account_uid_pass(u, p, region_hint=reg)
                except Exception as exc:
                    bot_state.log(f"[TICKET {ticket_id}] Custom login warn {u}: {exc}", "warning")
                if isinstance(ad, dict):
                    ak_raw = ad.get("aes_ak")
                    iv_raw = ad.get("iv_i")
                    return {
                        "uid": u,
                        "password": p,
                        "account_id": str(ad.get("account_id") or u),
                        "nickname": str(ad.get("nickname") or FIXED_GUEST_PREFIX),
                        "jwt_token": str(ad.get("token") or ""),
                        "access_token": str(ad.get("access_token") or ""),
                        "server_url": _normalize_server_url(ad.get("server_url"), reg),
                        "functional_addrs": str(ad.get("functional_addrs") or ""),
                        "informational_addrs": str(ad.get("informational_addrs") or ""),
                        "server_time": int(ad.get("server_time") or time.time()),
                        "aes_ak": ak_raw.hex() if isinstance(ak_raw, (bytes, bytearray)) else str(ak_raw or ""),
                        "iv_i": iv_raw.hex() if isinstance(iv_raw, (bytes, bytearray)) else str(iv_raw or ""),
                        "level": int(ad.get("level", 2) or 2),
                        "exp": int(ad.get("exp", 48) or 48),
                        "_cached": ad,
                    }
                return {
                    "uid": u,
                    "password": p,
                    "account_id": u,
                    "nickname": FIXED_GUEST_PREFIX,
                    "jwt_token": "",
                    "access_token": "",
                    "server_url": _default_client_url(reg),
                    "functional_addrs": "",
                    "informational_addrs": "",
                    "server_time": int(time.time()),
                    "aes_ak": "",
                    "iv_i": "",
                    "level": 2,
                    "exp": 0,
                    "_cached": None,
                }

            res_list = await asyncio.gather(*(_login_one(x) for x in custom_in))
            for r in res_list:
                c_obj = r.pop("_cached", None)
                resolved_accounts.append(r)
                if isinstance(c_obj, dict) and c_obj.get("token") and c_obj.get("access_token"):
                    br_engine.cache_set(r["uid"], c_obj)
                    pool_cached_entries.append(c_obj)
        else:
            bot_state.log(f"[TICKET {ticket_id}] Generating {count} active guest accounts ({reg}, prefix={FIXED_GUEST_PREFIX})...", "info")
            _set_stage(f"Generating {count} active guest accounts ({reg})...")
            def _on_gen_log(s: str):
                _set_stage(str(s))
                lvl = "error" if "[ERR]" in str(s) else ("warning" if "[WARN]" in str(s) or "[RETRY" in str(s) else ("success" if "[OK]" in str(s) else "info"))
                bot_state.log(f"[{ticket_id}] {s}", lvl, ticket=ticket_id)

            accounts = await loop.run_in_executor(
                None,
                lambda: AccountGenerator.generate_batch(
                    count=count,
                    region=reg,
                    prefix=FIXED_GUEST_PREFIX,
                    active_mode=True,
                    callback=_on_gen_log,
                ),
            )
            if not accounts:
                raise RuntimeError("Account generation failed")

            for a in accounts:
                uid_s = str(a["uid"])
                tok_val = str(a.get("jwt_token") or a.get("token") or "")
                ak_val = a.get("aes_ak")
                if isinstance(ak_val, str) and ak_val:
                    try:
                        ak_bytes = bytes.fromhex(ak_val)
                    except Exception:
                        ak_bytes = AES_KEY
                elif isinstance(ak_val, (bytes, bytearray)):
                    ak_bytes = bytes(ak_val)
                else:
                    ak_bytes = AES_KEY

                iv_val = a.get("iv_i")
                if isinstance(iv_val, str) and iv_val:
                    try:
                        iv_bytes = bytes.fromhex(iv_val)
                    except Exception:
                        iv_bytes = AES_IV
                elif isinstance(iv_val, (bytes, bytearray)):
                    iv_bytes = bytes(iv_val)
                else:
                    iv_bytes = AES_IV

                st_val = int(a.get("server_time") or time.time())
                rec = {
                    "uid": uid_s,
                    "password": str(a["password"]),
                    "account_id": str(a.get("account_id") or uid_s),
                    "nickname": str(a.get("name") or a.get("nickname") or FIXED_GUEST_PREFIX),
                    "jwt_token": tok_val,
                    "access_token": str(a.get("access_token") or ""),
                    "server_url": _normalize_server_url(a.get("server_url"), reg),
                    "functional_addrs": str(a.get("functional_addrs") or ("" if reg == "IND" else "202.81.106.94:39698")),
                    "informational_addrs": str(a.get("informational_addrs") or ("" if reg == "IND" else "202.81.106.13:39800")),
                    "server_time": st_val,
                    "aes_ak": ak_bytes.hex(),
                    "iv_i": iv_bytes.hex(),
                    "level": int(a.get("level", 2) or 2),
                    "exp": int(a.get("exp", 48) or 48),
                }
                resolved_accounts.append(rec)

                if tok_val and rec["access_token"]:
                    entry = {
                        "uid": uid_s,
                        "password": rec["password"],
                        "account_id": rec["account_id"],
                        "nickname": rec["nickname"],
                        "region": reg,
                        "level": rec["level"],
                        "exp": rec["exp"],
                        "likes": 0,
                        "token": tok_val,
                        "server_url": rec["server_url"],
                        "functional_addrs": rec["functional_addrs"],
                        "informational_addrs": rec["informational_addrs"],
                        "access_token": rec["access_token"],
                        "auth_type": "guest",
                        "auth_uid": uid_s,
                        "auth_password": rec["password"],
                        "release_version": "OB56",
                        "client_version": "1.135.2",
                        "aes_ak": ak_bytes,
                        "iv_i": iv_bytes,
                        "server_time": st_val,
                    }
                    br_engine.cache_set(uid_s, entry)
                    pool_cached_entries.append(entry)

        if not resolved_accounts:
            raise RuntimeError("No accounts available to start")

        with _tickets_lock:
            if trec.get("status") in ("stopped", "completed"):
                return
            trec["accounts"] = resolved_accounts
            trec["accounts_ready"] = True
        _save_team_file(ticket_id, cid, reg, resolved_accounts)
        _save_tickets_store()

        # 2. Fetch BEFORE glory snapshot immediately (using freshly created JWTs before joining!)
        _set_stage(f"Fetching guild {cid} initial glory...")
        pre_clan = await fetch_clan_info_live(cid, region=reg, force=True, ticket_id=ticket_id)
        _capture_ticket_baseline(ticket_id, pre_clan)

        # 3. Apply FIXED bio prefix & join guild concurrently
        async def _apply_fixed_bio():
            if not FIXED_BIO_PREFIX:
                return
            async def _bio_one(acc: dict):
                tok = acc.get("jwt_token")
                if not tok:
                    return
                res = await update_bio(tok, FIXED_BIO_PREFIX, region=reg, server_url=acc.get("server_url"))
                if res.get("ok"):
                    bot_state.log(f"[{ticket_id}] Bio applied to {acc['uid']}", "info")
            await asyncio.gather(*(_bio_one(a) for a in resolved_accounts), return_exceptions=True)

        async def _join_guild_phase():
            bot_state.record_join_feedback(cid, True, reset=True)
            bot_state.guild_join_feedback[cid]["ok"] = 0

            async def _join_one(idx: int, acc: dict):
                tok = acc.get("jwt_token")
                if not tok:
                    return
                await asyncio.sleep(idx * 0.35)
                ok_j, err_j = await join_clan(
                    tok, cid, region=reg,
                    server_url=acc.get("server_url"),
                    server_time=int(acc.get("server_time") or time.time()),
                )
                if not ok_j and not br_engine._clan_is_permanent_err(err_j):
                    await asyncio.sleep(1.2)
                    ok_j, err_j = await join_clan(
                        tok, cid, region=reg,
                        server_url=acc.get("server_url"),
                        server_time=int(acc.get("server_time") or time.time()),
                    )
                if ok_j:
                    bot_state.record_join_feedback(cid, True)
                    br_engine._clan_state_add(f"{acc['uid']}:{cid}")
                else:
                    bot_state.record_join_feedback(cid, False, err_j)

            await asyncio.gather(*(_join_one(i, a) for i, a in enumerate(resolved_accounts)), return_exceptions=True)

        _set_stage(f"Joining guild {cid} & applying {FIXED_BIO_PREFIX} bio...")
        await asyncio.gather(_join_guild_phase(), _apply_fixed_bio(), return_exceptions=True)

        # Check if user stopped ticket during initialization
        with _tickets_lock:
            if trec.get("status") in ("stopped", "completed"):
                return
            trec["status"] = "running"
            trec["stage"] = "Running BR Rank Glory matchmaking"
        _save_tickets_store()

        # 4. Spawn BR Rank Glory workers
        _spawn_workers_for_ticket(ticket_id, pool_cached_entries)
        asyncio.create_task(fetch_clan_info_live(cid, region=reg, force=True, ticket_id=ticket_id))

    except asyncio.CancelledError:
        pass
    except Exception as exc:
        bot_state.log(f"[TICKET {ticket_id}] Launch failed: {exc}", "error")
        with _tickets_lock:
            trec["status"] = "failed"
            trec["last_error"] = str(exc)
            trec["stopped_at"] = time.time()
            trec["completion_reason"] = f"launch_failed: {exc}"
            if _active_ticket_id == ticket_id:
                _active_ticket_id = None
        _save_tickets_store()
        await _process_ticket_queue()
    finally:
        if _launch_tasks.get(ticket_id) is asyncio.current_task():
            _launch_tasks.pop(ticket_id, None)


async def _process_ticket_queue():
    global _active_ticket_id
    next_tid = None
    with _tickets_lock:
        if _active_ticket_id is not None:
            cur = _tickets.get(_active_ticket_id)
            if cur and cur.get("status") in ("initializing", "running", "draining", "paused"):
                return
            _active_ticket_id = None
        while _ticket_queue:
            cand = _ticket_queue.pop(0)
            rec = _tickets.get(cand)
            if rec and rec.get("status") == "queued":
                _active_ticket_id = cand
                rec["status"] = "initializing"
                next_tid = cand
                break
    if next_tid:
        _save_tickets_store()
        bot_state.log(f"[QUEUE] Auto-starting next target ticket {next_tid} (Guild {_tickets[next_tid]['guild_id']})", "success")
        _launch_tasks[next_tid] = asyncio.create_task(_run_ticket_launch(next_tid))


async def _enqueue_or_start_ticket(ticket_id: str) -> dict:
    global _active_ticket_id
    start_now = False
    q_pos = None
    with _tickets_lock:
        trec = _tickets[ticket_id]
        cur_active = _tickets.get(_active_ticket_id) if _active_ticket_id else None
        if cur_active and cur_active.get("status") in ("initializing", "running", "draining", "paused"):
            if ticket_id not in _ticket_queue:
                _ticket_queue.append(ticket_id)
            trec["status"] = "queued"
            trec["is_draining"] = False
            q_pos = _ticket_queue.index(ticket_id) + 1
        else:
            _active_ticket_id = ticket_id
            if ticket_id in _ticket_queue:
                _ticket_queue.remove(ticket_id)
            trec["status"] = "initializing"
            start_now = True
    _save_tickets_store()

    if start_now:
        _launch_tasks[ticket_id] = asyncio.create_task(_run_ticket_launch(ticket_id))
        return {
            "ok": True,
            "ticket": ticket_id,
            "guild_id": trec["guild_id"],
            "region": trec["region"],
            "count": trec["count"],
            "bio_prefix": FIXED_BIO_PREFIX,
            "name_template": FIXED_GUEST_PREFIX,
            "status": "initializing",
            "queued": False,
            "queue_position": None,
            "message": f"Ticket {ticket_id} started immediately for guild {trec['guild_id']}",
        }
    return {
        "ok": True,
        "ticket": ticket_id,
        "guild_id": trec["guild_id"],
        "region": trec["region"],
        "count": trec["count"],
        "bio_prefix": FIXED_BIO_PREFIX,
        "name_template": FIXED_GUEST_PREFIX,
        "status": "queued",
        "queued": True,
        "queue_position": q_pos,
        "running_ticket": _active_ticket_id,
        "message": f"1 target already running ({_active_ticket_id}). Ticket {ticket_id} added to queue at #{q_pos}",
    }


async def _cmd_stop_ticket(ticket_id: str) -> dict:
    with _tickets_lock:
        trec = _tickets.get(ticket_id)
        if not trec:
            return {"ok": False, "error": f"Ticket '{ticket_id}' not found"}
        st = trec.get("status")
        if st == "queued":
            if ticket_id in _ticket_queue:
                _ticket_queue.remove(ticket_id)
            trec["status"] = "stopped"
            trec["stopped_at"] = time.time()
            trec["completion_reason"] = "removed_from_queue"
            _save_tickets_store()
            return {"ok": True, "ticket": ticket_id, "status": "stopped", "message": f"Ticket {ticket_id} removed from queue"}
        if st in ("stopped", "completed", "failed"):
            return {"ok": True, "ticket": ticket_id, "status": st, "message": f"Ticket {ticket_id} is already {st}"}

    await _finalize_ticket(ticket_id, "stopped", "stopped_by_api")
    data = _build_ticket_data(ticket_id)
    return {
        "ok": True,
        "ticket": ticket_id,
        "status": "stopped",
        "message": f"Ticket {ticket_id} stopped. Next queued target (if any) promoted.",
        "glory": (data or {}).get("glory"),
        "next_running_ticket": _active_ticket_id,
    }


async def _cmd_pause_ticket(ticket_id: str) -> dict:
    with _tickets_lock:
        trec = _tickets.get(ticket_id)
        if not trec:
            return {"ok": False, "error": f"Ticket '{ticket_id}' not found"}
        if trec.get("status") not in ("running", "draining"):
            return {"ok": False, "error": f"Ticket {ticket_id} cannot be paused (current status: {trec.get('status')})"}
        accs = trec.get("accounts") or []
        for a in accs:
            u = str(a.get("uid") or a.get("account_id") or "")
            if u:
                bot_state.toggle_pause(u, True)
                if squad_pool._started:
                    squad_pool.pause_uid(u, True)
        trec["status"] = "paused"
    _save_tickets_store()
    return {"ok": True, "ticket": ticket_id, "status": "paused", "message": f"Ticket {ticket_id} paused"}


async def _cmd_resume_ticket(ticket_id: str) -> dict:
    with _tickets_lock:
        trec = _tickets.get(ticket_id)
        if not trec:
            return {"ok": False, "error": f"Ticket '{ticket_id}' not found"}
        if trec.get("status") != "paused":
            return {"ok": False, "error": f"Ticket {ticket_id} is not paused (current status: {trec.get('status')})"}
        accs = trec.get("accounts") or []
        for a in accs:
            u = str(a.get("uid") or a.get("account_id") or "")
            if u:
                bot_state.toggle_pause(u, False)
                if squad_pool._started:
                    squad_pool.pause_uid(u, False)
        trec["status"] = "draining" if trec.get("is_draining") else "running"
    _save_tickets_store()
    return {"ok": True, "ticket": ticket_id, "status": trec["status"], "message": f"Ticket {ticket_id} resumed"}


async def _cmd_restart_ticket(ticket_id: str) -> dict:
    with _tickets_lock:
        trec = _tickets.get(ticket_id)
        if not trec:
            return {"ok": False, "error": f"Ticket '{ticket_id}' not found"}
        st = trec.get("status")
        if st == "queued":
            return {"ok": False, "error": f"Ticket {ticket_id} is waiting in queue (#{_ticket_queue.index(ticket_id) + 1})"}
        if st in ("stopped", "completed", "failed"):
            # Delegate to start/queue logic
            pass
        elif _active_ticket_id != ticket_id:
            return {"ok": False, "error": f"Ticket {ticket_id} is not the active ticket"}

    if trec.get("status") in ("stopped", "completed", "failed"):
        return await _enqueue_or_start_ticket(ticket_id)

    # Active ticket restart: cancel drain, reset no_match_streak, restart workers
    dt = _drain_tasks.pop(ticket_id, None)
    if dt and not dt.done():
        dt.cancel()

    cid = str(trec["guild_id"])
    reg = str(trec["region"]).upper()
    accs = trec.get("accounts") or []
    if not accs:
        return await _enqueue_or_start_ticket(ticket_id)

    with _tickets_lock:
        trec["status"] = "running"
        trec["is_draining"] = False
        trec["draining_at"] = None
        trec["consecutive_no_match"] = 0
        trec["completion_reason"] = None
    _save_tickets_store()

    pool_accs = []
    for a in accs:
        u = str(a.get("uid") or "")
        aid = str(a.get("account_id") or u)
        pwd = str(a.get("password") or "")
        bot_state.paused.discard(u)
        bot_state.paused.discard(aid)
        for k in {u, aid, bot_state.auth_to_game_id.get(u), bot_state.game_to_auth_id.get(aid)}:
            if not k:
                continue
            try:
                br_engine.cancel_matches_for_uid(k)
            except Exception:
                pass
            t = bot_state.account_workers.pop(k, None)
            if t and not t.done():
                t.cancel()
        if u and pwd:
            pool_accs.append({
                "uid": u,
                "account_id": aid,
                "password": pwd,
                "nickname": str(a.get("nickname") or FIXED_GUEST_PREFIX),
                "level": int(a.get("level", 2) or 2),
                "exp": int(a.get("exp", 48) or 48),
                "token": a.get("jwt_token") or a.get("token"),
            })
            if not squad_pool._started:
                task = asyncio.create_task(br_engine.account_loop_guest(
                    u, pwd, region_override=reg, clan_override=cid, group_id=ticket_id
                ))
                bot_state.account_workers[u] = task
            bot_state.update_status(aid, "CONNECTING", 0)

    try:
        br_engine._team_states.pop(ticket_id, None)
    except Exception:
        pass
    if squad_pool._started and pool_accs:
        squad_pool.restart_squad(ticket_id, cid, reg, pool_accs)

    bot_state.log(f"[TICKET {ticket_id}] Restarted ({len(pool_accs)} bots)", "success")
    return {"ok": True, "ticket": ticket_id, "status": "running", "restarted_bots": len(pool_accs), "message": f"Ticket {ticket_id} restarted"}


async def _cmd_start_ticket(ticket_id: str) -> dict:
    with _tickets_lock:
        trec = _tickets.get(ticket_id)
        if not trec:
            return {"ok": False, "error": f"Ticket '{ticket_id}' not found"}
        st = trec.get("status")
    if st == "paused":
        return await _cmd_resume_ticket(ticket_id)
    if st in ("initializing", "running", "draining"):
        return {"ok": True, "ticket": ticket_id, "status": st, "message": f"Ticket {ticket_id} is already {st}"}
    if st == "queued":
        pos = (_ticket_queue.index(ticket_id) + 1) if ticket_id in _ticket_queue else None
        return {"ok": True, "ticket": ticket_id, "status": "queued", "queue_position": pos, "message": f"Ticket {ticket_id} is already in queue at #{pos}"}
    return await _enqueue_or_start_ticket(ticket_id)


async def _cmd_fetch_ticket_data(ticket_id: str, force_refresh: bool = False) -> dict:
    trec = _tickets.get(ticket_id)
    if not trec:
        return {"ok": False, "error": f"Ticket '{ticket_id}' not found"}

    st = str(trec.get("status") or "").lower()
    cid = str(trec.get("guild_id") or "")
    reg = str(trec.get("region") or "IND").upper()
    clan_data = None

    if st in ("initializing", "running", "draining", "paused") or force_refresh:
        if cid.isdigit():
            try:
                clan_data = await fetch_clan_info_live(cid, region=reg, force=force_refresh, ticket_id=ticket_id)
                if st in ("initializing", "running", "draining", "paused"):
                    _capture_ticket_baseline(ticket_id, clan_data)
            except Exception:
                clan_data = None

    data = _build_ticket_data(ticket_id, clan_data=clan_data)
    if not data:
        return {"ok": False, "error": f"Ticket '{ticket_id}' not found"}
    return data


# ==================== BACKGROUND ASYNCIO ENGINE THREAD ====================
_engine_loop: Optional[asyncio.AbstractEventLoop] = None
_engine_thread: Optional[threading.Thread] = None
_engine_ready = threading.Event()
_engine_init_lock = threading.Lock()


def _run_engine_loop():
    global _engine_loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    _engine_loop = loop

    br_engine.MAX_CONCURRENT_MATCHES = MAX_CONCURRENT_PER_MEMBER
    br_engine.MAX_TOTAL_MATCHES = MAX_CONCURRENT_MATCHES
    br_engine.NO_MATCH_AUTO_COMPLETE_LIMIT = NO_MATCH_AUTO_COMPLETE_LIMIT

    _load_tickets_store()

    def _on_pool_worker_exit():
        if _ticket_queue and _active_ticket_id is None:
            try:
                loop.create_task(_process_ticket_queue())
            except Exception:
                pass

    ready_w = squad_pool.start(
        loop,
        bot_state,
        {
            "max_concurrent_matches": br_engine.MAX_CONCURRENT_MATCHES,
            "max_total_matches": br_engine.MAX_TOTAL_MATCHES,
            "match_idle_timeout": br_engine.MATCH_IDLE_TIMEOUT,
            "match_search_timeout": br_engine.MATCH_SEARCH_TIMEOUT,
            "token_cache_ttl": br_engine.TOKEN_CACHE_TTL,
            "no_match_limit": NO_MATCH_AUTO_COMPLETE_LIMIT,
        },
        on_worker_exit_cb=_on_pool_worker_exit,
    )
    bot_state.log(
        f"[ENGINE] Multi-core pool ready ({ready_w}/{squad_pool.num_workers} workers) | Bio='{FIXED_BIO_PREFIX}' | NoMatchLimit={NO_MATCH_AUTO_COMPLETE_LIMIT}",
        "success",
    )

    # Auto-kick persisted queue if any tickets were waiting
    if _ticket_queue:
        loop.create_task(_process_ticket_queue())

    _engine_ready.set()
    try:
        loop.run_forever()
    finally:
        squad_pool.shutdown()
        try:
            if _HTTP_CLIENT is not None and not _HTTP_CLIENT.is_closed:
                loop.run_until_complete(_HTTP_CLIENT.aclose())
        except Exception:
            pass
        loop.close()


def ensure_engine_started():
    global _engine_thread
    if _engine_ready.is_set():
        return
    with _engine_init_lock:
        if _engine_ready.is_set():
            return
        _engine_thread = threading.Thread(target=_run_engine_loop, daemon=True, name="xirusmodz-async-engine")
        _engine_thread.start()
    _engine_ready.wait(timeout=30.0)


def _run_coro(coro, timeout: float = 35.0):
    ensure_engine_started()
    if _engine_loop is None:
        raise RuntimeError("Async engine loop is not running")
    fut = asyncio.run_coroutine_threadsafe(coro, _engine_loop)
    return fut.result(timeout=timeout)


def _shutdown_engine():
    if _engine_loop is not None and _engine_loop.is_running():
        try:
            _engine_loop.call_soon_threadsafe(_engine_loop.stop)
        except Exception:
            pass


atexit.register(_shutdown_engine)


# ==================== PURE FLASK API (NO WEB PAGES, NO REQUEST LIMIT) ====================
app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False


def _get_payload() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    merged = dict(request.args)
    if request.form:
        merged.update(request.form.to_dict())
    merged.update(data)
    return merged


def _extract_ticket(ticket_param: Optional[str] = None) -> str:
    if ticket_param:
        return str(ticket_param).strip().upper()
    p = _get_payload()
    return str(p.get("ticket") or p.get("ticket_id") or p.get("id") or "").strip().upper()


@app.after_request
def _add_cors_headers(resp):
    resp.headers["Access-Control-Allow-Origin"] = "*"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-API-Key"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.errorhandler(404)
def _err_404(_e):
    return jsonify({
        "ok": False,
        "error": "Endpoint not found. Web UI is disabled.",
        "endpoints": ["/launch", "/data", "/stop", "/start", "/restart", "/pause", "/resume", "/all", "/logs", "/logs/stream"],
    }), 404


@app.errorhandler(405)
def _err_405(_e):
    return jsonify({"ok": False, "error": "Method not allowed"}), 405


@app.errorhandler(500)
def _err_500(e):
    return jsonify({"ok": False, "error": str(e)}), 500


# 1. /launch
@app.route("/launch", methods=["POST", "GET", "OPTIONS"])
def api_launch():
    if request.method == "OPTIONS":
        return ("", 204)
    p = _get_payload()
    guild_id = str(p.get("guild_id") or p.get("clan_id") or "").strip()
    if not guild_id or not guild_id.isdigit():
        return jsonify({"ok": False, "error": "Valid numeric guild_id is required"}), 400

    region, reg_err = _normalize_region(p.get("region"))
    if reg_err:
        return jsonify({"ok": False, "error": reg_err, "supported_regions": list(SUPPORTED_REGIONS)}), 400
    mode = str(p.get("mode") or "generate").strip().lower()
    try:
        count = max(1, min(4, int(p.get("count", 4) or 4)))
    except Exception:
        count = 4

    custom_accounts = []
    if mode == "custom":
        raw_accs = p.get("accounts") or []
        if not isinstance(raw_accs, list) or not raw_accs:
            return jsonify({"ok": False, "error": "mode='custom' requires accounts list [{uid, password}]"}), 400
        for a in raw_accs[:4]:
            if isinstance(a, dict) and str(a.get("uid") or "").strip() and str(a.get("password") or "").strip():
                custom_accounts.append({
                    "uid": str(a["uid"]).strip(),
                    "password": str(a["password"]).strip(),
                })
        if not custom_accounts:
            return jsonify({"ok": False, "error": "Valid uid & password required in accounts"}), 400
        count = len(custom_accounts)

    ensure_engine_started()
    with _tickets_lock:
        tid = _new_ticket_id()
        _tickets[tid] = {
            "ticket": tid,
            "guild_id": guild_id,
            "clan_name": f"Guild {guild_id}",
            "region": region,
            "count": count,
            "mode": mode,
            "bio_prefix": FIXED_BIO_PREFIX,
            "name_template": FIXED_GUEST_PREFIX,
            "status": "queued",
            "created_at": time.time(),
            "started_at": None,
            "draining_at": None,
            "completed_at": None,
            "stopped_at": None,
            "before_glory": 0,
            "guild_total_glory_before": 0,
            "baseline_locked": False,
            "bot_baselines": {},
            "accounts": [],
            "accounts_ready": False,
            "custom_accounts": custom_accounts,
            "consecutive_no_match": 0,
            "is_draining": False,
            "completion_reason": None,
            "last_error": None,
            "final_snapshot": None,
        }
    _save_tickets_store()

    res = _run_coro(_enqueue_or_start_ticket(tid))
    return jsonify(res), 200


# 2. /data & /data/<ticket>
@app.route("/data", methods=["GET", "POST", "OPTIONS"])
@app.route("/data/<ticket>", methods=["GET", "POST", "OPTIONS"])
def api_data(ticket=None):
    if request.method == "OPTIONS":
        return ("", 204)
    tid = _extract_ticket(ticket)
    if not tid:
        return jsonify({"ok": False, "error": "ticket is required (e.g. /data/TKT-XXXX or ?ticket=TKT-XXXX)"}), 400
    p = _get_payload()
    force = str(p.get("refresh") or "").lower() in ("1", "true", "yes")
    res = _run_coro(_cmd_fetch_ticket_data(tid, force_refresh=force))
    return jsonify(res), (200 if res.get("ok") else 404)


# 3. /stop & /stop/<ticket>
@app.route("/stop", methods=["POST", "GET", "OPTIONS"])
@app.route("/stop/<ticket>", methods=["POST", "GET", "OPTIONS"])
def api_stop(ticket=None):
    if request.method == "OPTIONS":
        return ("", 204)
    tid = _extract_ticket(ticket)
    if not tid:
        return jsonify({"ok": False, "error": "ticket is required"}), 400
    res = _run_coro(_cmd_stop_ticket(tid))
    return jsonify(res), (200 if res.get("ok") else 404)


# 4. /start & /start/<ticket>
@app.route("/start", methods=["POST", "GET", "OPTIONS"])
@app.route("/start/<ticket>", methods=["POST", "GET", "OPTIONS"])
def api_start(ticket=None):
    if request.method == "OPTIONS":
        return ("", 204)
    tid = _extract_ticket(ticket)
    if not tid:
        return jsonify({"ok": False, "error": "ticket is required"}), 400
    res = _run_coro(_cmd_start_ticket(tid))
    return jsonify(res), (200 if res.get("ok") else 404)


# 5. /restart & /restart/<ticket>
@app.route("/restart", methods=["POST", "GET", "OPTIONS"])
@app.route("/restart/<ticket>", methods=["POST", "GET", "OPTIONS"])
def api_restart(ticket=None):
    if request.method == "OPTIONS":
        return ("", 204)
    tid = _extract_ticket(ticket)
    if not tid:
        return jsonify({"ok": False, "error": "ticket is required"}), 400
    res = _run_coro(_cmd_restart_ticket(tid))
    return jsonify(res), (200 if res.get("ok") else 400)


# 6. /pause & /pause/<ticket>
@app.route("/pause", methods=["POST", "GET", "OPTIONS"])
@app.route("/pause/<ticket>", methods=["POST", "GET", "OPTIONS"])
def api_pause(ticket=None):
    if request.method == "OPTIONS":
        return ("", 204)
    tid = _extract_ticket(ticket)
    if not tid:
        return jsonify({"ok": False, "error": "ticket is required"}), 400
    res = _run_coro(_cmd_pause_ticket(tid))
    return jsonify(res), (200 if res.get("ok") else 400)


# 7. /resume & /resume/<ticket>
@app.route("/resume", methods=["POST", "GET", "OPTIONS"])
@app.route("/resume/<ticket>", methods=["POST", "GET", "OPTIONS"])
def api_resume(ticket=None):
    if request.method == "OPTIONS":
        return ("", 204)
    tid = _extract_ticket(ticket)
    if not tid:
        return jsonify({"ok": False, "error": "ticket is required"}), 400
    res = _run_coro(_cmd_resume_ticket(tid))
    return jsonify(res), (200 if res.get("ok") else 400)


# 8. /all
@app.route("/all", methods=["GET", "OPTIONS"])
def api_all():
    if request.method == "OPTIONS":
        return ("", 204)
    ensure_engine_started()

    with _tickets_lock:
        t_ids = list(_tickets.keys())
        q_copy = list(_ticket_queue)
        active_id = _active_ticket_id

    all_summaries = []
    running_summary = None
    total_completed = 0
    total_stopped = 0
    total_failed = 0
    total_running = 0
    grand_glory_given = 0
    grand_matches = 0

    for tid in t_ids:
        d = _build_ticket_data(tid)
        if not d:
            continue
        st = d["status"]
        gl = d["glory"]
        mt = d["matches"]
        bs = d["bots_summary"]
        compact = {
            "ticket": tid,
            "guild_id": d["guild"]["guild_id"],
            "clan_name": d["guild"]["clan_name"],
            "region": d["guild"]["region"],
            "status": st,
            "queue_position": d["queue_position"],
            "before_glory": gl["before_glory"],
            "after_glory": gl["after_glory"],
            "total_glory_given": gl["total_glory_given"],
            "active_matches": mt["active_matches"],
            "matches_played": mt["matches_played"],
            "consecutive_no_match": mt["consecutive_no_match"],
            "alive_bots": bs["alive_bots"],
            "total_bots": bs["total_bots"],
            "completion_reason": d["completion_reason"],
            "created_at": d["timing"]["created_at"],
            "started_at": d["timing"]["started_at"],
            "completed_at": d["timing"]["completed_at"],
        }
        all_summaries.append(compact)
        grand_glory_given += int(gl["total_glory_given"] or 0)
        grand_matches += int(mt["matches_played"] or 0)

        if st in ("initializing", "running", "draining", "paused"):
            total_running += 1
            if tid == active_id or running_summary is None:
                running_summary = compact
        elif st == "completed":
            total_completed += 1
        elif st == "stopped":
            total_stopped += 1
        elif st == "failed":
            total_failed += 1

    queue_list = []
    for idx, qtid in enumerate(q_copy, start=1):
        rec = _tickets.get(qtid)
        if not rec:
            continue
        queue_list.append({
            "position": idx,
            "ticket": qtid,
            "guild_id": rec.get("guild_id"),
            "region": rec.get("region"),
            "count": rec.get("count"),
            "queued_at": _fmt_ts(rec.get("created_at")),
        })

    all_summaries.sort(key=lambda x: (_tickets.get(x["ticket"], {}).get("created_at") or 0), reverse=True)

    return jsonify({
        "ok": True,
        "service": "@XIRUSMODZ BR RANK GLORY FLASK API",
        "web_ui": False,
        "request_limit": None,
        "max_concurrent_targets": MAX_CONCURRENT_TARGETS,
        "no_match_auto_complete_limit": NO_MATCH_AUTO_COMPLETE_LIMIT,
        "fixed_bio_prefix": FIXED_BIO_PREFIX,
        "fixed_name_template": FIXED_GUEST_PREFIX,
        "supported_regions": list(SUPPORTED_REGIONS),
        "total_running": total_running,
        "total_queued": len(queue_list),
        "total_completed": total_completed,
        "total_stopped": total_stopped,
        "total_failed": total_failed,
        "total_tickets": len(all_summaries),
        "total_glory_given": grand_glory_given,
        "total_matches_completed": grand_matches,
        "running_ticket": running_summary,
        "queue": queue_list,
        "tickets": all_summaries,
        "uptime_seconds": int(time.time() - bot_state.start_time),
    }), 200



# 9. /logs — Real-Time Live Sync Logs (Browser Live Console + JSON + SSE Stream)
def _render_live_logs_html(ticket_filter: Optional[str] = None) -> str:
    safe_tkt = re.sub(r"[^A-Z0-9_-]", "", str(ticket_filter or "").upper())
    title_suffix = f" · {safe_tkt}" if safe_tkt else ""
    stream_url = f"/logs/stream/{safe_tkt}" if safe_tkt else "/logs/stream"
    poll_url = f"/logs/{safe_tkt}?format=json" if safe_tkt else "/logs?format=json"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>@XIRUSMODZ Live Logs{title_suffix}</title>
<style>
  *{{box-sizing:border-box}}
  body{{margin:0;background:#080b12;color:#e2e8f0;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;height:100vh;display:flex;flex-direction:column}}
  header{{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;padding:12px 16px;background:rgba(15,23,42,.92);border-bottom:1px solid #1e293b;backdrop-filter:blur(10px)}}
  .brand{{display:flex;align-items:center;gap:10px;font-weight:700;font-size:14px;letter-spacing:.4px}}
  .dot{{width:10px;height:10px;border-radius:50%;background:#22c55e;box-shadow:0 0 10px #22c55e;animation:pulse 1.6s infinite}}
  .dot.err{{background:#ef4444;box-shadow:0 0 10px #ef4444;animation:none}}
  @keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.35}}}}
  .controls{{display:flex;flex-wrap:wrap;align-items:center;gap:8px}}
  input{{background:#0f172a;border:1px solid #334155;color:#f8fafc;border-radius:8px;padding:6px 10px;font-size:12px;outline:none;width:170px}}
  input:focus{{border-color:#38bdf8}}
  button{{background:#1e293b;border:1px solid #334155;color:#e2e8f0;border-radius:8px;padding:6px 10px;font-size:12px;cursor:pointer}}
  button:hover{{background:#334155}}
  button.active{{border-color:#38bdf8;color:#38bdf8}}
  .meta{{font-size:12px;color:#94a3b8;padding:6px 16px;background:#0b1120;border-bottom:1px solid #1e293b;display:flex;gap:16px;flex-wrap:wrap}}
  #logbox{{flex:1;overflow-y:auto;padding:12px 16px;font-size:12.5px;line-height:1.55}}
  .row{{display:flex;gap:10px;padding:2px 4px;border-radius:4px;word-break:break-word}}
  .row:hover{{background:rgba(255,255,255,.04)}}
  .ts{{color:#64748b;flex-shrink:0}}
  .lvl{{font-weight:700;width:64px;flex-shrink:0;text-transform:uppercase}}
  .lvl.info{{color:#38bdf8}}
  .lvl.success,.lvl.ok{{color:#4ade80}}
  .lvl.warning,.lvl.warn{{color:#facc15}}
  .lvl.error{{color:#f87171}}
  .msg{{color:#f1f5f9;white-space:pre-wrap}}
</style>
</head>
<body>
  <header>
    <div class="brand">
      <span class="dot" id="dot"></span>
      <span>@XIRUSMODZ LIVE LOGS{title_suffix}</span>
    </div>
    <div class="controls">
      <input id="filter" type="text" placeholder="Filter text / TKT-..." value="{safe_tkt}">
      <button id="scrollBtn" class="active">Auto-Scroll: ON</button>
      <button id="copyBtn">Copy</button>
      <button id="clearBtn">Clear View</button>
    </div>
  </header>
  <div class="meta">
    <span id="conn">Connecting live stream...</span>
    <span id="count">Lines: 0</span>
    <span id="activeTkt">Active: -</span>
  </div>
  <div id="logbox"></div>
<script>
(function(){{
  var box = document.getElementById('logbox');
  var dot = document.getElementById('dot');
  var conn = document.getElementById('conn');
  var countEl = document.getElementById('count');
  var activeEl = document.getElementById('activeTkt');
  var filterEl = document.getElementById('filter');
  var scrollBtn = document.getElementById('scrollBtn');
  var autoScroll = true;
  var lastId = 0;
  var allRows = [];
  var es = null;
  var pollTimer = null;

  scrollBtn.onclick = function(){{
    autoScroll = !autoScroll;
    scrollBtn.textContent = 'Auto-Scroll: ' + (autoScroll ? 'ON' : 'OFF');
    scrollBtn.classList.toggle('active', autoScroll);
    if(autoScroll) box.scrollTop = box.scrollHeight;
  }};
  document.getElementById('clearBtn').onclick = function(){{
    allRows = [];
    box.innerHTML = '';
    countEl.textContent = 'Lines: 0';
  }};
  document.getElementById('copyBtn').onclick = function(){{
    var txt = allRows.map(function(r){{ return '['+r.time+'] ['+r.level.toUpperCase()+'] '+r.message; }}).join('\\n');
    if(navigator.clipboard) navigator.clipboard.writeText(txt);
  }};

  function matchesFilter(r){{
    var q = (filterEl.value || '').trim().toLowerCase();
    if(!q) return true;
    return (r.message || '').toLowerCase().indexOf(q) !== -1 || (r.ticket || '').toLowerCase().indexOf(q) !== -1 || (r.level || '').toLowerCase().indexOf(q) !== -1;
  }}

  function appendRow(r){{
    if(!r || !r.id || r.id <= lastId) return;
    lastId = r.id;
    allRows.push(r);
    if(allRows.length > 1500) allRows.shift();
    if(!matchesFilter(r)) return;
    var div = document.createElement('div');
    div.className = 'row';
    var ts = document.createElement('span'); ts.className = 'ts'; ts.textContent = '[' + (r.time || '') + ']';
    var lv = document.createElement('span'); lv.className = 'lvl ' + (r.level || 'info'); lv.textContent = (r.level || 'info');
    var ms = document.createElement('span'); ms.className = 'msg'; ms.textContent = r.message || '';
    div.appendChild(ts); div.appendChild(lv); div.appendChild(ms);
    box.appendChild(div);
    while(box.children.length > 1200) box.removeChild(box.firstChild);
    countEl.textContent = 'Lines: ' + box.children.length;
    if(autoScroll) box.scrollTop = box.scrollHeight;
  }}

  function rerender(){{
    box.innerHTML = '';
    allRows.forEach(function(r){{
      if(!matchesFilter(r)) return;
      var div = document.createElement('div'); div.className = 'row';
      var ts = document.createElement('span'); ts.className = 'ts'; ts.textContent = '[' + (r.time || '') + ']';
      var lv = document.createElement('span'); lv.className = 'lvl ' + (r.level || 'info'); lv.textContent = (r.level || 'info');
      var ms = document.createElement('span'); ms.className = 'msg'; ms.textContent = r.message || '';
      div.appendChild(ts); div.appendChild(lv); div.appendChild(ms);
      box.appendChild(div);
    }});
    countEl.textContent = 'Lines: ' + box.children.length;
    if(autoScroll) box.scrollTop = box.scrollHeight;
  }}
  filterEl.addEventListener('input', rerender);

  function pollOnce(){{
    var sep = '{poll_url}'.indexOf('?') === -1 ? '?' : '&';
    fetch('{poll_url}' + sep + 'after=' + lastId + '&limit=300')
      .then(function(res){{ return res.json(); }})
      .then(function(d){{
        if(d && d.ok){{
          if(d.running_ticket) activeEl.textContent = 'Active: ' + d.running_ticket;
          else activeEl.textContent = 'Active: none';
          (d.logs || []).forEach(appendRow);
        }}
      }})
      .catch(function(){{}});
  }}

  function startSSE(){{
    if(es){{ try{{ es.close(); }}catch(e){{}} es = null; }}
    var url = '{stream_url}?after=' + lastId;
    try {{
      es = new EventSource(url);
      es.onopen = function(){{
        dot.classList.remove('err');
        conn.textContent = 'LIVE SYNC (SSE Connected)';
      }};
      es.onmessage = function(ev){{
        try {{
          var obj = JSON.parse(ev.data);
          if(obj && obj.running_ticket !== undefined){{
            activeEl.textContent = 'Active: ' + (obj.running_ticket || 'none');
          }}
          if(obj && obj.id) appendRow(obj);
        }} catch(_e){{}}
      }};
      es.onerror = function(){{
        dot.classList.add('err');
        conn.textContent = 'Reconnecting live sync...';
        try{{ es.close(); }}catch(e){{}}
        es = null;
        setTimeout(startSSE, 2000);
      }};
    }} catch(_e) {{
      conn.textContent = 'LIVE SYNC (Polling Mode)';
    }}
  }}

  pollOnce();
  startSSE();
  pollTimer = setInterval(pollOnce, 4000);
}})();
</script>
</body>
</html>"""


def _build_sse_response(ticket_filter: Optional[str] = None, after_id: int = 0) -> Response:
    ensure_engine_started()
    tkt = str(ticket_filter).strip().upper() if ticket_filter else None

    @stream_with_context
    def _event_gen():
        cur_id = max(0, int(after_id or 0))
        try:
            # Flush initial backlog cleanly
            initial_rows, last_seq = bot_state.get_logs(after_id=cur_id, limit=250, ticket=tkt)
            for row in initial_rows:
                cur_id = max(cur_id, int(row.get("id") or 0))
                payload = {**row, "running_ticket": _active_ticket_id}
                yield f"id: {cur_id}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
            if not initial_rows:
                cur_id = max(cur_id, last_seq)
                yield f": connected last_id={cur_id}\n\n"

            while True:
                new_rows, latest_seq = bot_state.wait_for_logs(cur_id, timeout=15.0, ticket=tkt)
                if new_rows:
                    for row in new_rows:
                        cur_id = max(cur_id, int(row.get("id") or 0))
                        payload = {**row, "running_ticket": _active_ticket_id}
                        yield f"id: {cur_id}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
                else:
                    cur_id = max(cur_id, latest_seq)
                    yield f": keepalive active={_active_ticket_id or 'none'} last_id={cur_id}\n\n"
        except (GeneratorExit, BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            return

    return Response(
        _event_gen(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@app.route("/logs/stream", methods=["GET", "OPTIONS"])
@app.route("/logs/stream/<ticket>", methods=["GET", "OPTIONS"])
def api_logs_stream(ticket=None):
    if request.method == "OPTIONS":
        return ("", 204)
    p = _get_payload()
    tkt = str(ticket or p.get("ticket") or "").strip().upper() or None
    try:
        after_id = int(p.get("after") or request.headers.get("Last-Event-ID") or 0)
    except Exception:
        after_id = 0
    return _build_sse_response(ticket_filter=tkt, after_id=after_id)


@app.route("/logs", methods=["GET", "OPTIONS"])
@app.route("/logs/<ticket>", methods=["GET", "OPTIONS"])
def api_logs(ticket=None):
    if request.method == "OPTIONS":
        return ("", 204)
    ensure_engine_started()
    p = _get_payload()
    tkt = str(ticket or p.get("ticket") or "").strip().upper() or None
    fmt = str(p.get("format") or "").strip().lower()
    want_stream = str(p.get("stream") or "").strip().lower() in ("1", "true", "yes") or fmt == "sse"

    try:
        after_id = int(p.get("after") or request.headers.get("Last-Event-ID") or 0)
    except Exception:
        after_id = 0
    try:
        limit = max(1, min(1000, int(p.get("limit") or 200)))
    except Exception:
        limit = 200

    accept_hdr = str(request.headers.get("Accept") or "").lower()
    if want_stream or ("text/event-stream" in accept_hdr and fmt != "json"):
        return _build_sse_response(ticket_filter=tkt, after_id=after_id)

    # If opened directly in a browser, serve the real-time live auto-syncing log console
    if fmt == "html" or (not fmt and "text/html" in accept_hdr):
        return Response(_render_live_logs_html(ticket_filter=tkt), mimetype="text/html; charset=utf-8")

    rows, last_id = bot_state.get_logs(after_id=after_id, limit=limit, ticket=tkt)
    if fmt == "text":
        lines_txt = "\n".join(f"[{r['time']}] [{r['level'].upper()}] {r['message']}" for r in rows)
        return Response(lines_txt + ("\n" if lines_txt else ""), mimetype="text/plain; charset=utf-8")

    return jsonify({
        "ok": True,
        "service": "@XIRUSMODZ BR RANK GLORY FLASK API",
        "ticket_filter": tkt,
        "running_ticket": _active_ticket_id,
        "last_id": last_id,
        "total": len(rows),
        "stream_url": f"/logs/stream/{tkt}" if tkt else "/logs/stream",
        "logs": rows,
    }), 200

if __name__ == "__main__":
    print("=" * 60, flush=True)
    print("  @XIRUSMODZ BR RANK GLORY — PURE FLASK API (WEB UI OFF)", flush=True)
    print(f"  Host/Port      : http://{API_HOST}:{API_PORT}", flush=True)
    print(f"  Bio Prefix     : {FIXED_BIO_PREFIX}", flush=True)
    print(f"  Name Template  : {FIXED_GUEST_PREFIX} (alphabets fixed, only ¹²³⁴⁵⁶⁷⁸⁹⁰ digits change)", flush=True)
    print(f"  Concurrency    : {MAX_CONCURRENT_TARGETS} active target (+ FIFO queue)", flush=True)
    print(f"  Auto-Complete  : {NO_MATCH_AUTO_COMPLETE_LIMIT} consecutive no-match -> drain & complete", flush=True)
    print("  Request Limit  : NONE (Unlimited)", flush=True)
    print("  Endpoints      : /launch, /data, /stop, /start, /restart, /pause, /resume, /all, /logs", flush=True)
    print("=" * 60, flush=True)
    ensure_engine_started()
    app.run(host=API_HOST, port=API_PORT, threaded=True, use_reloader=False)
