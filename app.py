"""AIライティングツール (個人用) - Streamlit + Gemini API"""
from __future__ import annotations

import os
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv

from writing_tools.gemini_client import DEFAULT_MODEL, stream_text
from writing_tools.tools import SYSTEM_BASE, TOOLS, TOOLS_BY_ID, Field

load_dotenv()

st.set_page_config(page_title="AIライティングツール", page_icon=":material/edit_note:", layout="wide")

if "history" not in st.session_state:
    st.session_state.history = []  # {time, tool, output}
if "last" not in st.session_state:
    st.session_state.last = None  # 直近の生成結果 {tool, output}


def render_field(tool_id: str, f: Field):
    key = f"{tool_id}_{f.key}"
    if f.kind == "text":
        return st.text_input(f.label, placeholder=f.placeholder, help=f.help or None, key=key)
    if f.kind == "area":
        return st.text_area(f.label, placeholder=f.placeholder, height=220, key=key)
    if f.kind == "select":
        return st.selectbox(f.label, f.options, index=f.options.index(f.default), key=key)
    if f.kind == "slider":
        return st.slider(f.label, f.min, f.max, f.default, f.step, key=key)
    raise ValueError(f.kind)


# --- サイドバー -------------------------------------------------------------
with st.sidebar:
    st.title("AIライティング")
    st.caption("用途を選んで、下書きから仕上げまで。")
    choice = st.radio(
        "ツールを選択",
        [t.id for t in TOOLS],
        format_func=lambda i: f"{TOOLS_BY_ID[i].icon} {TOOLS_BY_ID[i].name}",
        label_visibility="collapsed",
    )
    st.space("medium")
    with st.expander("設定", icon=":material/settings:"):
        api_key = st.text_input(
            "Gemini API キー",
            value=os.getenv("GEMINI_API_KEY", ""),
            type="password",
            help=".env の GEMINI_API_KEY でも設定できます",
        )
        model = st.text_input("モデル", value=os.getenv("GEMINI_MODEL", DEFAULT_MODEL))
    with st.expander(f"履歴 ({len(st.session_state.history)})", icon=":material/history:"):
        if not st.session_state.history:
            st.caption("生成すると、ここに残ります。")
        for i, h in enumerate(reversed(st.session_state.history)):
            with st.popover(f"{h['time']} {h['tool']}", width="stretch"):
                st.markdown(h["output"])
        if st.session_state.history and st.button("履歴を消去", icon=":material/delete:"):
            st.session_state.history = []
            st.session_state.last = None
            st.rerun()

tool = TOOLS_BY_ID[choice]


def render_result_actions(output: str) -> None:
    st.caption(f"{len(output):,} 文字")
    st.download_button(
        "Markdownで保存", output, file_name=f"{tool.id}.md", mime="text/markdown",
        icon=":material/download:",
    )
    with st.expander("コピー用テキスト", icon=":material/content_copy:"):
        st.code(output, language=None)


# --- メイン -----------------------------------------------------------------
st.title(f"{tool.icon} {tool.name}")
st.caption(tool.description)

form_col, result_col = st.columns([5, 6], gap="large")

with form_col:
    values = {f.key: render_field(tool.id, f) for f in tool.fields}
    # 必須: 主入力(text / topic / original)が空でないこと
    main_key = next(k for k in ("text", "topic", "original") if k in values)
    clicked = st.button("生成する", type="primary", icon=":material/auto_fix_high:", width="stretch")

with result_col:
    st.subheader("生成結果")
    result_box = st.container(border=True, height=640)

with form_col:
    stream = None
    if clicked:
        if not api_key:
            st.error("サイドバーの設定で Gemini API キーを入力してください。")
        elif not values[main_key].strip():
            st.warning(f"「{next(f.label for f in tool.fields if f.key == main_key)}」を入力してください。")
        else:
            stream = True

with result_box:
    last = st.session_state.last
    if stream:
        try:
            with st.spinner("生成中..."):
                chunks = stream_text(api_key, model, SYSTEM_BASE, tool.build_prompt(values))
                first = next(chunks, "")

            def _gen():
                yield first
                yield from chunks

            output = st.write_stream(_gen())
            st.session_state.history.append(
                {"time": datetime.now().strftime("%H:%M"), "tool": f"{tool.icon}{tool.name}", "output": output}
            )
            st.session_state.last = {"tool": tool.id, "output": output}
            render_result_actions(output)
        except Exception as e:  # APIキー不正・通信エラー等
            st.error(f"生成に失敗しました: {e}")
    elif last and last["tool"] == tool.id:
        st.markdown(last["output"])
        render_result_actions(last["output"])
    else:
        st.caption("左の入力を済ませて「生成する」を押すと、ここに結果が出ます。")
