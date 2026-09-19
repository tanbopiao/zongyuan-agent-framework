#!/usr/bin/env python3
"""
ZONGYUAN-ROOT Agent基类
所有Agent的公共基础：队列消费、日志、检查点、错误处理
DID-BR-000002 | Ω-TAN-7-001
"""
import os
import sys
import json
import time
import logging
from datetime import datetime
from pathlib import Path

# 添加当前目录到path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from queue_manager import TaskQueue, CheckpointManager

class AgentBase:
    """Agent基类"""
    
    def __init__(self, agent_id, agent_name, task_type=None):
        self.agent_id = agent_id
        self.agent_name = agent_name
        self.task_type = task_type
        
        # 初始化队列和检查点
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.queue = TaskQueue(os.path.join(base_dir, "queue"))
        self.checkpoint = CheckpointManager(os.path.join(base_dir, "checkpoint"))
        
        # 日志
        log_dir = os.path.join(base_dir, "logs")
        os.makedirs(log_dir, exist_ok=True)
        self.logger = logging.getLogger(agent_id)
        self.logger.setLevel(logging.INFO)
        fh = logging.FileHandler(os.path.join(log_dir, f"{agent_id}.log"), encoding='utf-8')
        fh.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
        self.logger.addHandler(fh)
        # 控制台输出
        ch = logging.StreamHandler()
        ch.setFormatter(logging.Formatter('%(asctime)s [%(name)s] %(message)s', datefmt='%H:%M:%S'))
        self.logger.addHandler(ch)
        
        self.running = True
    
    def execute(self, task):
        """执行任务（子类重写）"""
        raise NotImplementedError("子类必须实现execute方法")
    
    def run_once(self):
        """执行一次任务循环"""
        # 消费任务
        task, lock_path = self.queue.consume(self.agent_id, task_type=self.task_type)
        
        if not task:
            return False
        
        self.logger.info(f"开始执行任务 {task['task_id']} type={task['type']}")
        
        try:
            # 检查是否有断点
            cp = self.checkpoint.load(task['task_id'])
            if cp:
                self.logger.info(f"发现断点，从阶段 {cp['stage']} 恢复")
            
            # 执行
            result = self.execute(task)
            
            # 完成
            next_status = task.get("next_status")
            self.queue.update_status(task, "COMPLETED", result=result, 
                                      next_status=next_status, task_path=lock_path)
            self.logger.info(f"任务完成 {task['task_id']}")
            return True
            
        except Exception as e:
            self.logger.error(f"任务失败 {task['task_id']}: {str(e)}")
            self.queue.fail_task(task, str(e), task_path=lock_path)
            return False
    
    def run_loop(self, interval=5, max_iterations=None):
        """持续运行循环"""
        self.logger.info(f"{self.agent_name} 启动，轮询间隔={interval}s")
        iteration = 0
        
        while self.running:
            try:
                had_task = self.run_once()
                if not had_task:
                    time.sleep(interval)
                
                iteration += 1
                if max_iterations and iteration >= max_iterations:
                    break
                    
            except KeyboardInterrupt:
                self.logger.info("收到中断信号，停止")
                break
            except Exception as e:
                self.logger.error(f"循环异常: {str(e)}")
                time.sleep(interval)
        
        self.logger.info(f"{self.agent_name} 停止")
    
    def stop(self):
        """停止Agent"""
        self.running = False
    
    def log(self, msg, level="info"):
        """日志记录"""
        getattr(self.logger, level)(msg)
