# -*- coding: utf-8 -*-
"""
@XIRUSMODZ BR RANK GLORY — Non-Active & Fast Guest Account Generator
Integrated from Guest Generator reference for @XIRUSMODZ API System.
Default: 4 accounts, xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸ name template, Non-Active mode.

Guest functions (register_guest, get_token, send_major_register,
send_newbie, send_choose_region) now use gen.py logic.
"""

import hmac
import hashlib
import re
import requests
import string
import random
import json
import time
import os
import sys
import uuid
import threading
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Optional, List, Any, Tuple
from urllib.parse import quote

from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import urllib3
import socket

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
try:
    import urllib3.util.connection as _u3_conn
    _u3_conn.allowed_gai_family = lambda: socket.AF_INET
except Exception:
    pass

# ==================== CONFIG ====================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_FILE = os.path.join(CURRENT_DIR, "accounts.json")


class Config:
    ACCOUNTS_FILE = ACCOUNTS_FILE
    API_HEX_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
    API_SECRET_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"

    @staticmethod
    def _unwrap_aes_cfg():
        import hashlib as _hl, hmac as _hm, zlib as _zl
        from Crypto.Cipher import AES as _AE
        _sa = bytes((139, 25, 228, 113, 3, 200, 93, 162, 71, 144, 30, 191, 100, 58, 213, 12))
        _sb = bytes((47, 122, 145, 68, 189, 8, 230, 83, 193, 23, 136, 110, 169, 48, 245, 114))
        _mk = _hl.pbkdf2_hmac('sha256', _sa, _sb, 23, dklen=48)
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

    AES_KEY, AES_IV = _unwrap_aes_cfg.__func__()
    del _unwrap_aes_cfg

    CLIENT_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
    APP_ID = 100067
    RELEASE_VER = "OB56"
    GAME_VERSION = "1.135.2"
    GAME_VERSION_CODE = "2019121492"
    GA_SV = "1797394256"
    UNITY_VERSION = "2022.3.47f1"

    URL_GUEST_REGISTER = "https://100067.connect.garena.com/api/v2/oauth/guest:register"
    URL_TOKEN_GRANT = "https://100067.connect.garena.com/oauth/guest/token/grant"
    URL_MAJOR_LOGIN = "https://loginbp.ppmainecoonghj.com/MajorLogin"
    URL_MAJOR_REGISTER = "https://loginbp.ppmainecoonghj.com/MajorRegister"
    URL_NEWBIE_CHOICE = "https://loginbp.ppmainecoonghj.com/ChooseNewbieChoice"
    URL_GETLOGIN_IND = "https://clientbp.freefireind.in/GetLoginData"

    REGION_LANG = {
        "BD": "bn", "IND": "hi", "PK": "ur", "SG": "en", "ID": "id",
        "ME": "ar", "CIS": "ru", "TH": "th", "EU": "en", "US": "en",
        "SAC": "es", "LK": "en", "VN": "vi", "BR": "pt", "NA": "en", "TW": "zh", "RU": "ru"
    }

    BRAND = "@XIRUSMODZ"
    PASSWORD_PREFIX = "XIRUSMODZ"
    NICK_PREFIX = "xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸"


GUEST_PROXIES_FILE = os.path.join(CURRENT_DIR, "guest_proxies.json")
GUEST_GEN_PROXIES: List[str] = []


def load_guest_gen_proxies() -> List[str]:
    if GUEST_GEN_PROXIES:
        return [str(x).strip() for x in GUEST_GEN_PROXIES if str(x).strip()]
    env_val = os.environ.get("GUEST_GEN_PROXIES", "").strip()
    if env_val:
        return [x.strip() for x in env_val.replace("\n", ",").split(",") if x.strip()]
    try:
        if os.path.exists(GUEST_PROXIES_FILE):
            with open(GUEST_PROXIES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
    except Exception:
        pass
    return []


def _parse_proxy_dict(spec: Optional[str]) -> Optional[Dict[str, str]]:
    if not spec:
        return None
    s = str(spec).strip()
    if not s:
        return None
    if s.startswith(("http://", "https://", "socks5://", "socks5h://")):
        return {"http": s, "https": s}
    parts = s.split(":")
    if len(parts) == 4:
        ip, port, user, pwd = parts
        url = f"http://{quote(user, safe='')}:{quote(pwd, safe='')}@{ip}:{port}"
        return {"http": url, "https": url}
    if len(parts) == 2:
        ip, port = parts
        url = f"http://{ip}:{port}"
        return {"http": url, "https": url}
    return None


def _proxy_label(spec: Optional[str]) -> str:
    if not spec:
        return "VPS"
    parts = str(spec).strip().split(":")
    if len(parts) >= 2:
        return f"{parts[0]}:{parts[1]}"
    return str(spec)


def _build_route_session(proxy_spec: Optional[str] = None) -> requests.Session:
    s = requests.Session()
    s.verify = False
    s.trust_env = False
    p = _parse_proxy_dict(proxy_spec)
    if p:
        s.proxies.update(p)
    return s


REGIONAL_IPS = {
    "BD": ["103.145.210.140", "103.191.178.178", "103.191.179.228", "103.205.180.12", "103.108.144.50"],
    "IND": ["103.212.144.10", "49.36.128.45", "106.51.72.18", "117.211.89.20"],
    "ME": ["178.130.120.15", "82.167.12.33", "212.100.220.14"],
    "SG": ["103.252.112.5", "118.189.15.22", "165.225.112.44"],
    "ID": ["103.10.66.12", "180.252.88.19", "114.124.200.55"],
    "PK": ["110.37.224.15", "182.185.120.25"],
}

# India-specific IP pool (RishuXMaJor uses 27.59.76.x)
INDIA_IPS = ["27.59.76.116", "27.59.76.15", "27.59.76.100", "27.59.76.200"]

REGIONAL_AREAS = {
    "BD": [("Dhaka", "A"), ("Chittagong", "B"), ("Rajshahi", "C"), ("Sylhet", "E"), ("Khulna", "D")],
    "IND": [("Mumbai", "A"), ("Delhi", "B"), ("Bangalore", "C"), ("Kolkata", "D"), ("New Delhi", "DL")],
    "ME": [("Riyadh", "A"), ("Dubai", "B"), ("Jeddah", "C"), ("Cairo", "D")],
    "SG": [("Singapore", "A")],
    "ID": [("Jakarta", "A"), ("Surabaya", "B"), ("Bandung", "C")],
    "PK": [("Karachi", "A"), ("Lahore", "B"), ("Islamabad", "C")],
}

DEVICES = [
    ("Asus ASUS_AI2501_B", "Android OS 12 / API-31 (SP1A.210812.016.C2)", "Adreno (TM) 640", "OpenGL ES 3.2"),
    ("Redmi Note 12 Pro", "Android OS 13 / API-33 (TP1A.220624.014)", "Adreno (TM) 618", "OpenGL ES 3.2"),
    ("Samsung SM-M135F", "Android OS 13 / API-33 (TP1A.220624.014)", "Mali-G68", "OpenGL ES 3.2"),
    ("Realme RMX3630", "Android OS 12 / API-31 (SP1A.210812.016)", "Adreno (TM) 610", "OpenGL ES 3.2"),
    ("Vivo V2149", "Android OS 13 / API-33 (TP1A.220624.014)", "Adreno (TM) 642L", "OpenGL ES 3.2"),
    ("OnePlus CPH2411", "Android OS 13 / API-33 (TP1A.220624.014)", "Adreno (TM) 730", "OpenGL ES 3.2"),
    ("Poco M4 Pro 5G", "Android OS 12 / API-31 (SP1A.210812.016)", "Mali-G57 MC2", "OpenGL ES 3.2"),
]

USER_AGENTS = [
    "GarenaMSDK/4.0.44(Redmi Note 12 Pro;Android 13;bn;BD;app 1.135.1 2019121492;)",
    "GarenaMSDK/4.0.44(Samsung SM-M135F;Android 13;bn;BD;app 1.135.1 2019121492;)",
    "GarenaMSDK/4.0.44(Realme RMX3630;Android 12;bn;BD;app 1.135.1 2019121492;)",
    "GarenaMSDK/4.0.44(Vivo V2149;Android 13;en;BD;app 1.135.1 2019121492;)",
    "GarenaMSDK/4.0.44(OnePlus CPH2411;Android 13;en;BD;app 1.135.1 2019121492;)",
]

FIELD_22 = bytes.fromhex(
    "4747524501010100790200000d06c15740cedbcaf4093f3de6f36bc422fcaac1edfaf5ee123f3623021f22d460b38d1a6039c4eb07e8db1f12500de4977b89"
    "1ea3d538bf93ace5a079c8ac24a1b1da910fc6efb817a92055506d6227a97463010bfd9545008ad0253a48e2a2ddb2e22177573c7ae57be14989d27017019a4"
    "35e2a31f3aaad3f26f520550e07e57e1be3c3bd20a127a363c2e5e7d64ae6885338d47250e82911b7c0d60ebfe2bf6a88d9dfced8632b4bee3255c0a82ab09f8"
    "b067de17d50750f5f9e81cb70e3ff36f97691a0932d469c3ba1c3cee98e770b61a3c9676837dc03ddf44e8eda525101f28a670e93a890eacb6d047651649954a"
    "6951860205cfcf29e1ebd2dc70a64aba96ffadff018e6a5c538e9f8b8e0e9646d7e044e871f7ffd04a7bd458afa65b5f8029451b27cd2d40bc139743462ab982"
    "d2c0ebaf3e0d4885b7d7191332d45920871eb12f6127b95a5830438eb0f9a9a9620362507506ca43fa46eb3acac0ec8cd89895f172a16b7313656411e38e0b53"
    "6413c340836f649c9517c6f494b59e39c9db444573b870afc7aeb80c9caa37df649894c731b266beaaed578fefb6be1b1a6ffe5d3509829bcd1863682199fe0a"
    "d844bf718775d93c979693901d36755b266f0d56f395889bceaa6cce406c15b963b15e3832ce26d0c5873211dca4d6c7037084d1c18797c3fa82294ca20223da"
    "7d7d93aad92e8f19695c4a82cb24691dad3aa86f567618c4977cfdea0c88d100d488b60f2df6b36f879f2d17744268ae2eebf92fa5f1b7641d7f51750c3b7605"
    "798827df5863d5caf7827d27e82f544827d25f9f9496e1ed0ff97f306aa30dbfc4d44432f1660918c1bbe8bcb885d3b4e7a640609e2872894611f6bad92c9b9f"
    "3891573199234059725b776a2eb8e445b3f3cc9c59017a865f8fe1f1e7505ae62c4b26b5b099aaae2fdfff8d93a01"
)
GGRE_LOGIN_108 = bytes.fromhex(
    "474752450101010079020000a70aacf2dbebe337ad505e8590f1d46b5d890268e5ed587efaf0690d8f20cc718187f7ea28f49a711764e31c3fb6b5d9f8e89299"
    "d033eee98d811b1f685eb31c33df30d6fa71177e4d9804526dca583af660018e3bd7704dcd2fdcc96edbecbfca3c742d02c9de1711cbc4c67f0402e33aac05f"
    "4ce8fb22b2ea338e80460044e9562e17d7f0eb3861bfc4b761922cb0d11601c8f42b03bb9c969a19f91e53a7b94236bb515c9dee1d02fe976feddc7d96acf63b"
    "c9e3d11d2e54c35f168bacba2fab8881d76b54cedc2fc6c684fa6577b537a596f04be84d27d8a135514dc30dc60fcccaa102a18603421cfde205e60dd6c8c42e"
    "248167f78fa69e9d2d5ceea61efc885953804cce6d8de8c7449715a44c7c7d0c770a2ccbb71283d65e6e0495f1744b7fb76d10a157cde6d580a0ecec3cd5a8a0"
    "6ded509bf8c165028cc5e2c97344498bf6826056ee2ee6269259dc1104c5207322fe780aabaf02f47afa8c22fa0e24afb1a9da162458d366df5df6a8f2b3f7e"
    "9cd7ce9e6b7c8ecff26589c21156e7f87791cb1da113d824a761034690794ee445678c65b3ff07888ad493b694b4fc3d1f30565c5dc5cf70034ed3fda4afdcb5"
    "bd7af19a526b0f00defe78e34cccee3a20e1b88017448c3535cd30d854d9fe7b1e572c989f1cde40921e48376ee60efcebe5992c45f104ecdd6d574c6cdd8e1"
    "066db626e150d57d22592d298ca4643e3d934eee8afb2eb558fe1b76fcfcec12a7617bcefc22bca64f4f418eff9eb4d76048c1ab11f320905afa7a350277c97"
    "99c46584b908bada632d2868ea001f2541f67c87dd84b84bff716e94fc950c61fc86df1e4e66c167946214b827bccaccd9719ca61c9b245b8971659d5429329d"
    "379e31a04d0e8b500f2bd263977684aee2697c45fafbc7bc80e481bcc3ece4ed5bd668b4be64c1bdf1f96f0c63dbc9"
)
GGRE_DATA_108 = bytes.fromhex(
    "474752450101010079020000bc37e4ae1ce0bb4820ee50ed50d25079e7a36f0befb181efc8e1475331f2f48382e3defe7424fd52935cc4220125009476e11d93"
    "14418b28274028363746c1af7294564db13e7617d7c2920a179a11371e0de2b76f1ce012c37047236ecae7dfdaa58f8fecc012248414e2835b9b57f5cd5f23e1"
    "93d7b388c83aa7e0359df22575c2978abcfff34d1f936d7d3e664d05dbe6e60b97414b0d4e2983cf9b389b5b89a3233ec2825cc9ec8cc1600cf13a439c88e89b"
    "1385a10c2fc6a8517ae0d4e8c2ea65787e684385ed80f7830a6e20d68d4f7a5ff7efd3d9efe2ed3bee41a77ee6648bfcdb4602f9d2450cf53c82c5625c9b37b"
    "460c73db61620c56ae3254c2c21fbafd8d04119e33d1b32989a426c7303ec8891a99603c9931bc8cc3d776a93bc494702cf1d13ce3a9ed03d5ebd2997a125657"
    "3727af4a9e04b22e246afe02c2982d93fa1a8c78380ab6713d569af984b3ceab396255dcd61b1176dd955e2dddf681e148cabf6a9617acde3fe45bc7c3605ce"
    "0e9fee6c5eec4829c28ef5d4f45e5787ebdd0176642fb4fce2dbef6289cbaf1327edec36a7271451351acb9497604ff7846ef2a650b54ee8dcf9701777f3fd2"
    "d01fd34fd6f8b0be4c853f2fb1abb1dda0d678202ca0f71e840fcf4a07b8c5df4588ac7422634eb11e78f41cd85e266cde7074ca3519e6d11e28c7e848192a7"
    "e3557fa78875a03041a2c7775a6a1929071e8610282f29d61bf0ee58bf9599030c3ef179a019b9f2c57706782120c7f78a3e16a1951f92f5793c8d392dbe701a"
    "f3281976ddf9bf92dc2f6cf217affa96371d5454cd0579dd150b34be9a0edd91e907646514379c893b9b8385b61fdf2ea8ceceeacced91ddcb27e0444bd397e"
    "a870d219ce8757f136274c3be9d0463ee8c846d033f8a3be038b8f376e326ad53049462b5726adeea1610e7366824ef"
)
KEYSTREAM = bytes([0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30])

_VERSION_CONFIG_CACHE: Dict[str, Tuple[str, str, str, str, str]] = {}
_VERCFG_SIGN_CACHE: Dict[str, str] = {}
_VERSION_CFG_LOCK = threading.Lock()
DEFAULT_VERCFG_SIGN = "1.ca0297f5195a4bdf"


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def encode_varint(n: int) -> bytes:
    if n < 0:
        return b""
    res = bytearray()
    while True:
        towrite = n & 0x7F
        n >>= 7
        if n:
            res.append(towrite | 0x80)
        else:
            res.append(towrite)
            break
    return bytes(res)


def decode_varint(data: bytes, offset: int) -> Tuple[Optional[int], int]:
    result = 0
    shift = 0
    while offset < len(data):
        b = data[offset]
        offset += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            return result, offset
        shift += 7
        if shift > 64:
            return None, offset
    return None, offset


def decode_protobuf_dict(data: bytes) -> dict:
    result: Dict[str, Any] = {}
    offset = 0
    while offset < len(data):
        tag, offset = decode_varint(data, offset)
        if tag is None:
            break
        wire_type = tag & 0x07
        field_num = str(tag >> 3)
        if wire_type == 0:
            val, offset = decode_varint(data, offset)
            result[field_num] = {"type": "int", "data": val}
        elif wire_type == 2:
            length, offset = decode_varint(data, offset)
            if length is None or offset + length > len(data):
                break
            val_bytes = data[offset:offset + length]
            offset += length
            try:
                result[field_num] = {"type": "str", "data": val_bytes.decode("utf-8")}
            except Exception:
                result[field_num] = {"type": "bytes", "data": val_bytes}
        else:
            break
    return result


def create_proto(fields: Dict[Any, Any]) -> bytes:
    """
    Serialize dict to protobuf.
    NOTE: empty dict values are SKIPPED (RishuXMaJor field 102 = {} means
    'do not send this field at all'). Empty strings are still emitted as
    length-delimited zero-length fields.
    """
    buf = bytearray()
    for fn in sorted(int(k) for k in fields.keys()):
        value = fields[fn] if fn in fields else fields.get(str(fn))
        if value is None:
            continue
        # Skip empty dict → field not sent (RishuXMaJor field 102 = {})
        if isinstance(value, dict) and not value:
            continue
        if isinstance(value, bool):
            buf.extend(encode_varint((fn << 3) | 0))
            buf.extend(encode_varint(int(value)))
        elif isinstance(value, int):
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

_FIELD_102_BYTES = create_proto({8: 3602980918476556118})
DEVICES_FILE = os.path.join(CURRENT_DIR, "devices.json")
_FILE_LOCK = threading.Lock()

def _save_device_entry(uid_key: str, device_id: str, client_ip: str, dev_tuple: Optional[Tuple[str, str, str, str]] = None) -> None:
    model, sys_sw, gpu_r, gpu_v = dev_tuple or random.choice(DEVICES)
    brand = model.split()[0] if model else "Xiaomi"
    with _FILE_LOCK:
        try:
            devs = {}
            if os.path.exists(DEVICES_FILE):
                with open(DEVICES_FILE, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    if isinstance(d, dict):
                        devs = d
            devs[str(uid_key)] = {
                "unique_device_id": device_id,
                "client_ip": client_ip,
                "brand": brand,
                "model": model,
                "gpu_renderer": gpu_r,
                "gpu_version": gpu_v,
                "system_software": sys_sw,
            }
            tmp = DEVICES_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(devs, f, indent=2)
            os.replace(tmp, DEVICES_FILE)
        except Exception:
            pass


DEFAULT_NAME_TEMPLATE = "xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸"
SUPERSCRIPT_DIGITS = "¹²³⁴⁵⁶⁷⁸⁹⁰"
_SUPERSCRIPT_SET = set(SUPERSCRIPT_DIGITS)
_USED_NICKS = set()


def generate_random_name(prefix: str = DEFAULT_NAME_TEMPLATE) -> str:
    """
    Generate unique 12-char nickname from xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸.
    All alphabets (xɪʀᴜꜱ, ᴍᴏᴅᴢ) stay 100% FIXED — ONLY superscript digits (¹²³⁴⁵⁶⁷⁸⁹⁰) change.
    """
    tpl = str(prefix or DEFAULT_NAME_TEMPLATE).strip() or DEFAULT_NAME_TEMPLATE
    base_chars = list(tpl[:12])
    digit_positions = [i for i, ch in enumerate(base_chars) if ch in _SUPERSCRIPT_SET]

    if digit_positions:
        for _ in range(120):
            chars_out = list(base_chars)
            for pos in digit_positions:
                chars_out[pos] = random.choice(SUPERSCRIPT_DIGITS)
            cand = "".join(chars_out)[:12]
            with _FILE_LOCK:
                if cand not in _USED_NICKS:
                    _USED_NICKS.add(cand)
                    if len(_USED_NICKS) > 900:
                        _USED_NICKS.clear()
                    return cand
        return "".join(
            random.choice(SUPERSCRIPT_DIGITS) if ch in _SUPERSCRIPT_SET else ch
            for ch in base_chars
        )[:12]

    # If custom prefix has no superscript digits, keep prefix fixed and append superscript digits
    clean_pfx = tpl[:9]
    need = max(1, 12 - len(clean_pfx))
    suffix = "".join(random.choice(SUPERSCRIPT_DIGITS) for _ in range(need))
    return f"{clean_pfx}{suffix}"[:12]


def generate_password() -> str:
    return hashlib.sha256((str(uuid.uuid4()) + str(time.time())).encode()).hexdigest().upper()


def fetch_version_config(region: str = "BD", session: Optional[requests.Session] = None) -> Tuple[str, str, str, str, str]:
    reg = region.upper()
    if reg in _VERSION_CONFIG_CACHE:
        return _VERSION_CONFIG_CACHE[reg]
    with _VERSION_CFG_LOCK:
        if reg in _VERSION_CONFIG_CACHE:
            return _VERSION_CONFIG_CACHE[reg]
        app_version = "1.135.1"
        s = requests.Session()
        s.verify = False
        s.trust_env = False
        try:
            ps = s.get("https://play.google.com/store/apps/details?id=com.dts.freefireth&hl=en&gl=US",
                       headers={"User-Agent": "Mozilla/5.0"}, timeout=3, verify=False)
            if ps.status_code == 200:
                matches = re.findall(r'\[\[\["(\d+\.\d+\.\d+)"\]\]', ps.text)
                if matches:
                    best = max(matches, key=lambda v: tuple(int(x) for x in v.split(".")))
                    if tuple(int(x) for x in best.split(".")) >= (1, 135, 1):
                        app_version = best
        except Exception:
            pass
        lang = Config.REGION_LANG.get(reg, "en")
        url = (
            f"https://version.ggwhitehawk.com/live/ver.php?version={app_version}"
            f"&lang={lang}&device=android&channel=android&appstore=googleplay"
            f"&region={reg}&whitelist_version=1.3.0&whitelist_sp_version=1.0.0"
        )
        res = ("OB56", "1.135.2", "https://loginbp.ppmainecoonghj.com/", "https://ffmconnect.ppmainecoonghj.com", app_version)
        try:
            r = s.get(url, timeout=3, verify=False)
            if r.status_code == 200:
                j = r.json()
                server_url = j.get("server_url") or "https://loginbp.ppmainecoonghj.com/"
                remote_version = j.get("remote_version") or "1.135.2"
                latest_release = j.get("latest_release_version") or "OB56"
                gops = [u.strip() for u in j.get("gop_url", "").split(";") if u.strip()]
                gop_1 = gops[0] if gops else "https://ffmconnect.ppmainecoonghj.com"
                if j.get("vercfg_sign"):
                    _VERCFG_SIGN_CACHE[reg] = str(j["vercfg_sign"])
                res = (latest_release, remote_version, server_url, gop_1, app_version)
        except Exception:
            pass
        finally:
            try:
                s.close()
            except Exception:
                pass

        _VERSION_CONFIG_CACHE[reg] = res
        return res


# ==================== PAYLOAD PROFILES (RishuXMaJor-style) ====================

# Profil MajorLogin — identik dengan _build_major_login() di RishuXMaJor.py
_MAJOR_LOGIN_PROFILE = {
    4:  "free fire",
    5:  1,
    7:  "1.135.2",                                  # client version
    8:  "Android OS 14 / API-34 (UP1A.231005.007/V816.0.8.0.ULUINXM)",
    9:  "Handheld",
    10: "JIO 4G",
    11: "WIFI",
    12: 1672,
    13: 750,
    14: "440",
    15: "ARM64 FP ASIMD AES | 2200 | 8",
    16: 5661,
    17: "Mali-G57 MC2",
    18: "OpenGL ES 3.2 v1.r32p1-01eac0.9850964fe16242c585c8d423010c8595",
    19: None,                                        # device_id — runtime
    20: None,                                        # client_ip — runtime
    21: "en",
    22: None,                                        # open_id — runtime
    23: "4",                                         # platform
    24: "Handheld",
    25: "Xiaomi 22071219AI",
    26: "IND",
    29: None,                                        # access_token — runtime
    30: 1,
    41: "JIO 4G",
    42: "WIFI",
    57: "7428b253defc164018c604a1ebbfebdf",
    60: 109589,
    61: 87550,
    62: 1319,
    64: 88074,
    65: 109589,
    66: 88074,
    67: 109589,
    73: 1,
    74: "/data/app/~~nIkL6IfMwP0Bec2gaZksNg==/com.garena.game.ffi-AqwPJqkaXZitO2ovM5HETw==/lib/arm64",
    76: 3,
    77: "c36f629f511d029e451d306176defc22|/data/app/~~nIkL6IfMwP0Bec2gaZksNg==/com.garena.game.ffi-AqwPJqkaXZitO2ovM5HETw==/base.apk",
    78: 3,
    79: 2,
    81: "64",
    83: "2019121492",
    85: 3,
    86: "OpenGLES2",
    87: 4095,
    88: 4,
    92: 5390,
    93: "android",
    94: "KqsHT8OPfL51MOd9Lj5CJmQX5qPHIcmd+6idFt9tOM4ioXePPEif9YkCUYLMJmyGrg+u0CqYZNKmGr/3lShURRRqi9A=",
    95: 21111207,
    96: '{"cur_rate":[60,50,30,90],"support_etc2":false}',
    97: 1,
    98: 1,
    99: "4",
    100: "4",
    102: b"",
    104: 22280,
    105: 1,
    106: "https://dl-tata.freefireind.in/live/ABHotUpdates/|https://core-tata.freefireind.in/live/ABHotUpdates/|6a424c8e961f5b2ca2bb70259b5a2685",
    107: "1.caeafc5795425ebd",
    108: GGRE_LOGIN_108,
}

# Profil GetLoginData — identik dengan get_login_data() di RishuXMaJor.py
_GET_LOGIN_DATA_PROFILE = {
    4:  "free fire",
    5:  1,
    8:  "Android OS 14 / API-34 (UP1A.231005.007/V816.0.8.0.ULUINXM)",
    9:  "Handheld",
    10: "JIO 4G",
    11: "WIFI",
    12: 1672,
    13: 750,
    14: "440",
    15: "ARM64 FP ASIMD AES | 2200 | 8",
    16: 5661,
    17: "Mali-G57 MC2",
    18: "OpenGL ES 3.2 v1.r32p1-01eac0.9850964fe16242c585c8d423010c8595",
    19: None,                                        # device_id — runtime
    20: None,                                        # client_ip — runtime
    21: "en",
    22: None,                                        # open_id — runtime
    23: "4",
    24: "Handheld",
    25: "Xiaomi 22071219AI",
    26: "IND",
    29: None,                                        # JWT / access_token — runtime
    30: 1,
    41: "JIO 4G",
    42: "WIFI",
    57: "7428b253defc164018c604a1ebbfebdf",
    60: 109589,
    61: 87550,
    62: 1319,
    64: 88074,
    65: 109589,
    66: 88074,
    67: 109589,
    73: 1,
    74: "/data/app/~~nIkL6IfMwP0Bec2gaZksNg==/com.garena.game.ffi-AqwPJqkaXZitO2ovM5HETw==/lib/arm64",
    76: 3,
    77: "c36f629f511d029e451d306176defc22|/data/app/~~nIkL6IfMwP0Bec2gaZksNg==/com.garena.game.ffi-AqwPJqkaXZitO2ovM5HETw==/base.apk",
    78: 3,
    79: 2,
    81: "64",
    83: "2019121492",
    85: 3,
    86: "OpenGLES2",
    87: 4095,
    88: 4,
    90: "Lucknow",
    91: "UP",
    92: 5390,
    93: "android",
    94: "KqsHT8OPfL51MOd9Lj5CJmQX5qPHIcmd+6idFt9tOM4ioXePPEif9YkCUYLMJmyGrg+u0CqYZNKmGr/3lShURRRqi9A=",
    95: 21111207,
    96: '{"cur_rate":[60,50,30,90],"support_etc2":false}',
    97: 1,
    98: 1,
    99: "0",                                         # "0" — same as RishuXMaJor
    100: "4",
    102: b"",
    104: 22280,
    105: 1,
    106: "https://dl-tata.freefireind.in/live/ABHotUpdates/|https://core-tata.freefireind.in/live/ABHotUpdates/|6a424c8e961f5b2ca2bb70259b5a2685",
    107: "1.caeafc5795425ebd",
    108: GGRE_DATA_108,
}


def build_login_and_data_payloads(
    access_token: str,
    open_id: str,
    platform: Any,
    game_version: str,
    lang_code: str = "en",
    region: str = "BD",
    client_ip: Optional[str] = None,
    device_id: Optional[str] = None,
    device_profile: Optional[Dict[str, Any]] = None,
    jwt_token: Optional[str] = None,
) -> Tuple[bytes, bytes]:
    """
    Membangun payload MajorLogin dan GetLoginData dengan struktur
    identik RishuXMaJor.py (_build_major_login + get_login_data).
    """
    device_id = device_id or f"Google|{uuid.uuid4()}"
    plat_str = str(platform)
    now_str_val = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    reg_upper = region.upper()

    # ── Client IP: RishuXMaJor uses India IPs (27.59.76.x) ──
    if not client_ip or client_ip == "direct":
        if reg_upper == "IND":
            client_ip = random.choice(INDIA_IPS)
        else:
            ip_pool = REGIONAL_IPS.get(reg_upper, REGIONAL_IPS["BD"])
            client_ip = random.choice(ip_pool)

    # ── MAJOR LOGIN PAYLOAD ──
    major_login = dict(_MAJOR_LOGIN_PROFILE)
    major_login.update({
        3:   now_str_val,
        7:   game_version or "1.135.2",
        19:  device_id,
        20:  client_ip,
        21:  lang_code or "en",
        22:  str(open_id),
        23:  plat_str,
        26:  reg_upper,
        29:  str(access_token),
        83:  "2019121492",
        99:  plat_str,
        100: plat_str,
    })
    if reg_upper == "IND":
        major_login[74] = "/data/app/~~nIkL6IfMwP0Bec2gaZksNg==/com.garena.game.ffi-AqwPJqkaXZitO2ovM5HETw==/lib/arm64"
        major_login[77] = "c36f629f511d029e451d306176defc22|/data/app/~~nIkL6IfMwP0Bec2gaZksNg==/com.garena.game.ffi-AqwPJqkaXZitO2ovM5HETw==/base.apk"
        major_login[93] = "android"

    # Per-device overrides (MajorLogin)
    if isinstance(device_profile, dict):
        if device_profile.get("system_software"):
            major_login[8] = str(device_profile["system_software"])
        if device_profile.get("gpu_renderer"):
            major_login[17] = str(device_profile["gpu_renderer"])
        if device_profile.get("gpu_version"):
            major_login[18] = str(device_profile["gpu_version"])
        if device_profile.get("model"):
            major_login[25] = str(device_profile["model"])

    # ── GET LOGIN DATA PAYLOAD ──
    # RishuXMaJor uses JWT (not access_token) at field 29
    auth_field_29 = str(jwt_token) if jwt_token else str(access_token)
    get_login_data = dict(_GET_LOGIN_DATA_PROFILE)
    get_login_data.update({
        3:   now_str_val,
        7:   game_version or "1.135.2",
        19:  device_id,
        20:  client_ip,
        21:  lang_code or "en",
        22:  str(open_id),
        23:  plat_str,
        26:  reg_upper,
        29:  auth_field_29,
        99:  "0",
        100: plat_str,
    })

    # Per-device overrides (GetLoginData)
    if isinstance(device_profile, dict):
        if device_profile.get("system_software"):
            get_login_data[8] = str(device_profile["system_software"])
        if device_profile.get("gpu_renderer"):
            get_login_data[17] = str(device_profile["gpu_renderer"])
        if device_profile.get("gpu_version"):
            get_login_data[18] = str(device_profile["gpu_version"])
        if device_profile.get("model"):
            get_login_data[25] = str(device_profile["model"])

    # ── AES-CBC ENCRYPT ──
    cipher1 = AES.new(Config.AES_KEY, AES.MODE_CBC, Config.AES_IV)
    enc_ml = cipher1.encrypt(pad(create_proto(major_login), AES.block_size))

    cipher2 = AES.new(Config.AES_KEY, AES.MODE_CBC, Config.AES_IV)
    enc_ld = cipher2.encrypt(pad(create_proto(get_login_data), AES.block_size))

    return enc_ml, enc_ld


def _xor_open_id(open_id: str) -> bytes:
    b = open_id.encode("utf-8")
    return bytes(x ^ KEYSTREAM[i % len(KEYSTREAM)] for i, x in enumerate(b))


class GarenaClient:
    """
    Guest account client — menggunakan logic dari gen.py:
      - register_guest   (formerly register_account)
      - get_token        (formerly grant_token)
      - send_major_register (formerly major_register)
      - send_newbie      (formerly choose_newbie_choice)
      - send_choose_region (formerly choose_region)
    """
    def __init__(self, session: Optional[requests.Session] = None):
        self.session = session or requests.Session()
        self.session.verify = False
        self.last_error: str = ""
        self.rate_limited: bool = False

    def _check_rate_limit(self, resp) -> bool:
        if resp.status_code in (403, 429, 503):
            self.rate_limited = True
            self.last_error = f"HTTP {resp.status_code}"
            return True
        low = (resp.text or "")[:300].lower()
        if any(k in low for k in ("rate_limit", "ratelimit", "too_many", "too many", "frequent")):
            self.rate_limited = True
            self.last_error = f"rate_limit ({resp.status_code})"
            return True
        return False

    # ── 1. Register Guest (from gen.py register_guest) ──
    def register_guest(self, password: str, retries: int = 3) -> Optional[str]:
        """Register a new guest account. Returns uid as str."""
        url = Config.URL_GUEST_REGISTER
        payload = {
            "app_id": Config.APP_ID,
            "client_type": 2,
            "password": password,
            "source": 2,
        }
        body = json.dumps(payload, separators=(",", ":"))
        sig = hmac.new(Config.API_SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
        headers = {
            "User-Agent": "GarenaMSDK/4.0.30",
            "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
            "Connection": "Keep-Alive",
            "Accept-Encoding": "gzip",
            "Authorization": f"Signature {sig}",
        }
        for _ in range(retries):
            try:
                r = self.session.post(url, data=body, headers=headers, timeout=10, verify=False)
                if self._check_rate_limit(r):
                    return None
                if r.status_code != 200:
                    self.last_error = f"register_guest HTTP {r.status_code}"
                    time.sleep(0.1)
                    continue
                d = r.json()
                if d.get("code") != 0:
                    err_str = str(d.get("error") or d.get("msg") or d.get("code") or "")
                    self.last_error = f"register_guest code={d.get('code')} {err_str}".strip()
                    if any(k in err_str.lower() for k in ("rate", "limit", "frequent", "too_many")):
                        self.rate_limited = True
                        return None
                    time.sleep(0.1)
                    continue
                uid = d.get("data", {}).get("uid")
                if uid:
                    return str(uid)
            except (requests.exceptions.ProxyError, requests.exceptions.ConnectTimeout) as e:
                self.last_error = f"register_guest {type(e).__name__}"
                return None
            except Exception as e:
                self.last_error = f"register_guest {type(e).__name__}"
                time.sleep(0.1)
        return None

    # ── 2. Get Token (from gen.py get_token) ──
    def get_token(self, uid: str, password: str, retries: int = 3) -> Optional[Dict[str, Any]]:
        """Get access_token and open_id from uid+password."""
        url = Config.URL_TOKEN_GRANT
        payload = {
            "uid": str(uid),
            "password": password,
            "response_type": "token",
            "client_type": "2",
            "client_secret": Config.CLIENT_SECRET,
            "client_id": str(Config.APP_ID),
        }
        headers = {
            "User-Agent": "GarenaMSDK/4.0.30",
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
            "Connection": "Keep-Alive",
        }
        for _ in range(retries):
            try:
                r = self.session.post(url, data=payload, headers=headers, timeout=12, verify=False)
                if self._check_rate_limit(r):
                    return None
                if r.status_code != 200:
                    self.last_error = f"get_token HTTP {r.status_code}"
                    time.sleep(0.1)
                    continue
                d = r.json()
                at = d.get("access_token")
                oi = d.get("open_id")
                if at and oi:
                    return {
                        "access_token": at,
                        "open_id": oi,
                        "platform": 4,
                    }
            except (requests.exceptions.ProxyError, requests.exceptions.ConnectTimeout) as e:
                self.last_error = f"get_token {type(e).__name__}"
                return None
            except Exception as e:
                self.last_error = f"get_token {type(e).__name__}"
                time.sleep(0.1)
        return None

    # ── 3. Major Register (from gen.py send_major_register) ──
    def send_major_register(self, nickname: str, access_token: str, open_id: str, region: str = "BD", retries: int = 2) -> Optional[int]:
        """Register the account in the game server. Returns account_id (ingame uid) or None."""
        lang = Config.REGION_LANG.get(region.upper(), "en")
        fields = {
            1: nickname,
            2: access_token,
            3: open_id,
            5: 102000007,
            6: 4,
            7: 1,
            13: 1,
            14: _xor_open_id(open_id),
            15: lang,
            16: 3,
            20: "1.135.2",
            21: 1,
            22: FIELD_22,
        }
        encrypted = AES.new(Config.AES_KEY, AES.MODE_CBC, Config.AES_IV).encrypt(
            pad(create_proto(fields), AES.block_size)
        )
        headers = {
            "Host": "loginbp.ppmainecoonghj.com",
            "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "X-GA-SV": str(int(time.time())),
            "Authorization": "Bearer",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Unity-Version": "2022.3.47f1",
            "Content-Length": str(len(encrypted)),
        }
        for _ in range(retries):
            try:
                r = self.session.post(Config.URL_MAJOR_REGISTER, data=encrypted, headers=headers, timeout=12, verify=False)
                if self._check_rate_limit(r):
                    return None
                if r.status_code != 200:
                    _snip = (r.text or "")[:80].replace("\n", " ").strip()
                    self.last_error = f"major_register HTTP {r.status_code} {_snip}".strip()
                    time.sleep(0.1)
                    continue
                proto = decode_protobuf_dict(r.content)
                aid = proto.get("3", {}).get("data") or proto.get(3, {}).get("data") if isinstance(proto.get("3") or proto.get(3), dict) else None
                if aid:
                    return int(aid)
                # fallback: try raw parse
                parsed = decode_protobuf_dict(r.content)
                if "3" in parsed:
                    v = parsed["3"]
                    return int(v["data"] if isinstance(v, dict) else v)
            except (requests.exceptions.ProxyError, requests.exceptions.ConnectTimeout):
                return None
            except Exception:
                time.sleep(0.1)
        return None

    # ── 4. Send Newbie Choice (from gen.py send_newbie) ──
    def send_newbie(self, account_id: int, choice: int = 3, retries: int = 2) -> bool:
        """Send newbie choice for the account. Returns True on success."""
        plain = create_proto({1: int(account_id), 2: 3, 3: int(choice)})
        encrypted = AES.new(Config.AES_KEY, AES.MODE_CBC, Config.AES_IV).encrypt(
            pad(plain, AES.block_size)
        )
        headers = {
            "Host": "loginbp.ppmainecoonghj.com",
            "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "X-GA-SV": str(int(time.time())),
            "Authorization": "Bearer",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Unity-Version": "2022.3.47f1",
            "Content-Length": str(len(encrypted)),
        }
        for _ in range(retries):
            try:
                r = self.session.post(Config.URL_NEWBIE_CHOICE, headers=headers, data=encrypted, timeout=12, verify=False)
                if r.status_code == 200:
                    return True
                time.sleep(0.1)
            except Exception:
                time.sleep(0.1)
        return False

    # ── 5. Send Choose Region (from gen.py send_choose_region) ──
    def send_choose_region(self, jwt: str, region: str = "BD", retries: int = 2) -> bool:
        """Choose region for the account. Returns True on success."""
        region = str(region or "BD").upper()
        host = "loginbp.ppmainecoonghj.com"
        url = f"https://{host}/ChooseRegion"
        body = AES.new(Config.AES_KEY, AES.MODE_CBC, Config.AES_IV).encrypt(
            pad(create_proto({1: region}), AES.block_size)
        )
        headers = {
            "Host": host,
            "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 10; K)",
            "Accept": "*/*",
            "Accept-Encoding": "gzip",
            "Expect": "100-continue",
            "Authorization": f"Bearer {jwt}",
            "X-GA": "v1 1",
            "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Unity-Version": "2022.3.47f1",
            "Content-Length": str(len(body)),
            "Connection": "Keep-Alive",
        }
        for _ in range(retries):
            try:
                r = self.session.post(url, headers=headers, data=body, timeout=12, verify=False)
                if r.status_code == 200:
                    return True
                time.sleep(0.1)
            except Exception:
                time.sleep(0.1)
        return False

    # ── Helper: Major Login (unchanged from original, but kept for compatibility) ──
    def major_login(self, payload: bytes, login_url: str, release_version: str, retries: int = 3) -> Optional[Dict[str, Any]]:
        url = f"{login_url.rstrip('/')}/MajorLogin"
        hdrs = {
            "Host": "loginbp.ppmainecoonghj.com",
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "Authorization": "Bearer ",
            "Content-Type": "application/x-www-form-urlencoded",
            "ReleaseVersion": release_version,
            "User-Agent": f"UnityPlayer/{Config.UNITY_VERSION} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "X-GA": "v1 1",
            "X-GA-SV": str(int(time.time())),
            "X-Unity-Version": Config.UNITY_VERSION,
        }
        for _ in range(retries):
            try:
                resp = self.session.post(url, headers=hdrs, data=payload, verify=False, timeout=8)
                if self._check_rate_limit(resp):
                    return None
                if resp.status_code != 200 or len(resp.content) < 40:
                    self.last_error = f"major_login HTTP {resp.status_code}"
                    continue
                if b"Protection Bypass" in resp.content or b"account banned" in resp.content.lower():
                    return None
                best = None
                best_score = -1
                best_off = 0
                for offset in [0, 64, 48, 32, 80, 16, 128, 8, 96, 60, 56, 40, 24, 20, 12, 4]:
                    if offset >= len(resp.content):
                        continue
                    cb = resp.content[offset:]
                    cand = decode_protobuf_dict(cb)
                    if not cand:
                        continue
                    keys = set(cand.keys())
                    has_jwt = ("8" in keys) or (8 in keys)
                    has_url = ("10" in keys) or (10 in keys)
                    score = len(cand) + (100 if has_jwt else 0) + (50 if has_url else 0)
                    if score > best_score:
                        best = cand
                        best_score = score
                        best_off = offset
                    if has_jwt and has_url:
                        break
                if best and (("8" in best) or (8 in best)):
                    best["__RAW_HEX__"] = resp.content.hex()
                    best["__OFFSET__"] = best_off
                    return best
            except Exception:
                time.sleep(0.05)
        return None

    # ── Helper: GetLoginData (unchanged from original, but kept for compatibility) ──
    def get_login_data(self, payload: bytes, jwt_token: str, server_url: str, release_version: str) -> Optional[Dict[str, Any]]:
        base = server_url.rstrip("/")
        url = f"{base}/GetLoginData"
        hdrs = {
            "Accept": "*/*",
            "Accept-Encoding": "deflate, gzip",
            "Authorization": f"Bearer {jwt_token}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Host": base.replace("https://", "").replace("http://", "").split("/")[0],
            "ReleaseVersion": str(release_version),
            "User-Agent": f"UnityPlayer/{Config.UNITY_VERSION} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "X-GA": "v1 1",
            "X-GA-SV": str(int(time.time())),
            "X-Unity-Version": Config.UNITY_VERSION,
            "X-EP-Counter": "1",
        }
        try:
            resp = self.session.post(url, headers=hdrs, data=payload, verify=False, timeout=10)
            if resp.status_code != 200 or len(resp.content) < 50:
                return None
            for off in [0, 64, 48, 32, 16, 8, 4]:
                if off >= len(resp.content):
                    continue
                cand = decode_protobuf_dict(resp.content[off:])
                if cand and ("6" in cand or 6 in cand or "7" in cand or 7 in cand):
                    return cand
            return None
        except Exception:
            return None


def _save_account_record(data: Dict[str, Any], output_filename: Optional[str] = None) -> None:
    filename = output_filename or Config.ACCOUNTS_FILE
    with _FILE_LOCK:
        existing = []
        if os.path.exists(filename):
            try:
                with open(filename, "r", encoding="utf-8") as f:
                    content = json.load(f)
                    if isinstance(content, list):
                        existing = content
            except Exception:
                existing = []
        # Deduplicate by uid
        for acc in existing:
            if str(acc.get("uid")) == str(data.get("uid")):
                return
        existing.append(data)
        try:
            tmp = filename + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(existing, f, indent=2)
            os.replace(tmp, filename)
        except Exception:
            pass


class AccountGenerator:
    @classmethod
    def create_one(
        cls,
        region: str = "BD",
        prefix: str = DEFAULT_NAME_TEMPLATE,
        session: Optional[requests.Session] = None,
        custom_password: Optional[str] = None,
        output_filename: Optional[str] = None,
        active_mode: bool = True,
        callback=None,
    ) -> Optional[Dict[str, Any]]:
        """
        Creates one Free Fire Guest account.
        First attempt always uses VPS IP directly; on failure/rate-limit, rotates
        through GUEST_GEN_PROXIES sequentially.
        """
        def _gd(rj, k):
            if not rj:
                return None
            v = rj.get(str(k))
            if isinstance(v, dict) and "data" in v:
                return v["data"]
            if k in rj and not isinstance(rj[k], dict):
                return rj[k]
            if isinstance(v, dict):
                return v.get("data")
            return None

        lang = Config.REGION_LANG.get(region.upper(), "en")
        proxies = load_guest_gen_proxies()
        routes: List[Any] = [session] if session is not None else ([None] + proxies)
        # If no proxy routes exist on this server (e.g. Railway without env var), allow 1 short-backoff retry on VPS direct IP
        if len(routes) == 1 and session is None:
            routes = [None, "__RETRY_DELAY__"]
        last_reason = ""

        for r_idx, route in enumerate(routes):
            own_session = None
            if route == "__RETRY_DELAY__":
                time.sleep(1.3)
                own_session = _build_route_session(None)
                api = GarenaClient(own_session)
                route_label = "DIRECT-RETRY"
            elif isinstance(route, requests.Session):
                api = GarenaClient(route)
                route_label = "CUSTOM"
            else:
                own_session = _build_route_session(route)
                api = GarenaClient(own_session)
                route_label = _proxy_label(route)

            if r_idx > 0 and callback and route != "__RETRY_DELAY__":
                try:
                    callback(f"[IP-ROTATE] Route {routes[r_idx - 1] and _proxy_label(routes[r_idx - 1]) or 'VPS'} failed ({last_reason or 'error'}), rotating to {route_label}...")
                except Exception:
                    pass

            try:
                release_v, game_version, login_url, gop_url, app_version = fetch_version_config(region, api.session)
                password = custom_password or generate_password()

                # 1. Guest Registration (from gen.py register_guest)
                uid = api.register_guest(password)
                if not uid:
                    last_reason = api.last_error or "register_guest failed"
                    continue

                # 2. Token Grant (from gen.py get_token)
                tok = api.get_token(uid, password)
                if not tok:
                    last_reason = api.last_error or "get_token failed"
                    continue

                open_id = tok["open_id"]
                access_token = tok["access_token"]
                platform = tok.get("platform", 4)
                if region.upper() == "IND":
                    client_ip = random.choice(INDIA_IPS)
                else:
                    client_ip = random.choice(REGIONAL_IPS.get(region.upper(), REGIONAL_IPS["BD"]))
                device_id = f"Google|{uuid.uuid4()}"
                dev_tuple = random.choice(DEVICES)
                dev_prof = {
                    "model": dev_tuple[0],
                    "system_software": dev_tuple[1],
                    "gpu_renderer": dev_tuple[2],
                    "gpu_version": dev_tuple[3],
                }
                _save_device_entry(uid, device_id, client_ip, dev_tuple=dev_tuple)
                _save_device_entry(open_id, device_id, client_ip, dev_tuple=dev_tuple)

                # 3. Payloads & MajorRegister (retry superscript-digit variants keeping alphabets fixed)
                nick = generate_random_name(prefix)
                account_id = api.send_major_register(nick, access_token, open_id, region)
                for _nick_try in range(4):
                    if account_id:
                        break
                    nick = generate_random_name(prefix)
                    if _nick_try == 0:
                        dev_tuple = random.choice(DEVICES)
                        dev_prof = {
                            "model": dev_tuple[0],
                            "system_software": dev_tuple[1],
                            "gpu_renderer": dev_tuple[2],
                            "gpu_version": dev_tuple[3],
                        }
                    account_id = api.send_major_register(nick, access_token, open_id, region)
                if not account_id:
                    last_reason = api.last_error or "major_register failed"
                    continue

                # 4. Send Newbie Choice (from gen.py send_newbie)
                api.send_newbie(int(account_id), 3)

                # 5. MajorLogin (to get JWT, server_url, etc.)
                res_json = None
                for _login_att in range(3):
                    mp, _ = build_login_and_data_payloads(
                        access_token, open_id, platform, game_version, lang, region,
                        client_ip, device_id=device_id, device_profile=dev_prof
                    )
                    res_json = api.major_login(mp, login_url, release_v)
                    if res_json and (("8" in res_json) or (8 in res_json)):
                        break
                    time.sleep(0.01)

                if not res_json:
                    last_reason = api.last_error or "major_login failed"
                    continue

                jwt_token = _gd(res_json, 8)
                server_url_raw = _gd(res_json, 10)

                if not jwt_token:
                    last_reason = "missing jwt_token"
                    continue

                # Region selection if server_url not yet returned (from gen.py send_choose_region)
                if not server_url_raw:
                    api.send_choose_region(jwt_token, region)
                    for _login_att2 in range(3):
                        mp2, _ = build_login_and_data_payloads(
                            access_token, open_id, platform, game_version, lang, region,
                            client_ip, device_id=device_id, device_profile=dev_prof
                        )
                        res_json2 = api.major_login(mp2, login_url, release_v)
                        if res_json2 and (("10" in res_json2) or (10 in res_json2)):
                            res_json = res_json2
                            break
                        time.sleep(0.01)

                    jwt_token = _gd(res_json, 8) or jwt_token
                    server_url_raw = _gd(res_json, 10)
                    account_id = _gd(res_json, 1) or account_id

                if not server_url_raw:
                    last_reason = "missing server_url"
                    continue
                if region.upper() == "IND" and ("client.ind.freefiremobile.com" in str(server_url_raw) or "ppmainecoonghj.com" in str(server_url_raw)):
                    server_url_raw = "https://clientbp.freefireind.in"

                server_time = _gd(res_json, 21)
                aes_ak = _gd(res_json, 22)
                iv_i = _gd(res_json, 23)
                if "__RAW_HEX__" in res_json and "__OFFSET__" in res_json:
                    try:
                        _raw = bytes.fromhex(res_json["__RAW_HEX__"])[int(res_json["__OFFSET__"]):]
                        _off = 0
                        _rf = {}
                        while _off < len(_raw):
                            _tag, _off = decode_varint(_raw, _off)
                            if _tag is None: break
                            _fn, _wt = _tag >> 3, _tag & 7
                            if _wt == 0: _, _off = decode_varint(_raw, _off)
                            elif _wt == 2:
                                _ln, _off = decode_varint(_raw, _off)
                                if _ln is None or _off + _ln > len(_raw): break
                                _rf[_fn] = _raw[_off:_off + _ln]; _off += _ln
                            elif _wt == 1: _off += 8
                            elif _wt == 5: _off += 4
                            else: break
                        if isinstance(_rf.get(22), (bytes, bytearray)) and len(_rf[22]) == 16:
                            aes_ak = _rf[22]
                        if isinstance(_rf.get(23), (bytes, bytearray)) and len(_rf[23]) == 16:
                            iv_i = _rf[23]
                    except Exception:
                        pass
                ak_hex = (aes_ak.hex() if isinstance(aes_ak, (bytes, bytearray)) else (str(aes_ak).encode("latin1").hex() if isinstance(aes_ak, str) and len(aes_ak) == 16 else (str(aes_ak) if aes_ak else "")))
                iv_hex = (iv_i.hex() if isinstance(iv_i, (bytes, bytearray)) else (str(iv_i).encode("latin1").hex() if isinstance(iv_i, str) and len(iv_i) == 16 else (str(iv_i) if iv_i else "")))
                st_val = int(server_time) if (server_time and str(server_time).isdigit()) else int(time.time())

                level = 1
                exp = 0
                func_addrs = "" if region.upper() == "IND" else "202.81.106.94:39698"
                info_addrs = "" if region.upper() == "IND" else "202.81.106.13:39800"

                if active_mode:
                    # In-Game Activation Handshake (GetLoginData)
                    try:
                        _, login_payload = build_login_and_data_payloads(
                            access_token, open_id, platform, game_version, lang, region,
                            client_ip, device_id=device_id, device_profile=dev_prof,
                            jwt_token=jwt_token,
                        )
                        ld_data = api.get_login_data(login_payload, jwt_token, server_url_raw, release_v)
                        if ld_data:
                            def _gf(f, d=None):
                                v = ld_data.get(str(f), {}).get("data")
                                return v if v is not None else d
                            level = int(_gf(6, 2) or 2)
                            exp = int(_gf(7, 48) or 48)
                            nick = _gf(4, nick) or nick
                            func_addrs = _gf(14, func_addrs) or func_addrs
                            info_addrs = _gf(32, info_addrs) or info_addrs
                            acc_id_ld = _gf(1)
                            if acc_id_ld:
                                account_id = acc_id_ld
                        else:
                            level = 2
                            exp = 48
                    except Exception:
                        level = 2
                        exp = 48

                    # Newbie Choice Handshake (from gen.py send_newbie)
                    try:
                        api.send_newbie(int(account_id), 3)
                    except Exception:
                        pass

                    record = {
                        "uid": str(uid),
                        "password": password,
                        "account_id": str(account_id or ""),
                        "name": nick,
                        "region": region.upper(),
                        "date_created": now_str(),
                        "jwt_token": jwt_token,
                        "server_url": server_url_raw,
                        "functional_addrs": func_addrs,
                        "informational_addrs": info_addrs,
                        "access_token": access_token,
                        "server_time": st_val,
                        "aes_ak": ak_hex,
                        "iv_i": iv_hex,
                        "activation": True,
                        "activated": True,
                        "status": "ACTIVE",
                        "password_source": "custom" if custom_password else "generated",
                        "level": level,
                        "exp": exp,
                        "bio": None,
                        "bio_status": False,
                    }
                else:
                    record = {
                        "uid": str(uid),
                        "password": password,
                        "account_id": str(account_id or ""),
                        "name": nick,
                        "region": region.upper(),
                        "date_created": now_str(),
                        "jwt_token": jwt_token,
                        "server_url": server_url_raw,
                        "functional_addrs": "202.81.106.94:39698",
                        "informational_addrs": "202.81.106.13:39800",
                        "access_token": access_token,
                        "server_time": st_val,
                        "aes_ak": ak_hex,
                        "iv_i": iv_hex,
                        "activation": False,
                        "activated": False,
                        "status": "NON-ACTIVE",
                        "password_source": "custom" if custom_password else "generated",
                        "level": 1,
                        "exp": 0,
                        "bio": None,
                        "bio_status": False,
                    }

                _save_account_record(record, output_filename)
                return record

            except Exception as e:
                last_reason = f"{type(e).__name__}: {str(e)[:60]}"
                time.sleep(0.1)
            finally:
                if own_session is not None:
                    try:
                        own_session.close()
                    except Exception:
                        pass

        if callback and last_reason:
            try:
                callback(f"[ERR] Account creation failed ({last_reason})")
            except Exception:
                pass
        return None

    @classmethod
    def generate_batch(
        cls,
        count: int = 4,
        region: str = "BD",
        prefix: str = DEFAULT_NAME_TEMPLATE,
        active_mode: bool = True,
        callback=None,
    ) -> List[Dict[str, Any]]:
        """
        Generate multiple accounts concurrently and backfill any failed slots so
        count bots are reliably produced without rate-limit dropoffs.
        """
        results: List[Dict[str, Any]] = []
        seen_uids = set()
        res_lock = threading.Lock()
        cb_lock = threading.Lock()

        def _emit(msg: str):
            if callback:
                with cb_lock:
                    callback(msg)

        def _record_acc(acc: Optional[Dict[str, Any]], label: str) -> bool:
            if not acc or not acc.get("uid"):
                return False
            uid_k = str(acc["uid"])
            with res_lock:
                if uid_k in seen_uids or len(results) >= count:
                    return False
                seen_uids.add(uid_k)
                results.append(acc)
            _emit(f"[OK] [{label}] Created: {acc.get('name')} | UID: {uid_k} | Status: {acc.get('status')}")
            return True

        mode_label = "Active" if active_mode else "Non-Active"
        _emit(f"Initializing @XIRUSMODZ {mode_label} Guest Generation ({count} accounts, Region: {region})...")
        # Pre-warm version config once before parallel workers start
        fetch_version_config(region)

        def _worker(slot_num: int, stagger_idx: int) -> Optional[Dict[str, Any]]:
            # Small stagger prevents simultaneous register_guest rate-limit bursts
            if stagger_idx > 0:
                time.sleep(stagger_idx * 0.22 + random.uniform(0.02, 0.12))
            _emit(f"[Account {slot_num}/{count}] Generating @XIRUSMODZ guest credentials ({prefix})...")
            acc = cls.create_one(region=region, prefix=prefix, active_mode=active_mode, callback=_emit)
            if _record_acc(acc, f"Account {slot_num}/{count}"):
                return acc
            _emit(f"[WARN] [Account {slot_num}/{count}] Generation failed, retrying...")
            time.sleep(0.4 + random.uniform(0.1, 0.35))
            retry_acc = cls.create_one(region=region, prefix=prefix, active_mode=active_mode, callback=_emit)
            _record_acc(retry_acc, f"Account {slot_num}/{count}")
            return retry_acc

        max_workers = min(max(1, count), 4)
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = [pool.submit(_worker, idx, idx - 1) for idx in range(1, count + 1)]
            for fut in as_completed(futures):
                try:
                    fut.result()
                except Exception:
                    pass

        # Backfill loop: top up any missing bots (up to 5 rounds with adaptive backoff for rate limits)
        for rnd in range(1, 4):
            with res_lock:
                missing = count - len(results)
            if missing <= 0:
                break
            _emit(f"[RETRY {rnd}/3] Topping up {missing} missing account(s) ({len(results)}/{count} ready)...")
            time.sleep(0.8 * rnd)
            # After round 2, use sequential single-worker generation to clear IP rate-limit cleanly
            bf_workers = 1 if rnd >= 3 else min(missing, 2)
            with ThreadPoolExecutor(max_workers=bf_workers) as pool:
                bf_futures = [pool.submit(_worker, count - missing + j + 1, j) for j in range(missing)]
                for fut in as_completed(bf_futures):
                    try:
                        fut.result()
                    except Exception:
                        pass

        _emit(f"Generated {len(results)}/{count} @XIRUSMODZ accounts successfully.")
        return results


if __name__ == "__main__":
    print("=" * 60)
    print("  @XIRUSMODZ BR RANK GLORY — GUEST ACCOUNT GENERATOR")
    print("=" * 60)
    def _print_cb(msg):
        print(f"[*] {msg}")
    res = AccountGenerator.generate_batch(count=4, region="BD", prefix=DEFAULT_NAME_TEMPLATE, callback=_print_cb)
    print(f"\nCompleted! Generated {len(res)} accounts.")
    for r in res:
        print(f"UID: {r['uid']} | Password: {r['password']} | Name: {r['name']}")