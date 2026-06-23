"""
声音克隆工具 — 阿里云百炼 CosyVoice + OSS
=======================================
用法:
  1. 先录制 10~20 秒你的语音（安静环境，清晰说话）
  2. 把音频文件放到 demo-server 目录下
  3. 运行:  python clone_voice.py 你的音频文件.wav

流程:
  本地音频 → 上传 OSS → 调用百炼声音克隆 API → 获取音色 ID

音色 ID 会自动写入 .env 文件，重启服务即可生效！
"""

import os, sys, json, uuid, time
from pathlib import Path

# ─── 配置（自动读取 .env） ──────────────────────────────────
from dotenv import load_dotenv
env_path = Path(__file__).parent / '.env'
load_dotenv(str(env_path))

ALIYUN_AK_ID     = os.getenv("ALIYUN_ACCESS_KEY_ID", "")
ALIYUN_AK_SECRET = os.getenv("ALIYUN_ACCESS_KEY_SECRET", "")
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY", "")
OSS_BUCKET_PREFIX = "nainai-voice"  # 自动追加随机后缀，确保全局唯一
OSS_REGION = "cn-shanghai"
OSS_ENDPOINT = f"oss-{OSS_REGION}.aliyuncs.com"

# ─── 准备工作 ──────────────────────────────────────────────
def check_config():
    """检查必要的配置项"""
    errors = []
    if not ALIYUN_AK_ID:
        errors.append("❌ ALIYUN_ACCESS_KEY_ID 未配置")
    if not ALIYUN_AK_SECRET:
        errors.append("❌ ALIYUN_ACCESS_KEY_SECRET 未配置")
    if not DASHSCOPE_API_KEY:
        errors.append("❌ DASHSCOPE_API_KEY 未配置（百炼 API Key）")
    if errors:
        print("\n".join(errors))
        print("\n请先在 .env 文件中配置以上信息！")
        return False
    print("✅ 配置检查通过")
    return True


def validate_audio(filepath):
    """验证音频文件"""
    if not os.path.exists(filepath):
        print(f"❌ 文件不存在: {filepath}")
        return False

    size = os.path.getsize(filepath)
    if size > 10 * 1024 * 1024:
        print(f"❌ 文件太大: {size/1024/1024:.1f}MB（最大 10MB）")
        return False
    if size < 1024:
        print(f"❌ 文件太小: {size} 字节（录音至少 10 秒）")
        return False

    # 检查格式
    ext = os.path.splitext(filepath)[1].lower()
    if ext not in ('.wav', '.mp3', '.m4a'):
        print(f"⚠️ 推荐使用 .wav / .mp3 / .m4a 格式，当前: {ext}")
        print("  可以继续，但建议转成 WAV 格式")

    duration_str = f"{size / 16000 / 2:.1f} 秒（估计值）" if ext == '.wav' else "请确认时长"
    print(f"✅ 音频文件: {os.path.basename(filepath)} ({size/1024:.0f}KB, {duration_str})")
    return True


# ─── OSS 操作 ─────────────────────────────────────────────
def ensure_oss_bucket():
    """获取或创建 OSS Bucket（自动生成唯一名称）"""
    import oss2

    auth = oss2.Auth(ALIYUN_AK_ID, ALIYUN_AK_SECRET)
    service = oss2.Service(auth, OSS_ENDPOINT)

    # 生成唯一 bucket 名
    suffix = str(uuid.uuid4())[:8]
    bucket_name = f"{OSS_BUCKET_PREFIX}-{suffix}"
    bucket = oss2.Bucket(auth, OSS_ENDPOINT, bucket_name)

    try:
        # 检查 bucket 是否存在
        for b in oss2.BucketIterator(service):
            if b.name.startswith(OSS_BUCKET_PREFIX):
                print(f"📦 使用已有 Bucket: {b.name}")
                return oss2.Bucket(auth, OSS_ENDPOINT, b.name)
    except Exception as e:
        print(f"⚠️ 查询 Bucket 列表失败: {e}")

    # 创建新 bucket（默认私有权限，使用签名 URL 访问）
    try:
        bucket.create_bucket(oss2.BUCKET_ACL_PRIVATE)
        print(f"创建 Bucket 成功: {bucket_name}")
        # 等待 bucket 生效
        time.sleep(2)
        return bucket
    except Exception as e:
        print(f"❌ 创建 Bucket 失败: {e}")
        print("\n提示: 你也可以手动操作：")
        print(f"   1. 打开 https://oss.console.aliyun.com/overview")
        print(f"   2. 创建 Bucket（地域选 {OSS_REGION}）")
        print(f"   3. 上传音频文件，生成签名 URL（有效期1小时以上）")
        print(f"   4. 修改本脚本直接填入 URL，跳过 OSS 上传步骤")
        return None


def upload_to_oss(bucket, local_path):
    """上传音频到 OSS，返回公网可访问的 URL"""
    import oss2

    key = f"voice-samples/{uuid.uuid4()}{os.path.splitext(local_path)[1]}"
    print(f"⬆️  上传中... ({os.path.basename(local_path)})")

    try:
        # 带进度回调的上传
        def progress(consumed, total):
            if total > 0:
                pct = int(consumed * 100 / total)
                print(f"\r  上传: {pct}%", end="", flush=True)

        bucket.put_object_from_file(key, local_path, progress_callback=progress)
        print("\r✅ 上传完成")

        # 生成签名 URL（有效期 3 小时，无需 Bucket 公共读权限）
        url = bucket.sign_url('GET', key, 3 * 3600)
        print(f"文件 URL (签名, 3小时有效): {url[:80]}...")
        return url

    except oss2.exceptions.OssError as e:
        print(f"\nOSS 上传失败: {e}")
        return None


# ─── 声音克隆 API ──────────────────────────────────────────
def create_cosyvoice_voice(audio_url, prefix="myvoice"):
    """调用百炼声音克隆 API，创建 CosyVoice 个性化音色"""
    import requests

    payload = {
        "model": "voice-enrollment",
        "input": {
            "action": "create_voice",
            "target_model": "cosyvoice-v3.5-plus",
            "prefix": prefix,
            "url": audio_url,
            "language_hints": ["zh"],
        },
    }

    print(f"\n🎯 调用百炼声音克隆 API...")
    print(f"   模型: cosyvoice-v3.5-plus")
    print(f"   前缀: {prefix}")

    try:
        resp = requests.post(
            "https://dashscope.aliyuncs.com/api/v1/services/audio/tts/customization",
            json=payload,
            headers={
                "Authorization": f"Bearer {DASHSCOPE_API_KEY}",
                "Content-Type": "application/json",
            },
            timeout=60,
        )

        result = resp.json()

        if resp.status_code == 200:
            voice_id = result.get("output", {}).get("voice_id", "")
            if voice_id:
                print(f"\n🎉🎉🎉 声音克隆成功！ 🎉🎉🎉")
                print(f"   音色 ID: {voice_id}")
                return voice_id
            else:
                print(f"❌ 响应中未找到 voice_id: {json.dumps(result, ensure_ascii=False, indent=2)}")
        else:
            print(f"❌ API 返回错误: HTTP {resp.status_code}")
            print(f"   {json.dumps(result, ensure_ascii=False, indent=2)[:500]}")

    except Exception as e:
        print(f"❌ API 调用异常: {e}")

    return None


# ─── 更新 .env ─────────────────────────────────────────────
def update_env(voice_id):
    """将新的音色 ID 写入 .env"""
    import shutil

    # 备份
    backup = str(env_path) + ".bak"
    shutil.copy2(str(env_path), backup)
    print(f"📝 已备份 .env → {os.path.basename(backup)}")

    # 读取 .env
    lines = env_path.read_text(encoding="utf-8").splitlines()
    new_lines = []
    updated = False

    for line in lines:
        if line.startswith("COSYVOICE_VOICE="):
            new_lines.append(f"COSYVOICE_VOICE={voice_id}")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(f"\n# 个性化音色（声音克隆）")
        new_lines.append(f"COSYVOICE_VOICE={voice_id}")

    env_path.write_text("\n".join(new_lines), encoding="utf-8")
    print(f"✅ .env 已更新: COSYVOICE_VOICE={voice_id}")
    print(f"   ⚠️  请重启服务后生效！")


# ─── 主流程 ────────────────────────────────────────────────
def main():
    print("=" * 55)
    print("   🎤 奶奶棉袄 — CosyVoice 声音克隆工具")
    print("=" * 55)

    # 1. 检查配置
    if not check_config():
        sys.exit(1)

    # 2. 获取音频文件
    if len(sys.argv) < 2:
        print("\n用法: python clone_voice.py <音频文件> [音色前缀]")
        print("示例: python clone_voice.py my-voice.wav baobei")
        print("示例: python clone_voice.py C:\\Users\\xxx\\record.mp3")
        sys.exit(1)

    audio_path = sys.argv[1]
    prefix = sys.argv[2] if len(sys.argv) > 2 else "baobei"

    if not validate_audio(audio_path):
        sys.exit(1)

    # 3. 上传到 OSS
    print(f"\n{'─'*50}")
    print("步骤 1/3: 上传音频到阿里云 OSS")
    print(f"{'─'*50}")

    bucket = ensure_oss_bucket()
    if not bucket:
        sys.exit(1)

    audio_url = upload_to_oss(bucket, audio_path)
    if not audio_url:
        sys.exit(1)

    # 4. 调用声音克隆 API
    print(f"\n{'─'*50}")
    print("步骤 2/3: 创建 CosyVoice 个性化音色")
    print(f"{'─'*50}")

    voice_id = create_cosyvoice_voice(audio_url, prefix)
    if not voice_id:
        sys.exit(1)

    # 5. 更新 .env
    print(f"\n{'─'*50}")
    print("步骤 3/3: 更新配置")
    print(f"{'─'*50}")

    update_env(voice_id)

    # 6. 完成
    print(f"\n{'='*55}")
    print(f"  🎯 全部完成！")
    print(f"  你的专属音色: {voice_id}")
    print(f"")
    print(f"  下一步:")
    print(f"  1. 重启服务器才能生效！")
    print(f"  2. 打开 http://localhost:8000 测试")
    print(f"  3. AI 现在会用你的声音说话了！")
    print(f"{'='*55}")


if __name__ == "__main__":
    main()
