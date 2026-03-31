from unittest.mock import Mock

from scripts import minimax_gen_audio as app


def _resp(json_data, status_code=200):
    resp = Mock()
    resp.status_code = status_code
    resp.json = Mock(return_value=json_data)
    resp.raise_for_status = Mock()
    resp.iter_content = Mock(return_value=[b"a", b"b"])
    return resp


def test_create_task_text_payload(monkeypatch):
    captured = {}

    def fake_request(method, url, timeout=None, **kwargs):
        captured["method"] = method
        captured["url"] = url
        captured["json"] = kwargs["json"]
        return _resp({"task_id": "t1", "base_resp": {"status_code": 0, "status_msg": "success"}})

    monkeypatch.setattr(app.requests, "request", fake_request)

    task_id = app.create_task(
        "k",
        text="hello",
        text_file_id=None,
        voice_id="English_Trustworthy_Man",
        model="speech-2.6-hd",
        speed=1.0,
        volume=1.0,
        pitch=0,
        language_boost="auto",
        audio_format="mp3",
        sample_rate=32000,
        bitrate=128000,
        channel=1,
        pronunciation_dict=["omg/oh my god"],
    )

    assert task_id == "t1"
    assert captured["method"] == "POST"
    assert captured["url"].endswith("/t2a_async_v2")
    assert captured["json"]["text"] == "hello"
    assert captured["json"]["audio_setting"]["audio_sample_rate"] == 32000
    assert captured["json"]["pronunciation_dict"]["tone"] == ["omg/oh my god"]


def test_upload_file_success(monkeypatch, tmp_path):
    test_file = tmp_path / "in.txt"
    test_file.write_text("abc", encoding="utf-8")

    def fake_request(method, url, timeout=None, **kwargs):
        assert method == "POST"
        assert url.endswith("/files/upload")
        assert kwargs["data"]["purpose"] == "t2a_async_input"
        return _resp({"file": {"file_id": 123}, "base_resp": {"status_code": 0, "status_msg": "success"}})

    monkeypatch.setattr(app.requests, "request", fake_request)
    out = app.upload_file("k", test_file)
    assert out == 123


def test_wait_for_completion_success(monkeypatch):
    seq = iter([("processing", None), ("success", 9)])
    monkeypatch.setattr(app, "query_task", lambda api_key, task_id: next(seq))
    monkeypatch.setattr(app.time, "sleep", lambda _: None)
    out = app.wait_for_completion("k", "tid", poll_interval=0, max_poll_time=20)
    assert out == 9


def test_wait_for_completion_timeout(monkeypatch):
    t = iter([0.0, 1.0, 3.0])
    monkeypatch.setattr(app.time, "time", lambda: next(t))
    monkeypatch.setattr(app, "query_task", lambda api_key, task_id: ("processing", None))
    monkeypatch.setattr(app.time, "sleep", lambda _: None)

    try:
        app.wait_for_completion("k", "tid", poll_interval=0, max_poll_time=2.0)
        assert False, "should timeout"
    except TimeoutError:
        assert True


def test_list_voices_and_delete_voice(monkeypatch):
    calls = {"n": 0}

    def fake_request(method, url, timeout=None, **kwargs):
        calls["n"] += 1
        if url.endswith("/get_voice"):
            return _resp(
                {
                    "system_voice": [{"voice_id": "sys1", "voice_name": "系统1", "description": []}],
                    "base_resp": {"status_code": 0, "status_msg": "success"},
                }
            )
        return _resp(
            {
                "voice_id": "v1",
                "base_resp": {"status_code": 0, "status_msg": "success"},
            }
        )

    monkeypatch.setattr(app.requests, "request", fake_request)

    voices = app.list_voices("k", "all")
    assert voices["system_voice"][0]["voice_id"] == "sys1"

    deleted = app.delete_voice("k", "voice_generation", "v1")
    assert deleted["voice_id"] == "v1"
    assert calls["n"] == 2
