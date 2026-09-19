#!/usr/bin/env python3
"""
校验筛查Agent (Validator Agent)
负责天元法则校验、雄性化元素筛查、JSON合法性、目录完整性
DID-BR-000002 | Ω-TAN-7-001 | L0天元法则
"""
import os
import sys
import json
import re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent_base import AgentBase

class ValidatorAgent(AgentBase):
    def __init__(self):
        super().__init__(
            agent_id="validator-agent",
            agent_name="校验筛查Agent",
            task_type="VALIDATE"
        )
        # L0天元法则负面词库
        self.negative_words = [
            "白发", "white hair", "西方人", "western", "西方铠甲", "armor",
            "畸形", "deformed", "雄性化", "masculine", "外国人", "foreigner",
            "西方建筑", "western architecture"
        ]
        # 必须包含的东方元素
        self.required_elements = ["乌黑", "东方", "神女"]
    
    def execute(self, task):
        payload = task.get("payload", {})
        target_file = payload.get("file_to_validate") or payload.get("_output_file")
        
        self.log(f"开始校验: {target_file}")
        
        results = {
            "task_id": task["task_id"],
            "validated_at": __import__("datetime").datetime.now().isoformat(),
            "checks": {},
            "passed": True,
            "errors": [],
            "warnings": []
        }
        
        # 1. 文件存在性检查
        if target_file and os.path.exists(target_file):
            results["checks"]["file_exists"] = True
            with open(target_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 2. JSON合法性
            try:
                data = json.loads(content)
                results["checks"]["json_valid"] = True
            except json.JSONDecodeError as e:
                results["checks"]["json_valid"] = False
                results["errors"].append(f"JSON格式错误: {str(e)}")
                results["passed"] = False
            
            # 3. L0天元法则校验（雄性化元素零容忍）
            text_content = json.dumps(data, ensure_ascii=False) if isinstance(data, dict) else content
            for word in self.negative_words:
                if word.lower() in text_content.lower():
                    results["errors"].append(f"L0天元法则违规: 发现负面词 '{word}'")
                    results["passed"] = False
            results["checks"]["l0_compliance"] = len([e for e in results["errors"] if "L0" in e]) == 0
            
            # 4. 东方元素检查
            has_oriental = any(elem in text_content for elem in self.required_elements)
            results["checks"]["oriental_elements"] = has_oriental
            if not has_oriental:
                results["warnings"].append("未检测到明确的东方元素标识")
            
            # 5. 哈希预检（如果有sha256字段）
            if isinstance(data, dict) and "sha256" in data:
                results["checks"]["hash_field_present"] = True
            else:
                results["checks"]["hash_field_present"] = False
                results["warnings"].append("缺少sha256哈希字段，锁档阶段将自动补充")
        else:
            results["checks"]["file_exists"] = False
            results["errors"].append(f"待校验文件不存在: {target_file}")
            results["passed"] = False
        
        # 标记下一个状态
        if results["passed"]:
            task["next_status"] = "LOCK_REQUIRED"
            self.log(f"校验通过 ✅")
        else:
            self.log(f"校验失败 ❌: {results['errors']}")
            # 失败不进入锁档，直接标记失败
            task["next_status"] = None
        
        return results


if __name__ == "__main__":
    agent = ValidatorAgent()
    if len(sys.argv) > 1 and sys.argv[1] == "loop":
        agent.run_loop(interval=3)
    else:
        agent.run_once()
        print("校验Agent单次执行完成")
