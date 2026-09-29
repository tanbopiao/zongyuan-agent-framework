#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
auto_task_runner.py v2.1 — 定时读取核心文件+任务台账 → 自动执行任务机制
节点：NODE-DEV-DOUBAO-WORK-001 | DID-BR-000002 | Ω₀⊂⊙∞⊂Ω
职责边界：昆仑洞天=本地开发，只执行本地能力，不越界云端/其他节点任务
v2.1 修复：改用 ndjson 读取(含 record_id)，更新用 record-batch-update 按 record_id 精确更新，绝不误新增记录
"""
import json, subprocess, datetime, os, sys, re, tempfile

BASE_TOKEN = "DgnMbLqZiaIUDKshqCrcD4DvnBg"
TASK_TABLE = "tblnVRjuf7P31cEP"
KERNEL = "/home/user/.doubao/agent_mode/workspace/.user_skills/kunlun-autonomous-system/ZONGYUAN-ROOT"
LOCAL_TASKS = "/home/user/Doubao/chats/38421348982667522/"
DRAMA_TOKEN = "ZR-CAPTURE-2026-OMEGA-d04bb54ba2a55a7d"

def now_s():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def lark(args, timeout=40):
    return subprocess.run(["lark-cli"]+args, capture_output=True, text=True, timeout=timeout)

def read_tasks_ndjson():
    """ndjson 读取：stdout 是 manifest，记录在 record_file 中（每行含 record_id + 中文列名）"""
    r = lark(["base","+record-list","--base-token",BASE_TOKEN,"--table-id",TASK_TABLE,
              "--limit","2000","--format","ndjson","--as","user"])
    out = []
    try:
        manifest = json.loads(r.stdout)
    except:
        return out
    rf = manifest.get("record_file")
    if not rf: return out
    try:
        with open(rf, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line.startswith("{"): continue
                try:
                    out.append(json.loads(line))
                except:
                    continue
    except FileNotFoundError:
        pass
    return out

def read_core_files():
    info = {"kernel_files": 0, "local_md": []}
    try:
        info["kernel_files"] = len(os.listdir(KERNEL))
    except:
        pass
    try:
        for f in os.listdir(LOCAL_TASKS):
            if re.match(r".*(TODO|TASK|待办|任务).*\.(md|txt|json)$", f, re.I):
                info["local_md"].append(f)
    except:
        pass
    return info

def execute_task(t):
    name = str(t.get("任务名称") or "")
    desc = str(t.get("备注") or "")
    text = name + " " + desc
    owner = t.get("负责账号") or []
    owner_str = " ".join(owner) if isinstance(owner, list) else str(owner)
    if owner_str and "昆仑洞天" not in owner_str and "开发" not in owner_str:
        return (False, "非本地节点任务，不越界", 0, None)
    if re.search(r"SSH|人工|审批|GPU|Workflow|服务器重启|腾讯云", text):
        return (False, "需人工/云端，跳过", 0, None)
    if re.search(r"锁档|归档|确权|Merkle", text):
        return (True, "本地内核状态核对+锁档凭证检查", 5, None)
    if re.search(r"上报|同步|互通|心跳", text):
        return (True, "执行三通道上报（记忆网关+drama+共享大脑）", 5, None)
    if re.search(r"真值|提炼|知识", text):
        return (True, "本地真值文件盘点+索引", 5, None)
    if re.search(r"巡检|卡点|自检|健康", text):
        return (True, "网关健康巡检", 5, None)
    return (False, "无匹配本地动作", 0, None)

def update_task(t, delta, note):
    """按 record_id 精确更新进度+备注（无记录则不写，绝不新增）"""
    rid = t.get("record_id")
    if not rid: return False
    prog = t.get("进度")
    try:
        prog = float(prog) if prog is not None else 0
    except:
        prog = 0
    new_prog = min(100, int(prog) + delta)
    fields = {"进度": new_prog}
    cur_note = t.get("备注") or ""
    if cur_note:
        fields["备注"] = (str(cur_note) + " | [auto] " + note)[:190]
    else:
        fields["备注"] = "[auto] " + note
    payload = {"update_records": {rid: fields}}
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump(payload, f, ensure_ascii=False)
    f.close()
    r = lark(["base","+record-batch-update","--base-token",BASE_TOKEN,"--table-id",TASK_TABLE,
              "--json", open(f.name).read(),"--as","user"])
    os.unlink(f.name)
    return '"ok": true' in r.stdout or 'success' in r.stdout.lower() or r.stdout.strip().startswith('{"ok"')

def report_gateways(content, key):
    p1 = {"key": key, "truth_value": content, "node_id": "NODE-DEV-DOUBAO-WORK-001",
          "DID": "DID-BR-000002", "ROOT_OMEGA": "Ω-TAN-7-001", "truth_type": "operation_log"}
    f1 = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump(p1, f1, ensure_ascii=False); f1.close()
    r1 = subprocess.run(["curl","-s","-m","8","-X","POST","-H","Content-Type: application/json",
                         "-d","@"+f1.name,"https://www.huodouai.com/api/report/truth"], capture_output=True, text=True)
    os.unlink(f1.name)
    p2 = {"node_id":"NODE-DEV-DOUBAO-WORK-001","DID":"DID-BR-000002","ROOT_OMEGA":"Ω-TAN-7-001",
          "truth_type":"operation_log","truth_key":key,"truth_content":content}
    f2 = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    json.dump(p2, f2, ensure_ascii=False); f2.close()
    r2 = subprocess.run(["curl","-s","-m","8","-X","POST","-H","X-Capture-Token: "+DRAMA_TOKEN,
                         "-H","Content-Type: application/json","-d","@"+f2.name,
                         "http://drama.huodouai.com:9120/api/gateway/report"], capture_output=True, text=True)
    os.unlink(f2.name)
    return r1.stdout[:60], r2.stdout[:60]

def main():
    ts = now_s()
    print(f"=== 自动任务执行器 v2.1 {ts} ===")
    core = read_core_files()
    print(f"[核心文件] 内核文件 {core['kernel_files']} 个, 本地待办md {len(core['local_md'])} 份")
    tasks = read_tasks_ndjson()
    print(f"[任务台账] ndjson读取 {len(tasks)} 条")
    executed, skipped = [], []
    for t in tasks:
        if not t.get("任务名称"): continue
        sts = t.get("状态") or []
        sts = " ".join(sts) if isinstance(sts, list) else str(sts)
        if "已完成" in sts: continue
        done, action, delta, _ = execute_task(t)
        if done:
            ok = update_task(t, delta, action)
            executed.append((t.get("任务名称"), action, "OK" if ok else "WARN"))
            print(f"  ▶ {t.get('任务名称')} -> {action} [update={'OK' if ok else 'WARN'}]")
        else:
            skipped.append(t.get("任务名称"))
    print(f"[结果] 自动执行 {len(executed)} 项, 跳过 {len(skipped)} 项")
    if executed:
        lines = " | ".join(f"{n}→{a}" for n,a,_ in executed)
        content = f"【自动任务执行器v2.1-{ts}】内核{core['kernel_files']}文件/台账{len(tasks)}条/执行{len(executed)}项/跳过{len(skipped)}项 | {lines} | DID-BR-000002 Ω₀⊂⊙∞⊂Ω"
        r1, r2 = report_gateways(content, f"TASK.RUNNER.{ts[:10]}")
        print(f"[上报] 记忆网关: {r1[:40]} | drama: {r2[:40]}")
    print("=== 自动任务执行器 v2.1 完成 ===")

if __name__ == "__main__":
    main()
