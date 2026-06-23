# 🧓 奶奶棉袄

> 用 **你的声音** 陪奶奶聊天 —— 语音 AI 陪聊应用

一个简单温暖的聊天软件，让奶奶不用打字，张嘴就能和"你"对话。界面大字大按钮，简单到不用教也会用。

![Demo](https://img.shields.io/badge/Demo-Localhost%3A8000-orange)
![Python](https://img.shields.io/badge/Python-3.10+-blue)
![License](https://img.shields.io/badge/License-MIT-green)

---

## ✨ 功能特点

| 功能 | 说明 |
|------|------|
| 🎤 **语音对话** | 奶奶按住说话，松手自动发送，AI 用你的声音回答 |
| 🗣️ **声音克隆** | 用你录制的声音回复，不是冷冰冰的机器人声 |
| 🧓 **适老界面** | 大字、大按钮、暖色调，任何人一学就会 |
| 💬 **文字输入** | 支持打字输入，照顾不同习惯 |
| 🔊 **自动播放** | 回复自动播放，同时显示文字 |
| 🌐 **跨设备访问** | 通过 ngrok 公网访问，手机/平板都能用 |

---

## 🏠 效果演示

```
┌──────────────────────────────────────┐
│           🧓 奶奶棉袄                 │
│           小宝在线                    │
├──────────────────────────────────────┤
│                                      │
│  👵 奶奶早上好呀！今天天气真好～☀️     │
│                                      │
│                    太好了！您开心    │
│              🔊 我就开心！😊          │
│                                      │
├──────────────────────────────────────┤
│  [打字]  🎤 按住说话，松开发送        │
└──────────────────────────────────────┘
```

---

## 🛠️ 技术架构

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   前端页面   │ ──▶ │  FastAPI    │ ──▶ │  AI 服务    │
│  (适老 HTML) │     │   后端      │     │             │
└─────────────┘     └─────────────┘     └─────────────┘
                           │                   │
                           ▼                   ▼
                    ┌─────────────┐     ┌─────────────┐
                    │  语音识别    │     │  语音合成    │
                    │  Whisper/阿里云│   │  CosyVoice  │
                    └─────────────┘     └─────────────┘
```

### 核心技术栈

| 模块 | 技术选型 |
|------|---------|
| 后端框架 | FastAPI + Uvicorn |
| AI 对话 | DeepSeek API / 关键词降级 |
| 语音识别 | faster-whisper（本地）/ 阿里云 ASR |
| 语音合成 | 阿里云 CosyVoice / edge-tts 降级 |
| 跨设备 | ngrok 内网穿透 |

---

## 🚀 快速启动

### 1. 克隆项目

```bash
git clone <your-repo-url>
cd 奶奶棉袄/demo-server
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置环境变量

创建 `.env` 文件，填入你的 API Key：

```env
# DeepSeek AI 对话
DEEPSEEK_API_KEY=sk-your-key
DEEPSEEK_MODEL=deepseek-chat

# 阿里云语音识别（可选）
ALIYUN_ACCESS_KEY_ID=your-id
ALIYUN_ACCESS_KEY_SECRET=your-secret
ALIYUN_ASR_APPKEY=your-appkey

# 阿里云语音合成 / 声音克隆
DASHSCOPE_API_KEY=your-key
COSYVOICE_VOICE=cosyvoice-v3.5-plus
COSYVOICE_MODEL=cosyvoice-v3.5-plus
```

> 💡 初期体验可用免费的关键词降级模式，无需配置 API Key

### 4. 启动服务

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

### 5. 访问

- **本机访问**：浏览器打开 http://localhost:8000
- **手机访问**：配置 ngrok 隧道后访问公网地址

### 6. 配置 ngrok（公网访问）

```bash
# 安装 authtoken（从 https://dashboard.ngrok.com 获取）
ngrok config add-authtoken <your-token>

# 启动隧道
ngrok http 8000
```

---

## 💡 工作原理

```
奶奶按下录音  →  麦克风录音  →  上传到服务器
                                        │
                                        ▼
奶奶听到回答 ←  播放语音    ←  AI回复 + TTS合成
                      ↑                        │
                      └──────── 语音识别 ──────┘
```

1. **录音**：奶奶按住按钮说话，松手发送
2. **语音识别**：上传音频，后端转为文字（Whisper/阿里云）
3. **AI 对话**：DeepSeek 生成回复，模拟"你"的身份和奶奶聊天
4. **语音合成**：将文字转成语音，用克隆的声音朗读
5. **播放**：自动播放回复，同时显示文字

---

## 🧓 适老化设计

| 设计要点 | 实现 |
|---------|------|
| 字体大小 | 正文 ≥ 21px，标题 ≥ 28px |
| 按钮大小 | 主按钮 72px 高，触摸友好 |
| 颜色对比 | 暖橙色调，高对比度文字 |
| 操作简化 | 所有功能 ≤ 2 步完成 |
| 视觉反馈 | 点击有声效，状态有动画 |
| 暖色主题 | 橙红色系，亲切不刺眼 |

---

## 📁 项目结构

```
奶奶棉袄/
├── demo-server/
│   ├── main.py              # FastAPI 后端服务
│   ├── clone_voice.py       # 声音克隆脚本
│   ├── requirements.txt    # Python 依赖
│   ├── .env                # 环境变量（API Key）
│   ├── static/
│   │   └── index.html      # 适老前端页面
│   └── data/
│       ├── audio/          # 合成的音频文件
│       └── uploads/        # 上传的录音文件
└── README.md
```

---

## 💰 费用说明

| 服务 | 推荐方案 | 费用 |
|------|---------|------|
| AI 对话 | DeepSeek API | ~0.02 元/100 次 |
| 语音识别 | 阿里云 ASR | 新用户送 2 小时免费 |
| 语音合成 | edge-tts 降级 | 免费 |
| **合计** | | **约 1-5 元/月** |

---

## 🙏 初衷

奶奶年纪大了，打字不方便。想做一个软件，让她能像和我视频通话一样聊天——张嘴说话，用熟悉的声音回应。

用爱发电，用技术传递温度。

---

## 📄 License

MIT
