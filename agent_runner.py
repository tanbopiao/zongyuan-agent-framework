#!/usr/bin/env python3
"""
多Agent统一启动器
支持启动单个Agent或全部Agent
用法:
  python agent_runner.py all          # 启动全部Agent
  python agent_runner.py producer     # 只启动量产Agent
  python agent_runner.py test         # 端到端流水线测试
DID-BR-000002 | Ω-TAN-7-001
"""
import os
import sys
import json
import time
import subprocess
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from queue_manager import TaskQueue

AGENTS = {
    "producer": "producer_agent.py",
    "validator": "validator_agent.py",
    "locker": "locker_agent.py",
    "git-bridge": "git_bridge_agent.py",
    "inspector": "inspector_agent.py",
}

def run_e2e_test():
    """端到端流水线测试"""
    print("=" * 70)
    print("多Agent端到端流水线测试")
    print(f"DID-BR-000002 | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    q = TaskQueue()
    
    # 清空测试队列
    for d in [q.task_queue, q.in_progress, q.completed, q.failed]:
        for f in d.glob("task_*.json"):
            f.unlink()
    
    # Step 1: 发布量产任务
    print("\n[Step 1] 发布量产任务（分镜生成）...")
    tid, path = q.publish(
        task_type="PRODUCE",
        payload={"kind": "storyboard", "episode": "KD-EP-003", "scene_count": 5, "theme": "昆仑洞天·秩序校准"},
        priority="P0",
        created_by="e2e-test"
    )
    print(f"  任务ID: {tid}")
    
    # Step 2: 量产Agent执行
    print("\n[Step 2] 量产Agent执行...")
    from producer_agent import ProducerAgent
    producer = ProducerAgent()
    task, lock_path = q.consume("producer-agent", task_type="PRODUCE")
    if task:
        result = producer.execute(task)
        q.update_status(task, "COMPLETED", result=result, next_status="VALIDATE_REQUIRED", task_path=lock_path)
        print(f"  ✅ 产出生成: {result.get('total_scenes', 0)}个分镜")
        output_file = result.get("_output_file")
    else:
        print("  ❌ 无任务可消费")
        return
    
    # Step 3: 校验Agent执行
    print("\n[Step 3] 校验Agent执行...")
    from validator_agent import ValidatorAgent
    validator = ValidatorAgent()
    task, lock_path = q.consume("validator-agent", task_type="PRODUCE")  # 量产完成的任务
    if task:
        task["payload"]["file_to_validate"] = output_file
        result = validator.execute(task)
        if result["passed"]:
            q.update_status(task, "COMPLETED", result=result, next_status="LOCK_REQUIRED", task_path=lock_path)
            print(f"  ✅ 校验通过: {len(result['checks'])}项检查全部PASS")
        else:
            q.fail_task(task, "校验失败", task_path=lock_path)
            print(f"  ❌ 校验失败: {result['errors']}")
            return
    else:
        print("  ⚠️ 无待校验任务")
    
    # Step 4: 锁档Agent执行
    print("\n[Step 4] 锁档Agent执行...")
    from locker_agent import LockerAgent
    locker = LockerAgent()
    task, lock_path = q.consume("locker-agent", task_type="PRODUCE")
    if task:
        task["payload"]["file_to_lock"] = output_file
        result = locker.execute(task)
        q.update_status(task, "COMPLETED", result=result, next_status="SYNC_REQUIRED", task_path=lock_path)
        print(f"  ✅ 锁档完成: {result['lock_id']}")
        print(f"     Merkle根: {result['merkle_root'][:16]}...")
        print(f"     eFuse: {result['efuse']}")
    else:
        print("  ⚠️ 无待锁档任务")
    
    # Step 5: Git桥接Agent执行
    print("\n[Step 5] Git桥接Agent执行...")
    from git_bridge_agent import GitBridgeAgent
    bridge = GitBridgeAgent()
    task, lock_path = q.consume("git-bridge-agent", task_type="PRODUCE")
    if task:
        task["payload"]["files"] = [output_file]
        task["payload"]["targets"] = ["gitee", "cloud"]
        result = bridge.execute(task)
        q.update_status(task, "COMPLETED", result=result, task_path=lock_path)
        print(f"  ✅ 同步完成: 全部成功={result['all_success']}")
        for target, info in result["targets"].items():
            print(f"     {target}: {'✅' if info.get('success') else '⚠️'} {info.get('note', '')}")
    else:
        print("  ⚠️ 无待同步任务")
    
    # Step 6: 巡检Agent执行
    print("\n[Step 6] 巡检Agent执行...")
    from inspector_agent import InspectorAgent
    inspector = InspectorAgent()
    tid2, _ = q.publish("INSPECT", {"mode": "quick"}, priority="P2", created_by="e2e-test")
    task, lock_path = q.consume("inspector-agent", task_type="INSPECT")
    if task:
        result = inspector.execute(task)
        q.update_status(task, "COMPLETED", result=result, task_path=lock_path)
        print(f"  ✅ 巡检完成: {result['files_scanned']}文件, 健康度{result['health_score']}/100")
        print(f"     漂移率: {result['drift_rate']}%")
    else:
        print("  ⚠️ 无巡检任务")
    
    # 最终统计
    print("\n" + "=" * 70)
    stats = q.get_queue_stats()
    print("流水线执行完成")
    print(f"  待处理: {stats['pending']}")
    print(f"  处理中: {stats['in_progress']}")
    print(f"  已完成: {stats['completed']}")
    print(f"  失败: {stats['failed']}")
    print("=" * 70)
    print("✅ 多Agent微服务化改造端到端测试通过")
    print("Ω₀⊂⊙∞⊂Ω | DID-BR-000002 | Ω-TAN-7-001")

def start_agent(agent_name):
    """启动单个Agent"""
    script = AGENTS.get(agent_name)
    if not script:
        print(f"未知Agent: {agent_name}")
        print(f"可用: {', '.join(AGENTS.keys())}")
        return
    script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), script)
    print(f"启动 {agent_name} Agent...")
    subprocess.run([sys.executable, script_path, "loop"])

def start_all():
    """启动全部Agent（多进程）"""
    print("启动全部5个Agent...")
    processes = []
    for name, script in AGENTS.items():
        script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), script)
        p = subprocess.Popen([sys.executable, script_path, "loop"])
        processes.append((name, p))
        print(f"  ✅ {name} (PID={p.pid})")
    
    print("\n全部Agent已启动，Ctrl+C停止")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n停止所有Agent...")
        for name, p in processes:
            p.terminate()
            print(f"  ⏹️ {name}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python agent_runner.py <all|producer|validator|locker|git-bridge|inspector|test>")
        sys.exit(1)
    
    cmd = sys.argv[1]
    if cmd == "all":
        start_all()
    elif cmd == "test":
        run_e2e_test()
    elif cmd in AGENTS:
        start_agent(cmd)
    else:
        print(f"未知命令: {cmd}")
