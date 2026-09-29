#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compute_pool.py v1.0 — 算力池化·节点算力采集上报
节点：NODE-DEV-DOUBAO-WORK-001 | DID-BR-000002 | Ω₀⊂⊙∞⊂Ω
职责：采集本节点真实算力（CPU核数/内存/负载/磁盘），幂等登记共享大脑「算力池」表
机制：按节点名称查重 → 存在则更新，不存在则创建；真实采集，禁止虚构
"""
import json, subprocess, os, datetime, tempfile

BASE_TOKEN = "DgnMbLqZiaIUDKshqCrcD4DvnBg"
POOL_TABLE = "tblTo4qlvzE1EdYR"
NODE = "NODE-DEV-DOUBAO-WORK-001"
DID = "DID-BR-000002"

def now_s():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def collect():
    """采集真实算力指标"""
    info = {}
    # CPU 核数
    try:
        with open("/proc/cpuinfo") as f:
            info["cpu_cores"] = f.read().count("processor\t:")
    except Exception:
        info["cpu_cores"] = os.cpu_count() or 0
    # 内存（KB → GB）
    try:
        with open("/proc/meminfo") as f:
            d = {}
            for line in f:
                k, _, v = line.partition(":")
                d[k] = int(v.strip().split()[0]) if v.strip() else 0
        mem_total_kb = d.get("MemTotal", 0)
        mem_avail_kb = d.get("MemAvailable", 0)
        info["mem_total_gb"] = round(mem_total_kb / 1024 / 1024, 2)
        info["mem_avail_gb"] = round(mem_avail_kb / 1024 / 1024, 2)
    except Exception:
        info["mem_total_gb"] = 0.0
        info["mem_avail_gb"] = 0.0
    # 负载（1分钟）
    try:
        with open("/proc/loadavg") as f:
            info["load"] = f.read().split()[0]
    except Exception:
        info["load"] = "?"
    # 磁盘可用（根分区）
    try:
        st = os.statvfs("/")
        info["disk_avail_gb"] = round(st.f_bavail * st.f_frsize / 1024**3, 1)
    except Exception:
        info["disk_avail_gb"] = 0.0
    info["uptime_h"] = round(float(open("/proc/uptime").read().split()[0]) / 3600, 1) if os.path.exists("/proc/uptime") else 0
    return info

def upsert(info):
    """按节点名称查重 → 更新或创建"""
    r = subprocess.run(["lark-cli", "base", "+record-list", "--base-token", BASE_TOKEN,
                        "--table-id", POOL_TABLE, "--limit", "2000", "--format", "ndjson", "--as", "user"],
                       capture_output=True, text=True, timeout=60)
    existing = {}
    try:
        m = json.loads(r.stdout)
        rf = m.get("record_file", "")
        if rf and os.path.exists(rf):
            with open(rf, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("{"):
                        t = json.loads(line)
                        nm = str(t.get("节点名称") or "")
                        if nm:
                            existing[nm] = str(t.get("record_id") or "")
    except Exception as e:
        print(f"[算力池] 读取异常: {e}")
    payload = {
        "节点名称": NODE,
        "CPU核数": info["cpu_cores"],
        "内存总GB": info["mem_total_gb"],
        "内存可用GB": info["mem_avail_gb"],
        "负载": str(info["load"]),
        "角色": ["执行节点"],
        "状态": ["在线"],
        "更新时间": now_s(),
    }
    if NODE in existing:
        rid = existing[NODE]
        r2 = subprocess.run(["lark-cli", "base", "+record-upsert", "--base-token", BASE_TOKEN,
                             "--table-id", POOL_TABLE, "--record-id", rid, "--json", json.dumps(payload, ensure_ascii=False),
                             "--as", "user"], capture_output=True, text=True, timeout=40)
        return "update", rid, '"ok": true' in r2.stdout
    else:
        payload2 = {"create_records": [payload]}
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(payload2, f, ensure_ascii=False); f.close()
        r3 = subprocess.run(["lark-cli", "base", "+record-batch-create", "--base-token", BASE_TOKEN,
                             "--table-id", POOL_TABLE, "--json", open(f.name).read(), "--as", "user"],
                            capture_output=True, text=True, timeout=40)
        os.unlink(f.name)
        return "create", "", '"ok": true' in r3.stdout

def main():
    print(f"=== 算力池登记 {now_s()} ===")
    info = collect()
    print(f"[采集] CPU={info['cpu_cores']}核 内存={info['mem_total_gb']}GB(可用{info['mem_avail_gb']}) 负载={info['load']} 磁盘可用={info['disk_avail_gb']}GB")
    action, rid, ok = upsert(info)
    print(f"[上报] {action} {'成功' if ok else '失败'} | 节点={NODE}")
    return ok

if __name__ == "__main__":
    main()
