#!/usr/bin/env python3
"""MiniMax 异步语音合成与音色管理 CLI。"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import requests

BASE_URL = "https://api.minimaxi.com/v1"
ENV_KEY = "MINIMAX_API_KEY"


def load_env_file(env_file: str | None) -> None:
    """从 .env 加载变量（不覆盖已存在环境变量）。"""
    env_path = Path(env_file) if env_file else Path.cwd() / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        if key and key not in os.environ:
            os.environ[key] = value


def request_with_retries(
    method: str,
    url: str,
    *,
    max_retries: int = 2,
    timeout: float = 30.0,
    backoff_factor: float = 1.6,
    **kwargs: Any,
) -> requests.Response:
    retriable_statuses = {429, 500, 502, 503, 504}
    last_exc: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            resp = requests.request(method, url, timeout=timeout, **kwargs)
            if resp.status_code in retriable_statuses and attempt < max_retries:
                time.sleep(backoff_factor**attempt)
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < max_retries:
                time.sleep(backoff_factor**attempt)
                continue
            raise
    if last_exc:
        raise last_exc
    raise RuntimeError("请求失败，且未捕获到具体异常")


def get_headers(api_key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}


def ensure_output_path(path: Path) -> None:
    if path.parent and not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True)


def upload_file(api_key: str, file_path: Path, purpose: str = "t2a_async_input") -> int:
    url = f"{BASE_URL}/files/upload"
    if not file_path.exists():
        raise FileNotFoundError(f"输入文件不存在: {file_path}")

    headers = {"Authorization": f"Bearer {api_key}"}
    payload = {"purpose": purpose}
    with file_path.open("rb") as fp:
        files = [("file", (file_path.name, fp))]
        resp = request_with_retries(
            "POST",
            url,
            headers=headers,
            data=payload,
            files=files,
            timeout=60,
            max_retries=2,
        )
    data = resp.json()
    base = data.get("base_resp", {})
    if base.get("status_code") != 0:
        raise RuntimeError(f"文件上传失败: {base.get('status_msg', 'unknown')}")
    return int(data["file"]["file_id"])


def create_task(
    api_key: str,
    *,
    text: str | None,
    text_file_id: int | None,
    voice_id: str,
    model: str,
    speed: float,
    volume: float,
    pitch: int,
    language_boost: str,
    audio_format: str,
    sample_rate: int,
    bitrate: int,
    channel: int,
    pronunciation_dict: list[str] | None,
) -> str:
    if not text and text_file_id is None:
        raise ValueError("text 与 text_file_id 不能同时为空")

    payload: dict[str, Any] = {
        "model": model,
        "voice_setting": {
            "voice_id": voice_id,
            "speed": speed,
            "vol": volume,
            "pitch": pitch,
        },
        "audio_setting": {
            "audio_sample_rate": sample_rate,
            "bitrate": bitrate,
            "format": audio_format,
            "channel": channel,
        },
        "language_boost": language_boost,
    }
    if pronunciation_dict:
        payload["pronunciation_dict"] = {"tone": pronunciation_dict}
    if text:
        payload["text"] = text
    else:
        payload["text_file_id"] = text_file_id

    resp = request_with_retries(
        "POST",
        f"{BASE_URL}/t2a_async_v2",
        headers=get_headers(api_key),
        json=payload,
        timeout=60,
        max_retries=2,
    )
    data = resp.json()
    base = data.get("base_resp", {})
    if base.get("status_code") != 0:
        raise RuntimeError(f"创建任务失败: {base.get('status_msg', 'unknown')}")
    return str(data["task_id"])


def query_task(api_key: str, task_id: str) -> tuple[str | None, int | None]:
    resp = request_with_retries(
        "GET",
        f"{BASE_URL}/query/t2a_async_query_v2?task_id={task_id}",
        headers=get_headers(api_key),
        timeout=30,
        max_retries=2,
    )
    data = resp.json()
    base = data.get("base_resp", {})
    if base.get("status_code") != 0:
        return None, None
    return data.get("status"), data.get("file_id")


def wait_for_completion(api_key: str, task_id: str, poll_interval: float, max_poll_time: float) -> int:
    start = time.time()
    while True:
        if time.time() - start > max_poll_time:
            raise TimeoutError(f"任务超时（>{max_poll_time}s）")
        status, file_id = query_task(api_key, task_id)
        normalized = (status or "").lower()
        if normalized == "success":
            if file_id is None:
                raise RuntimeError("任务成功但未返回 file_id")
            return int(file_id)
        if normalized in {"failed", "expired"}:
            raise RuntimeError(f"任务结束状态: {normalized}")
        if normalized != "processing":
            raise RuntimeError(f"未知任务状态: {status}")
        time.sleep(poll_interval)


def download_file(api_key: str, file_id: int, output: Path) -> None:
    ensure_output_path(output)
    resp = request_with_retries(
        "GET",
        f"{BASE_URL}/files/retrieve_content?file_id={file_id}",
        headers={"Authorization": f"Bearer {api_key}"},
        stream=True,
        timeout=60,
        max_retries=2,
    )
    with output.open("wb") as fp:
        for chunk in resp.iter_content(chunk_size=8192):
            if chunk:
                fp.write(chunk)


def list_voices(api_key: str, voice_type: str = "all") -> dict[str, Any]:
    resp = request_with_retries(
        "POST",
        f"{BASE_URL}/get_voice",
        headers=get_headers(api_key),
        json={"voice_type": voice_type},
        timeout=30,
        max_retries=2,
    )
    data = resp.json()
    base = data.get("base_resp", {})
    if base.get("status_code") != 0:
        raise RuntimeError(f"查询音色失败: {base.get('status_msg', 'unknown')}")
    return data


def delete_voice(api_key: str, voice_type: str, voice_id: str) -> dict[str, Any]:
    resp = request_with_retries(
        "POST",
        f"{BASE_URL}/delete_voice",
        headers=get_headers(api_key),
        json={"voice_type": voice_type, "voice_id": voice_id},
        timeout=30,
        max_retries=2,
    )
    data = resp.json()
    base = data.get("base_resp", {})
    if base.get("status_code") != 0:
        raise RuntimeError(f"删除音色失败: {base.get('status_msg', 'unknown')}")
    return data


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="MiniMax 异步语音合成与音色管理")
    parser.add_argument("--env-file", type=str, default=None, help=".env 绝对路径，可选")
    parser.add_argument("--api-key", type=str, default=None, help="直接传入 API Key（优先级最高）")

    sub = parser.add_subparsers(dest="command", required=True)

    synth = sub.add_parser("synthesize", help="执行异步语音合成并下载音频")
    synth.add_argument("--text", type=str, help="待合成文本")
    synth.add_argument("--file", type=str, help="待合成文本文件路径（txt/zip）")
    synth.add_argument("--voice-id", type=str, default="English_Trustworthy_Man")
    synth.add_argument(
        "--model",
        type=str,
        default="speech-2.6-hd",
        choices=["speech-2.6-hd", "speech-2.6-turbo", "speech-02-hd", "speech-02-turbo"],
    )
    synth.add_argument("--speed", type=float, default=1.0)
    synth.add_argument("--volume", type=float, default=1.0)
    synth.add_argument("--pitch", type=int, default=0)
    synth.add_argument("--language-boost", type=str, default="auto")
    synth.add_argument("--format", type=str, default="mp3", choices=["mp3", "pcm", "flac"])
    synth.add_argument("--sample-rate", type=int, default=32000, choices=[8000, 16000, 22050, 24000, 32000, 44100])
    synth.add_argument("--bitrate", type=int, default=128000, choices=[32000, 64000, 128000, 256000])
    synth.add_argument("--channel", type=int, default=1, choices=[1, 2])
    synth.add_argument("--pronunciation-dict", type=str, help='JSON 数组，如 ["燕少飞/(yan4)(shao3)(fei1)"]')
    synth.add_argument("--output", type=str, default=None, help="输出文件路径")
    synth.add_argument("--poll-interval", type=float, default=3.0)
    synth.add_argument("--max-poll-time", type=float, default=600.0)

    voices = sub.add_parser("voices", help="查询可用音色")
    voices.add_argument(
        "--voice-type",
        type=str,
        default="all",
        choices=["system", "voice_cloning", "voice_generation", "all"],
    )
    voices.add_argument("--pretty", action="store_true", help="更友好的列表输出")

    dvoice = sub.add_parser("delete-voice", help="删除已创建音色")
    dvoice.add_argument("--voice-type", required=True, choices=["voice_cloning", "voice_generation"])
    dvoice.add_argument("--voice-id", required=True)
    dvoice.add_argument("--confirm", action="store_true", help="跳过确认")

    return parser.parse_args()


def resolve_api_key(args: argparse.Namespace) -> str:
    load_env_file(args.env_file)
    api_key = args.api_key or os.getenv(ENV_KEY)
    if not api_key:
        raise RuntimeError(
            "未找到 API Key。请在 .env 中设置 MINIMAX_API_KEY，或使用 --api-key 明确传入。"
        )
    return api_key


def render_voices_pretty(data: dict[str, Any]) -> str:
    lines: list[str] = []
    for section in ("system_voice", "voice_cloning", "voice_generation"):
        items = data.get(section) or []
        if not items:
            continue
        lines.append(f"[{section}]")
        for item in items:
            voice_id = item.get("voice_id", "")
            voice_name = item.get("voice_name", "")
            created_time = item.get("created_time", "")
            desc = " | ".join(item.get("description", []) or [])
            parts = [f"id={voice_id}"]
            if voice_name:
                parts.append(f"name={voice_name}")
            if created_time:
                parts.append(f"created_time={created_time}")
            if desc:
                parts.append(f"desc={desc}")
            lines.append("  - " + ", ".join(parts))
    return "\n".join(lines) if lines else "无音色数据"


def run_synthesize(args: argparse.Namespace, api_key: str) -> None:
    if not args.text and not args.file:
        raise ValueError("synthesize 模式下必须提供 --text 或 --file（二选一）")
    if args.text and args.file:
        raise ValueError("synthesize 模式下 --text 与 --file 只能二选一")

    pronunciation_dict = None
    if args.pronunciation_dict:
        parsed = json.loads(args.pronunciation_dict)
        if not isinstance(parsed, list):
            raise ValueError("--pronunciation-dict 必须是 JSON 数组")
        pronunciation_dict = [str(v) for v in parsed]

    text_file_id: int | None = None
    if args.file:
        text_file_id = upload_file(api_key, Path(args.file))

    task_id = create_task(
        api_key,
        text=args.text,
        text_file_id=text_file_id,
        voice_id=args.voice_id,
        model=args.model,
        speed=args.speed,
        volume=args.volume,
        pitch=args.pitch,
        language_boost=args.language_boost,
        audio_format=args.format,
        sample_rate=args.sample_rate,
        bitrate=args.bitrate,
        channel=args.channel,
        pronunciation_dict=pronunciation_dict,
    )
    file_id = wait_for_completion(api_key, task_id, args.poll_interval, args.max_poll_time)

    if args.output:
        output_path = Path(args.output)
    elif args.file:
        stem = Path(args.file).stem
        output_path = Path.cwd() / f"{stem}.{args.format}"
    else:
        output_path = Path.cwd() / f"output.{args.format}"

    download_file(api_key, file_id, output_path)
    print(json.dumps({"task_id": task_id, "file_id": file_id, "output": str(output_path)}, ensure_ascii=False))


def main() -> int:
    args = parse_args()
    try:
        api_key = resolve_api_key(args)

        if args.command == "synthesize":
            run_synthesize(args, api_key)
        elif args.command == "voices":
            data = list_voices(api_key, args.voice_type)
            if args.pretty:
                print(render_voices_pretty(data))
            else:
                print(json.dumps(data, ensure_ascii=False))
        elif args.command == "delete-voice":
            if not args.confirm:
                answer = input(f"确认删除音色 {args.voice_id} ({args.voice_type})? [y/N]: ").strip().lower()
                if answer != "y":
                    print("已取消")
                    return 0
            data = delete_voice(api_key, args.voice_type, args.voice_id)
            print(json.dumps(data, ensure_ascii=False))
        else:
            raise RuntimeError(f"未知命令: {args.command}")
        return 0
    except KeyboardInterrupt:
        print("用户中断", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
