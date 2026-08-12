import json
import os
import time
import urllib.error
import urllib.request


def complete(messages):
    api_key = os.getenv("LLM_API_KEY")
    if not api_key:
        raise RuntimeError("服务端尚未设置 LLM_API_KEY")

    request = urllib.request.Request(
        os.getenv("LLM_API_URL", "https://api.moonshot.cn/v1/chat/completions"),
        data=json.dumps(
            {"model": os.getenv("LLM_MODEL", "kimi-k2.6"), "messages": messages}
        ).encode(),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            retryable = error.code in {429, 500, 502, 503, 504}
            if not retryable or attempt == 2:
                detail = error.read().decode(errors="replace")
                raise RuntimeError(f"模型 API 请求失败（{error.code}）：{detail}") from error
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            if attempt == 2:
                raise RuntimeError(f"模型 API 请求失败：{error}") from error
        time.sleep(2**attempt)
