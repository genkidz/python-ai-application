"""Gemini API の薄いラッパー。"""
from __future__ import annotations

from typing import Iterator

from google import genai
from google.genai import types

DEFAULT_MODEL = "gemini-3.5-flash-lite"


def stream_text(
    api_key: str,
    model: str,
    system_instruction: str,
    prompt: str,
) -> Iterator[str]:
    """テキストをストリーミング生成し、チャンクごとに yield する。"""
    client = genai.Client(api_key=api_key)
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
    )
    for chunk in client.models.generate_content_stream(
        model=model, contents=prompt, config=config
    ):
        if chunk.text:
            yield chunk.text
