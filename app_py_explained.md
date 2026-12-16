# 100行のPythonでAIライティングツールを作る: `app.py` を読み解く

Streamlit と Gemini API で作った、個人用のAIライティングツールの `app.py` を解説します。ブログ記事、メール返信、要約、校正、翻訳など9種類のツールがありますが、`app.py` は100行足らずです。

## 1. 全体像: データ駆動の設計

このアプリでは、画面を手で組み立てていません。「ツールの定義」というデータを用意し、`app.py` がそこから画面を自動生成します。

```
writing_tools/tools.py        ← ツール定義(入力欄 + プロンプトの作り方)
        ↓ 読み込む
app.py                        ← 定義から画面を自動生成、ボタンで生成を実行
        ↓ 呼び出す
writing_tools/gemini_client.py ← Gemini API のストリーミング呼び出し
```

役割は次のように分かれています。

| ファイル | 役割 |
|---|---|
| `tools.py` | 何を入力させるか、どんなプロンプトにするか |
| `app.py` | 画面の描画、ボタン処理、履歴管理 |
| `gemini_client.py` | API との通信だけ |

新しいツールを足したいときは、`tools.py` に1つ書き足せば済みます。`app.py` は触りません。

## 2. 前提知識: ツール定義はこうなっている

`app.py` を読む前に、`tools.py` のデータ構造を押さえておきます。

```python
@dataclass
class Field:          # 入力欄1つぶん
    key: str          # 識別子 (例: "topic")
    label: str        # 画面に出す名前
    kind: str = "text"  # text | area | select | slider
    ...

@dataclass
class Tool:           # ツール1つぶん
    id: str
    icon: str
    name: str
    description: str
    fields: list[Field]
    build_prompt: Callable[[dict], str]   # 入力値 → プロンプト文字列
```

たとえば「要約」ツールは、こう定義されています。

```python
Tool(
    id="summary", icon="📄", name="要約",
    description="長い文章を短くまとめます。",
    fields=[
        Field("text", "要約したい文章", "area"),
        Field("style", "形式", "select", ["箇条書き", "1段落", "要点+結論"], "箇条書き"),
        Field("length", "目標文字数", "slider", default=300, min=50, max=1500, step=50),
    ],
    build_prompt=summary_prompt,
)
```

入力欄の一覧と、入力値からプロンプトを作る関数をセットで持っています。

## 3. `app.py` を上から読む

### 3-1. 初期化 (1〜18行目)

```python
load_dotenv()
st.set_page_config(page_title="AIライティングツール", page_icon="✍️", layout="wide")

if "history" not in st.session_state:
    st.session_state.history = []
```

- `load_dotenv()` は `.env` を読み込み、`GEMINI_API_KEY` などを環境変数にします。
- `st.set_page_config` はタブのタイトルとアイコン、横幅いっぱいのレイアウトを指定します。
- `st.session_state` は、Streamlit で状態を保持するための場所です。ここが重要です。

**Streamlit は、ボタンを押すたびに `app.py` を最初から最後まで再実行します。** 普通の変数は毎回リセットされます。履歴のように残したいものは `session_state` に入れます。`if "history" not in ...` と確認しているのは、初回だけ空リストを作り、再実行で上書きしないためです。

履歴はブラウザのセッション中だけ保持されます。DBやファイルへの保存は、意図的にしていません。

### 3-2. 入力欄を描画する関数 (21〜31行目)

```python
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
```

この関数が、データ駆動の中心です。`Field.kind` の値を見て、対応するStreamlitのウィジェットに振り分けます。

| kind | ウィジェット |
|---|---|
| `text` | 1行入力 |
| `area` | 複数行入力 |
| `select` | プルダウン |
| `slider` | スライダー |

見ておきたい点が2つあります。

- **`key=f"{tool_id}_{f.key}"`**: ブログの「文体」とメールの「文体」はどちらも `tone` です。ウィジェットのキーが重複するとStreamlitがエラーにするため、ツールIDを前に付けて `blog_tone` / `email_tone` のように区別しています。副次的な利点もあります。ツールを切り替えても、各ツールの入力内容がそれぞれ保持されます。
- **最後の `raise ValueError`**: 未知の `kind` を黙って無視せず、すぐエラーにします。定義ミスに早く気づけます。

### 3-3. サイドバー (34〜59行目)

```python
with st.sidebar:
    st.title("✍️ AIライティング")
    choice = st.radio(
        "ツールを選択",
        [t.id for t in TOOLS],
        format_func=lambda i: f"{TOOLS_BY_ID[i].icon} {TOOLS_BY_ID[i].name}",
    )
```

ラジオボタンの選択肢には `id` を渡し、表示だけ `format_func` で「📝 ブログ記事」のように整えています。内部ではIDで扱い、見た目は別に作る、という分け方です。`choice` には選ばれたツールの `id` が入ります。

次は設定欄です。

```python
api_key = st.text_input(
    "Gemini API キー",
    value=os.getenv("GEMINI_API_KEY", ""),
    type="password", ...
)
model = st.text_input("モデル", value=os.getenv("GEMINI_MODEL", DEFAULT_MODEL))
```

- 初期値は環境変数 (`.env`) から取ります。画面から上書き入力もできます。
- `type="password"` で、キーが画面に表示されません。
- モデル名もコードに固定せず、環境変数または画面で切り替えられます。

最後は履歴欄です。

```python
for i, h in enumerate(reversed(st.session_state.history)):
    with st.popover(f"{h['time']} {h['tool']}", use_container_width=True):
        st.markdown(h["output"])
if st.session_state.history and st.button("履歴を消去"):
    st.session_state.history = []
    st.rerun()
```

- `reversed` で新しい順に並べ、クリックで内容を見られるポップオーバーにしています。
- 消去後に `st.rerun()` を呼んでいます。履歴欄はボタンより前に描画済みなので、これがないと消去が画面に反映されないためです。

### 3-4. メイン画面: フォームの自動生成 (61〜67行目)

```python
tool = TOOLS_BY_ID[choice]

st.header(f"{tool.icon} {tool.name}")
st.caption(tool.description)

values = {f.key: render_field(tool.id, f) for f in tool.fields}
```

最後の1行が、このアプリの肝です。

- 選ばれたツールの `fields` を順に `render_field` に渡して、入力欄を描画します。
- 各ウィジェットが返した入力値を `{key: 値}` の辞書に集めます。

ブログなら `{"topic": "...", "audience": "...", "tone": "丁寧", "length": 2000, ...}` のような辞書になります。この辞書をそのまま `build_prompt` に渡せば、プロンプトが完成します。

### 3-5. 必須チェック (69〜70行目)

```python
main_key = next(k for k in ("text", "topic", "original") if k in values)
```

「主入力(メインの入力欄)」を探す処理です。ツールごとに主入力のキーが違います(ブログは `topic`、メールは `original`、他は `text`)。そこで3つの候補を順に調べ、最初に見つかったものを必須項目にします。

この関数の前提に注意が必要です。**新ツールには `text` / `topic` / `original` のいずれかのキーが必要**です。どれもないと `next()` が `StopIteration` を出します。

### 3-6. 生成ボタンと検証 (72〜76行目)

```python
if st.button("生成する", type="primary"):
    if not api_key:
        st.error("サイドバーの設定で Gemini API キーを入力してください。")
    elif not values[main_key].strip():
        st.warning(f"「{...}」を入力してください。")
    else:
        ...
```

API を呼ぶ前に、次の2点を確認します。

1. APIキーがあるか。
2. 主入力が空(または空白だけ)でないか。`.strip()` で空白だけの入力も弾きます。

空のままAPIを呼ぶと、課金やレート制限を無駄に消費します。その手前で止めています。

### 3-7. ストリーミング生成 (77〜96行目)

ここが一番の読みどころです。

```python
try:
    with st.spinner("生成中..."):
        stream = stream_text(api_key, model, SYSTEM_BASE, tool.build_prompt(values))
        first = next(stream, "")

    def _gen():
        yield first
        yield from stream

    st.divider()
    output = st.write_stream(_gen())
```

#### なぜ「最初の1チャンク」だけ別に取るのか

`stream_text` はジェネレータ(`yield` を使う関数)です。**ジェネレータは、最初に値を要求されるまで中身が実行されません。** `stream_text(...)` を呼んだだけでは、APIとの通信はまだ始まっていません。

そこで `next(stream, "")` で最初のチャンクを取り出し、通信を始めます。これには2つの狙いがあります。

1. **スピナーの表示範囲**: 「生成中...」のスピナーを、AIが最初の文字を返すまで出しておけます。以降は `write_stream` が文字を流し込むので、スピナーは不要になります。
2. **エラーの早期検出**: APIキーの誤りなどは、最初のチャンクを取る時点で例外になります。これを `try` の中で捕まえられます。

取り出した `first` は、あとで先頭に戻す必要があります。そのために `_gen()` で `first` を先に `yield` し、続けて残りのストリームを `yield from` でつなぎ直しています。

#### 表示と履歴

```python
output = st.write_stream(_gen())
```

`st.write_stream` はチャンクを受け取りながら画面にタイピング風に表示します。完了すると、全文を連結した文字列を返します。

```python
st.session_state.history.append({"time": ..., "tool": ..., "output": output})
st.download_button("Markdownで保存", output, file_name=f"{tool.id}.md", mime="text/markdown")
with st.expander("コピー用テキスト"):
    st.code(output, language=None)
```

- 履歴に追加します。
- Markdownファイルとして保存するボタンを出します。
- `st.code` でコピー用のテキストを出します。コードブロックには右上にコピーボタンが付くので、手軽です。

#### エラー処理

```python
except Exception as e:  # APIキー不正・通信エラー等
    st.error(f"生成に失敗しました: {e}")
```

APIの失敗はここで捕まえ、赤いエラー表示にします。アプリは落ちず、原因(`e`)も画面に出ます。

## 4. 裏側: `gemini_client.py` と `SYSTEM_BASE`

`app.py` が呼ぶ `stream_text` はとても短い関数です。

```python
def stream_text(api_key, model, system_instruction, prompt) -> Iterator[str]:
    client = genai.Client(api_key=api_key)
    config = types.GenerateContentConfig(system_instruction=system_instruction)
    for chunk in client.models.generate_content_stream(
        model=model, contents=prompt, config=config
    ):
        if chunk.text:
            yield chunk.text
```

- `generate_content_stream` でチャンクを順次受け取り、テキストがあるものだけ `yield` します。
- `system_instruction` には全ツール共通の `SYSTEM_BASE` を渡します。内容は「プロとして振る舞い、前置きなしで本文だけ出力する」という指示です。「はい、承知しました。以下が記事です」のような余計な一言が付かなくなります。

役割は、プロンプトの個別部分は各ツールの `build_prompt` が作り、共通ルールは `SYSTEM_BASE` が担う、と整理できます。`app.py` 自体にプロンプトの文言は書かれていません。

## 5. 処理の流れまとめ

```
ユーザーがツールを選ぶ
   ↓
fields から入力欄を自動描画 (render_field)
   ↓
「生成する」クリック → スクリプト全体が再実行される
   ↓
APIキー・主入力のチェック
   ↓
build_prompt(values) でプロンプト作成
   ↓
stream_text → Gemini が少しずつ返答 → write_stream で逐次表示
   ↓
履歴に追加 + 保存ボタン + コピー用テキスト
```

## 6. 設計のうまい点と、気をつける点

**うまい点**

- 画面ロジック(`app.py`)、ツール定義(`tools.py`)、API通信(`gemini_client.py`)がきれいに分かれています。
- ツール追加が `tools.py` への追記だけで済みます。
- API呼び出し前の検証、例外の画面表示など、個人ツールでも使い勝手を落とさない配慮があります。

**気をつける点**

- **主入力のキー制約**: 前述のとおり、`text` / `topic` / `original` のいずれかが必須です。
- **保存ボタン押下で結果が消える**: `st.download_button` を押すとスクリプトが再実行されます。そのとき「生成する」ボタンは `False` に戻るため、画面上の生成結果は消えます。保存したファイルは無事で、内容は履歴からも見られます。ただ、「保存したら結果が消えた」と驚くことがあります。気になるなら、`session_state` に結果を保存しておき、ボタンの外で表示する形に直せます。
- **履歴ループの未使用変数**: `enumerate` の `i` は使われていません。動作に影響はありません。

## まとめ

`app.py` のポイントは次の3つです。

1. **ツール定義から画面を自動生成**する(`render_field` と辞書内包表記)。
2. **ジェネレータとストリーミング**で、AIの返答をリアルタイムに表示する(`first = next(...)` の工夫)。
3. **`session_state` で履歴を保持**し、API失敗は `try/except` で受け止める。

Streamlitの「操作のたびに全体を再実行する」という性質を押さえると、各所の書き方に納得がいくはずです。次のステップとしては、`tools.py` に自分用のツールを1つ追加してみるのがおすすめです。`app.py` を触らずに画面へ反映されるので、設計の気持ちよさを体感できます。
