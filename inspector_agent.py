#!/usr/bin/env python3
"""
漂移巡检Agent (Inspector Agent)
负责Lv9稳态校验、Merkle基线比对、漂移检测、自愈触发
DID-BR-000002 | Ω-TAN-7-001 | Lv9稳态
"""
import os
import sys
import json
import hashlib
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent_base import AgentBase

class InspectorAgent(AgentBase):
    def __init__(self):
        super().__init__(
            agent_id="inspector-agent",
            agent_name="漂移巡检Agent",
            task_type="INSPECT"
        )
        self.baseline_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checkpoint", "merkle_baseline.json")
        self.report_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "reports")
        os.makedirs(self.report_dir, exist_ok=True)
    
    def execute(self, task):
        payload = task.get("payload", {})
        scan_dir = payload.get("scan_dir", os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        mode = payload.get("mode", "full")  # full/quick/drift
        
        self.log(f"开始巡检: mode={mode} dir={scan_dir}")
        
        report = {
            "inspect_id": f"INSPECT-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "inspected_at": datetime.now().isoformat(),
            "mode": mode,
            "did": "DID-BR-000002",
            "files_scanned": 0,
            "files_changed": 0,
            "files_missing": 0,
            "drift_detected": False,
            "drift_rate": 0.0,
            "health_score": 100,
            "baseline_match": True,
            "changed_files": [],
            "missing_files": [],
            "new_files": [],
            "self_heal_triggered": False,
            "self_heal_result": None
        }
        
        # 1. 扫描目录计算当前Merkle根
        current_hashes = {}
        for root, dirs, files in os.walk(scan_dir):
            # 跳过.git和queue目录
            if '.git' in root or 'queue' in root or '__pycache__' in root:
                continue
            for f in files:
                if f.endswith(('.pyc', '.lock')):
                    continue
                filepath = os.path.join(root, f)
                try:
                    rel_path = os.path.relpath(filepath, scan_dir)
                    current_hashes[rel_path] = self._sha256_file(filepath)
                    report["files_scanned"] += 1
                except:
                    pass
        
        # 2. 加载基线比对
        if os.path.exists(self.baseline_file):
            with open(self.baseline_file, 'r', encoding='utf-8') as f:
                baseline = json.load(f)
            baseline_hashes = baseline.get("file_hashes", {})
            
            # 比对
            for path, h in current_hashes.items():
                if path in baseline_hashes:
                    if baseline_hashes[path] != h:
                        report["changed_files"].append(path)
                        report["files_changed"] += 1
                else:
                    report["new_files"].append(path)
            
            for path in baseline_hashes:
                if path not in current_hashes:
                    report["missing_files"].append(path)
                    report["files_missing"] += 1
            
            # 漂移率
            total = len(baseline_hashes) if baseline_hashes else 1
            report["drift_rate"] = round((report["files_changed"] + report["files_missing"]) / total * 100, 2)
            report["drift_detected"] = report["drift_rate"] > 1.0
            report["baseline_match"] = not report["drift_detected"]
            report["health_score"] = max(0, 100 - report["drift_rate"] * 10)
        else:
            # 首次运行，建立基线
            self._save_baseline(current_hashes)
            report["baseline_created"] = True
        
        # 3. 自愈逻辑
        if report["drift_detected"] and payload.get("auto_heal", False):
            report["self_heal_triggered"] = True
            report["self_heal_result"] = self._attempt_self_heal(report)
        
        # 4. 如果巡检通过且是full模式，更新基线
        if not report["drift_detected"] and mode == "full":
            self._save_baseline(current_hashes)
        
        # 保存报告
        report_file = os.path.join(self.report_dir, f"{report['inspect_id']}.json")
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        report["_report_file"] = report_file
        task["next_status"] = None
        
        status = "✅ 稳态正常" if not report["drift_detected"] else f"⚠️ 漂移率{report['drift_rate']}%"
        self.log(f"巡检完成: {report['files_scanned']}文件 {status}")
        return report
    
    def _sha256_file(self, filepath):
        h = hashlib.sha256()
        try:
            with open(filepath, 'rb') as f:
                for chunk in iter(lambda: f.read(8192), b''):
                    h.update(chunk)
        except:
            pass
        return h.hexdigest()
    
    def _save_baseline(self, file_hashes):
        """保存Merkle基线"""
        baseline = {
            "created_at": datetime.now().isoformat(),
            "file_count": len(file_hashes),
            "file_hashes": file_hashes,
            "did": "DID-BR-000002"
        }
        with open(self.baseline_file, 'w', encoding='utf-8') as f:
            json.dump(baseline, f, ensure_ascii=False, indent=2)
    
    def _attempt_self_heal(self, report):
        """尝试自愈（从Git恢复）"""
        try:
            # 简化版：记录自愈尝试
            return {
                "attempted": True,
                "method": "git restore",
                "recovered_files": 0,
                "note": "需集成Git bundle恢复逻辑"
            }
        except Exception as e:
            return {"attempted": True, "error": str(e)}


if __name__ == "__main__":
    agent = InspectorAgent()
    if len(sys.argv) > 1 and sys.argv[1] == "loop":
        agent.run_loop(interval=300)  # 5分钟巡检一次
    else:
        agent.run_once()
        print("巡检Agent单次执行完成")
