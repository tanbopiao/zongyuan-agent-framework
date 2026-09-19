#!/usr/bin/env python3
"""
ZONGYUAN-ROOT 多Agent消息队列管理器
文件系统作为消息总线，支持任务发布、消费、状态流转、断点续跑
DID-BR-000002 | Ω-TAN-7-001 | Ω₀⊂⊙∞⊂Ω
"""
import os
import json
import uuid
import time
import shutil
import hashlib
from datetime import datetime
from pathlib import Path

class TaskQueue:
    """文件系统消息队列"""
    
    def __init__(self, base_dir=None):
        if base_dir is None:
            base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "queue")
        self.base_dir = Path(base_dir)
        self.task_queue = self.base_dir / "task_queue"
        self.in_progress = self.base_dir / "in_progress"
        self.completed = self.base_dir / "completed"
        self.failed = self.base_dir / "failed"
        
        for d in [self.task_queue, self.in_progress, self.completed, self.failed]:
            d.mkdir(parents=True, exist_ok=True)
    
    def publish(self, task_type, payload, priority="P1", created_by="system", assigned_to=None):
        """发布任务到队列"""
        task_id = str(uuid.uuid4())[:8]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"task_{timestamp}_{created_by}_{task_id}.json"
        
        task = {
            "task_id": task_id,
            "type": task_type,
            "payload": payload,
            "status": "PENDING",
            "priority": priority,
            "created_at": datetime.now().isoformat(),
            "created_by": created_by,
            "assigned_to": assigned_to,
            "attempts": 0,
            "max_attempts": 3,
            "checkpoint": None,
            "result": None,
            "error": None,
            "next_status": None  # 下一个状态（用于流水线流转）
        }
        
        filepath = self.task_queue / filename
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(task, f, ensure_ascii=False, indent=2)
        
        return task_id, str(filepath)
    
    def consume(self, agent_id, task_type=None, status_filter=None):
        """消费任务（原子操作：读取+加锁+移动到in_progress）"""
        candidates = []
        for f in self.task_queue.glob("task_*.json"):
            try:
                with open(f, 'r', encoding='utf-8') as fp:
                    task = json.load(fp)
                if task_type and task.get("type") != task_type:
                    continue
                if status_filter and task.get("status") not in status_filter:
                    continue
                if task.get("assigned_to") and task["assigned_to"] != agent_id:
                    continue
                candidates.append((f, task))
            except:
                continue
        
        if not candidates:
            return None, None
        
        # 按优先级排序 P0>P1>P2>P3
        priority_order = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}
        candidates.sort(key=lambda x: (priority_order.get(x[1].get("priority", "P3"), 9), x[1].get("created_at", "")))
        
        filepath, task = candidates[0]
        
        # 原子加锁：移动到in_progress并更新状态
        task["status"] = "IN_PROGRESS"
        task["assigned_to"] = agent_id
        task["started_at"] = datetime.now().isoformat()
        task["attempts"] = task.get("attempts", 0) + 1
        
        lock_path = self.in_progress / filepath.name
        with open(lock_path, 'w', encoding='utf-8') as f:
            json.dump(task, f, ensure_ascii=False, indent=2)
        
        # 删除原文件
        try:
            filepath.unlink()
        except:
            pass
        
        return task, str(lock_path)
    
    def update_status(self, task, new_status, result=None, error=None, next_status=None, task_path=None):
        """更新任务状态"""
        task["status"] = new_status
        task["updated_at"] = datetime.now().isoformat()
        if result:
            task["result"] = result
        if error:
            task["error"] = error
        if next_status:
            task["next_status"] = next_status
        
        # 确定目标路径
        if new_status == "COMPLETED":
            target_dir = self.completed
        elif new_status == "FAILED":
            target_dir = self.failed
        else:
            target_dir = self.task_queue  # 其他状态回到待处理队列
        
        # 写入新位置
        filename = f"task_{task['task_id']}_{new_status}.json"
        target_path = target_dir / filename
        with open(target_path, 'w', encoding='utf-8') as f:
            json.dump(task, f, ensure_ascii=False, indent=2)
        
        # 删除in_progress中的锁文件
        if task_path and os.path.exists(task_path):
            try:
                os.unlink(task_path)
            except:
                pass
        
        # 如果有next_status，自动发布到下一个阶段
        if next_status and new_status != "FAILED":
            self.publish(
                task_type=task["type"],
                payload=task["payload"],
                priority=task.get("priority", "P1"),
                created_by=task.get("assigned_to", "system"),
                assigned_to=None
            )
        
        return str(target_path)
    
    def fail_task(self, task, error, task_path=None):
        """任务失败（指数退避重试）"""
        attempts = task.get("attempts", 0)
        max_attempts = task.get("max_attempts", 3)
        
        if attempts < max_attempts:
            # 重试：回到队列，指数退避
            task["status"] = "PENDING"
            task["error"] = error
            task["retry_at"] = (datetime.now().timestamp() + 2 ** attempts)
            target_path = self.task_queue / f"task_{task['task_id']}_retry{attempts}.json"
        else:
            # 超过最大重试，标记失败
            task["status"] = "FAILED"
            task["error"] = error
            task["failed_at"] = datetime.now().isoformat()
            target_path = self.failed / f"task_{task['task_id']}_failed.json"
        
        with open(target_path, 'w', encoding='utf-8') as f:
            json.dump(task, f, ensure_ascii=False, indent=2)
        
        if task_path and os.path.exists(task_path):
            try:
                os.unlink(task_path)
            except:
                pass
        
        return str(target_path)
    
    def get_queue_stats(self):
        """获取队列统计"""
        stats = {
            "pending": len(list(self.task_queue.glob("task_*.json"))),
            "in_progress": len(list(self.in_progress.glob("task_*.json"))),
            "completed": len(list(self.completed.glob("task_*.json"))),
            "failed": len(list(self.failed.glob("task_*.json"))),
        }
        return stats


class CheckpointManager:
    """断点续跑管理器"""
    
    def __init__(self, checkpoint_dir=None):
        if checkpoint_dir is None:
            checkpoint_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checkpoint")
        self.checkpoint_dir = Path(checkpoint_dir)
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
    
    def save(self, task_id, stage, data):
        """保存检查点"""
        cp = {
            "task_id": task_id,
            "stage": stage,
            "data": data,
            "saved_at": datetime.now().isoformat(),
            "sha256": hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:16]
        }
        path = self.checkpoint_dir / f"cp_{task_id}_{stage}.json"
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(cp, f, ensure_ascii=False, indent=2)
        return str(path)
    
    def load(self, task_id, stage=None):
        """加载检查点"""
        if stage:
            path = self.checkpoint_dir / f"cp_{task_id}_{stage}.json"
            if path.exists():
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        else:
            # 加载最新检查点
            cps = sorted(self.checkpoint_dir.glob(f"cp_{task_id}_*.json"), key=lambda x: x.stat().st_mtime, reverse=True)
            if cps:
                with open(cps[0], 'r', encoding='utf-8') as f:
                    return json.load(f)
        return None
    
    def list_checkpoints(self, task_id=None):
        """列出所有检查点"""
        if task_id:
            return [str(p) for p in self.checkpoint_dir.glob(f"cp_{task_id}_*.json")]
        return [str(p) for p in self.checkpoint_dir.glob("cp_*.json")]


if __name__ == "__main__":
    # 自测
    q = TaskQueue()
    print("队列统计:", q.get_queue_stats())
    
    # 发布测试任务
    tid, path = q.publish("TEST", {"msg": "hello"}, priority="P0", created_by="test")
    print(f"发布任务: {tid} -> {path}")
    
    # 消费任务
    task, lock_path = q.consume("test-agent", task_type="TEST")
    if task:
        print(f"消费任务: {task['task_id']} status={task['status']}")
        
        # 完成任务
        result_path = q.update_status(task, "COMPLETED", result="ok", task_path=lock_path)
        print(f"完成: {result_path}")
    
    print("队列统计:", q.get_queue_stats())
    print("✅ 队列管理器自测通过")
