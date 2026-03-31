# xh-minimax-gen-audio

`xh-minimax-gen-audio` 是一个可被 OpenClaw/Cursor 等 Agent Skills 体系加载的技能包，封装了 MiniMax 异步语音合成流程：

- 文本或文件输入（txt/zip）
- 创建异步合成任务并轮询
- 下载音频文件
- 查询可用音色
- 删除克隆/文生音色

项目基于你提供的 `minimax-api` 全量业务代码与文档能力重构，统一到一个可维护 CLI 脚本中。

---

## 目录结构

```text
.
├── SKILL.md
├── skill.yaml
├── package.json
├── requirements.txt
├── .env.example
├── README.md
└── scripts/
    └── minimax_gen_audio.py
```

---

## 安装方式（支持 npx-skill / npx skills）

> 说明：社区常见叫法是 “npx-skill”，实际常用命令是 `npx skills add`。

### 1) 本地路径安装（推荐）

```bash
npx skills add /Users/cyberx/Desktop/skills/xh-skills-minimax -y
```

仅安装到 OpenClaw：

```bash
npx skills add /Users/cyberx/Desktop/skills/xh-skills-minimax -a openclaw -y
```

### 2) Git 地址安装

```bash
npx skills add https://github.com/<your-org>/xh-minimax-gen-audio -y
```

### 3) npm 包安装（发布后）

```bash
npx skills add xh-minimax-gen-audio -y
```

---

## 环境准备

### 1) 安装 Python 依赖

```bash
pip install -r requirements.txt
```

### 2) 配置 `.env`

复制示例：

```bash
cp .env.example .env
```

编辑 `.env`：

```env
MINIMAX_API_KEY=your_minimax_api_key_here
```

> 脚本会优先使用系统环境变量；若系统中未设置，再读取 `.env`。  
> `.env` 中变量不会覆盖已有系统变量。

---

## CLI 用法

脚本入口：

```bash
python3 scripts/minimax_gen_audio.py <subcommand> [args]
```

可选全局参数：

- `--env-file /abs/path/.env`
- `--api-key <key>`

### A. 合成音频：`synthesize`

文本输入：

```bash
python3 scripts/minimax_gen_audio.py synthesize \
  --text "Hello, this is MiniMax." \
  --voice-id "English_Trustworthy_Man" \
  --model "speech-2.6-hd" \
  --format mp3 \
  --output ./out/demo.mp3
```

文件输入：

```bash
python3 scripts/minimax_gen_audio.py synthesize \
  --file ./input/article.txt \
  --format flac
```

发音字典示例：

```bash
python3 scripts/minimax_gen_audio.py synthesize \
  --text "燕少飞和omg" \
  --pronunciation-dict '["燕少飞/(yan4)(shao3)(fei1)", "omg/oh my god"]'
```

### B. 查询音色：`voices`

```bash
python3 scripts/minimax_gen_audio.py voices --voice-type all --pretty
```

`--voice-type` 可选：

- `system`
- `voice_cloning`
- `voice_generation`
- `all`

### C. 删除音色：`delete-voice`

```bash
python3 scripts/minimax_gen_audio.py delete-voice \
  --voice-type voice_generation \
  --voice-id ttv-voice-xxxx \
  --confirm
```

---

## 与原项目映射关系

- `minimax_speech_api.py` -> `scripts/minimax_gen_audio.py synthesize`
- `get_voice_ids.py` -> `scripts/minimax_gen_audio.py voices`
- `delete_voice.py` -> `scripts/minimax_gen_audio.py delete-voice`

并保留了关键行为：

- `MINIMAX_API_KEY` 环境变量鉴权
- 上传文件 -> 创建任务 -> 查询状态 -> 下载结果
- 429/5xx 重试与指数退避

---

## 安全建议

- 不要把真实 `MINIMAX_API_KEY` 提交到仓库。
- 生产环境建议由密钥管理系统注入环境变量。

---

## 回归测试（mock API）

安装测试依赖：

```bash
pip install -r requirements-dev.txt
```

运行测试：

```bash
python3 -m pytest -q
```

测试不依赖真实 MiniMax 网络请求，使用 mock 校验关键行为：

- 合成任务请求体构造（含 `audio_sample_rate`、`pronunciation_dict`）
- 文件上传请求参数
- 任务轮询成功与超时分支
- 音色查询与删除接口解析

---

## 许可证

MIT
