---
name: xh-minimax-gen-audio
description: 调用 MiniMax 异步语音合成 API 完成文本转音频，支持文本或文件输入、轮询任务状态、下载音频结果，以及查询/删除音色。用户在 .env 中提供 MINIMAX_API_KEY；当用户提到 MiniMax、TTS、语音合成、音色管理时使用。
metadata: {"openclaw": {"requires": {"bins": ["python3"], "env": ["MINIMAX_API_KEY"]}, "primaryEnv": "MINIMAX_API_KEY", "homepage": "https://platform.minimaxi.com/docs"}}
---

# MiniMax 异步语音合成 Skill

## 前置条件

1. Python 3.9+。
2. 先安装依赖：`pip install -r "{baseDir}/requirements.txt"`。
3. 在用户项目根目录或当前工作目录放置 `.env`，至少包含：
   - `MINIMAX_API_KEY=你的key`
4. 可执行脚本：`{baseDir}/scripts/minimax_gen_audio.py`。

## 执行时机

- 用户要把文本生成音频（TTS）。
- 用户要用 txt/zip 文件做异步长文本合成。
- 用户要查询音色列表或删除 `voice_cloning` / `voice_generation` 音色。

## 执行方式

在包含 `.env` 的目录执行：

```bash
python3 "{baseDir}/scripts/minimax_gen_audio.py" <subcommand> <args>
```

如果 `.env` 不在当前目录，可传 `--env-file /abs/path/.env`。

## 常用命令

**文本合成并下载：**

```bash
python3 "{baseDir}/scripts/minimax_gen_audio.py" synthesize \
  --text "你好，这是一个 MiniMax 语音合成测试。" \
  --voice-id "English_Trustworthy_Man" \
  --model "speech-2.6-hd" \
  --format mp3 \
  --output ./output/demo.mp3
```

**文件合成（txt/zip）：**

```bash
python3 "{baseDir}/scripts/minimax_gen_audio.py" synthesize \
  --file ./input/article.txt \
  --format flac
```

**查询音色：**

```bash
python3 "{baseDir}/scripts/minimax_gen_audio.py" voices --voice-type all --pretty
```

**删除音色：**

```bash
python3 "{baseDir}/scripts/minimax_gen_audio.py" delete-voice \
  --voice-type voice_generation \
  --voice-id ttv-voice-xxxx \
  --confirm
```

## 参数要点

- `synthesize`：
  - 输入二选一：`--text` 或 `--file`
  - 可选参数：`--speed`、`--volume`、`--pitch`、`--language-boost`
  - 音频参数：`--format`、`--sample-rate`、`--bitrate`、`--channel`
  - 发音规则：`--pronunciation-dict '["燕少飞/(yan4)(shao3)(fei1)"]'`
  - 轮询：`--poll-interval`（默认 3 秒）、`--max-poll-time`（默认 600 秒）
- `voices`：`--voice-type system|voice_cloning|voice_generation|all`
- `delete-voice`：只能删 `voice_cloning` 或 `voice_generation`

## 输出与错误

- `synthesize` 成功时输出 JSON：`task_id`、`file_id`、`output`。
- 常见错误：
  - `1004/2049`：密钥错误
  - `1002/1039`：限流，稍后重试
  - `1042`：非法字符比例超限
  - `2013`：参数错误

## 参考

- MiniMax 文档首页：https://platform.minimaxi.com/docs
- 异步语音合成指南：https://platform.minimaxi.com/docs/guides/voice-generation/async-text-to-speech
