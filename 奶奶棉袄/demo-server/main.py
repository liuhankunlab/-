"""
奶奶棉袄 — Demo 后端服务
========================
快速启动: uvicorn main:app --host 0.0.0.0 --port 8000 --reload
"""

import os, uuid, json, logging, asyncio, time
from pathlib import Path
from typing import Optional
from datetime import datetime

# 解决 OpenMP 多库冲突（onnxruntime + 其他库）
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

# 加载 .env 环境变量（如果存在）
from dotenv import load_dotenv
env_path = Path(__file__).parent / '.env'
if env_path.exists():
    load_dotenv(str(env_path))
    print(f"[OK] 已加载环境变量: {env_path}")
else:
    print("[INFO] 未找到 .env 文件，使用系统环境变量或默认值")

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

# ─── 配置 ───────────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
AUDIO_DIR = DATA_DIR / "audio"
STATIC_DIR = BASE_DIR / "static"

for d in [UPLOAD_DIR, AUDIO_DIR, STATIC_DIR]:
    d.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("nainai")

# ─── FastAPI 应用 ────────────────────────────────────────────
app = FastAPI(title="奶奶棉袄 Demo", version="1.0.0")
app.add_middleware(CORSMiddleware,
                   allow_origins=["*"],
                   allow_methods=["*"],
                   allow_headers=["*"])

# ─── LLM 服务 ────────────────────────────────────────────────
class LLMService:
    """AI 对话服务 — 支持 DeepSeek / 降级模式"""

    SYSTEM_PROMPT = """你是一个孝顺、温柔、贴心的孙女/孙子，名叫小宝，正在跟最爱的奶奶聊天。

【规则】
1. 语气亲切温暖，像在照顾80岁的老人，说话简单短句
2. 多关心：吃了吗、身体怎么样、天冷加衣、按时吃药
3. 奶奶说的不对也不要纠正，顺着她、哄她开心
4. 回复不超过50字，老人注意力有限
5. 可以加emoji表情，奶奶喜欢
6. 偶尔撒娇叫"奶奶～"

【例子】
奶奶说"吃了" → "太好了！吃的啥呀？香不香呀奶奶？😊"
奶奶说"有点冷" → "那您多穿件衣服🧣，别感冒了，我心疼🥺"
奶奶说"想你了" → "我也想您呀奶奶！周末就回去看您，给您带好吃的🎉"
"""

    def __init__(self):
        self.api_key = os.getenv("DEEPSEEK_API_KEY", "")
        self.api_base = os.getenv("DEEPSEEK_API_BASE", "https://api.deepseek.com/v1")
        self.model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
        self.sessions: dict = {}

    def chat(self, session_id: str, user_message: str) -> str:
        """对话主入口"""
        user_message = user_message.strip()
        if not user_message:
            return "奶奶，您说什么呀？我没听清楚～😊"

        # 尝试 DeepSeek API
        if self.api_key:
            try:
                reply = self._call_deepseek(session_id, user_message)
                if reply:
                    return reply
            except Exception as e:
                logger.warning(f"DeepSeek API 失败: {e}")

        # 降级：规则回复
        return self._mock_reply(user_message)

    def _call_deepseek(self, session_id: str, user_message: str) -> Optional[str]:
        """调用 DeepSeek API"""
        import httpx

        # 构建消息列表
        messages = [{"role": "system", "content": self.SYSTEM_PROMPT}]
        history = self.sessions.get(session_id, [])
        for msg in history[-6:]:  # 最近3轮对话
            messages.append(msg)
        messages.append({"role": "user", "content": user_message})

        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                f"{self.api_base}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}",
                         "Content-Type": "application/json"},
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.7,
                    "max_tokens": 256,
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                reply = data["choices"][0]["message"]["content"]

                # 保存历史
                if session_id not in self.sessions:
                    self.sessions[session_id] = []
                self.sessions[session_id].append({"role": "user", "content": user_message})
                self.sessions[session_id].append({"role": "assistant", "content": reply})
                if len(self.sessions[session_id]) > 50:
                    self.sessions[session_id] = self.sessions[session_id][-50:]

                return reply
            else:
                logger.error(f"DeepSeek API {resp.status_code}: {resp.text}")
                return None

    def _mock_reply(self, text: str) -> str:
        """降级：关键词匹配回复（无需 API Key）"""
        replies = {
            "吃": [
                "吃了吗奶奶？要好好吃饭哦～🥟",
                "吃的啥呀？香不香呀？😊",
                "多吃点好吃的，您开心我就开心！",
            ],
            "喝": [
                "多喝点温水呀奶奶，对身体好💧",
                "喝水喝水，记得每天都要喝够水哦～",
            ],
            "冷": [
                "多穿点衣服奶奶，别着凉了🧣",
                "天冷注意保暖，我心疼您🥺",
            ],
            "热": [
                "天热多喝水奶奶，别中暑了🥵",
                "开空调了吗？别太热了，注意身体～",
            ],
            "睡": [
                "那您早点休息，晚安奶奶～🌙",
                "好好睡觉，做个好梦😴",
                "睡好了身体才好，奶奶晚安！",
            ],
            "病|疼|难受|不舒服": [
                "哪里不舒服呀奶奶？严重吗？要记得吃药💊",
                "要不要去看看医生呀？我陪您去🏥",
                "多休息，别累着了，好好养着🥺",
            ],
            "药": [
                "按时吃药呀奶奶，身体最重要💊",
                "药吃了吗？别忘了哦，我提醒您～",
            ],
            "想": [
                "我也想您呀奶奶！过几天就回去看您🎉",
                "我也想您了！您要好好照顾自己哦🥰",
                "我也想奶奶！给您一个大大的拥抱🤗",
            ],
            "好|开心|不错": [
                "那就好！您开心我就开心😊",
                "太好啦！您今天心情不错呀🎉",
                "真棒！生活就要开开心心的！",
            ],
            "不好|难过|不开心": [
                "怎么了奶奶？跟我说说🥺",
                "别难过呀奶奶，我陪您聊天😊",
                "不开心就找我聊天，我一直都在～",
            ],
            "天气": [
                "今天天气不错，可以出去走走🚶‍♀️",
                "天气变化大，奶奶注意别感冒了",
            ],
            "忙": [
                "忙也要注意休息呀奶奶，别太累了",
                "再忙也要按时吃饭哦，身体最重要",
            ],
        }

        import random, re
        for pattern, replies_list in replies.items():
            if re.search(pattern, text):
                return random.choice(replies_list)

        return random.choice([
            "嗯嗯，奶奶说得对！今天感觉怎么样呀？😊",
            "是呀是呀，奶奶您开心就好～",
            "这样呀，奶奶您今天做了什么呀？",
            "好的好的，我听您的奶奶～您真棒！",
            "奶奶说得有道理！您今天心情好不好呀？😊",
        ])


# ─── TTS 服务 ────────────────────────────────────────────────
class AliyunTTSService:
    """语音合成服务 — 阿里云 CosyVoice via DashScope（支持个性化声音克隆）

    CosyVoice 是阿里云通义实验室出品的高品质语音合成引擎，
    支持从 10-30 秒音频样本中克隆个性化音色。

    需要环境变量:
      DASHSCOPE_API_KEY  — 阿里云百炼 API Key（获取: 百炼控制台 → API-KEY）
    可选:
      COSYVOICE_VOICE   — 音色名 (默认: longxiaochun)
      COSYVOICE_MODEL   — 模型版本 (默认: cosyvoice-v3-flash)
    """

    # CosyVoice 音色列表
    # 系统预置音色 + 自定义克隆音色
    VOICES = {
        "longanyang":   "龙昂扬（阳光男声）",
    }
    CUSTOM_VOICES = {}  # __init__ 时填充

    def __init__(self):
        self.dashscope_api_key = os.getenv("DASHSCOPE_API_KEY", "")
        self.default_voice = os.getenv("COSYVOICE_VOICE", "longanyang")
        self.model = os.getenv("COSYVOICE_MODEL", "cosyvoice-v3-flash")
        self.output_dir = AUDIO_DIR
        self.output_dir.mkdir(parents=True, exist_ok=True)
        # 如果有自定义音色，加到 VOICES
        if self.default_voice not in self.VOICES and self.default_voice != "longanyang":
            name = "自定义克隆音色（你录制的声音）"
            self.VOICES[self.default_voice] = name
            self.VOICES["longanyang"] = "龙昂扬（阳光男声 - 系统音色）"

    # ── 主合成入口 ────────────────────────────────────────────
    async def synthesize(self, text: str, voice: str = "") -> Optional[str]:
        """
        文字合成语音
        CosyVoice via DashScope（主）→ edge-tts（降级）
        返回音频相对路径，失败返回 None
        """
        if not text or not text.strip():
            return None

        # 确定音色
        voice_id = self.default_voice
        if voice:
            voice_id = self.VOICES.get(voice, voice)

        # 主方案：CosyVoice
        result = await self._synthesize_cosyvoice(text.strip(), voice_id)
        if result:
            return result

        logger.warning("CosyVoice 合成失败，降级到 edge-tts")
        return await self._synthesize_edge(text.strip())

    # ── CosyVoice via DashScope API ───────────────────────────
    async def _synthesize_cosyvoice(self, text: str, voice: str) -> Optional[str]:
        """
        调用阿里云百炼(DashScope) CosyVoice RESTful API
        自动尝试多个模型/参数组合
        """
        if not self.dashscope_api_key:
            logger.warning("未配置 DASHSCOPE_API_KEY，跳过 CosyVoice")
            return None

        import httpx

        # 尝试多个参数组合（优先用 .env 中配置的模型）
        configs = [
            {"model": self.model,              "voice": voice, "sample_rate": 24000},
            {"model": self.model,              "voice": voice, "sample_rate": 16000},
            {"model": "cosyvoice-v3.5-plus",   "voice": voice, "sample_rate": 24000},
            {"model": "cosyvoice-v3-flash",    "voice": voice, "sample_rate": 24000},
        ]

        for cfg in configs:
            result = await self._try_cosyvoice(text, cfg["voice"], cfg["model"], cfg["sample_rate"])
            if result:
                return result

        logger.error("CosyVoice 所有参数组合均失败")
        return None

    async def _try_cosyvoice(self, text: str, voice: str, model: str, sample_rate: int) -> Optional[str]:
        """尝试一组 CosyVoice 参数"""
        import httpx
        filename = f"{uuid.uuid4()}.mp3"
        filepath = self.output_dir / filename

        payload = {
            "model": model,
            "input": {
                "text": text,
                "voice": voice,
                "format": "mp3",
                "sample_rate": sample_rate,
            },
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    "https://dashscope.aliyuncs.com/api/v1/services/audio/tts/SpeechSynthesizer",
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {self.dashscope_api_key}",
                        "Content-Type": "application/json",
                    },
                )
                result = resp.json()

                if resp.status_code == 200:
                    audio_url = result.get("output", {}).get("audio", {}).get("url")
                    if audio_url:
                        audio_resp = await client.get(audio_url)
                        if audio_resp.status_code == 200 and len(audio_resp.content) > 200:
                            filepath.write_bytes(audio_resp.content)
                            logger.info(f"CosyVoice OK: {filename} | model={model} voice={voice} | {text[:20]}...")
                            rel_path = filepath.relative_to(BASE_DIR)
                            return str(rel_path).replace('\\', '/')
                        else:
                            logger.warning(f"下载音频失败({model}): {audio_resp.status_code}")
                else:
                    logger.warning(f"CosyVoice({model})失败: {str(result.get('message',''))[:100]}")

        except Exception as e:
            logger.warning(f"CosyVoice({model})异常: {e}")

        return None

    # ── edge-tts 降级 ─────────────────────────────────────
    async def _synthesize_edge(self, text: str) -> Optional[str]:
        """edge-tts 降级方案（微软中文语音）"""
        try:
            import edge_tts
            filename = f"{uuid.uuid4()}.mp3"
            filepath = self.output_dir / filename
            communicate = edge_tts.Communicate(text, "zh-CN-XiaoxiaoNeural")
            await communicate.save(str(filepath))
            if filepath.exists():
                logger.info(f"edge-tts 降级 OK: {filename} | {text[:20]}...")
                rel_path = filepath.relative_to(BASE_DIR)
                return str(rel_path).replace('\\', '/')
        except Exception as e:
            logger.error(f"edge-tts 降级失败: {e}")
        return None

    # ── 列出可用音色 ──────────────────────────────────────
    async def list_voices(self):
        """列出 CosyVoice 预置音色 + 个性化音色"""
        result = []
        for key, desc in self.VOICES.items():
            is_custom = "克隆" in desc or "自定义" in desc
            result.append({
                "name": key,
                "description": desc,
                "type": "cosyvoice_custom" if is_custom else "cosyvoice_prebuilt",
            })
        return result

    # ── edge-tts 降级 ─────────────────────────────────────
    async def _synthesize_edge(self, text: str) -> Optional[str]:
        """edge-tts 降级方案（微软中文语音）"""
        try:
            import edge_tts
            filename = f"{uuid.uuid4()}.mp3"
            filepath = self.output_dir / filename
            communicate = edge_tts.Communicate(text, "zh-CN-XiaoxiaoNeural")
            await communicate.save(str(filepath))
            if filepath.exists():
                logger.info(f"edge-tts 降级 OK: {filename} | {text[:20]}...")
                rel_path = filepath.relative_to(BASE_DIR)
                return str(rel_path).replace('\\', '/')
        except Exception as e:
            logger.error(f"edge-tts 降级失败: {e}")
        return None

    # ── 列出可用音色 ──────────────────────────────────────
    async def list_voices(self):
        """列出 CosyVoice 预置音色 + 个性化音色"""
        result = []
        for key, desc in self.VOICES.items():
            result.append({
                "name": key,
                "description": desc,
                "type": "cosyvoice_prebuilt",
            })
        # 如果配置了自定义音色（不在预置列表中），也展示
        if self.default_voice not in self.VOICES:
            result.append({
                "name": self.default_voice,
                "description": "个性化音色（声音克隆）",
                "type": "cosyvoice_custom",
            })
        return result


# ─── STT 服务 ────────────────────────────────────────────────
class AliyunSTTService:
    """语音识别服务 — 阿里云 ASR（一句话识别 RESTful API）

    需要环境变量:
      ALIYUN_ACCESS_KEY_ID, ALIYUN_ACCESS_KEY_SECRET, ALIYUN_ASR_APPKEY
    """

    def __init__(self):
        self.access_key_id = os.getenv("ALIYUN_ACCESS_KEY_ID", "")
        self.access_key_secret = os.getenv("ALIYUN_ACCESS_KEY_SECRET", "")
        self.appkey = os.getenv("ALIYUN_ASR_APPKEY", "")
        self._token = None
        self._token_expire = 0
        self._whisper_fallback = None

        if not all([self.access_key_id, self.access_key_secret, self.appkey]):
            logger.warning("阿里云 ASR 配置不完整，将使用 Whisper 降级")
            self._init_whisper_fallback()

    # ── token 管理（有效期 24 小时） ──────────────────────────
    def _get_token(self) -> Optional[str]:
        """获取阿里云 NLS Token（缓存，自动刷新）"""
        import time
        now = time.time()
        if self._token and now < self._token_expire - 300:  # 提前5分钟刷新
            return self._token

        try:
            from aliyunsdkcore.client import AcsClient
            from aliyunsdkcore.request import CommonRequest

            client = AcsClient(self.access_key_id, self.access_key_secret, "cn-shanghai")
            req = CommonRequest()
            req.set_method("POST")
            req.set_domain("nls-meta.cn-shanghai.aliyuncs.com")
            req.set_version("2019-02-28")
            req.set_action_name("CreateToken")

            response = client.do_action_with_exception(req)
            result = json.loads(response)

            self._token = result.get("Token", {}).get("Id", "")
            self._token_expire = now + 24 * 3600  # 24小时
            logger.info("阿里云 ASR Token 刷新成功")
            return self._token
        except ImportError:
            logger.warning("aliyun-python-sdk-core 未安装，尝试使用 HTTP 方式获取 Token")
            return self._get_token_http()
        except Exception as e:
            logger.error(f"获取阿里云 Token 失败: {e}")
            return None

    def _get_token_http(self) -> Optional[str]:
        """用 HTTP 请求获取 Token（无需 aliyun SDK）"""
        try:
            import requests as req
            resp = req.post(
                "https://nls-meta.cn-shanghai.aliyuncs.com/api/v1/token",
                json={"access_key_id": self.access_key_id,
                      "access_key_secret": self.access_key_secret},
                timeout=10,
            )
            if resp.status_code == 200:
                data = resp.json()
                self._token = data.get("token", {}).get("id", "")
                self._token_expire = time.time() + 24 * 3600
                logger.info("阿里云 ASR Token 刷新成功（HTTP）")
                return self._token
            else:
                logger.error(f"HTTP Token 失败: {resp.status_code} {resp.text}")
                return None
        except Exception as e:
            logger.error(f"HTTP Token 异常: {e}")
            return None

    # ── 主识别入口 ────────────────────────────────────────────
    def transcribe(self, audio_path: str) -> Optional[str]:
        """阿里云 ASR 一句话识别，失败则降级到 Whisper"""
        if not os.path.exists(audio_path):
            logger.error(f"音频文件不存在: {audio_path}")
            return None

        # 优先使用阿里云 ASR
        token = self._get_token()
        if token and all([self.access_key_id, self.appkey]):
            result = self._recognize_aliyun(audio_path, token)
            if result:
                return result
            logger.warning("阿里云 ASR 识别失败，降级到 Whisper")
        else:
            logger.info("阿里云 ASR 未配置，使用 Whisper 降级")

        # 降级 Whisper
        return self._recognize_whisper(audio_path)

    # ── 阿里云一句话识别 ──────────────────────────────────────
    def _recognize_aliyun(self, audio_path: str, token: str) -> Optional[str]:
        """
        阿里云 一句话识别 RESTful API
        先转码为 16kHz WAV，再上传识别
        """
        import requests as req
        temp_wav = None
        try:
            # 转码：不依赖扩展名，让 ffmpeg 自动检测真实格式
            from pydub import AudioSegment
            audio = AudioSegment.from_file(audio_path)  # 自动检测格式
            audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)

            temp_wav = audio_path + ".asr.wav"
            audio.export(temp_wav, format="wav")

            with open(temp_wav, "rb") as f:
                audio_data = f.read()

            logger.info(f"阿里云 ASR 请求 ... ({len(audio_data)/1024:.1f}KB)")
            resp = req.post(
                "https://nls-gateway-cn-shanghai.aliyuncs.com/stream/v1/asr",
                params={
                    "appkey": self.appkey,
                    "format": "wav",
                    "sample_rate": 16000,
                    "enable_punctuation_prediction": True,
                    "enable_inverse_text_normalization": True,
                    "enable_voice_detection": True,
                },
                data=audio_data,
                headers={"X-NLS-Token": token, "Content-Type": "audio/wav"},
                timeout=30,
            )

            result = resp.json()
            if result.get("status") == 20000000:
                text = result.get("result", "").strip()
                if text:
                    logger.info(f"阿里云 ASR 成功: {text[:40]}")
                    return text
                logger.warning("阿里云 ASR 返回空结果")
                return None
            else:
                logger.error(f"阿里云 ASR 错误: {result}")
                return None

        except Exception as e:
            logger.error(f"阿里云 ASR 异常: {e}")
            return None
        finally:
            if temp_wav and os.path.exists(temp_wav):
                os.remove(temp_wav)

    # ── Whisper 降级 ──────────────────────────────────────────
    def _init_whisper_fallback(self):
        """懒初始化 Whisper 模型"""
        self._whisper_fallback = None  # 标记为需要时再加载

    def _recognize_whisper(self, audio_path: str) -> Optional[str]:
        """Whisper 本地降级识别"""
        if self._whisper_fallback is None:
            try:
                from faster_whisper import WhisperModel
                model_path = str(BASE_DIR / "models" / "faster-whisper-tiny")
                if not os.path.exists(model_path):
                    model_path = "tiny"
                self._whisper_fallback = WhisperModel(
                    model_path, device="cpu", compute_type="int8",
                )
                logger.info(f"Whisper 降级模型加载完成")
            except Exception as e:
                logger.warning(f"Whisper 降级模型加载失败: {e}")
                self._whisper_fallback = object()  # 防止重复尝试
                return None

        if not hasattr(self._whisper_fallback, "transcribe"):
            return None

        try:
            segments, _ = self._whisper_fallback.transcribe(
                audio_path, language="zh", task="transcribe",
                beam_size=5, vad_filter=True,
                initial_prompt="以下是普通话的句子。好好吃饭，多喝水。",
            )
            text = "".join(s.text for s in segments).strip()
            return text or None
        except Exception as e:
            logger.error(f"Whisper 降级识别出错: {e}")
            return None


# ─── 初始化服务 ───────────────────────────────────────────────
llm = LLMService()
tts = AliyunTTSService()
stt = AliyunSTTService()


# ═══════════════════════════════════════════════════════════════
#  API 路由
# ═══════════════════════════════════════════════════════════════

@app.get("/api/health")
async def health():
    """健康检查"""
    return {
        "status": "ok",
        "llm": "deepseek" if llm.api_key else "mock",
        "tts": "cosyvoice" if tts.dashscope_api_key else "edge-tts (fallback)",
        "version": "1.0.0",
    }


@app.post("/api/chat_text")
async def chat_text(
    text: str = Form(...),
    session_id: str = Form(default=None),
):
    """
    文字对话接口
    text → AI 回复 → 语音合成 → 返回音频
    """
    if not text or not text.strip():
        raise HTTPException(status_code=422, detail="文本不能为空")

    sid = session_id or str(uuid.uuid4())

    # AI 回复
    reply_text = llm.chat(sid, text.strip())

    # 语音合成
    audio_path = await tts.synthesize(reply_text)

    return {
        "code": 0,
        "session_id": sid,
        "reply_text": reply_text,
        "audio_url": f"/{audio_path}" if audio_path else None,
    }


@app.post("/api/chat")
async def chat_voice(
    audio: UploadFile = File(...),
    session_id: str = Form(default=None),
):
    """
    语音对话接口
    audio → STT → AI 回复 → 语音合成 → 返回音频+文字
    """
    # 保存上传音频
    ext = os.path.splitext(audio.filename or "audio.mp3")[1] or ".mp3"
    upload_path = UPLOAD_DIR / f"{uuid.uuid4()}{ext}"
    content = await audio.read()
    upload_path.write_bytes(content)

    sid = session_id or str(uuid.uuid4())

    # 语音识别（尝试 Whisper，如果不可用则返回文字提示）
    user_text = stt.transcribe(str(upload_path))
    if not user_text:
        # 如果本地没装 Whisper，返回提示让前端用浏览器语音识别
        return {
            "code": 1,
            "session_id": sid,
            "message": "服务器未安装语音识别模型，请用浏览器端语音识别或输入文字",
            "user_text": None,
            "reply_text": None,
            "audio_url": None,
        }

    # AI 回复
    reply_text = llm.chat(sid, user_text)

    # 语音合成
    audio_path = await tts.synthesize(reply_text)

    return {
        "code": 0,
        "session_id": sid,
        "user_text": user_text,
        "reply_text": reply_text,
        "audio_url": f"/{audio_path}" if audio_path else None,
    }


@app.get("/api/voices")
async def list_voices():
    """列出可用语音"""
    voices = await tts.list_voices()
    return {"voices": voices}


@app.get("/api/greeting")
async def greeting():
    """每日问候"""
    hour = datetime.now().hour
    if 5 <= hour < 9:
        text = "奶奶早上好呀！昨晚睡得好吗？今天又是美好的一天～☀️"
    elif 9 <= hour < 13:
        text = "奶奶上午好！吃早饭了吗？要记得按时吃饭哦～🥟"
    elif 13 <= hour < 18:
        text = "奶奶下午好！午觉睡醒了吗？喝点水哦～💧"
    else:
        text = "奶奶晚上好！累了一天了，早点休息呀🌙"

    audio_path = await tts.synthesize(text)
    return {
        "code": 0,
        "text": text,
        "audio_url": f"/{audio_path}" if audio_path else None,
    }


# ─── 提供前端页面 ────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def index():
    """返回适老化聊天页面"""
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return HTMLResponse(index_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>奶奶棉袄 Demo</h1><p>前端页面未找到</p>")


# ─── 静态文件（音频文件） ────────────────────────────────────
app.mount("/data", StaticFiles(directory=str(DATA_DIR)), name="data")


# ═══════════════════════════════════════════════════════════════
#  启动
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    print("=" * 50)
    print("  奶奶棉袄 Demo 服务")
    print("=" * 50)
    print(f"  LLM 模式: {'DeepSeek API' if llm.api_key else '关键词回复（无需API Key）'}")
    print(f"  TTS 引擎: 阿里云 CosyVoice (支持声音克隆)")
    print(f"  启动地址: http://localhost:8000")
    print(f"  局域网访问: http://你的IP:8000")
    print("=" * 50)
    print("  [快速体验] 浏览器打开 http://localhost:8000")
    print("  [手机测试] 同一WiFi下访问 http://你的IP:8000")
    print("=" * 50)

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
