import os
import json
from datetime import datetime

BASE = r"C:\Users\4906\.zongyuan-root\agents"

# 目录结构
dirs = [
    "queue/task_queue",
    "queue/in_progress",
    "queue/completed",
    "queue/failed",
    "checkpoint",
    "hooks",
    "config",
    "logs",
    "roles",
]

print("=" * 60)
print("P0-A 多Agent微服务化改造")
print("架构定义 + 目录结构创建")
print("=" * 60)

# 创建目录
for d in dirs:
    path = os.path.join(BASE, d)
    os.makedirs(path, exist_ok=True)
    print(f"  ✅ {d}/")

# 创建架构定义文件
architecture = {
    "system": "ZONGYUAN-ROOT Multi-Agent Microservice Architecture",
    "version": "v1.0",
    "did": "DID-BR-000002",
    "sovereign_root": "Ω-TAN-7-001",
    "created": datetime.now().isoformat(),
    "architecture": {
        "pattern": "文件消息队列 + 角色分离 + 事件驱动",
        "communication": "本地文件系统作为消息总线（task_queue目录）",
        "coordination": "无中心调度，各Agent自主消费任务，状态文件锁防冲突",
        "persistence": "所有业务状态落盘JSON，不依赖对话上下文",
        "recovery": "checkpoint断点续跑 + Git bundle冷备份"
    },
    "agents": [
        {
            "id": "producer-agent",
            "name": "量产Agent",
            "role": "产出分镜、关键帧、金句、提示词",
            "input_queue": "queue/task_queue/",
            "output_queue": "queue/task_queue/",
            "output_tag": "VALIDATE_REQUIRED",
            "capabilities": ["分镜生成", "关键帧描述", "旁白金句", "提示词工程"],
            "failure_mode": "产出不合格资产，由validator拦截"
        },
        {
            "id": "validator-agent",
            "name": "校验筛查Agent",
            "role": "天元法则校验、雄性化元素筛查、JSON合法性、目录完整性",
            "input_queue": "queue/task_queue/",
            "input_tag": "VALIDATE_REQUIRED",
            "output_queue_pass": "queue/task_queue/",
            "output_tag_pass": "LOCK_REQUIRED",
            "output_queue_fail": "queue/failed/",
            "capabilities": ["L0天元法则校验", "负面词筛查", "格式校验", "哈希预检"],
            "failure_mode": "漏检不合格资产，需双校验兜底"
        },
        {
            "id": "locker-agent",
            "name": "锁档Merkle Agent",
            "role": "SHA256计算、Merkle树构建、快照生成、eFuse熔断",
            "input_queue": "queue/task_queue/",
            "input_tag": "LOCK_REQUIRED",
            "output_queue": "queue/task_queue/",
            "output_tag": "SYNC_REQUIRED",
            "capabilities": ["SHA256", "Merkle-DAG", "快照打包", "eFuse熔断"],
            "failure_mode": "哈希计算错误，需对账校验"
        },
        {
            "id": "git-bridge-agent",
            "name": "Git桥接Agent",
            "role": "Git推送、云内核归档、飞书同步、多目标分发",
            "input_queue": "queue/task_queue/",
            "input_tag": "SYNC_REQUIRED",
            "output_queue": "queue/completed/",
            "capabilities": ["Git双仓推送", "云内核SCP", "飞书lark-cli", "多目标分发"],
            "failure_mode": "网络超时，需重试+退避"
        },
        {
            "id": "inspector-agent",
            "name": "漂移巡检Agent",
            "role": "Lv9稳态校验、Merkle基线比对、漂移检测、自愈触发",
            "trigger": "定时(cron) + 事件(锁档完成后)",
            "output": "巡检报告 + 告警日志",
            "capabilities": ["Merkle基线比对", "漂移检测", "自愈恢复", "异常停机保护"],
            "failure_mode": "误报漂移，需人工复核阈值"
        }
    ],
    "task_lifecycle": [
        "CREATED -> QUEUED -> IN_PROGRESS -> VALIDATE_REQUIRED -> LOCK_REQUIRED -> SYNC_REQUIRED -> COMPLETED",
        "任意阶段失败 -> FAILED (隔离到error_pool，不污染主基线)"
    ],
    "queue_protocol": {
        "task_file_format": "task_{timestamp}_{agent_id}_{task_id}.json",
        "required_fields": ["task_id", "type", "payload", "status", "created_at", "created_by"],
        "status_transitions": {
            "PENDING": "等待消费",
            "IN_PROGRESS": "处理中（加锁）",
            "VALIDATE_REQUIRED": "待校验",
            "LOCK_REQUIRED": "待锁档",
            "SYNC_REQUIRED": "待同步",
            "COMPLETED": "已完成",
            "FAILED": "失败（已隔离）"
        }
    },
    "pre_commit_hooks": [
        "天元法则校验（雄性化元素零容忍）",
        "JSON格式合法性校验",
        "SHA256哈希完整性校验",
        "目录结构完整性校验",
        "密钥泄露扫描（禁止提交.env/key/pem）"
    ]
}

arch_path = os.path.join(BASE, "config", "multi_agent_architecture.json")
with open(arch_path, 'w', encoding='utf-8') as f:
    json.dump(architecture, f, ensure_ascii=False, indent=2)
print(f"\n✅ 架构定义: config/multi_agent_architecture.json")

# 创建任务队列协议文件
protocol = {
    "protocol_version": "v1.0",
    "queue_base": "agents/queue/",
    "task_schema": {
        "task_id": "唯一任务ID（UUID）",
        "type": "任务类型（PRODUCE/VALIDATE/LOCK/SYNC/INSPECT）",
        "payload": "任务负载（文件路径/参数/元数据）",
        "status": "PENDING/IN_PROGRESS/VALIDATE_REQUIRED/LOCK_REQUIRED/SYNC_REQUIRED/COMPLETED/FAILED",
        "priority": "P0/P1/P2/P3",
        "created_at": "创建时间ISO8601",
        "created_by": "创建者Agent ID",
        "assigned_to": "分配给哪个Agent",
        "attempts": "重试次数",
        "max_attempts": "最大重试次数（默认3）",
        "checkpoint": "断点续跑快照路径",
        "result": "执行结果摘要",
        "error": "错误信息（失败时）"
    },
    "lock_mechanism": "任务被消费时重命名为 .lock 文件，完成后移到completed或failed",
    "retry_policy": "失败后指数退避（1s/2s/4s），最多3次，超过移到failed"
}

proto_path = os.path.join(BASE, "config", "queue_protocol.json")
with open(proto_path, 'w', encoding='utf-8') as f:
    json.dump(protocol, f, ensure_ascii=False, indent=2)
print(f"✅ 队列协议: config/queue_protocol.json")

print("\n" + "=" * 60)
print("架构定义完成，5个Agent角色已定义")
print("=" * 60)
