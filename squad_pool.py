# -*- coding: utf-8 -*-
"""
Multi-core squad worker pool.
Runs each guild squad in its own OS worker process (separate Python GIL + asyncio event loop)
so squads scale across all available CPU cores.
"""

import asyncio
try:
    import fcntl
except ImportError:
    fcntl = None
import json
import multiprocessing
import os
import time
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set


def _detect_worker_count() -> int:
    """Detect effective CPU & RAM limits safely for both bare-metal VPS and containers."""
    env_n = os.environ.get("SQUAD_WORKERS", "").strip()
    if env_n.isdigit() and int(env_n) > 0:
        return max(1, min(32, int(env_n)))

    try:
        cpus = float(len(os.sched_getaffinity(0)))
    except Exception:
        cpus = float(os.cpu_count() or 2)

    try:
        if os.path.exists("/sys/fs/cgroup/cpu.max"):
            with open("/sys/fs/cgroup/cpu.max", "r", encoding="utf-8") as f:
                parts = f.read().strip().split()
            if len(parts) == 2 and parts[0] != "max" and int(parts[1]) > 0:
                cpus = min(cpus, max(1.0, int(parts[0]) / int(parts[1])))
        elif os.path.exists("/sys/fs/cgroup/cpu/cpu.cfs_quota_us") and os.path.exists("/sys/fs/cgroup/cpu/cpu.cfs_period_us"):
            with open("/sys/fs/cgroup/cpu/cpu.cfs_quota_us", "r", encoding="utf-8") as fq:
                q = int(fq.read().strip())
            with open("/sys/fs/cgroup/cpu/cpu.cfs_period_us", "r", encoding="utf-8") as fp:
                p = int(fp.read().strip())
            if q > 0 and p > 0:
                cpus = min(cpus, max(1.0, q / p))
    except Exception:
        pass

    mem_mb: Optional[float] = None
    try:
        for path in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    raw = f.read().strip()
                if raw.isdigit():
                    val_mb = int(raw) / (1024 * 1024)
                    if 64 <= val_mb < 512 * 1024:
                        mem_mb = val_mb
                        break
        if mem_mb is None and os.path.exists("/proc/meminfo"):
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        mem_mb = int(line.split()[1]) / 1024.0
                        break
    except Exception:
        pass

    n = max(1, int(round(cpus)))
    if mem_mb is not None:
        n = min(n, max(1, int(mem_mb // 220)))
    return max(1, min(32, n))


class WorkerBotState:
    """Lightweight BotState proxy inside a worker process.
    Forwards status, matches, exp, and logs back to the main process over IPC."""

    def __init__(self, worker_id: int, event_q):
        self.worker_id = worker_id
        self.event_q = event_q
        self.accounts: Dict[str, dict] = {}
        self.account_credentials: Dict[str, dict] = {}
        self.account_workers: Dict[str, asyncio.Task] = {}
        self.auth_to_game_id: Dict[str, str] = {}
        self.game_to_auth_id: Dict[str, str] = {}
        self.writers: Dict[str, list] = {}
        self.logs: List[dict] = []
        self.paused: Set[str] = set()
        self.on_match_complete_cb = None
        self.refresh_callbacks: Dict[str, Any] = {}
        self._dirty_uids: Set[str] = set()
        self._stopped_uids: Set[str] = set()
        self._urgent_sync_cb: Optional[Callable[[], None]] = None

    def _emit(self, kind: str, payload: Any):
        try:
            self.event_q.put_nowait((kind, payload))
        except Exception:
            pass

    def _resolve_uid(self, uid: Any) -> str:
        s = str(uid)
        if s in self.accounts:
            return s
        mapped = self.auth_to_game_id.get(s)
        if mapped and mapped in self.accounts:
            return mapped
        mapped2 = self.game_to_auth_id.get(s)
        if mapped2 and mapped2 in self.accounts:
            return mapped2
        return s

    def log(self, msg: str, level: str = "info"):
        t = datetime.now().strftime("%H:%M:%S")
        entry = {"t": time.time(), "time": t, "message": str(msg), "level": str(level or "info")}
        self._emit("log", entry)

    def register_account(self, uid, nickname, region, level=1, exp=0, likes=0, token=None,
                         auth_uid=None, group_id=None, clan_id=None):
        uid = str(uid)
        auth_s = str(auth_uid) if auth_uid else None
        if auth_s:
            self.auth_to_game_id[auth_s] = uid
            self.game_to_auth_id[uid] = auth_s
        existing = self.accounts.get(uid, {})
        if not existing and auth_s and auth_s in self.accounts:
            existing = self.accounts.pop(auth_s)
            if auth_s in self.paused:
                self.paused.add(uid)
        prev_status = existing.get("status")
        cur_status = prev_status if prev_status in ("PAUSED", "IN_MATCH", "SEARCHING", "IN_TEAM") else "ONLINE"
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
        self._dirty_uids.add(uid)

    def update_status(self, uid, status, matches=None):
        s = str(uid)
        key = self._resolve_uid(s)
        if (key in self._stopped_uids or s in self._stopped_uids) and status != "OFFLINE":
            return
        if key in self.accounts:
            acc = self.accounts[key]
            prev_status = acc.get("status")
            prev_matches = int(acc.get("active_matches", 0) or 0)
            acc["status"] = status
            if matches is not None:
                acc["active_matches"] = int(matches)
            acc["is_paused"] = (status == "PAUSED")
            acc["updated_at"] = time.time()
            self._dirty_uids.add(key)
            new_matches = int(acc.get("active_matches", 0) or 0)
            if self._urgent_sync_cb and (
                (prev_matches == 0 and new_matches > 0)
                or (prev_matches > 0 and new_matches == 0)
                or (prev_status != status and status in ("OFFLINE", "ERROR", "PAUSED", "IN_MATCH", "ONLINE", "DRAINING"))
            ):
                try:
                    self._urgent_sync_cb()
                except Exception:
                    pass

    def update_exp(self, uid, exp, level=None):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            a = self.accounts[key]
            old = a.get("current_exp", 0)
            diff = 0
            if exp > old:
                diff = exp - old
                a["gained_exp"] = a.get("gained_exp", 0) + diff
            a["current_exp"] = exp
            a["exp"] = exp
            if level:
                a["level"] = level
            a["updated_at"] = time.time()
            self._dirty_uids.add(key)
            if diff > 0:
                self._emit("exp_delta", diff)

    def increment_match(self, uid):
        key = self._resolve_uid(uid)
        if key in self.accounts:
            m = self.accounts[key].get("matches", 0) + 1
            self.accounts[key]["matches"] = m
            self.accounts[key]["matches_played"] = m
            self.accounts[key]["last_match_time"] = datetime.now().strftime("%H:%M:%S")
            self.accounts[key]["updated_at"] = time.time()
            self._dirty_uids.add(key)
        self._emit("match_done", 1)

    def increment_match_started(self):
        self._emit("match_started", 1)

    def report_no_match(self, group_id: str, streak: int, draining: bool = False):
        self._emit("no_match_update", {"group_id": str(group_id), "streak": int(streak), "draining": bool(draining)})

    def report_match_found(self, group_id: str):
        self._emit("match_found_group", {"group_id": str(group_id)})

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

    def get_account(self, uid):
        return self.accounts.get(self._resolve_uid(uid), {})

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

    def pop_dirty_snapshot(self) -> Optional[dict]:
        if not self._dirty_uids:
            return None
        uids = list(self._dirty_uids)
        self._dirty_uids.clear()
        rows = []
        for u in uids:
            rec = self.accounts.get(u)
            if rec:
                rows.append({k: v for k, v in rec.items() if k != "token"})
        if not rows:
            return None
        return {
            "accounts": rows,
            "auth_to_game_id": {a: self.auth_to_game_id[a] for a in (r.get("auth_uid") for r in rows) if a and a in self.auth_to_game_id},
            "game_to_auth_id": {r["uid"]: self.game_to_auth_id[r["uid"]] for r in rows if r["uid"] in self.game_to_auth_id},
        }


def _worker_process_main(worker_id: int, cmd_conn, event_q, init_cfg: dict):
    """Entry point for each OS worker process."""
    import br_engine

    # Cross-process flock + read-merge-write so worker processes never wipe each other's shared JSON files
    _deleted_token_keys: Set[str] = set()
    _orig_cache_set = br_engine.cache_set
    _orig_cache_invalidate = br_engine.cache_invalidate

    def _tracked_cache_set(uid, data):
        _deleted_token_keys.discard(str(uid))
        return _orig_cache_set(uid, data)

    def _tracked_cache_invalidate(uid):
        _deleted_token_keys.add(str(uid))
        return _orig_cache_invalidate(uid)

    br_engine.cache_set = _tracked_cache_set
    br_engine.cache_invalidate = _tracked_cache_invalidate

    def _safe_atomic_write(path: str, payload_str: str) -> None:
        with br_engine._FILE_WRITE_LOCK:
            lock_f = None
            try:
                if fcntl is not None:
                    lock_f = open(f"{path}.lock", "a+", encoding="utf-8")
                    fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX)
                final_payload = payload_str
                if path in (br_engine.TOKEN_CACHE_FILE, br_engine.DEVICES_FILE, br_engine.CLAN_STATE_FILE, br_engine.GLORY_FILE):
                    try:
                        new_obj = json.loads(payload_str)
                    except Exception:
                        new_obj = None
                    disk_obj = None
                    if new_obj is not None and os.path.exists(path):
                        try:
                            with open(path, "r", encoding="utf-8") as rf:
                                disk_obj = json.load(rf)
                        except Exception:
                            disk_obj = None
                    if isinstance(new_obj, dict) and isinstance(disk_obj, dict):
                        if path == br_engine.GLORY_FILE:
                            merged = dict(disk_obj)
                            merged.update(new_obj)
                            merged["glory"] = max(int(disk_obj.get("glory", 0) or 0), int(new_obj.get("glory", 0) or 0))
                            final_payload = json.dumps(merged, separators=(",", ":"))
                        else:
                            merged = dict(disk_obj)
                            if path == br_engine.TOKEN_CACHE_FILE and _deleted_token_keys:
                                for dk in list(_deleted_token_keys):
                                    merged.pop(dk, None)
                                _deleted_token_keys.clear()
                            merged.update(new_obj)
                            sep = (",", ":") if path == br_engine.TOKEN_CACHE_FILE else None
                            ind = 2 if path == br_engine.DEVICES_FILE else None
                            final_payload = json.dumps(merged, indent=ind, separators=sep)
                    elif isinstance(new_obj, list) and isinstance(disk_obj, list) and path == br_engine.CLAN_STATE_FILE:
                        merged_list = sorted({str(x) for x in disk_obj} | {str(x) for x in new_obj})
                        final_payload = json.dumps(merged_list)

                tmp = f"{path}.{os.getpid()}.tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(final_payload)
                os.replace(tmp, path)
            except Exception:
                pass
            finally:
                if lock_f is not None and fcntl is not None:
                    try:
                        fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)
                        lock_f.close()
                    except Exception:
                        pass

    br_engine._atomic_write_json_sync = _safe_atomic_write
    br_engine.MAX_CONCURRENT_MATCHES = int(init_cfg.get("max_concurrent_matches", 250))
    br_engine.MAX_TOTAL_MATCHES = int(init_cfg.get("max_total_matches", 2000))
    if "match_idle_timeout" in init_cfg:
        br_engine.MATCH_IDLE_TIMEOUT = float(init_cfg["match_idle_timeout"])
    if "match_search_timeout" in init_cfg:
        br_engine.MATCH_SEARCH_TIMEOUT = float(init_cfg["match_search_timeout"])
    if "token_cache_ttl" in init_cfg:
        br_engine.TOKEN_CACHE_TTL = int(init_cfg["token_cache_ttl"])
    if "no_match_limit" in init_cfg:
        br_engine.NO_MATCH_AUTO_COMPLETE_LIMIT = int(init_cfg["no_match_limit"])

    wstate = WorkerBotState(worker_id, event_q)
    br_engine.set_bot_state(wstate)
    num_workers_cfg = int(init_cfg.get("num_workers", 1) or 1)
    remote_udp_tasks: Dict[str, set] = {}

    if num_workers_cfg >= 2:
        def _dispatch_udp_remote(payload: dict) -> bool:
            try:
                p = dict(payload)
                p["src_wid"] = worker_id
                event_q.put_nowait(("udp_start", p))
                return True
            except Exception:
                return False

        def _cancel_udp_remote(uid_key: str) -> None:
            try:
                event_q.put_nowait(("udp_cancel_uid", {"keys": [str(uid_key)]}))
            except Exception:
                pass

        br_engine.set_udp_dispatch_fn(_dispatch_udp_remote, _cancel_udp_remote)

    group_accounts: Dict[str, List[dict]] = {}

    async def _worker_loop():
        loop = asyncio.get_running_loop()
        stop_event = asyncio.Event()

        def _flush_now():
            snap = wstate.pop_dirty_snapshot()
            if snap:
                wstate._emit("accounts_sync", snap)

        _urgent_pending = False

        def _schedule_urgent_sync():
            nonlocal _urgent_pending
            if _urgent_pending:
                return
            _urgent_pending = True

            def _do():
                nonlocal _urgent_pending
                _urgent_pending = False
                _flush_now()

            loop.call_later(0.12, _do)

        wstate._urgent_sync_cb = _schedule_urgent_sync

        def _spawn_bot(uid_s: str, pwd: str, reg: Optional[str], clan_id: Optional[str], gid: str):
            wstate._stopped_uids.discard(uid_s)
            existing = wstate.account_workers.pop(uid_s, None)
            if existing and not existing.done():
                existing.cancel()
            task = asyncio.create_task(br_engine.account_loop_guest(
                uid_s, pwd, region_override=reg, clan_override=clan_id, group_id=gid
            ))
            wstate.account_workers[uid_s] = task

            def _on_done(t: asyncio.Task):
                if wstate.account_workers.get(uid_s) is t:
                    wstate.account_workers.pop(uid_s, None)
                if not t.cancelled():
                    _flush_now()
                    grp_accs = group_accounts.get(gid) or []
                    grp_alive = any(
                        str(ga.get("uid") or "") in wstate.account_workers
                        for ga in grp_accs
                    )
                    wstate._emit("worker_done", {"uid": uid_s, "group_id": gid, "group_alive": grp_alive})

            task.add_done_callback(_on_done)

        def _handle_cmd(cmd: dict):
            op = cmd.get("op")
            if op == "start_squad":
                gid = str(cmd["group_id"])
                clan_id = str(cmd.get("clan_id") or "")
                reg = str(cmd.get("region") or "BD").upper()
                accs = cmd.get("accounts") or []
                group_accounts[gid] = accs
                br_engine._team_states.pop(gid, None)
                for ce in (cmd.get("cached_entries") or []):
                    uid_c = str(ce.get("uid") or "")
                    if uid_c and ce.get("access_token"):
                        br_engine.cache_set(uid_c, ce)
                for a in accs:
                    uid_s = str(a["uid"])
                    acc_id_s = str(a.get("account_id") or uid_s)
                    pwd = str(a.get("password") or "")
                    wstate._stopped_uids.discard(uid_s)
                    wstate._stopped_uids.discard(acc_id_s)
                    wstate.register_account(
                        uid=acc_id_s,
                        nickname=str(a.get("nickname") or "xɪʀᴜꜱ¹⁸ᴍᴏᴅᴢ⁸"),
                        region=reg,
                        level=int(a.get("level", 2) or 2),
                        exp=int(a.get("exp", 48) or 48),
                        likes=0,
                        token=a.get("token"),
                        auth_uid=uid_s,
                        group_id=gid,
                        clan_id=clan_id,
                    )
                    wstate.update_status(acc_id_s, "CONNECTING", 0)
                    if uid_s and pwd:
                        _spawn_bot(uid_s, pwd, reg, clan_id, gid)
                _flush_now()

            elif op == "stop_squad":
                gid = str(cmd["group_id"])
                accs = group_accounts.pop(gid, None) or cmd.get("accounts") or []
                br_engine._team_states.pop(gid, None)
                for a in accs:
                    u = str(a.get("uid") or "")
                    aid = str(a.get("account_id") or "")
                    for k in {u, aid, wstate.auth_to_game_id.get(u), wstate.game_to_auth_id.get(aid)}:
                        if not k:
                            continue
                        wstate._stopped_uids.add(k)
                        try:
                            br_engine.cancel_matches_for_uid(k)
                        except Exception:
                            pass
                        t = wstate.account_workers.pop(k, None)
                        if t and not t.done():
                            t.cancel()
                    target_id = aid or u
                    if target_id:
                        wstate.update_status(target_id, "OFFLINE", 0)
                    if u and u != target_id:
                        wstate.update_status(u, "OFFLINE", 0)
                _flush_now()

            elif op == "restart_squad":
                gid = str(cmd["group_id"])
                clan_id = str(cmd.get("clan_id") or "")
                reg = str(cmd.get("region") or "BD").upper()
                accs = cmd.get("accounts") or group_accounts.get(gid) or []
                group_accounts[gid] = accs
                br_engine._team_states.pop(gid, None)
                for a in accs:
                    u = str(a.get("uid") or "")
                    aid = str(a.get("account_id") or "")
                    pwd = str(a.get("password") or "")
                    resolved = wstate._resolve_uid(u or aid)
                    for k in {u, aid, resolved, wstate.game_to_auth_id.get(resolved)}:
                        if not k:
                            continue
                        wstate._stopped_uids.discard(k)
                        try:
                            br_engine.cancel_matches_for_uid(k)
                        except Exception:
                            pass
                        t = wstate.account_workers.pop(k, None)
                        if t and not t.done():
                            t.cancel()
                    if u and pwd:
                        wstate.update_status(resolved, "CONNECTING", 0)
                        _spawn_bot(u, pwd, reg, clan_id, gid)
                _flush_now()

            elif op == "pause_uid":
                uid = str(cmd["uid"])
                state = cmd.get("state")
                extra_keys = [str(k) for k in (cmd.get("keys") or []) if k]
                wstate.toggle_pause(uid, state)
                if extra_keys:
                    if state:
                        wstate.paused.update(extra_keys)
                    else:
                        wstate.paused.difference_update(extra_keys)
                _flush_now()

            elif op == "pause_all":
                state = bool(cmd.get("state"))
                for u in list(wstate.accounts.keys()):
                    wstate.toggle_pause(u, state)
                _flush_now()

            elif op == "restart_uid":
                uid_s = str(cmd["uid"])
                pwd = str(cmd.get("password") or "")
                reg = cmd.get("region")
                clan_id = cmd.get("clan_id")
                gid = str(cmd.get("group_id") or "default")
                for k in set(cmd.get("cancel_keys") or [uid_s]):
                    if not k:
                        continue
                    wstate._stopped_uids.discard(k)
                    try:
                        br_engine.cancel_matches_for_uid(k)
                    except Exception:
                        pass
                    t = wstate.account_workers.pop(k, None)
                    if t and not t.done():
                        t.cancel()
                if pwd:
                    wstate.update_status(uid_s, "CONNECTING", 0)
                    _spawn_bot(uid_s, pwd, reg, clan_id, gid)
                _flush_now()

            elif op == "delete_uid":
                for k in (cmd.get("keys") or []):
                    if not k:
                        continue
                    try:
                        br_engine.cancel_matches_for_uid(k)
                    except Exception:
                        pass
                    t = wstate.account_workers.pop(k, None)
                    if t and not t.done():
                        t.cancel()
                    wstate.accounts.pop(k, None)
                    try:
                        br_engine.cache_invalidate(k)
                    except Exception:
                        pass

            elif op == "add_uid":
                uid_s = str(cmd["uid"])
                pwd = str(cmd["password"])
                _spawn_bot(uid_s, pwd, None, None, "default")

            elif op == "refresh_uid":
                uid_s = wstate._resolve_uid(cmd["uid"])
                asyncio.create_task(br_engine.refresh_account_profile(uid_s))

            elif op == "set_config":
                if "max_concurrent_matches" in cmd:
                    br_engine.MAX_CONCURRENT_MATCHES = max(0, int(cmd["max_concurrent_matches"]))
                if "max_total_matches" in cmd:
                    br_engine.MAX_TOTAL_MATCHES = max(0, int(cmd["max_total_matches"]))
                if "match_idle_timeout" in cmd:
                    br_engine.MATCH_IDLE_TIMEOUT = float(cmd["match_idle_timeout"])
                if "match_search_timeout" in cmd:
                    br_engine.MATCH_SEARCH_TIMEOUT = float(cmd["match_search_timeout"])
                if "token_cache_ttl" in cmd:
                    br_engine.TOKEN_CACHE_TTL = int(cmd["token_cache_ttl"])
                if "no_match_limit" in cmd:
                    br_engine.NO_MATCH_AUTO_COMPLETE_LIMIT = int(cmd["no_match_limit"])

            elif op == "run_udp_match":
                src_wid = int(cmd["src_wid"])
                bot_uid = str(cmd["bot_uid"])
                auth_uid = str(cmd.get("auth_uid") or "")
                m_idx = int(cmd["match_index"])

                async def _on_remote_done(completed: bool, _sw=src_wid, _bu=bot_uid, _mi=m_idx):
                    wstate._emit("udp_done", {
                        "src_wid": _sw,
                        "target_wid": worker_id,
                        "uid": _bu,
                        "match_index": _mi,
                        "completed": bool(completed),
                    })

                task = asyncio.create_task(br_engine.play_game(
                    cmd["server_ip_port"],
                    cmd["thunder"],
                    cmd["sharma"],
                    cmd["udp_key"],
                    cmd["match_code"],
                    cmd["account_id"],
                    cmd["player_region"],
                    cmd["client_version"],
                    b"",
                    b"",
                    match_index=m_idx,
                    on_match_complete=_on_remote_done,
                    bot_uid=bot_uid,
                    remote_mode=True,
                ))
                reg_keys = [k for k in (bot_uid, auth_uid) if k]
                for rk in reg_keys:
                    remote_udp_tasks.setdefault(rk, set()).add(task)

                def _cleanup_rt(_t, _rks=reg_keys):
                    for rk in _rks:
                        s = remote_udp_tasks.get(rk)
                        if s is not None:
                            s.discard(_t)

                task.add_done_callback(_cleanup_rt)

            elif op == "udp_done":
                asyncio.create_task(br_engine.handle_remote_udp_done(
                    str(cmd["uid"]), int(cmd["match_index"]), bool(cmd.get("completed"))
                ))

            elif op == "cancel_udp_uid":
                for rk in (cmd.get("keys") or []):
                    if not rk:
                        continue
                    for t in list(remote_udp_tasks.pop(str(rk), set())):
                        if t and not t.done():
                            t.cancel()

            elif op == "shutdown":
                for t in list(wstate.account_workers.values()):
                    if t and not t.done():
                        t.cancel()
                for s in list(remote_udp_tasks.values()):
                    for t in list(s):
                        if t and not t.done():
                            t.cancel()
                remote_udp_tasks.clear()
                wstate.account_workers.clear()
                stop_event.set()

        def _on_pipe_readable():
            try:
                while cmd_conn.poll():
                    cmd = cmd_conn.recv()
                    if isinstance(cmd, dict):
                        _handle_cmd(cmd)
            except EOFError:
                stop_event.set()
            except Exception as e:
                wstate.log(f"[POOL-W{worker_id}] cmd error: {e}", "error")

        use_add_reader = False
        try:
            loop.add_reader(cmd_conn.fileno(), _on_pipe_readable)
            use_add_reader = True
        except Exception:
            use_add_reader = False

        event_q.put(("ready", worker_id))

        async def _pipe_poll_fallback():
            while not stop_event.is_set():
                _on_pipe_readable()
                await asyncio.sleep(0.05)

        async def _sync_loop():
            while not stop_event.is_set():
                await asyncio.sleep(0.4)
                _flush_now()

        tasks = [asyncio.create_task(_sync_loop())]
        if not use_add_reader:
            tasks.append(asyncio.create_task(_pipe_poll_fallback()))

        await stop_event.wait()
        if use_add_reader:
            try:
                loop.remove_reader(cmd_conn.fileno())
            except Exception:
                pass
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    try:
        asyncio.run(_worker_loop())
    except KeyboardInterrupt:
        pass


class SquadWorkerPool:
    """Manages N OS worker processes (1 per CPU core) and routes squads across them."""

    def __init__(self, num_workers: Optional[int] = None):
        if num_workers is not None:
            n = max(1, min(16, int(num_workers)))
        else:
            n = _detect_worker_count()
        self.num_workers: int = n
        self._ctx = multiprocessing.get_context("spawn")
        self._procs: Dict[int, Any] = {}
        self._cmd_conns: Dict[int, Any] = {}
        self._event_q = None
        self._reader_task: Optional[asyncio.Task] = None
        self._watchdog_task: Optional[asyncio.Task] = None
        self._group_to_worker: Dict[str, int] = {}
        self._uid_to_worker: Dict[str, int] = {}
        self._worker_groups: Dict[int, Set[str]] = {i: set() for i in range(self.num_workers)}
        self._squad_specs: Dict[str, dict] = {}
        self._init_cfg: dict = {}
        self._started = False
        self._bot_state = None
        self._on_worker_exit_cb: Optional[Callable[[], Any]] = None
        self._udp_rr: int = 0
        self._remote_udp_inflight: Dict[int, Dict[tuple, tuple]] = {}

    def _spawn_worker_process(self, wid: int):
        recv_conn, send_conn = self._ctx.Pipe(duplex=False)
        p = self._ctx.Process(
            target=_worker_process_main,
            args=(wid, recv_conn, self._event_q, self._init_cfg),
            daemon=True,
            name=f"xirusmodz-w{wid}",
        )
        p.start()
        recv_conn.close()
        self._procs[wid] = p
        self._cmd_conns[wid] = send_conn

    def start(self, loop: asyncio.AbstractEventLoop, bot_state, init_cfg: dict,
              on_worker_exit_cb: Optional[Callable[[], Any]] = None) -> int:
        if self._started:
            return len(self._procs)
        self._bot_state = bot_state
        self._init_cfg = dict(init_cfg or {})
        self._init_cfg["num_workers"] = self.num_workers
        self._on_worker_exit_cb = on_worker_exit_cb
        try:
            self._event_q = self._ctx.Queue()
        except (OSError, PermissionError) as e:
            self._event_q = None
            self._started = False
            if self._bot_state:
                self._bot_state.log(f"[POOL] Multiprocessing unavailable ({e}) — running in single-process async mode", "warning")
            return 0

        ready_set: Set[int] = set()
        try:
            for wid in range(self.num_workers):
                self._spawn_worker_process(wid)
        except (OSError, PermissionError) as e:
            self.shutdown()
            if self._bot_state:
                self._bot_state.log(f"[POOL] Worker spawn failed ({e}) — falling back to single-process async mode", "warning")
            return 0

        deadline = time.time() + min(20.0, 5.0 + self.num_workers * 1.5)
        while len(ready_set) < self.num_workers and time.time() < deadline:
            try:
                kind, payload = self._event_q.get(timeout=0.5)
                if kind == "ready":
                    ready_set.add(int(payload))
                else:
                    self._apply_event(kind, payload)
            except Exception:
                pass

        self._started = True
        self._reader_task = loop.create_task(self._event_reader_loop(loop))
        self._watchdog_task = loop.create_task(self._watchdog_loop())
        return len(ready_set)

    async def _watchdog_loop(self):
        """Auto-respawn any worker process that dies unexpectedly and restore its squads."""
        while self._started:
            await asyncio.sleep(4.0)
            for wid in range(self.num_workers):
                p = self._procs.get(wid)
                if p is not None and not p.is_alive() and self._started:
                    if self._bot_state:
                        self._bot_state.log(f"[POOL] Worker #{wid} exited (code={p.exitcode}) — respawning", "warning")
                    orphaned = self._remote_udp_inflight.pop(wid, {})
                    for (src_wid, stat_uid, m_idx) in orphaned.values():
                        self._send(src_wid, {
                            "op": "udp_done",
                            "uid": stat_uid,
                            "match_index": m_idx,
                            "completed": False,
                        })
                    try:
                        conn = self._cmd_conns.pop(wid, None)
                        if conn:
                            conn.close()
                    except Exception:
                        pass
                    self._spawn_worker_process(wid)
                    for gid in list(self._worker_groups.get(wid, set())):
                        spec = self._squad_specs.get(gid)
                        if spec:
                            self._send(wid, {"op": "start_squad", "group_id": gid, **spec})

    def _apply_event(self, kind: str, payload: Any):
        bs = self._bot_state
        if not bs:
            return
        if kind == "log" and isinstance(payload, dict):
            bs.log(payload.get("message", ""), payload.get("level", "info"))
        elif kind == "match_done":
            bs._roll_daily_counters()
            bs.total_matches += int(payload or 1)
            bs.matches_completed_today += int(payload or 1)
        elif kind == "match_started":
            bs._roll_daily_counters()
            bs.matches_started += int(payload or 1)
            bs.matches_started_today += int(payload or 1)
        elif kind == "exp_delta":
            bs.total_exp_gained += int(payload or 0)
        elif kind == "no_match_update" and isinstance(payload, dict):
            if hasattr(bs, "report_no_match"):
                bs.report_no_match(
                    str(payload.get("group_id") or ""),
                    int(payload.get("streak") or 0),
                    bool(payload.get("draining", False)),
                )
        elif kind == "match_found_group" and isinstance(payload, dict):
            if hasattr(bs, "report_match_found"):
                bs.report_match_found(str(payload.get("group_id") or ""))
        elif kind == "udp_start" and isinstance(payload, dict):
            alive = self._alive_worker_ids()
            src_wid = int(payload.get("src_wid", 0))
            if len(alive) >= 3:
                pool = [w for w in alive if w != src_wid] or alive
            else:
                pool = alive
            target_wid = pool[self._udp_rr % len(pool)]
            self._udp_rr += 1
            key = (src_wid, str(payload.get("bot_uid") or ""), int(payload.get("match_index") or 0))
            self._remote_udp_inflight.setdefault(target_wid, {})[key] = key
            self._send(target_wid, {"op": "run_udp_match", **payload})
        elif kind == "udp_done" and isinstance(payload, dict):
            src_wid = int(payload.get("src_wid", 0))
            target_wid = int(payload.get("target_wid", 0))
            stat_uid = str(payload.get("uid") or "")
            m_idx = int(payload.get("match_index") or 0)
            key = (src_wid, stat_uid, m_idx)
            self._remote_udp_inflight.get(target_wid, {}).pop(key, None)
            self._send(src_wid, {
                "op": "udp_done",
                "uid": stat_uid,
                "match_index": m_idx,
                "completed": bool(payload.get("completed")),
            })
        elif kind == "udp_cancel_uid" and isinstance(payload, dict):
            self._broadcast({"op": "cancel_udp_uid", "keys": payload.get("keys") or []})
        elif kind == "accounts_sync" and isinstance(payload, dict):
            for a_uid, g_uid in (payload.get("auth_to_game_id") or {}).items():
                bs.auth_to_game_id[str(a_uid)] = str(g_uid)
            for g_uid, a_uid in (payload.get("game_to_auth_id") or {}).items():
                bs.game_to_auth_id[str(g_uid)] = str(a_uid)
            for rec in (payload.get("accounts") or []):
                uid = str(rec.get("uid") or "")
                if not uid:
                    continue
                auth_u = str(rec.get("auth_uid") or "")
                if auth_u and auth_u != uid:
                    stale = bs.accounts.get(auth_u)
                    if stale and str(stale.get("uid") or "") == auth_u:
                        bs.accounts.pop(auth_u, None)
                old = bs.accounts.get(uid, {})
                merged = dict(old)
                merged.update(rec)
                bs.accounts[uid] = merged
                gid = str(merged.get("group_id") or "")
                wid = self._group_to_worker.get(gid)
                if wid is not None:
                    self._uid_to_worker[uid] = wid
                    if auth_u:
                        self._uid_to_worker[auth_u] = wid
        elif kind == "worker_done" and isinstance(payload, dict):
            uid = str(payload.get("uid") or "")
            gid = str(payload.get("group_id") or "")
            if uid:
                bs.account_workers.pop(uid, None)
            if gid:
                group_alive = payload.get("group_alive")
                if group_alive is None:
                    group_alive = any(
                        str(a.get("group_id") or "") == gid
                        and str(a.get("status") or "").upper() not in ("OFFLINE", "STOPPED", "COMPLETED")
                        for a in bs.accounts.values()
                    )
                if not group_alive:
                    self._squad_specs.pop(gid, None)
                    wid = self._group_to_worker.get(gid)
                    if wid is not None:
                        self._worker_groups.get(wid, set()).discard(gid)
            if self._on_worker_exit_cb:
                try:
                    self._on_worker_exit_cb()
                except Exception:
                    pass

    async def _event_reader_loop(self, loop: asyncio.AbstractEventLoop):
        while self._started:
            try:
                kind, payload = await loop.run_in_executor(None, self._event_q.get)
                if kind == "__shutdown__":
                    break
                if kind == "ready":
                    continue
                self._apply_event(kind, payload)
                # Drain queued burst events, yielding periodically so web handlers stay responsive
                drained = 0
                while drained < 40:
                    try:
                        kind2, payload2 = self._event_q.get_nowait()
                        if kind2 == "__shutdown__":
                            return
                        if kind2 != "ready":
                            self._apply_event(kind2, payload2)
                        drained += 1
                    except Exception:
                        break
                if drained >= 40:
                    await asyncio.sleep(0)
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(0.05)

    def _alive_worker_ids(self) -> List[int]:
        alive = [wid for wid, p in self._procs.items() if p and p.is_alive()]
        return alive or list(self._procs.keys())

    def pick_worker_for_group(self, group_id: str) -> int:
        gid = str(group_id)
        if gid in self._group_to_worker:
            wid = self._group_to_worker[gid]
            p = self._procs.get(wid)
            if p and p.is_alive():
                return wid
        alive = self._alive_worker_ids()
        wid = min(alive, key=lambda w: len(self._worker_groups.get(w, set())))
        self._group_to_worker[gid] = wid
        self._worker_groups.setdefault(wid, set()).add(gid)
        return wid

    def _send(self, wid: int, cmd: dict):
        conn = self._cmd_conns.get(wid)
        if conn:
            try:
                conn.send(cmd)
            except Exception:
                pass

    def _broadcast(self, cmd: dict):
        for wid in list(self._cmd_conns.keys()):
            self._send(wid, cmd)

    def start_squad(self, group_id: str, clan_id: str, region: str, accounts: List[dict],
                    cached_entries: Optional[List[dict]] = None) -> int:
        gid = str(group_id)
        wid = self.pick_worker_for_group(gid)
        self._worker_groups.setdefault(wid, set()).add(gid)
        spec = {
            "clan_id": str(clan_id),
            "region": str(region).upper(),
            "accounts": accounts,
            "cached_entries": cached_entries or [],
        }
        self._squad_specs[gid] = spec
        for a in accounts:
            u = str(a.get("uid") or "")
            aid = str(a.get("account_id") or "")
            if u:
                self._uid_to_worker[u] = wid
            if aid:
                self._uid_to_worker[aid] = wid
        self._send(wid, {"op": "start_squad", "group_id": gid, **spec})
        return wid

    def stop_squad(self, group_id: str, accounts: Optional[List[dict]] = None):
        gid = str(group_id)
        self._squad_specs.pop(gid, None)
        wid = self._group_to_worker.get(gid)
        if wid is not None:
            self._worker_groups.get(wid, set()).discard(gid)
            self._send(wid, {"op": "stop_squad", "group_id": gid, "accounts": accounts or []})
        else:
            self._broadcast({"op": "stop_squad", "group_id": gid, "accounts": accounts or []})
        cancel_keys = []
        for a in (accounts or []):
            u = str(a.get("uid") or "")
            aid = str(a.get("account_id") or "")
            if u:
                cancel_keys.append(u)
            if aid:
                cancel_keys.append(aid)
        if cancel_keys:
            self._broadcast({"op": "cancel_udp_uid", "keys": cancel_keys})

    def restart_squad(self, group_id: str, clan_id: str, region: str, accounts: List[dict]) -> int:
        gid = str(group_id)
        wid = self.pick_worker_for_group(gid)
        self._worker_groups.setdefault(wid, set()).add(gid)
        prev = self._squad_specs.get(gid) or {}
        self._squad_specs[gid] = {
            "clan_id": str(clan_id),
            "region": str(region).upper(),
            "accounts": accounts,
            "cached_entries": prev.get("cached_entries") or [],
        }
        for a in accounts:
            u = str(a.get("uid") or "")
            aid = str(a.get("account_id") or "")
            if u:
                self._uid_to_worker[u] = wid
            if aid:
                self._uid_to_worker[aid] = wid
        self._send(wid, {
            "op": "restart_squad",
            "group_id": gid,
            "clan_id": str(clan_id),
            "region": str(region).upper(),
            "accounts": accounts,
        })
        cancel_keys = []
        for a in accounts:
            u = str(a.get("uid") or "")
            aid = str(a.get("account_id") or "")
            if u:
                cancel_keys.append(u)
            if aid:
                cancel_keys.append(aid)
        if cancel_keys:
            self._broadcast({"op": "cancel_udp_uid", "keys": cancel_keys})
        return wid

    def _worker_for_uid(self, uid: str) -> Optional[int]:
        s = str(uid)
        wid = self._uid_to_worker.get(s)
        if wid is not None:
            return wid
        if self._bot_state:
            res = self._bot_state._resolve_uid(s)
            wid = self._uid_to_worker.get(res)
            if wid is not None:
                return wid
            acc = self._bot_state.get_account(res)
            gid = str(acc.get("group_id") or "")
            if gid and gid in self._group_to_worker:
                return self._group_to_worker[gid]
        return None

    def pause_uid(self, uid: str, state: Optional[bool] = None):
        keys = [str(uid)]
        if self._bot_state:
            res = self._bot_state._resolve_uid(str(uid))
            alt = self._bot_state.game_to_auth_id.get(res)
            keys = [k for k in {str(uid), res, alt} if k]
        self._broadcast({"op": "pause_uid", "uid": str(uid), "state": state, "keys": keys})

    def pause_all(self, state: bool):
        self._broadcast({"op": "pause_all", "state": bool(state)})

    def restart_uid(self, uid: str, password: str, region: Optional[str], clan_id: Optional[str],
                    group_id: str, cancel_keys: List[str]):
        gid = str(group_id or "default")
        wid = self._worker_for_uid(uid)
        if wid is None:
            wid = self.pick_worker_for_group(gid)
        for k in cancel_keys:
            if k:
                self._uid_to_worker[str(k)] = wid
        self._send(wid, {
            "op": "restart_uid",
            "uid": str(uid),
            "password": str(password),
            "region": region,
            "clan_id": clan_id,
            "group_id": gid,
            "cancel_keys": cancel_keys,
        })
        if cancel_keys:
            self._broadcast({"op": "cancel_udp_uid", "keys": cancel_keys})

    def delete_uid(self, keys: List[str]):
        wids = {self._worker_for_uid(k) for k in keys if k}
        wids.discard(None)
        if wids:
            for wid in wids:
                self._send(wid, {"op": "delete_uid", "keys": keys})
        else:
            self._broadcast({"op": "delete_uid", "keys": keys})
        if keys:
            self._broadcast({"op": "cancel_udp_uid", "keys": keys})

    def add_uid(self, uid: str, password: str):
        wid = self.pick_worker_for_group("default")
        self._uid_to_worker[str(uid)] = wid
        self._send(wid, {"op": "add_uid", "uid": str(uid), "password": str(password)})

    def refresh_uid(self, uid: str):
        wid = self._worker_for_uid(uid)
        if wid is not None:
            self._send(wid, {"op": "refresh_uid", "uid": str(uid)})

    def update_engine_config(self, cfg: dict):
        self._broadcast({"op": "set_config", **cfg})

    def is_group_active(self, group_id: str) -> bool:
        gid = str(group_id)
        wid = self._group_to_worker.get(gid)
        if wid is None:
            return False
        p = self._procs.get(wid)
        return bool(p and p.is_alive() and gid in self._worker_groups.get(wid, set()))

    def status_summary(self) -> List[dict]:
        out = []
        for wid in sorted(self._procs.keys()):
            p = self._procs[wid]
            out.append({
                "worker_id": wid,
                "pid": p.pid if p else None,
                "alive": bool(p and p.is_alive()),
                "squads": sorted(self._worker_groups.get(wid, set())),
            })
        return out

    def shutdown(self):
        self._started = False
        self._broadcast({"op": "shutdown"})
        if self._event_q is not None:
            try:
                self._event_q.put_nowait(("__shutdown__", None))
            except Exception:
                pass
        if self._watchdog_task and not self._watchdog_task.done():
            self._watchdog_task.cancel()
        if self._reader_task and not self._reader_task.done():
            self._reader_task.cancel()
        for p in self._procs.values():
            if p and p.is_alive():
                p.join(timeout=1.5)
                if p.is_alive():
                    p.terminate()
