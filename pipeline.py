#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
短剧生产流水线 v1.1 · 本地实例版
七阶段：剧本 → 关键帧 → 视频 → 音频 → 合流 → 管理 → 归档
免费优先：本地 edge-tts + ffmpeg + 免费图像/视频额度
Ω₀⊂⊙∞⊂Ω ｜ DID-BR-000002 ｜ ZONGYUAN-ROOT
"""
import os, json, subprocess, hashlib, datetime, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA = os.path.join(ROOT, "media-library", "pipeline")

def log(stage, msg):
    print(f"[{datetime.datetime.now():%H:%M:%S}] [{stage}] {msg}")

def run(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout, r.stderr

def stage_audio(project, text, voice="zh-CN-XiaoxiaoNeural"):
    d = os.path.join(MEDIA, project)
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, "audio.mp3")
    code, _, err = run(f'edge-tts --voice {voice} --text "{text}" --write-media {out}')
    if code == 0 and os.path.exists(out):
        log("audio", f"✅ 配音完成 {out} ({os.path.getsize(out)//1024}KB)")
        return out
    log("audio", f"❌ {err[:200]}")
    return None

def stage_merge(project, image, audio):
    d = os.path.join(MEDIA, project)
    out = os.path.join(d, "final.mp4")
    # 图片+音频合成视频（本地 ffmpeg，零额度）
    code, _, err = run(
        f'ffmpeg -y -loop 1 -i "{image}" -i "{audio}" '
        f'-c:v libx264 -tune stillimage -c:a aac -b:a 192k '
        f'-pix_fmt yuv420p -shortest {out}')
    if code == 0 and os.path.exists(out):
        log("merge", f"✅ 合流完成 {out} ({os.path.getsize(out)//1024}KB)")
        return out
    log("merge", f"❌ {err[:200]}")
    return None

def stage_archive(project, artifacts):
    d = os.path.join(MEDIA, project)
    manifest = {"project": project, "artifacts": artifacts,
                "did": "DID-BR-000002", "trace": "Ω₀⊂⊙∞⊂Ω",
                "time": datetime.datetime.now().isoformat()}
    # Merkle
    h = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    manifest["merkle"] = h
    mp = os.path.join(d, "manifest.json")
    with open(mp, "w") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    log("archive", f"✅ 归档完成 Merkle={h[:16]}  {mp}")
    return mp

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    project = sys.argv[2] if len(sys.argv) > 2 else "test-closure"
    if mode == "audio":
        text = sys.argv[3] if len(sys.argv) > 3 else "昆仑洞天，太阴月神降临。"
        stage_audio(project, text)
    elif mode == "merge":
        image = sys.argv[3]; audio = sys.argv[4]
        stage_merge(project, image, audio)
    elif mode == "archive":
        stage_archive(project, sys.argv[3:] or [])
    else:
        log("status", f"流水线就绪 root={ROOT} media={MEDIA}")
