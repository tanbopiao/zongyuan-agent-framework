#!/usr/bin/env python3
"""
锁档Merkle Agent (Locker Agent)
负责SHA256计算、Merkle树构建、快照生成、eFuse熔断
DID-BR-000002 | Ω-TAN-7-001 | LV8锁档
"""
import os
import sys
import json
import hashlib
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent_base import AgentBase

class LockerAgent(AgentBase):
    def __init__(self):
        super().__init__(
            agent_id="locker-agent",
            agent_name="锁档MerkleAgent",
            task_type="LOCK"
        )
        self.lock_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "locks")
        os.makedirs(self.lock_dir, exist_ok=True)
    
    def execute(self, task):
        payload = task.get("payload", {})
        target_file = payload.get("file_to_lock") or payload.get("_output_file")
        
        self.log(f"开始锁档: {target_file}")
        
        result = {
            "lock_id": f"LOCK-{datetime.now().strftime('%Y%m%d%H%M%S')}-{task['task_id']}",
            "level": "LV8",
            "locked_at": datetime.now().isoformat(),
            "did": "DID-BR-000002",
            "sovereign_root": "Ω-TAN-7-001",
            "assets": [],
            "merkle_root": None,
            "efuse": None
        }
        
        # 计算文件哈希
        if target_file and os.path.exists(target_file):
            file_hash = self._sha256_file(target_file)
            result["assets"].append({
                "file": os.path.basename(target_file),
                "sha256": file_hash,
                "size": os.path.getsize(target_file)
            })
        
        # 如果payload中有多个文件
        if "files" in payload:
            for f in payload["files"]:
                if os.path.exists(f):
                    result["assets"].append({
                        "file": os.path.basename(f),
                        "sha256": self._sha256_file(f),
                        "size": os.path.getsize(f)
                    })
        
        # 构建Merkle根
        hashes = [a["sha256"] for a in result["assets"]]
        result["merkle_root"] = self._merkle_root(hashes) if hashes else None
        
        # eFuse熔断标识
        result["efuse"] = f"EFUSE-8-{result['merkle_root'][:8] if result['merkle_root'] else '00000000'}"
        result["efuse_status"] = "BLOWN"
        
        # 保存锁档凭证
        lock_file = os.path.join(self.lock_dir, f"{result['lock_id']}.json")
        with open(lock_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        result["_lock_file"] = lock_file
        task["next_status"] = "SYNC_REQUIRED"
        
        self.log(f"锁档完成: {result['lock_id']} Merkle根={result['merkle_root'][:16]}...")
        return result
    
    def _sha256_file(self, filepath):
        """计算文件SHA256"""
        h = hashlib.sha256()
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                h.update(chunk)
        return h.hexdigest()
    
    def _merkle_root(self, hashes):
        """构建Merkle根"""
        if not hashes:
            return None
        if len(hashes) == 1:
            return hashes[0]
        # 两两配对
        while len(hashes) > 1:
            new_level = []
            for i in range(0, len(hashes), 2):
                left = hashes[i]
                right = hashes[i+1] if i+1 < len(hashes) else hashes[i]
                combined = hashlib.sha256((left + right).encode()).hexdigest()
                new_level.append(combined)
            hashes = new_level
        return hashes[0]


if __name__ == "__main__":
    agent = LockerAgent()
    if len(sys.argv) > 1 and sys.argv[1] == "loop":
        agent.run_loop(interval=3)
    else:
        agent.run_once()
        print("锁档Agent单次执行完成")
