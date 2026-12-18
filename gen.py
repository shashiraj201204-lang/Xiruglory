#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ═══════════════════════════════════════════════════════════════════════════
#   @XIRUSMODZ FAST GENERATE V2.0
#   @XIRUSMODZ PREMIUM
# ═══════════════════════════════════════════════════════════════════════════
import os, sys, time, json, random, string, hmac, hashlib, subprocess, secrets
from typing import Dict, Optional, Any
import urllib3

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ═══════════════════════════════════════════════════════════════════════════
#  COLORS & UI EFFECTS (FULL CYAN/BLUE)
# ═══════════════════════════════════════════════════════════════════════════
class C:
    CYAN  = '\033[96m'
    BLUE  = '\033[94m'
    GREEN = '\033[92m'
    WHITE = '\033[97m'
    DIM   = '\033[2m'
    BOLD  = '\033[1m'
    END   = '\033[0m'

def loading_animation(text):
    chars = "◐◓◑◒"
    for _ in range(15):
        for char in chars:
            sys.stdout.write(f"\r{C.CYAN}[{char}] {C.WHITE}{text}{C.END}")
            sys.stdout.flush()
            time.sleep(0.04)
    sys.stdout.write(f"\r{C.GREEN}[✓] {C.WHITE}{text} {C.END}\n")

def type_writer(text, color=C.CYAN, delay=0.04):
    for char in text:
        sys.stdout.write(f"{color}{char}{C.END}")
        sys.stdout.flush()
        time.sleep(delay)
    print()

def _banner_art(offset=0.0):
    logo = [
        "██████╗ ██████╗ ██╗   ██╗    ████████╗███████╗ █████╗ ███╗   ███╗",
        "██╔════╝██╔════╝ ██║   ██║    ╚══██╔══╝██╔════╝██╔══██╗████╗ ████║",
        "██║     ██║  ███╗██║   ██║       ██║   █████╗  ███████║██╔████╔██║",
        "██║     ██║   ██║██║   ██║       ██║   ██╔══╝  ██╔══██║██║╚██╔╝██║",
        "╚██████╗╚██████╔╝╚██████╔╝       ██║   ███████╗██║  ██║██║ ╚═╝ ██║",
        " ╚═════╝ ╚═════╝  ╚═════╝        ╚═╝   ╚══════╝╚═╝  ╚═╝╚═╝     ╚═╝",
    ]
    return [C.BOLD + C.BLUE + line + C.END for line in logo]

def _render_banner(offset=0.0):
    sys.stdout.write("\033[2J\033[H")
    for line in _banner_art(offset):
        sys.stdout.write(line + "\033[K\n")
    sys.stdout.write(f"{C.BLUE}╔══════════════════════════════════════════════════╗{C.END}\033[K\n")
    sys.stdout.write(f"{C.BLUE}║{C.BOLD}{C.WHITE}             @XIRUSMODZ  FAST GENERATE           {C.END}{C.BLUE}║{C.END}\033[K\n")
    sys.stdout.write(f"{C.BLUE}║{C.CYAN}          @XIRUSMODZ PREMIUM GENERATOR              {C.BLUE}║{C.END}\033[K\n")
    sys.stdout.write(f"{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}\033[K\n")
    sys.stdout.write(f"{C.DIM}────────────────────────────────────────────────────{C.END}\033[K\n")
    sys.stdout.flush()

def print_banner():
    frames = 18
    for frame in range(frames):
        _render_banner((frame * 0.045) % 1.0)
        time.sleep(0.10)
    _render_banner((frames * 0.045) % 1.0)

# ═══════════════════════════════════════════════════════════════════════════
#  BOOTSTRAP
# ═══════════════════════════════════════════════════════════════════════════
class _Bootstrapper:
    @staticmethod
    def install() -> None:
        required = [('requests', 'requests'), ('Crypto', 'pycryptodome')]
        for mod_name, pip_name in required:
            try: __import__(mod_name)
            except ImportError:
                subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-cache-dir', pip_name, '-q'],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)

_Bootstrapper.install()
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ═══════════════════════════════════════════════════════════════════════════
#  CONFIG (EXACT VALUES FROM GNR.py)
# ═══════════════════════════════════════════════════════════════════════════
class Config:
    ACCOUNTS_FILE = "accounts.json"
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
    
    NAME_PREFIX = "xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸"
    GEN_COUNT = 4
    DEFAULT_REGION = "BD"
    REGION_LANG = {
        "ME": "ar", "IND": "hi", "ID": "id", "VN": "vi", "TH": "th",
        "BD": "bn", "PK": "ur", "TW": "zh", "CIS": "ru", "SAC": "es",
        "BR": "pt", "NA": "en", "LK": "en",
    }
    
    OAUTH_REGISTER_URL = "https://100067.connect.garena.com/api/v2/oauth/guest:register"
    OAUTH_TOKEN_URL    = "https://100067.connect.garena.com/oauth/guest/token/grant"
    MAJOR_REGISTER_URL = "https://loginbp.ppmainecoonghj.com/MajorRegister"
    NEWBIE_URL         = "https://loginbp.ppmainecoonghj.com/ChooseNewbieChoice"
    MAJOR_LOGIN_URL    = "https://loginbp.ppmainecoonghj.com/MajorLogin"
    CHOOSE_REGION_URL  = "https://loginbp.ppmainecoonghj.com/ChooseRegion"
    GET_LOGIN_URL      = "https://clientbp.ppmainecoonghj.com/GetLoginData"
    
    XOR_KEY = [0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,
               0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30]
    
    FIELD_22_HEX = (
        "4747524501010100790200000d06c15740cedbcaf4093f3de6f36bc422fcaac1edfaf5ee123f3623"
        "021f22d460b38d1a6039c4eb07e8db1f12500de4977b891ea3d538bf93ace5a079c8ac24a1b1da91"
        "0fc6efb817a92055506d6227a97463010bfd9545008ad0253a48e2a2ddb2e22177573c7ae57be14"
        "989d27017019a435e2a31f3aaad3f26f520550e07e57e1be3c3bd20a127a363c2e5e7d64ae688533"
        "8d47250e82911b7c0d60ebfe2bf6a88d9dfced8632b4bee3255c0a82ab09f8b067de17d50750f5f9"
        "e81cb70e3ff36f97691a0932d469c3ba1c3cee98e770b61a3c9676837dc03ddf44e8eda525101f2"
        "8a670e93a890eacb6d047651649954a6951860205cfcf29e1ebd2dc70a64aba96ffadff018e6a5c"
        "538e9f8b8e0e9646d7e044e871f7ffd04a7bd458afa65b5f8029451b27cd2d40bc139743462ab982"
        "d2c0ebaf3e0d4885b7d7191332d45920871eb12f6127b95a5830438eb0f9a9a9620362507506ca43"
        "fa46eb3acac0ec8cd89895f172a16b7313656411e38e0b536413c340836f649c9517c6f494b59e39"
        "c9db444573b870afc7aeb80c9caa37df649894c731b266beaaed578fefb6be1b1a6ffe5d3509829"
        "bcd1863682199fe0ad844bf718775d93c979693901d36755b266f0d56f395889bceaa6cce406c15b"
        "963b15e3832ce26d0c5873211dca4d6c7037084d1c18797c3fa82294ca20223da7d7d93aad92e8f1"
        "9695c4a82cb24691dad3aa86f567618c4977cfdea0c88d100d488b60f2df6b36f879f2d17744268a"
        "e2eebf92fa5f1b7641d7f51750c3b7605798827df5863d5caf7827d27e82f544827d25f9f9496e1e"
        "d0ff97f306aa30dbfc4d44432f1660918c1bbe8bcb885d3b4e7a640609e2872894611f6bad92c9b9"
        "f3891573199234059725b776a2eb8e445b3f3cc9c59017a865f8fe1f1e7505ae62c4b26b5b099aaa"
        "e2fdfff8d93a01"
    )
    
    FF_CLIENT_VERSION = "1.135.2"
    FF_CLIENT_VERSION_CODE = "2019121492"
    FF_ENGINE_HASH = "7428b253defc164018c604a1ebbfebdf"
    FF_GPU_VERSION = "OpenGL ES 3.2 v1.r32p1-01eac0.9850964fe16242c585c8d423010c8595"
    FF_EXTRA_INFO = "KqsHT8OPfL51MOd9Lj5CJmQX5qPHIcmd+6idFt9tOM4ioXePPEif9YkCUYLMJmyGrg+u0CqYZNKmGr/3lShURRRqi9A="
    FF_HOT_UPDATE_URLS = "https://dl-tata.freefireind.in/live/ABHotUpdates/|https://core-tata.freefireind.in/live/ABHotUpdates/|6a424c8e961f5b2ca2bb70259b5a2685"
    FF_HOT_UPDATE_SIGN = "1.caeafc5795425ebd"
    FF_UNKNOWN_102 = b""
    FF_EXTRA_JSON = '{"cur_rate":[60,50,30,90],"support_etc2":false}'
    FF_PKG = "com.dts.freefireth"
    FF_LANG = "en"
    FF_REGION = "IN"
    FF_CARRIER = "JIO"
    
    ACTIVATION_REGIONS = {
        "IND": "https://client.ind.freefiremobile.com",
        "BD":  "https://client.bd.freefiremobile.com",
        "ID":  "https://client.id.freefiremobile.com",
        "TH":  "https://client.th.freefiremobile.com",
        "VN":  "https://client.vn.freefiremobile.com",
        "TW":  "https://clientbp.ppmainecoonghj.com",
        "ME":  "https://clientbp.ppmainecoonghj.com",
        "PK":  "https://clientbp.ggpolarbear.com",
        "BR":  "https://clientbp.ggpolarbear.com",
        "NA":  "https://clientbp.ggpolarbear.com",
        "LK":  "https://clientbp.ggpolarbear.com",
        "CIS": "https://clientbp.ggpolarbear.com",
        "SAC": "https://clientbp.ggpolarbear.com",
    }

# ═══════════════════════════════════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════════════════════════════════
class ProtoBuilder:
    @staticmethod
    def encode_varint(n: int) -> bytes:
        if n < 0: return b''
        out = bytearray()
        while True:
            b = n & 0x7F; n >>= 7
            if n: b |= 0x80
            out.append(b)
            if not n: break
        return bytes(out)

    @classmethod
    def create_field(cls, field_num: int, value) -> bytes:
        if isinstance(value, int):
            return cls.encode_varint((field_num << 3) | 0) + cls.encode_varint(value)
        elif isinstance(value, (str, bytes)):
            v = value.encode() if isinstance(value, str) else value
            return cls.encode_varint((field_num << 3) | 2) + cls.encode_varint(len(v)) + v
        return b''

    @classmethod
    def build(cls, fields_dict: Dict[int, any]) -> bytes:
        return b''.join(cls.create_field(k, v) for k, v in fields_dict.items())

def read_varint(data, offset):
    r, s = 0, 0
    while True:
        b = data[offset]; offset += 1
        r |= (b & 0x7F) << s
        if not (b & 0x80): break
        s += 7
    return r, offset

def parse_proto(data):
    out = {}; off = 0
    while off < len(data):
        try:
            tag, off = read_varint(data, off)
        except Exception: break
        f = tag >> 3; w = tag & 0x7
        if f == 0: break
        try:
            if w == 0: v, off = read_varint(data, off); out[f] = v
            elif w == 2:
                ln, off = read_varint(data, off)
                val = data[off:off + ln]; off += ln
                try: out[f] = val.decode("utf-8")
                except Exception: out[f] = val.hex()
            else: break
        except Exception: break
    return out

def aes_encrypt(plain):
    return AES.new(Config.AES_KEY, AES.MODE_CBC, Config.AES_IV).encrypt(pad(plain, AES.block_size))

def aes_decrypt(ciphertext, key=None, iv=None):
    k = key if key is not None else Config.AES_KEY
    i_ = iv if iv is not None else Config.AES_IV
    if not ciphertext or len(ciphertext) % 16 != 0:
        return ciphertext
    try:
        from Crypto.Util.Padding import unpad as _unpad
        try:
            return _unpad(AES.new(k, AES.MODE_CBC, i_).decrypt(ciphertext), AES.block_size)
        except ValueError:
            return AES.new(k, AES.MODE_CBC, i_).decrypt(ciphertext)
    except Exception:
        return ciphertext

def xor_open_id(open_id: str) -> bytes:
    b = open_id.encode("utf-8")
    return bytes(x ^ Config.XOR_KEY[i % len(Config.XOR_KEY)] for i, x in enumerate(b))

def _ags_generate_password() -> str:
    suffix_chars = string.ascii_uppercase + string.digits
    suffix = "".join(secrets.choice(suffix_chars) for _ in range(5))
    return f"SG{suffix}"

SUPERSCRIPT_DIGITS = "¹²³⁴⁵⁶⁷⁸⁹⁰"

def build_custom_name(prefix: str = "xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸") -> str:
    tpl = str(prefix or "xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸").strip() or "xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸"
    if any(ch in SUPERSCRIPT_DIGITS for ch in tpl):
        return "".join(
            random.choice(SUPERSCRIPT_DIGITS) if ch in SUPERSCRIPT_DIGITS else ch
            for ch in tpl[:12]
        )
    need = max(1, 12 - len(tpl[:9]))
    return f"{tpl[:9]}{''.join(random.choice(SUPERSCRIPT_DIGITS) for _ in range(need))}"[:12]

# ═══════════════════════════════════════════════════════════════════════════
#  VIRTUAL DEVICE (RAM ONLY)
# ═══════════════════════════════════════════════════════════════════════════
_DEVICES_MEM: Dict[str, Dict[str, Any]] = {}
_FF_PAYLOAD_CACHE: Dict[str, bytes] = {}

def _ff_pkg_dir() -> str:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    return Config.FF_PKG + "-" + "".join(random.choice(alphabet) for _ in range(11)) + "=="

def _ff_md5(nchars: int = 32) -> str:
    return "".join(random.choice("0123456789abcdef") for _ in range(nchars))

def get_ff_device(account_identifier: str) -> Dict[str, Any]:
    acc_key = str(account_identifier)
    dev = _DEVICES_MEM.get(acc_key)
    if dev: return dev
    device_list = [
        ("Xiaomi", "Redmi 1912375Y", "Mali-G52", "Android OS 10 / API-29 (QP1A.190711.020/V12.0.26.0.QCDINXM)"),
        ("Xiaomi", "Redmi Note 8", "Adreno (TM) 610", "Android OS 10 / API-29 (QP1A.190711.020/QP1A.190711.020)"),
        ("Samsung", "SM-A205F", "Mali-G52 MP2", "Android OS 10 / API-29 (QP1A.190711.020)"),
        ("Vivo", "V2027", "Mali-G57 MC2", "Android OS 11 / API-30 (RP1A.200720.011)"),
        ("OPPO", "CPH2145", "Adreno (TM) 610", "Android OS 10 / API-29 (QP1A.190711.020)"),
        ("Realme", "RMX2026", "Mali-G57 MC2", "Android OS 11 / API-30 (RP1A.200720.011)"),
        ("Xiaomi", "M2007J17G", "Adreno (TM) 618", "Android OS 10 / API-29 (QKQ1.190828.002)"),
    ]
    brand, model, gpu, os_ver = random.choice(device_list)
    dev = {
        "unique_device_id": f"Google|{secrets.token_hex(16)}",
        "brand": brand, "model": model, "gpu_renderer": gpu, "system_software": os_ver,
        "screen_dpi": str(random.choice([320, 360, 400, 420])),
        "memory": random.randint(2800, 6500),
        "processor_details": f"ARMv7 VFPv3 NEON | {random.randint(1800, 2400)} | {random.randint(4, 8)}",
        "client_ip": f"{random.randint(103, 223)}.{random.randint(10, 250)}.{random.randint(10, 250)}.{random.randint(10, 250)}",
        "package_dir": _ff_pkg_dir(), "library_token": _ff_md5(),
    }
    _DEVICES_MEM[acc_key] = dev
    return dev

def build_ff_login_fields(open_id: str, access_token: str, platform: str = "4", region: str = "BD") -> Dict[int, Any]:
    dev = get_ff_device(open_id)
    pkg_dir = dev["package_dir"]
    lib_token = dev["library_token"]
    return {
        3: str(int(time.time())), 4: "free fire", 5: 1, 7: Config.FF_CLIENT_VERSION,
        8: dev.get("system_software", "Android OS 11 / API-30 (RP1A.200720.011)"),
        9: "Handheld", 10: Config.FF_CARRIER, 11: "WIFI", 12: 1600, 13: 720, 14: dev.get("screen_dpi", "400"),
        15: dev.get("processor_details", "ARMv7 VFPv3 NEON | 2179 | 6"), 16: int(dev.get("memory", 4422)),
        17: dev.get("gpu_renderer", "Mali-G57 MC2"), 18: Config.FF_GPU_VERSION,
        19: dev.get("unique_device_id", "Google|0"), 20: dev.get("client_ip", "128.166.125.13"),
        21: Config.FF_LANG, 22: open_id, 23: platform, 24: "Handheld", 25: dev.get("model", "V2027"),
        26: Config.FF_REGION, 29: access_token, 30: 1, 41: Config.FF_CARRIER, 42: "WIFI",
        57: Config.FF_ENGINE_HASH, 60: 53041, 61: 7291, 62: 2176, 63: 2176, 64: 7395, 65: 53041, 66: 7395, 67: 53041,
        70: 4, 73: 2, 74: f"/data/app/{pkg_dir}/lib/arm", 76: 1,
        77: f"{lib_token}|/data/app/{pkg_dir}/base.apk", 78: 6, 79: 1, 81: "32", 83: Config.FF_CLIENT_VERSION_CODE, 85: 3,
        86: "OpenGLES2", 87: 3071, 88: 4, 92: 9329, 93: "3rd_party", 94: Config.FF_EXTRA_INFO,
        95: 21111207, 96: Config.FF_EXTRA_JSON, 97: 1, 98: 1, 99: platform, 100: platform, 102: Config.FF_UNKNOWN_102,
        104: 22280, 105: 1, 106: Config.FF_HOT_UPDATE_URLS, 107: Config.FF_HOT_UPDATE_SIGN,
        108: bytes.fromhex(Config.FIELD_22_HEX),
    }

def build_ff_login_payload(open_id: str, access_token: str, platform: str = "4", region: str = "BD") -> bytes:
    region = str(region or Config.DEFAULT_REGION).upper()
    key = f"{open_id}|{platform}|{region}"
    cached = _FF_PAYLOAD_CACHE.get(key)
    if cached: return cached
    plain = ProtoBuilder.build(build_ff_login_fields(open_id, access_token, platform, region))
    enc = aes_encrypt(plain)
    _FF_PAYLOAD_CACHE[key] = enc
    return enc

# ═══════════════════════════════════════════════════════════════════════════
#  GARENA CLIENT (EXACT GNR.py LOGIC)
# ═══════════════════════════════════════════════════════════════════════════
class GarenaClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.verify = False

    def register_guest(self, password: str) -> str:
        payload = {"app_id": 100067, "client_type": 2, "password": password, "source": 2}
        body = json.dumps(payload, separators=(",", ":"))
        sig = hmac.new(Config.API_SECRET_KEY.encode(), body.encode(), hashlib.sha256).hexdigest()
        headers = {
            "User-Agent": "GarenaMSDK/4.0.30", "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8", "Connection": "Keep-Alive",
            "Accept-Encoding": "gzip", "Authorization": f"Signature {sig}",
        }
        r = self.session.post(Config.OAUTH_REGISTER_URL, data=body, headers=headers, timeout=15, verify=False)
        if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}")
        d = r.json()
        if d.get("code") != 0: raise RuntimeError(f"{d.get('message')}")
        return str(d["data"]["uid"])

    def get_token(self, uid: str, password: str):
        payload = {"uid": uid, "password": password, "response_type": "token",
                   "client_type": "2", "client_secret": Config.API_SECRET_KEY, "client_id": "100067"}
        headers = {"User-Agent": "GarenaMSDK/4.0.30", "Accept": "application/json",
                   "Accept-Encoding": "gzip", "Connection": "Keep-Alive"}
        r = self.session.post(Config.OAUTH_TOKEN_URL, data=payload, headers=headers, timeout=30, verify=False)
        if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}")
        d = r.json()
        at = d.get("access_token"); oi = d.get("open_id")
        if not at or not oi: raise RuntimeError("token missing")
        return at, oi

    def send_major_register(self, nickname: str, access_token: str, open_id: str, region: str = "BD") -> int:
        lang = Config.REGION_LANG.get(region, "en")
        fields = {
            1: nickname, 2: access_token, 3: open_id, 5: 102000007, 6: 4, 7: 1, 13: 1,
            14: xor_open_id(open_id), 15: lang, 16: 3, 20: "1.135.2", 21: 1,
            22: bytes.fromhex(Config.FIELD_22_HEX),
        }
        encrypted = aes_encrypt(ProtoBuilder.build(fields))
        headers = {
            "Host": "loginbp.ppmainecoonghj.com",
            "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*", "Accept-Encoding": "deflate, gzip", "X-GA-SV": str(int(time.time())),
            "Authorization": "Bearer", "X-GA": "v1 1", "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded", "X-Unity-Version": "2022.3.47f1",
            "Content-Length": str(len(encrypted)),
        }
        r = self.session.post(Config.MAJOR_REGISTER_URL, data=encrypted, headers=headers, timeout=30, verify=False)
        if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}")
        aid = parse_proto(r.content).get(3)
        if not aid: raise RuntimeError("no account_id")
        return int(aid)

    def send_newbie(self, account_id: int, choice: int = 3) -> bool:
        plain = ProtoBuilder.build({1: int(account_id), 2: 3, 3: int(choice)})
        encrypted = aes_encrypt(plain)
        headers = {
            "Host": "loginbp.ppmainecoonghj.com",
            "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*", "Accept-Encoding": "deflate, gzip", "X-GA-SV": str(int(time.time())),
            "Authorization": "Bearer", "X-GA": "v1 1", "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded", "X-Unity-Version": "2022.3.47f1",
            "Content-Length": str(len(encrypted)),
        }
        r = self.session.post(Config.NEWBIE_URL, headers=headers, data=encrypted, timeout=30, verify=False)
        if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}")
        return True

    def send_major_login(self, access_token: str, open_id: str, region: str = "BD", platform: str = "4"):
        region = str(region or Config.DEFAULT_REGION).upper()
        encrypted = build_ff_login_payload(open_id, access_token, platform, region)
        headers = {
            "Host": "loginbp.ppmainecoonghj.com",
            "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*", "Accept-Encoding": "deflate, gzip", "X-GA-SV": str(int(time.time())),
            "Authorization": "Bearer", "X-GA": "v1 1", "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded", "X-Unity-Version": "2022.3.47f1",
            "Content-Length": str(len(encrypted)),
        }
        r = self.session.post(Config.MAJOR_LOGIN_URL, data=encrypted, headers=headers, timeout=30, verify=False)
        if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}")
        raw = r.content
        for buf in (aes_decrypt(raw), raw[64:] if len(raw) > 64 else b"", raw):
            if not buf: continue
            try: parsed = parse_proto(buf)
            except Exception: continue
            jwt = parsed.get(8)
            if isinstance(jwt, bytes):
                try: jwt = jwt.decode("utf-8", "ignore")
                except Exception: jwt = ""
            if isinstance(jwt, str) and jwt.startswith("eyJ") and jwt.count(".") == 2:
                sixteen = []
                for fnum in sorted(parsed.keys()):
                    v = parsed[fnum]
                    vals = v if isinstance(v, list) else [v]
                    for val in vals:
                        if isinstance(val, (bytes, bytearray)) and len(val) == 16:
                            sixteen.append(bytes(val))
                session_key = sixteen[-2] if len(sixteen) >= 2 else Config.AES_KEY
                session_iv  = sixteen[-1] if len(sixteen) >= 2 else Config.AES_IV
                def _s(field):
                    v = parsed.get(field)
                    if isinstance(v, bytes):
                        try: return v.decode("utf-8", "ignore")
                        except Exception: return ""
                    return str(v or "")
                server_url = _s(10).strip()
                if server_url and "://" not in server_url: server_url = f"https://{server_url}"
                srv_region = (_s(6).strip() or _s(2).strip()).upper()
                return jwt, session_key, session_iv, server_url, srv_region
        raise RuntimeError("no JWT")

    def send_choose_region(self, jwt: str, region: str = "BD") -> int:
        region = str(region or Config.DEFAULT_REGION).upper()
        host = "loginbp.ppmainecoonghj.com"
        url = f"https://{host}/ChooseRegion"
        body = aes_encrypt(ProtoBuilder.build({1: region}))
        headers = {
            "Host": host, "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 10; K)",
            "Accept": "*/*", "Accept-Encoding": "gzip", "Expect": "100-continue",
            "Authorization": f"Bearer {jwt}", "X-GA": "v1 1", "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded", "X-Unity-Version": "2022.3.47f1",
            "Content-Length": str(len(body)), "Connection": "Keep-Alive",
        }
        r = self.session.post(url, headers=headers, data=body, timeout=30, verify=False)
        return r.status_code

    def send_getlogindata(self, jwt: str, open_id: str, region: str = "BD", platform: str = "4",
                          url_override: str = "", access_token: str = "",
                          session_key: bytes = None, session_iv: bytes = None):
        base_url = str(url_override or "").strip().rstrip("/") or Config.ACTIVATION_REGIONS.get(region, "https://clientbp.ggpolarbear.com")
        host = base_url.replace("https://", "").replace("http://", "").split("/")[0]
        region = str(region or Config.DEFAULT_REGION).upper()
        key = f"{open_id}|{platform}|{region}"
        encrypted = _FF_PAYLOAD_CACHE.get(key)
        if not encrypted: encrypted = build_ff_login_payload(open_id, access_token or jwt, platform, region)
        url = f"{base_url}/GetLoginData"
        headers = {
            "Host": host, "User-Agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*", "Accept-Encoding": "deflate, gzip", "X-GA-SV": str(int(time.time())),
            "Authorization": f"Bearer {jwt}", "X-GA": "v1 1", "ReleaseVersion": "OB56",
            "Content-Type": "application/x-www-form-urlencoded", "X-Unity-Version": "2022.3.47f1",
            "Content-Length": str(len(encrypted)),
        }
        r = self.session.post(url, headers=headers, data=encrypted, timeout=30, verify=False)
        if r.status_code != 200: raise RuntimeError(f"HTTP {r.status_code}")
        raw = r.content
        sk = session_key if session_key is not None else Config.AES_KEY
        si = session_iv  if session_iv  is not None else Config.AES_IV
        for buf in (aes_decrypt(raw, sk, si), raw[64:] if len(raw) > 64 else b"", raw):
            if not buf: continue
            try: p = parse_proto(buf)
            except Exception: continue
            online = p.get(14)
            if isinstance(online, bytes):
                try: online = online.decode("utf-8", "ignore")
                except Exception: online = ""
            if online and ":" in str(online):
                chat = p.get(32)
                if isinstance(chat, bytes):
                    try: chat = chat.decode("utf-8", "ignore")
                    except Exception: chat = ""
                return str(online), str(chat) if chat else None
        raise RuntimeError("no gateway")

# ═══════════════════════════════════════════════════════════════════════════
#  MAIN LOGIC
# ═══════════════════════════════════════════════════════════════════════════
def generate_account(region: str) -> Optional[Dict[str, any]]:
    try:
        client = GarenaClient()
        password = _ags_generate_password()
        uid = client.register_guest(password)
        access_token, open_id = client.get_token(uid, password)
        nickname = build_custom_name(Config.NAME_PREFIX)
        account_id = client.send_major_register(nickname, access_token, open_id, region)
        client.send_newbie(account_id, 3)

        return {
            "uid": uid,
            "password": password,
            "nickname": nickname,
            "ingame_uid": str(account_id),
        }
    except Exception:
        return None

def save_accounts(accounts):
    save_data = [{"name": acc["nickname"], "uid": acc["uid"], "password": acc["password"], "ingame_uid": acc["ingame_uid"]} for acc in accounts]
    with open(Config.ACCOUNTS_FILE, "w", encoding="utf-8") as f:
        json.dump(save_data, f, indent=2, ensure_ascii=False)
    return save_data

def load_accounts() -> list:
    if not os.path.exists(Config.ACCOUNTS_FILE):
        return []
    try:
        with open(Config.ACCOUNTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []

def activate_existing_account(uid, password, ingame_uid, region) -> bool:
    try:
        client = GarenaClient()
        access_token, open_id = client.get_token(uid, password)
        login = client.send_major_login(access_token, open_id, region)
        if not login: return False
        jwt, session_key, session_iv, server_url, srv_region = login

        if str(region).upper() == "TW":
            try: client.send_choose_region(jwt, region)
            except Exception: pass
            login2 = client.send_major_login(access_token, open_id, region)
            if not login2: return False
            jwt, session_key, session_iv, server_url, srv_region = login2
            server_url = Config.ACTIVATION_REGIONS.get("TW", "https://clientbp.ppmainecoonghj.com")
            srv_region = "TW"

        client.send_getlogindata(jwt, open_id, region, "4", server_url, access_token, session_key, session_iv)
        client.send_newbie(int(ingame_uid), 3)
        return True
    except Exception:
        return False

# ═══════════════════════════════════════════════════════════════════════════
#  MENUS
# ═══════════════════════════════════════════════════════════════════════════
def generate_accounts_menu():
    regions = list(Config.REGION_LANG.keys())
    print(f"\n{C.BLUE}╔══════════════════════════════════════════════════╗{C.END}")
    print(f"{C.BLUE}║{C.CYAN}              @XIRUSMODZ FAST GENERATE           {C.BLUE}║{C.END}")
    print(f"{C.BLUE}╠══════════════════════════════════════════════════╣{C.END}")
    print(f"{C.BLUE}║{C.WHITE}  Available: {C.CYAN}{', '.join(regions)}{C.BLUE}║{C.END}")
    print(f"{C.BLUE}║{C.WHITE}  Default:   {C.CYAN}{Config.DEFAULT_REGION}{C.BLUE}                          ║{C.END}")
    print(f"{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}")
    
    choice = input(f"{C.BLUE}  ➤ {C.WHITE}Enter Region: {C.CYAN}").strip().upper()
    region = Config.DEFAULT_REGION if not choice or choice not in regions else choice
    
    print(f"\n{C.BLUE}╔══════════════════════════════════════════════════╗{C.END}")
    print(f"{C.BLUE}║{C.CYAN}           ENTER GENERATION COUNT                 {C.BLUE}║{C.END}")
    print(f"{C.BLUE}╠══════════════════════════════════════════════════╣{C.END}")
    print(f"{C.BLUE}║{C.WHITE}  Default:   {C.CYAN}{Config.GEN_COUNT}{C.BLUE}                             ║{C.END}")
    print(f"{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}")
    
    count_str = input(f"{C.BLUE}  ➤ {C.WHITE}Enter Acc Count: {C.CYAN}").strip()
    try:
        count = int(count_str) if count_str else Config.GEN_COUNT
    except:
        count = Config.GEN_COUNT
    
    print(f"\n{C.DIM}─────────────────────────────────────────────────{C.END}")
    print(f"{C.GREEN}[✓] {C.WHITE}Region Selected: {C.CYAN}{region}{C.END}")
    print(f"{C.GREEN}[✓] {C.WHITE}Generating {C.CYAN}{count}{C.WHITE} Accounts...{C.END}")
    print(f"{C.DIM}─────────────────────────────────────────────────{C.END}\n")
    
    accounts = []
    failed = 0
    
    for i in range(1, count + 1):
        loading_animation(f"Generating Account {i}/{count}...")
        acc = generate_account(region)
        if acc:
            accounts.append(acc)
            print(f"""
{C.BLUE}╔══════════════════════════════════════════════════╗
{C.BLUE}║ {C.CYAN}ACCOUNT {i} SUCCESSFULLY CREATED!{C.BLUE}
{C.BLUE}╠══════════════════════════════════════════════════╣
{C.BLUE}║ {C.WHITE}NAME        : {C.CYAN}{acc['nickname']:<29}
{C.BLUE}║ {C.WHITE}UID         : {C.CYAN}{acc['uid']:<29}
{C.BLUE}║ {C.WHITE}PASSWORD    : {C.CYAN}{acc['password']:<29}
{C.BLUE}║ {C.WHITE}INGAME UID  : {C.CYAN}{acc['ingame_uid']:<29}
{C.BLUE}║ {C.WHITE}STATUS      : {C.DIM}NOT ACTIVATED
{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}
""")
        else:
            failed += 1
            print(f"{C.BLUE}╔══════════════════════════════════════════════════╗{C.END}")
            print(f"{C.BLUE}║ {C.DIM}✗ ACCOUNT {i} FAILED!{C.BLUE}                        ║{C.END}")
            print(f"{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}\n")
    
    if accounts:
        save_accounts(accounts)
    
    print(f"{C.DIM}─────────────────────────────────────────────────{C.END}")
    type_writer(f"✓ COMPLETED: {len(accounts)}", C.GREEN, 0.05)
    type_writer(f"✗ FAILED: {failed}", C.DIM, 0.05)
    type_writer("✓ SAVED TO accounts.json", C.CYAN, 0.05)

def load_and_activate_menu():
    accounts = load_accounts()
    if not accounts:
        print(f"{C.BLUE}[!] No accounts found in {Config.ACCOUNTS_FILE}{C.END}")
        return
    
    print(f"\n{C.BLUE}╔══════════════════════════════════════════════════╗{C.END}")
    print(f"{C.BLUE}║{C.CYAN}         @XIRUSMODZ LOAD & ACTIVATE                 {C.BLUE}║{C.END}")
    print(f"{C.BLUE}╠══════════════════════════════════════════════════╣{C.END}")
    print(f"{C.BLUE}║{C.WHITE}  Total Accounts: {C.CYAN}{len(accounts)}{C.BLUE}                        ║{C.END}")
    print(f"{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}")
    
    region = input(f"{C.BLUE}  ➤ {C.WHITE}Enter Region for Activation: {C.CYAN}").strip().upper()
    if region not in Config.REGION_LANG:
        region = Config.DEFAULT_REGION
    
    print(f"\n{C.DIM}─────────────────────────────────────────────────{C.END}")
    print(f"{C.GREEN}[✓] {C.WHITE}Activating {C.CYAN}{len(accounts)}{C.WHITE} Accounts...{C.END}")
    print(f"{C.DIM}─────────────────────────────────────────────────{C.END}\n")
    
    success = 0
    failed = 0
    
    for i, acc in enumerate(accounts, 1):
        loading_animation(f"Activating Account {i}/{len(accounts)}...")
        ingame_uid = acc.get("ingame_uid")
        if not ingame_uid:
            failed += 1
            continue
            
        ok = activate_existing_account(acc["uid"], acc["password"], ingame_uid, region)
        if ok:
            success += 1
            print(f"""
{C.BLUE}╔══════════════════════════════════════════════════╗
{C.BLUE}║ {C.CYAN}ACCOUNT {i} ACTIVATED!{C.BLUE}
{C.BLUE}╠══════════════════════════════════════════════════╣
{C.BLUE}║ {C.WHITE}NAME        : {C.CYAN}{acc['name']}
{C.BLUE}║ {C.WHITE}UID         : {C.CYAN}{acc['uid']}
{C.BLUE}║ {C.WHITE}INGAME UID  : {C.CYAN}{ingame_uid}
{C.BLUE}║ {C.WHITE}STATUS      : {C.GREEN}ACTIVATED: YES
{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}
""")
        else:
            failed += 1
            print(f"""
{C.BLUE}╔══════════════════════════════════════════════════╗
{C.BLUE}║ {C.DIM}ACCOUNT {i} ACTIVATION FAILED!{C.BLUE}
{C.BLUE}╠══════════════════════════════════════════════════╣
{C.BLUE}║ {C.WHITE}NAME        : {C.CYAN}{acc.get('name', 'Unknown')}
{C.BLUE}║ {C.WHITE}UID         : {C.CYAN}{acc['uid']}
{C.BLUE}║ {C.WHITE}STATUS      : {C.DIM}ACTIVATED: NO
{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}
""")
    
    print(f"{C.DIM}─────────────────────────────────────────────────{C.END}")
    type_writer(f"✓ ACTIVATED: {success}", C.GREEN, 0.05)
    type_writer(f"✗ FAILED: {failed}", C.DIM, 0.05)

def view_saved_accounts_menu():
    accounts = load_accounts()
    if not accounts:
        print(f"{C.BLUE}[!] No accounts found in {Config.ACCOUNTS_FILE}{C.END}")
        return
    
    print(f"\n{C.BLUE}╔══════════════════════════════════════════════════╗{C.END}")
    print(f"{C.BLUE}║{C.CYAN}       @XIRUSMODZ SAVED ACCOUNTS ({len(accounts)})           {C.BLUE}║{C.END}")
    print(f"{C.BLUE}╠══════════════════════════════════════════════════╣{C.END}")
    for i, acc in enumerate(accounts, 1):
        name = acc.get("name", "Unknown")
        print(f"{C.BLUE}║{C.WHITE} {i:03d}. {C.CYAN}{name:<35}{C.BLUE}║{C.END}")
    print(f"{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}\n")

def main():
    print_banner()
    
    while True:
        print(f"\n{C.BLUE}╔══════════════════════════════════════════════════╗{C.END}")
        print(f"{C.BLUE}║{C.CYAN}            @XIRUSMODZ FAST GENERATE              {C.BLUE}║{C.END}")
        print(f"{C.BLUE}╠══════════════════════════════════════════════════╣{C.END}")
        print(f"{C.BLUE}║{C.WHITE}  [1] {C.CYAN}GENERATE ACCOUNT                        {C.BLUE}║{C.END}")
        print(f"{C.BLUE}║{C.WHITE}  [2] {C.CYAN}LOAD & ACTIVATE                         {C.BLUE}║{C.END}")
        print(f"{C.BLUE}║{C.WHITE}  [3] {C.CYAN}VIEW SAVED ACCOUNTS                     {C.BLUE}║{C.END}")
        print(f"{C.BLUE}║{C.WHITE}  [0] {C.DIM}EXIT                                    {C.BLUE}║{C.END}")
        print(f"{C.BLUE}╚══════════════════════════════════════════════════╝{C.END}")
        
        choice = input(f"{C.BLUE}  ➤ {C.WHITE}Select Option (0-3): {C.CYAN}").strip()
        
        if choice == "1":
            generate_accounts_menu()
        elif choice == "2":
            load_and_activate_menu()
        elif choice == "3":
            view_saved_accounts_menu()
        elif choice == "0":
            print(f"\n{C.BLUE}  [!] Exiting...{C.END}")
            break
        else:
            print(f"{C.BLUE}  [!] Invalid Option!{C.END}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n{C.BLUE}[!] Cancelled{C.END}")