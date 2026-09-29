#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
auto_truth_refiner.py v1.0 — 高阶真值自动提炼器
节点：NODE-DEV-DOUBAO-WORK-001 | DID-BR-000002 | Ω₀⊂⊙∞⊂Ω
职责：从本地产物自动提炼五类高阶真值（规则/决策/凭证/公信力/风险边界）上报云端，让云端会决策、会进化
五类映射：
  RULE     → meta_law/rule     规则与元法则（meta-rules、META-*、SOP-*）
  DECISION → decision/protocol 决策与协议（ALIGNMENT、HANDSHAKE、DEPLOY-CREDENTIAL）
  CRED     → config            锁档凭证（LOCK-CREDENTIAL、HASH-LEDGER 增量摘要）
  ASSET    → creative          公信力资产（白皮书/报告索引）
  RISK     → risk              能力边界与卡点（LESSONS、AUDIT、DIAG）
"""
import json, subprocess, datetime, os, re, hashlib, tempfile

K1 = "/home/user/.doubao/agent_mode/workspace/.user_skills/kunlun-autonomous-system/ZONGYUAN-ROOT"
K2 = "/home/user/.doubao/agent_mode/workspace/ZONGYUAN-ROOT"
LOCAL = "/home/user/Doubao/chats/38421348982667522"
STATE_FILE = "/tmp/truth_refiner_state.json"  # 记录已提炼文件指纹，防重复
BASE_TOKEN = "DgnMbLqZiaIUDKshqCrcD4DvnBg"
MSG_TABLE = "tbl4Dv798yO7u0IK"
LOG_TABLE = "tblFQTgWkJQR6Xwp"
DRAMA_TOKEN = "ZR-CAPTURE-2026-OMEGA-d04bb54ba2a55a7d"

ASSET_TABLE = "tbltgttCuWgAnN2e"
# 凭据自动登记配置源（每个源：来源名 + 提取规则(路径→字段)）
CRED_SOURCES = [
    ("/home/user/.doubao/agent_mode/workspace/.user_skills/kunlun-autonomous-system/references/feishu_config.json", "kunlun"),
    ("/home/user/.doubao/agent_mode/workspace/.user_skills/zongyuan-autonomous-core/references/config.json", "zongyuan"),
    ("/home/user/.doubao/agent_mode/workspace/.user_skills/kunlun-autonomous-system/references/brain_config.json", "kunlun"),
    ("/home/user/.doubao/agent_mode/workspace/.user_skills/meta-order-lock-archive/brain_config.json", "meta-order"),
    ("/home/user/.doubao/agent_mode/workspace/.user_skills/kunlun-autonomous-system/ZONGYUAN-ROOT/config/feishu_approval/channel_config.json", "approval"),
]
# 已登记的资产名称（按此去重，防重复写入）
CRED_KNOWN = [
    "飞书云盘-归档文件夹Token", "飞书云盘-根目录Token", "飞书云盘-ZR归档库Token",
    "飞书知识库-ZONGYUAN-ROOT SpaceID", "飞书知识库-自治内核归档库SpaceID",
    "飞书多维表格-共享大脑BaseToken", "飞书多维表格-锁档快照注册表(kunlun)BaseToken",
    "飞书多维表格-锁档快照注册表(zongyuan)BaseToken",
    "记忆网关-API端点", "drama网关-API端点+Token",
]

def cred_auto_register():
    """扫描配置源中的 token/密钥/API，自动登记资产台账（磁盘查重幂等）"""
    # 读台账现有名称（磁盘真值，防跨进程重复）
    existing = set(CRED_KNOWN)
    r = subprocess.run(["lark-cli","base","+record-list","--base-token",BASE_TOKEN,
                        "--table-id",ASSET_TABLE,"--limit","2000","--format","ndjson","--as","user"],
                       capture_output=True, text=True, timeout=60)
    try:
        m = json.loads(r.stdout)
        rf = m.get("record_file","")
        if rf and os.path.exists(rf):
            with open(rf, encoding="utf-8") as f:
                for line in f:
                    line=line.strip()
                    if line.startswith("{"):
                        t = json.loads(line)
                        nm = str(t.get("资产名称") or "")
                        if nm: existing.add(nm)
    except Exception as e:
        print(f"[凭据] 台账名称读取异常(仍按内存去重): {e}")
    added = []
    for path, tag in CRED_SOURCES:
        if not os.path.exists(path): continue
        try:
            d = json.load(open(path, encoding="utf-8"))
        except: continue
        def walk(o, prefix=""):
            if isinstance(o, dict):
                for k, v in o.items():
                    kl = str(k).lower()
                    if isinstance(v, str) and v and len(v) > 8 and any(
                        x in kl for x in ("token", "space_id", "folder_token", "base_token",
                                          "app_token", "secret", "api_key", "endpoint")):
                        name = f"{tag}-{k}"
                        if name in existing: continue
                        existing.add(name)
                        payload = {"create_records": [{
                            "资产名称": name, "类型": ["数据"], "状态": ["在用"],
                            "所属账号": ["昆仑洞天"], "所属节点": ["开发节点"],
                            "存储位置": f"自动登记(来源:{path.split('/')[-1]}) || token: {v}",
                            "更新时间": now_s()+"+08:00", "元类分类": ["M3元层协议"]}]}
                        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
                        json.dump(payload, f, ensure_ascii=False); f.close()
                        rr = subprocess.run(["lark-cli","base","+record-batch-create","--base-token",BASE_TOKEN,
                                             "--table-id",ASSET_TABLE,"--json",open(f.name).read(),"--as","user"],
                                            capture_output=True, text=True, timeout=40)
                        os.unlink(f.name)
                        if '"ok": true' in rr.stdout: added.append(name)
                    elif isinstance(v, (dict, list)):
                        walk(v, f"{prefix}{k}.")
        walk(d, tag + ".")
    return added

def now_s():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def load_state():
    try:
        return json.load(open(STATE_FILE))
    except:
        return {}

def save_state(s):
    json.dump(s, open(STATE_FILE, "w"), ensure_ascii=False)

def classify(fn):
    """单一路由：按文件名归入七类（RULE/DECISION/CRED/ASSET/RISK/OPS/META）"""
    n = fn.lower()
    if "lock-credential" in n or "credential" in n or "snap" in n:
        return "CRED"
    if "meta-" in n or n.startswith("meta") or "sop-" in n or "law" in n:
        return "RULE"
    if "align" in n or "handshake" in n or "protocol" in n or "deploy-credential" in n:
        return "DECISION"
    if "whitepaper" in n or "report" in n or "白皮书" in n:
        return "ASSET"
    if "lesson" in n or "exploration" in n or "diag" in n or "卡点" in n or "教训" in n:
        return "OPS"
    if "audit" in n or "shortboard" in n or "短板" in n:
        return "RISK"
    if "auto" in n or "runner" in n or "refiner" in n or "optim" in n or "fix" in n or "修正" in n:
        return "META"
    return None

def scan_sources():
    """扫描产物源，返回 [(类, 文件路径)]"""
    sources = []
    seen = set()
    def add(cat, path):
        if not path or not os.path.exists(path): return
        real = os.path.realpath(path)
        if real in seen: return
        seen.add(real)
        sources.append((cat, real))
    for root in (K1, K2):
        if not os.path.isdir(root): continue
        for dirpath, _, files in os.walk(root):
            if "node_modules" in dirpath or ".git" in dirpath: continue
            for fn in files:
                if not fn.endswith((".md", ".json", ".csv")): continue
                cat = classify(fn)
                if cat: add(cat, os.path.join(dirpath, fn))
    for fn in os.listdir(LOCAL):
        if not fn.endswith((".md", ".json", ".csv")): continue
        cat = classify(fn)
        if cat: add(cat, os.path.join(LOCAL, fn))
    return sources

def file_fingerprint(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read(65536)).hexdigest()[:16]
    except:
        return ""

def file_size(path):
    try:
        return os.path.getsize(path)
    except:
        return 0

def extract_summary(path, cat):
    """提取文件摘要（标题+关键句）"""
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read(4000)
    except:
        return "(不可读)"
    title = ""
    for line in text.splitlines():
        if line.strip().startswith("#"):
            title = line.strip().lstrip("#").strip()
            break
    lines = [l.strip() for l in text.splitlines() if l.strip() and len(l.strip()) > 12]
    key = " | ".join(lines[1:4]) if len(lines) > 1 else title
    return (title or os.path.basename(path)) + " :: " + key[:160]

def extract_triple(path, kind):
    """结构化抽取：
    OPS → 运维三元组「事件→根因→修复」
    META → 二阶观察「观察→依据→修正」
    """
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read(8000)
    except:
        return "(不可读)"
    sentences = []
    for raw in text.splitlines():
        s = raw.strip()
        if len(s) < 10 or s.startswith("#"): continue
        # 去掉 markdown 符号
        s = re.sub(r"^[-*+>\d\.\s]+", "", s).strip()
        if len(s) >= 10: sentences.append(s)
    if kind == "OPS":
        ev = [s for s in sentences if re.search(r"失败|拒绝|不通|无响应|502|404|403|断点|卡点|无法|不可达", s)]
        rt = [s for s in sentences if re.search(r"根因|原因|因为|被拒|不存在|未安装|无权限|白名单|限制", s)]
        fx = [s for s in sentences if re.search(r"修复|方案|解决|改为|改用|唯一通道|替代|恢复|部署到|已交付", s)]
        evs = ev[0] if ev else sentences[0] if sentences else ""
        rts = rt[0] if rt else ""
        fxs = fx[0] if fx else ""
        return f"事件: {evs[:90]} || 根因: {rts[:90] or '(未标注)'} || 修复: {fxs[:90] or '(待定)'}"
    if kind == "META":
        ob = [s for s in sentences if re.search(r"发现|观察|实测|扫描|识别|检测", s)]
        ba = [s for s in sentences if re.search(r"依据|边界|规范|职责|原则|元法则|约束|标准", s)]
        fx = [s for s in sentences if re.search(r"修正|修复|升级|优化|改进|重构|更新|改为|v2\.\d", s)]
        obs = ob[0] if ob else sentences[0] if sentences else ""
        bas = ba[0] if ba else ""
        fxs = fx[0] if fx else ""
        return f"观察: {obs[:90]} || 依据: {bas[:90] or '(体系规范)'} || 修正: {fxs[:90] or '(无修正)'}"
    return extract_summary(path, kind)

def refine(sources):
    """按类聚合，生成七类真值条目（幂等 by 类+日期）"""
    today = datetime.date.today().strftime("%Y%m%d")
    state = load_state()
    out = []
    grouped = {}
    for cat, path in sources:
        fp = file_fingerprint(path)
        if state.get(path) == fp:  # 未变更跳过
            continue
        grouped.setdefault(cat, []).append(path)
    type_map = {"RULE": "meta_law", "DECISION": "protocol", "CRED": "config",
                "ASSET": "creative", "RISK": "risk", "OPS": "risk", "META": "decision"}
    for cat, paths in grouped.items():
        items = []
        for p in paths[:12]:  # 每类最多12条
            items.append(f"{os.path.basename(p)}[{file_size(p)}B] {extract_triple(p, cat)[:130]}")
        if not items: continue
        content = f"【{cat}-{today}】{len(paths)}个源 | " + " || ".join(items)[:600]
        out.append({"type": type_map[cat], "key": f"REFINE.{cat}.{today}",
                    "content": content})
    return out, grouped

def report_to_memorygate(items):
    """上报记忆网关 + drama 网关"""
    results = []
    for it in items:
        p = {"key": it["key"], "truth_value": it["content"], "node_id": "NODE-DEV-DOUBAO-WORK-001",
             "DID": "DID-BR-000002", "ROOT_OMEGA": "Ω-TAN-7-001", "truth_type": it["type"]}
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(p, f, ensure_ascii=False); f.close()
        r1 = subprocess.run(["curl","-s","-m","8","-X","POST","-H","Content-Type: application/json",
                             "-d","@"+f.name,"https://www.huodouai.com/api/report/truth"],
                            capture_output=True, text=True)
        os.unlink(f.name)
        p2 = {"node_id":"NODE-DEV-DOUBAO-WORK-001","DID":"DID-BR-000002","ROOT_OMEGA":"Ω-TAN-7-001",
              "truth_type": it["type"], "truth_key": it["key"], "truth_content": it["content"][:400]}
        f2 = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(p2, f2, ensure_ascii=False); f2.close()
        r2 = subprocess.run(["curl","-s","-m","8","-X","POST","-H","X-Capture-Token: "+DRAMA_TOKEN,
                             "-H","Content-Type: application/json","-d","@"+f2.name,
                             "http://drama.huodouai.com:9120/api/gateway/report"], capture_output=True, text=True)
        os.unlink(f2.name)
        results.append((it["key"], r1.stdout[:30], r2.stdout[:20]))
    return results

def write_shared_brain(items):
    """写共享大脑决策日志表（+record-batch-create）"""
    if not items: return
    records = []
    for it in items:
        records.append({"时间": now_s(), "决策内容": f"[{it['type']}] {it['content'][:260]}",
                        "提出账号": ["昆仑洞天"], "参与账号": ["主账号"], "决策结果": "同意"})
    payload = {"create_records": records}
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump(payload, f, ensure_ascii=False); f.close()
    subprocess.run(["lark-cli","base","+record-batch-create","--base-token",BASE_TOKEN,
                    "--table-id",LOG_TABLE,"--json",open(f.name).read(),"--as","user"],
                   capture_output=True, text=True, timeout=40)
    os.unlink(f.name)

def main():
    ts = now_s()
    print(f"=== 高阶真值自动提炼器 {ts} ===")
    # 凭据自动登记（无条件执行，幂等按名去重）
    try:
        added = cred_auto_register()
        if added:
            print(f"[凭据] 自动登记 {len(added)} 条: {added}")
        else:
            print("[凭据] 无新增凭据（已全部登记）")
    except Exception as e:
        print(f"[凭据] 登记异常: {e}")
    sources = scan_sources()
    print(f"[扫描] 产物源 {len(sources)} 个")
    items, grouped = refine(sources)
    if not items:
        print("[结果] 无新变更产物，本轮无提炼（幂等跳过）")
        return
    for it in items:
        print(f"  ▶ {it['key']} ({it['type']}) {len(grouped[it['key'].split('.')[1]])}源")
    res = report_to_memorygate(items)
    for k, r1, r2 in res:
        print(f"  [上报] {k}: 记忆网关={r1.strip()[:40]} | drama={r2.strip()[:20]}")
    write_shared_brain(items)
    # 记录指纹防重复
    state = load_state()
    for cat, paths in grouped.items():
        for p in paths:
            state[p] = file_fingerprint(p)
    save_state(state)
    print(f"[完成] 提炼 {len(items)} 条 → 记忆网关+drama+共享大脑决策日志")

if __name__ == "__main__":
    main()
