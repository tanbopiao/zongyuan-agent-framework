#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_data_lake.py v1.0 — ZONGYUAN-ROOT 数据湖构建器
节点：NODE-DEV-DOUBAO-WORK-001 | DID-BR-000002 | Ω₀⊂⊙∞⊂Ω
职责：汇聚全部数据源 → 三层数据湖（raw 原始 / refined 清洗 / curated 主题）
数据源：
  A. 飞书共享大脑 8 表（跨节点消息/节点状态/问题阻塞/资产台账/任务台账/决策日志/知识库索引/账号主表）
  B. 昆仑洞天项目 18 类报告 JSON
  C. 记忆网关/drama 网关 truths 真值库
输出：
  data_lake/raw/*      原始快照（时间戳版 + latest 软链）
  data_lake/refined/*  统一清洗层（行数/状态汇总）
  data_lake/INDEX.json 数据湖目录索引
"""
import json, subprocess, os, datetime, shutil, tempfile

KROOT = "/home/user/.doubao/agent_mode/workspace/.user_skills/kunlun-autonomous-system/ZONGYUAN-ROOT"
LAKE = os.path.join(KROOT, "data_lake")
BASE_TOKEN = "DgnMbLqZiaIUDKshqCrcD4DvnBg"
REPORT_DIR = "/home/user/Doubao/chats/38418284746129666"
DRAMA = "http://drama.huodouai.com:9120"
DRAMA_TOKEN = "ZR-CAPTURE-2026-OMEGA-d04bb54ba2a55a7d"

# 共享大脑 8 表（名称 → table_id）
FEISHU_TABLES = {
    "跨节点消息同步": "tbl4Dv798yO7u0IK",
    "节点状态总览": "tblOmIRJtTn2EsvM",
    "问题阻塞记录": "tbljp3z11UtiuWCF",
    "资产台账": "tbltgttCuWgAnN2e",
    "任务台账": "tblnVRjuf7P31cEP",
    "决策日志": "tblFQTgWkJQR6Xwp",
    "知识库索引": "tblmMEeXhlrOvXI2",
    "账号主表": "tblYnYxlpcGeX4mG",
}

def now_ts():
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

def pull_feishu():
    """拉取 8 表全量 → raw/feishu/（latest 覆盖）"""
    stats = {}
    ts = now_ts()
    for name, tid in FEISHU_TABLES.items():
        r = subprocess.run(["lark-cli", "base", "+record-list", "--base-token", BASE_TOKEN,
                            "--table-id", tid, "--limit", "2000", "--format", "ndjson", "--as", "user"],
                           capture_output=True, text=True, timeout=90)
        try:
            m = json.loads(r.stdout)
            rf = m.get("record_file", "")
        except Exception:
            stats[name] = {"error": r.stdout[:80]}
            continue
        rows = []
        if rf and os.path.exists(rf):
            with open(rf, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("{"):
                        rows.append(json.loads(line))
        latest = os.path.join(LAKE, "raw", "feishu", f"{name}.json")
        with open(latest, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        stats[name] = {"rows": len(rows), "snapshot": ts, "path": f"raw/feishu/{name}.json"}
        if os.path.exists(rf):
            os.unlink(rf)
    return stats

def pull_reports():
    """拷贝昆仑洞天 18 类报告 → raw/reports/"""
    stats = {}
    if not os.path.isdir(REPORT_DIR):
        return stats
    for fn in sorted(os.listdir(REPORT_DIR)):
        if not fn.endswith(".json"):
            continue
        src = os.path.join(REPORT_DIR, fn)
        dst = os.path.join(LAKE, "raw", "reports", fn)
        shutil.copy2(src, dst)
        try:
            d = json.load(open(src, encoding="utf-8"))
            n = len(d) if isinstance(d, (list, dict)) else 1
        except Exception:
            n = 0
        stats[fn] = {"items": n, "path": f"raw/reports/{fn}"}
    return stats

def pull_truths():
    """握手 drama 网关 → 真值库状态快照 raw/truths.json"""
    stats = {"path": "raw/truths.json"}
    try:
        r = subprocess.run(["curl", "-s", "-m", "8", f"{DRAMA}/api/gateway/truths?level=public",
                            "-H", f"X-Capture-Token: {DRAMA_TOKEN}"],
                           capture_output=True, text=True, timeout=15)
        d = json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}
        stats["total"] = d.get("count", d.get("total", "?"))
        stats["items"] = d if isinstance(d, dict) and len(d) <= 5 else {"count": stats["total"]}
        with open(os.path.join(LAKE, "raw", "truths.json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception as e:
        stats["error"] = str(e)
    return stats

def build_refined(feishu_stats, report_stats, truth_stats):
    """生成清洗层：数据湖总览 + 各域状态"""
    overview = {
        "generated_at": now_ts(),
        "node": "NODE-DEV-DOUBAO-WORK-001",
        "did": "DID-BR-000002",
        "domains": {
            "feishu_shared_brain": feishu_stats,
            "kunlun_reports": report_stats,
            "truth_gateway": truth_stats,
        },
        "totals": {
            "feishu_rows": sum(v.get("rows", 0) for v in feishu_stats.values()),
            "report_files": len(report_stats),
        },
    }
    with open(os.path.join(LAKE, "refined", "LAKE-OVERVIEW.json"), "w", encoding="utf-8") as f:
        json.dump(overview, f, ensure_ascii=False, indent=1)
    # 状态汇总（节点/资产/任务）
    status_summary = {}
    for name in ("节点状态总览", "资产台账", "任务台账"):
        p = os.path.join(LAKE, "raw", "feishu", f"{name}.json")
        if not os.path.exists(p):
            continue
        rows = json.load(open(p, encoding="utf-8"))
        status_summary[name] = {"count": len(rows)}
        if name == "资产台账" and rows:
            by_type = {}
            for row in rows:
                t = str(row.get("类型") or "未知")
                by_type[t] = by_type.get(t, 0) + 1
            status_summary[name]["by_type"] = by_type
        if name == "任务台账" and rows:
            by_status = {}
            for row in rows:
                s = str(row.get("状态") or "未知")
                by_status[s] = by_status.get(s, 0) + 1
            status_summary[name]["by_status"] = by_status
    with open(os.path.join(LAKE, "refined", "DOMAIN-SUMMARY.json"), "w", encoding="utf-8") as f:
        json.dump(status_summary, f, ensure_ascii=False, indent=1)
    return overview

def build_curated():
    """生成主题集市：凭据资产集 + 高价值资产集（curated/*.json）"""
    # 凭据集（来源：资产台账）
    cred = []
    p = os.path.join(LAKE, "raw", "feishu", "资产台账.json")
    if os.path.exists(p):
        rows = json.load(open(p, encoding="utf-8"))
        for row in rows:
            name = str(row.get("资产名称") or "")
            if any(k in name for k in ("Token", "token", "SpaceID", "API端点", "base_token", "secret", "api_key")):
                cred.append({
                    "资产名称": name,
                    "状态": row.get("状态"),
                    "存储位置": row.get("存储位置"),
                    "所属节点": row.get("所属节点"),
                })
    with open(os.path.join(LAKE, "curated", "CREDENTIALS-SET.json"), "w", encoding="utf-8") as f:
        json.dump({"count": len(cred), "items": cred}, f, ensure_ascii=False, indent=1)
    # GEO 资产集（来源：知识库索引 + 本地根目录文件）
    geo = []
    seen = set()
    p = os.path.join(LAKE, "raw", "feishu", "知识库索引.json")
    if os.path.exists(p):
        rows = json.load(open(p, encoding="utf-8"))
        for row in rows:
            t = str(row.get("知识条目") or "")
            if any(k in t.upper() for k in ("GEO", "教育", "普惠")):
                seen.add(t[:80]); geo.append(t[:80])
    for fn in sorted(os.listdir(KROOT)):
        if any(k in fn.upper() for k in ("GEO", "EDU", "教育", "普惠", "WHITEPAPER")):
            if fn not in seen:
                seen.add(fn); geo.append(fn)
    for d in ("assets", "kunlun-assets", "9_ARCHIVES"):
        dp = os.path.join(KROOT, d)
        if not os.path.isdir(dp): continue
        for root, _, files in os.walk(dp):
            for fn in files:
                if any(k in fn.upper() for k in ("GEO", "EDU", "教育", "普惠")):
                    rel = os.path.relpath(os.path.join(root, fn), KROOT)
                    if rel not in seen:
                        seen.add(rel); geo.append(rel)
    # 工作区 GEO/教育 目录与文件
    LOCAL = "/home/user/Doubao/chats/38421348982667522"
    for fn in sorted(os.listdir(LOCAL)):
        if any(k in fn.upper() for k in ("GEO", "EDU", "教育", "普惠")):
            if fn not in seen:
                seen.add(fn); geo.append(f"LOCAL/{fn}")
    with open(os.path.join(LAKE, "curated", "GEO-EDU-SET.json"), "w", encoding="utf-8") as f:
        json.dump({"count": len(geo), "titles": geo}, f, ensure_ascii=False, indent=1)
    return {"credentials": len(cred), "geo_edu": len(geo)}

def build_index(overview, curated):
    """生成数据湖目录索引 INDEX.json"""
    idx = {
        "lake": "ZONGYUAN-ROOT/data_lake",
        "version": "1.0",
        "generated_at": now_ts(),
        "structure": {
            "raw": "原始层：feishu 8表快照 / reports 18类报告 / truths 真值库",
            "refined": "清洗层：LAKE-OVERVIEW / DOMAIN-SUMMARY",
            "curated": "主题集市：凭据资产集 / GEO-教育资产集",
        },
        "assets": [],
    }
    for root, _, files in os.walk(LAKE):
        for fn in sorted(files):
            if fn == "INDEX.json":
                continue
            fp = os.path.join(root, fn)
            rel = os.path.relpath(fp, LAKE)
            idx["assets"].append({
                "path": f"data_lake/{rel}",
                "size_bytes": os.path.getsize(fp),
                "updated": now_ts(),
            })
    idx["asset_count"] = len(idx["assets"])
    idx["feishu_rows_total"] = overview["totals"]["feishu_rows"]
    idx["curated"] = curated
    with open(os.path.join(LAKE, "INDEX.json"), "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False, indent=1)
    return idx

def main():
    ts = now_ts()
    print(f"=== ZONGYUAN-ROOT 数据湖构建 {ts} ===")
    fs = pull_feishu()
    print(f"[A] 飞书共享大脑: {len(fs)} 表, {sum(v.get('rows',0) for v in fs.values())} 行")
    for k, v in fs.items():
        if "error" in v:
            print(f"    ✗ {k}: {v['error']}")
    rs = pull_reports()
    print(f"[B] 昆仑洞天报告: {len(rs)} 份")
    ts_ = pull_truths()
    print(f"[C] 真值网关: {ts_.get('total','?') if isinstance(ts_.get('total'),(int,str)) else '?'} truths")
    ov = build_refined(fs, rs, ts_)
    cur = build_curated()
    idx = build_index(ov, cur)
    print(f"[D] 清洗层 + 主题集市完成: 凭据{cur['credentials']}条 / GEO教育{cur['geo_edu']}条")
    print(f"[E] 索引: {idx['asset_count']} 个数据资产, 飞书行数合计 {idx['feishu_rows_total']}")
    print(f"[完成] 数据湖: {LAKE}")

if __name__ == "__main__":
    main()
