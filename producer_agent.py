#!/usr/bin/env python3
"""
量产Agent (Producer Agent)
负责产出分镜、关键帧、金句、提示词
DID-BR-000002 | Ω-TAN-7-001
"""
import os
import sys
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent_base import AgentBase

class ProducerAgent(AgentBase):
    def __init__(self):
        super().__init__(
            agent_id="producer-agent",
            agent_name="量产Agent",
            task_type="PRODUCE"
        )
        self.output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kunlun-assets", "produced")
        os.makedirs(self.output_dir, exist_ok=True)
    
    def execute(self, task):
        payload = task.get("payload", {})
        task_kind = payload.get("kind", "storyboard")  # storyboard/keyframe/quote/prompt
        
        self.log(f"开始量产: {task_kind}")
        
        if task_kind == "storyboard":
            result = self._produce_storyboard(payload)
        elif task_kind == "keyframe":
            result = self._produce_keyframe(payload)
        elif task_kind == "quote":
            result = self._produce_quote(payload)
        elif task_kind == "prompt":
            result = self._produce_prompt(payload)
        else:
            result = {"error": f"未知量产类型: {task_kind}"}
        
        # 标记需要校验
        task["next_status"] = "VALIDATE_REQUIRED"
        
        # 保存产出
        output_file = os.path.join(self.output_dir, f"{task['task_id']}_{task_kind}.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        result["_output_file"] = output_file
        return result
    
    def _produce_storyboard(self, payload):
        """生成分镜"""
        episode = payload.get("episode", "EP-001")
        scene_count = payload.get("scene_count", 5)
        storyboard = []
        for i in range(1, scene_count + 1):
            storyboard.append({
                "scene": f"S{i:02d}",
                "duration": "10s",
                "emotion": ["铺垫", "发展", "爆点", "转折", "收尾"][min(i-1, 4)],
                "description": f"第{i}镜：{payload.get('theme', '昆仑洞天')}场景",
                "characters": payload.get("characters", ["太阴月神"])
            })
        return {"episode": episode, "storyboard": storyboard, "total_scenes": scene_count}
    
    def _produce_keyframe(self, payload):
        """生成关键帧描述"""
        return {
            "keyframe_id": f"KF-{payload.get('scene', 'S01')}",
            "visual_prompt": "纯东方神女，乌黑长发，九头身，青黑长裙，玄鸟图腾，霞光轮廓光",
            "style": "UE5.7光追，Portra400胶片质感，9:16竖屏",
            "negative_prompt": "白发，西方铠甲，畸形肢体，雄性化元素，外国人"
        }
    
    def _produce_quote(self, payload):
        """生成旁白金句"""
        quotes = [
            "天元初判，阴阳分立，雌雄纯一，秩序永恒。",
            "玄鸟降世，天书启封，剑指苍穹，万法归一。",
            "太阴照世，月神临凡，昆仑洞天，真相渐显。"
        ]
        return {"quotes": quotes[:payload.get("count", 3)]}
    
    def _produce_prompt(self, payload):
        """生成提示词"""
        return {
            "prompt": f"纯东方神女{payload.get('character', '太阴月神')}，乌黑长发及腰，九头身体态，青黑长裙，玄鸟图腾纹章，手持天书与剑，强烈轮廓光，霞光万道，UE5.7光追，Portra400胶片质感，8K超清，9:16竖屏构图",
            "negative_prompt": "白发，西方人，西方建筑，西方铠甲，畸形肢体，性别特征混杂，雄性化元素",
            "parameters": {"aspect_ratio": "9:16", "quality": "8K", "style": "东方神话"}
        }


if __name__ == "__main__":
    agent = ProducerAgent()
    if len(sys.argv) > 1 and sys.argv[1] == "loop":
        agent.run_loop(interval=3)
    else:
        # 单次执行测试
        agent.run_once()
        print("量产Agent单次执行完成")
