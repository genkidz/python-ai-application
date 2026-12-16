# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

個人用のAIライティングツール (Streamlit + Gemini API / `google-genai` SDK)。DB・認証は意図的に持たない。UI・プロンプトは日本語。

## Commands

```bash
.venv/bin/streamlit run app.py          # 起動 (http://localhost:8501)
.venv/bin/pip install -r requirements.txt
```

- API キーは `.env` の `GEMINI_API_KEY` (雛形は `.env.example`)、またはサイドバーの設定欄から入力。モデルは `GEMINI_MODEL` (既定 `gemini-3.5-flash-lite`)。
- テスト・Lint は未整備。画面の動作確認は `streamlit.testing.v1.AppTest.from_file("app.py")` でヘッドレスに行える (API 呼び出しなしで全ツールの描画を検証可能)。

## Architecture

UI はツール定義から自動生成される、データ駆動の構成。

- `writing_tools/tools.py`: 各ツールを `Tool` dataclass (`id`, `name`, `fields: list[Field]`, `build_prompt`) として `TOOLS` に列挙。`build_prompt(values: dict) -> str` が入力値からプロンプトを組み立てる。
- `app.py`: サイドバーで `TOOLS` から選択 → `Field.kind` (`text`/`area`/`select`/`slider`) に応じて入力ウィジェットを描画 → 「生成する」で `stream_text` を呼び `st.write_stream` で表示。履歴は `st.session_state.history` のみ (永続化なし)。
- `writing_tools/gemini_client.py`: `generate_content_stream` の薄いラッパー。`system_instruction` は共通の `SYSTEM_BASE` (前置きなしで本文のみ出力させる指示)。

### ツール追加時の注意

`TOOLS` に `Tool(...)` を足せば UI に反映される。ただし `app.py` は入力必須チェックのため、各ツールの `fields` に `text` / `topic` / `original` のいずれかのキーがあることを前提にしている (主入力が空だと生成を拒否)。Field の `key` はウィジェットの session_state キー (`{tool.id}_{key}`) にも使われるため、ツール内で一意にすること。

## Conventions

- ユーザー向けの文言 (UI ラベル・エラー表示・プロンプト) は日本語で統一する。コード中の識別子・コメントの言語は既存コードに合わせる。
- `temperature` / `top_p` / `top_k` は API に渡さない (Gemini 3.5 Flash-Lite で非推奨のため)。
- 型ヒントを付ける。外部依存は `requirements.txt` に追記し、不要な依存は増やさない (DB・認証・永続化は意図的に持たない方針を崩さない)。
- プロンプトの組み立ては `tools.py` の `build_prompt` に集約し、`app.py` にプロンプト文言を書かない。共通の出力ルールは `SYSTEM_BASE` で管理する。
- API 失敗は `app.py` で捕捉して `st.error` で表示する (アプリを落とさない)。例外を握りつぶさず、原因がわかる文言を出す。

## Do / Don't

- `.env` と API キーは読み取り・表示・ログ出力・コミットをしない。`.env.example` にも実キーを書かない。
- 実際の Gemini API 呼び出しはユーザーが依頼したときのみ行う (課金・レート制限のため)。動作確認は `AppTest` を優先する。
- `.venv/` と `__pycache__/` は編集・コミットしない (`.gitignore` 済み)。
- モデル名は `GEMINI_MODEL` で切り替えられる設計のため、コードにハードコードしない。
- 依頼範囲外のリファクタリングや、ツール以外の機能 (履歴の永続化など) の追加はしない。必要そうなら先に提案する。
