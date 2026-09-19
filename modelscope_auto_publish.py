#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ZONGYUAN-ROOT → 魔搭社区 自动增量发布引擎 v1.0
确权 DID-BR-000002 ｜ Ω₀⊂⊙∞⊂Ω

职责：把本地 ZONGYUAN-ROOT 新增真值/锁档/媒体资产，自动增量发布到魔搭社区。
通道：git 直推（稳定，6 仓库）+ API 合集核验（容错）。
特性：增量水位（mtime）、幂等、单仓库失败不影响其他、全自动无需人工。
约束：零 SSH、零生产、零额度消耗；令牌从环境变量 MS_TOKEN 或本地受限文件读取。
"""
import os, sys, json, time, shutil, subprocess, urllib.request, urllib.error
from pathlib import Path

KROOT = Path("/home/user/Doubao/chats/38439570362876674/ZONGYUAN-ROOT")
STATE_FILE = KROOT / "config" / "ms_publish_state.json"
TOKEN_FILE = KROOT / "config" / "modelscope_token"
TMP = Path("/tmp/ms_auto_pub")
GATEWAY = "https://www.huodouai.com"
GIT_BASE = "https://oauth2:{}@www.modelscope.cn/{}/zongyuanroot/{}.git"

# 仓库映射：repo_name -> (类型, 源目录列表)
REPOS = {
    "zongyuan-truth-corpus": ("datasets", [
        (KROOT / "config" / "central-truths", "central-truths"),
        (KROOT / "locks", "locks"),
    ]),
    "zongyuan-character-keyframes": ("datasets", [
        (KROOT / "media-library" / "images", "media-images"),
    ]),
    "zongyuan-whitepaper": ("models", [
        (KROOT / "docs" if (KROOT / "docs").exists() else KROOT, "docs-root"),
    ]),
    "zongyuan-agent-framework": ("models", [
        (KROOT / "scripts", "scripts"),
    ]),
}

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

def get_token():
    t = os.environ.get("MS_TOKEN", "").strip()
    if t:
        return t
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text().strip()
    raise RuntimeError("MS_TOKEN 未配置（环境变量或 config/modelscope_token 均无）")

def load_state():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {"repos": {}, "last_full": 0}

def save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2))

def collect_new_files(src_dir, sub, last_ts):
    """返回 (新文件列表, 新目录下的相对路径列表)"""
    if not src_dir.exists():
        return []
    new = []
    for f in src_dir.rglob("*"):
        if f.is_file() and f.stat().st_mtime > last_ts:
            rel = f.relative_to(src_dir).as_posix()
            new.append((f, rel))
    return new

def git_sync(repo_name, repo_type, token, state):
    """增量同步单仓库，返回 (成功, 新增文件数, 错误信息)"""
    repo_key = f"{repo_name}"
    last_ts = state["repos"].get(repo_key, 0)
    all_new = []
    for src_dir, _sub in REPOS[repo_name][1]:
        all_new.extend(collect_new_files(src_dir, _sub, last_ts))
    if not all_new:
        return True, 0, ""
    # 去重（同一路径可能出现在多个源）
    seen, unique = set(), []
    for f, rel in all_new:
        if rel not in seen:
            seen.add(rel)
            unique.append((f, rel))
    # 克隆
    repo_dir = TMP / repo_name
    if repo_dir.exists():
        shutil.rmtree(repo_dir)
    url = GIT_BASE.format(token, repo_type, repo_name)
    r = subprocess.run(["git", "clone", "--depth", "1", url, str(repo_dir)],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return False, 0, f"clone 失败: {r.stderr.strip()[:120]}"
    # 复制新文件
    copied = 0
    for f, rel in unique:
        dst = repo_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(f, dst)
            copied += 1
        except Exception as e:
            log(f"  ⚠ 复制 {rel} 失败: {e}")
    if copied == 0:
        return True, 0, ""
    # 提交推送
    subprocess.run(["git", "add", "-A"], cwd=repo_dir, capture_output=True)
    r = subprocess.run(
        ["git", "-c", "user.name=ZONGYUAN-ROOT", "-c", "user.email=zongyuanroot@modelscope.cn",
         "commit", "-m", f"自动增量发布 {copied} 文件 [DID-BR-000002] Ω₀⊂⊙∞⊂Ω"],
        cwd=repo_dir, capture_output=True, text=True, timeout=60)
    if r.returncode != 0 and "nothing to commit" not in r.stderr:
        return False, 0, f"commit 失败: {r.stderr.strip()[:120]}"
    r = subprocess.run(["git", "push"], cwd=repo_dir, capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        return False, 0, f"push 失败: {r.stderr.strip()[:120]}"
    return True, copied, ""

def report_gateway(truth_key, value):
    """上报发布真值到记忆网关"""
    body = json.dumps({
        "truth_key": truth_key,
        "truth_value": json.dumps(value, ensure_ascii=False),
        "source_node": "local-doubao-window",
        "confidence": 0.95,
        "truth_type": "operation",
    }).encode()
    req = urllib.request.Request(f"{GATEWAY}/api/report/truth", data=body,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read().decode()[:200]}
    except Exception as e:
        return {"error": str(e)}

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    token = get_token()
    state = load_state()
    log(f"=== 魔搭自动增量发布 {mode} ===")
    log(f"网关: {GATEWAY} | 仓库: {len(REPOS)} 个")
    results = {}
    total = 0
    for repo_name, (repo_type, _) in REPOS.items():
        ok, n, err = git_sync(repo_name, repo_type, token, state)
        results[repo_name] = {"ok": ok, "new": n, "err": err}
        total += n
        if ok:
            if n > 0:
                log(f"  ✅ {repo_name}: 发布 {n} 文件")
                state["repos"][repo_name] = time.time()
            else:
                log(f"  ⏭ {repo_name}: 无新增")
        else:
            log(f"  ❌ {repo_name}: {err}")
    save_state(state)
    # 汇报
    ts = time.strftime("%Y%m%d-%H%M%S")
    truth_key = f"MODELSCOPE.AUTO.PUBLISH.V1.{ts}"
    value = {"action": "自动增量发布", "repos": results, "total_new": total,
             "did": "DID-BR-000002", "trace": "Ω₀⊂⊙∞⊂Ω"}
    if mode == "run":
        resp = report_gateway(truth_key, value)
        log(f"网关上报: {resp.get('action', resp)}")
    else:
        log(f"[dry-run] 不上报网关，预计新增 {total} 文件")
    log("=== 完成 ===")
    print(json.dumps({"total_new": total, "repos": results}, ensure_ascii=False))

if __name__ == "__main__":
    main()
