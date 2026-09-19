#!/usr/bin/env python3
"""
pre-commit Git钩子
提交前自动执行：天元法则校验、JSON合法性、密钥泄露扫描
不合格直接阻止提交
DID-BR-000002 | Ω-TAN-7-001 | L0天元法则
"""
import os
import sys
import json
import re
import subprocess
from datetime import datetime

# 负面词库（L0天元法则，零容忍）
NEGATIVE_WORDS = [
    "白发", "white hair", "西方人", "western", "西方铠甲", "armor",
    "畸形", "deformed", "雄性化", "masculine", "外国人", "foreigner",
    "西方建筑", "western architecture", "白人", "caucasian"
]

# 禁止提交的文件模式
FORBIDDEN_FILES = [
    r"\.env$", r"\.key$", r"\.pem$", r"\.p12$", r"\.pfx$",
    r"id_rsa$", r"id_ed25519$", r"\.secret$", r"credentials\.json$"
]

# 密钥泄露正则
SECRET_PATTERNS = [
    r"AKIA[0-9A-Z]{16}",  # AWS Access Key
    r"sk-[a-zA-Z0-9]{20,}",  # OpenAI Key
    r"ghp_[a-zA-Z0-9]{36}",  # GitHub Token
    r"xox[baprs]-[a-zA-Z0-9-]{10,}",  # Slack Token
    r"-----BEGIN (RSA |EC |DSA )?PRIVATE KEY-----"  # 私钥
]

def get_staged_files():
    """获取暂存区文件列表"""
    try:
        r = subprocess.run(["git", "diff", "--cached", "--name-only"], 
                          capture_output=True, text=True, timeout=10)
        return [f.strip() for f in r.stdout.split('\n') if f.strip()]
    except:
        return []

def check_file_content(filepath):
    """检查单个文件内容"""
    errors = []
    warnings = []
    
    if not os.path.exists(filepath):
        return errors, warnings
    
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
    except:
        return errors, warnings
    
    # 1. 负面词检查（L0天元法则）
    for word in NEGATIVE_WORDS:
        if word.lower() in content.lower():
            errors.append(f"L0天元法则违规: 发现负面词 '{word}'")
    
    # 2. JSON合法性检查
    if filepath.endswith('.json'):
        try:
            json.loads(content)
        except json.JSONDecodeError as e:
            errors.append(f"JSON格式错误: {str(e)[:80]}")
    
    # 3. 密钥泄露扫描
    for pattern in SECRET_PATTERNS:
        matches = re.findall(pattern, content)
        if matches:
            errors.append(f"密钥泄露: 匹配到 {pattern[:20]}... (共{len(matches)}处)")
    
    return errors, warnings

def main():
    print("=" * 60)
    print("ZONGYUAN-ROOT pre-commit 合规筛查")
    print(f"DID-BR-000002 | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    staged = get_staged_files()
    if not staged:
        print("⚠️ 没有暂存文件，跳过检查")
        sys.exit(0)
    
    print(f"\n待检查文件: {len(staged)} 个")
    
    all_errors = []
    all_warnings = []
    
    for filepath in staged:
        # 检查禁止提交的文件
        for pattern in FORBIDDEN_FILES:
            if re.search(pattern, filepath, re.IGNORECASE):
                all_errors.append(f"禁止提交敏感文件: {filepath}")
                break
        
        # 检查文件内容
        errors, warnings = check_file_content(filepath)
        for e in errors:
            all_errors.append(f"[{filepath}] {e}")
        for w in warnings:
            all_warnings.append(f"[{filepath}] {w}")
    
    # 输出结果
    if all_warnings:
        print(f"\n⚠️ 警告 ({len(all_warnings)}):")
        for w in all_warnings[:10]:
            print(f"  - {w}")
    
    if all_errors:
        print(f"\n❌ 合规检查失败 ({len(all_errors)} 个错误):")
        for e in all_errors:
            print(f"  - {e}")
        print(f"\n提交被阻止。请修复上述问题后重新提交。")
        print("=" * 60)
        sys.exit(1)
    else:
        print(f"\n✅ 合规检查通过")
        print(f"  - L0天元法则: PASS")
        print(f"  - JSON合法性: PASS")
        print(f"  - 密钥泄露: PASS")
        print(f"  - 文件类型: PASS")
        print("=" * 60)
        sys.exit(0)

if __name__ == "__main__":
    main()
