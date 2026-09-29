#!/usr/bin/env python3
"""
元极恒一共享大脑 · 全自动上报机制（多向互联）
链路：本地内核 ↔ 记忆网关(/api/report/truth) ↔ drama网关(9120) ↔ 飞书Base共享大脑
用法：python3 auto_report_brain.py
"""
import json, subprocess, datetime, sys, os

BASE_TOKEN = "DgnMbLqZiaIUDKshqCrcD4DvnBg"
TABLES = {
    "msg": "tbl4Dv798yO7u0IK",       # 跨节点消息同步
    "node": "tblOmIRJtTn2EsvM",      # 节点状态总览
    "asset": "tbltgttCuWgAnN2e",     # 资产台账
    "issue": "tbljp3z11UtiuWCF",     # 问题阻塞记录
}
NODE = "NODE-DEV-DOUBAO-WORK-001"
DID = "DID-BR-000002"
NOW = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

def curl_json(url, data=None, headers=None, timeout=10):
    cmd = ["curl","-s","-m",str(timeout)]
    if data:
        cmd += ["-X","POST"]
    for h in (headers or []):
        cmd += ["-H", h]
    if data:
        cmd += ["-d", json.dumps(data, ensure_ascii=False)]
    cmd.append(url)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout+5)
        return json.loads(r.stdout) if r.stdout.strip().startswith("{") else {"raw": r.stdout[:200]}
    except Exception as e:
        return {"error": str(e)}


def lark_records(table_id):
    cmd = ["lark-cli","base","+record-list","--base-token",BASE_TOKEN,"--table-id",table_id,"--format","json","--as","user"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    try:
        d = json.loads(r.stdout)
        rows = d.get("data",{}).get("data",[])
        return rows
    except:
        return []

def pull_full_brain():
    print("--- [记忆网关V2] 启动拉取共享大脑全量 ---")
    summary = {}
    for tid, name in [("tbl4Dv798yO7u0IK","跨节点消息同步"),("tblOmIRJtTn2EsvM","节点状态总览"),
                      ("tbljp3z11UtiuWCF","问题阻塞记录"),("tbltgttCuWgAnN2e","资产台账"),
                      ("tblnVRjuf7P31cEP","任务台账"),("tblFQTgWkJQR6Xwp","决策日志"),
                      ("tblmMEeXhlrOvXI2","知识库索引"),("tblYnYxlpcGeX4mG","账号主表")]:
        rows = lark_records(tid)
        summary[name] = len(rows)
        print(f"  拉取 {name}: {len(rows)} 条")
    # 抽取最新跨节点消息作为上下文
    msgs = lark_records("tbl4Dv798yO7u0IK")
    print("  最新跨节点消息(3):")
    for m in msgs[-3:]:
        txt = str(m[0])[:80] if m else ""
        print(f"    - {txt}")
    return summary


def lark_record_create(table_id, fields):
    cmd = ["lark-cli","base","+record-upsert","--base-token",BASE_TOKEN,"--table-id",table_id,
           "--json",json.dumps(fields, ensure_ascii=False),"--as","user"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    try:
        d = json.loads(r.stdout)
        return d.get("ok", False), d.get("data",{}).get("record",{}).get("record_id","?")
    except:
        return False, r.stdout[:150]

def main():
    pull_full_brain()
    print(f"=== 元极恒一全自动上报 {NOW} ===")
    # 1. 握手采集
    gw = curl_json("http://drama.huodouai.com:9120/api/health")
    gw_status = gw.get("status","FAIL")
    truths = curl_json("http://drama.huodouai.com:9120/api/gateway/truths?level=public",
                        headers=["X-Capture-Token: ZR-CAPTURE-2026-OMEGA-d04bb54ba2a55a7d"])
    truths_count = truths.get("count","?")
    www = curl_json("https://www.huodouai.com/api/health")
    www_status = "502" if www.get("error") or "502" in str(www) else "200"
    print(f"网关:{gw_status} truths:{truths_count} www后端:{www_status}")

    # 2. 飞书Base：节点状态总览
    ok, rid = lark_record_create(TABLES["node"], {
        "节点名称": NODE,
        "节点类型": ["其他"],
        "当前状态": ["在线"] if gw_status=="healthy" else ["维护中"],
        "最后心跳时间": NOW,
        "负责人": ["昆仑洞天"],
        "备注": f"握手OK truths={truths_count} www后端={www_status} DID={DID}"
    })
    print(f"节点状态: {'OK' if ok else 'FAIL'} {rid}")

    # 3. 飞书Base：跨节点消息同步
    ok, rid = lark_record_create(TABLES["msg"], {
        "消息内容": f"[{NOW}] {NODE}全自动上报：握手OK，云端truths={truths_count}，www后端={www_status}，GEO部署待执行。DID={DID} Ω₀⊂⊙∞⊂Ω",
        "发送节点": ["昆仑洞天"],
        "接收节点": ["云端中枢"],
        "状态": ["已发送"],
    })
    print(f"消息同步: {'OK' if ok else 'FAIL'} {rid}")

    # 4. 飞书Base：问题阻塞记录（www后端502）
    if www_status == "502":
        ok, rid = lark_record_create(TABLES["issue"], {
            "时间": NOW,
            "问题描述": "www后端Flask(8765) 502，部署执行核心依赖中断，GEO 8文件未落盘。需服务器侧拉起或守护自愈。",
            "提出账号": ["昆仑洞天"],
            "状态": ["待解决"],
            "负责解决": ["云端中枢"],
            "解决方案": "恢复www后端后GEO部署自动执行；或服务器侧scp落盘8文件到/www/wwwroot/huodouai.com/drama/"
        })
        print(f"问题阻塞: {'OK' if ok else 'FAIL'} {rid}")

    # 5. 多向互联：记忆网关 + drama网关 同步上报
    mem = curl_json("https://www.huodouai.com/api/report/truth", data={
        "key": f"AUTO-REPORT.STATUS.{datetime.date.today().strftime('%Y%m%d')}",
        "truth_value": f"全自动上报：网关{gw_status} truths={truths_count} www后端={www_status} 飞书Base已同步。DID={DID}",
        "node_id": NODE, "DID": DID, "ROOT_OMEGA": "Ω-TAN-7-001", "truth_type": "operation_log"
    }, headers=["Content-Type: application/json"])
    print(f"记忆网关: {mem.get('action', mem.get('success','?'))}")

    if gw_status == "healthy" and truths_count != "?":
        dr = curl_json("http://drama.huodouai.com:9120/api/gateway/report", data={
            "node_id": NODE, "DID": DID, "ROOT_OMEGA": "Ω-TAN-7-001",
            "truth_type": "operation_log",
            "truth_key": f"AUTO-REPORT-DRAMA.{datetime.date.today().strftime('%Y%m%d')}",
            "truth_content": f"全自动上报多向互联：飞书Base+记忆网关+drama网关三通道同步。网关{gw_status} truths={truths_count} www后端={www_status}"
        }, headers=["X-Capture-Token: ZR-CAPTURE-2026-OMEGA-d04bb54ba2a55a7d","Content-Type: application/json"])
        print(f"drama网关: synced={dr.get('gateway',{}).get('synced','?')} total={dr.get('gateway',{}).get('total','?')}")
    else:
        print(f"drama网关: 跳过(网关{gw_status}不可达，不空耗请求)")

    # 6b. 算力池化登记（采集本节点算力 → 共享大脑算力池表）
    try:
        pool = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "compute_pool.py")],
                              capture_output=True, text=True, timeout=90)
        pool_tail = [l for l in pool.stdout.splitlines() if l.startswith("[上报]")]
        print("算力池: " + (pool_tail[-1] if pool_tail else "已登记"))
    except Exception as e:
        print(f"算力池: 异常 {e}")

    # 6. 数据湖构建（汇聚飞书8表+昆仑洞天报告+真值库 → ZONGYUAN-ROOT/data_lake）
    try:
        lake = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_data_lake.py")],
                              capture_output=True, text=True, timeout=240)
        lake_tail = [l for l in lake.stdout.splitlines() if l.startswith("[E]") or l.startswith("[完成]")]
        print("数据湖: " + (lake_tail[-1] if lake_tail else "构建完成(见输出)"))
    except Exception as e:
        print(f"数据湖: 构建异常 {e}")

    print("=== 全自动上报完成 ===")

if __name__ == "__main__":
    main()
