"""各ライティングツールの定義。

新しいツールを追加するには、`TOOLS` に `Tool` を1つ追加するだけでUIに反映される。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

SYSTEM_BASE = (
    "あなたは優秀な日本語のプロ編集者・ライターです。"
    "指示された成果物の本文のみを出力し、前置きや余計な説明は書かないでください。"
    "出力はMarkdown形式で構いません。"
)

TONES = ["丁寧", "カジュアル", "フォーマット(ビジネス)", "フレンドリー", "論理的・専門的", "ユーモラス"]


@dataclass
class Field:
    key: str
    label: str
    kind: str = "text"  # text | area | select | slider
    options: list[str] = field(default_factory=list)
    default: object = ""
    placeholder: str = ""
    help: str = ""
    min: int = 0
    max: int = 0
    step: int = 1


@dataclass
class Tool:
    id: str
    icon: str
    name: str
    description: str
    fields: list[Field]
    build_prompt: Callable[[dict], str]


def _opt(label: str, value: str) -> str:
    return f"- {label}: {value}\n" if value else ""


# --- プロンプト生成 ---------------------------------------------------------

def blog_prompt(v: dict) -> str:
    return (
        "以下の条件でブログ記事を執筆してください。\n"
        "構成: タイトル → 導入 → 見出し(H2/H3)付きの本文 → まとめ。\n\n"
        + _opt("テーマ", v["topic"])
        + _opt("ターゲット読者", v["audience"])
        + _opt("キーワード(自然に含める)", v["keywords"])
        + _opt("文体", v["tone"])
        + _opt("目標文字数", f'{v["length"]}字程度')
        + _opt("補足・含めたい内容", v["notes"])
    )


def email_prompt(v: dict) -> str:
    return (
        "以下の受信メールに対する返信メールを作成してください。\n"
        "件名(Re:)・宛名・本文・署名の流れで書いてください。\n\n"
        + _opt("文体", v["tone"])
        + _opt("返信で伝えたい要点", v["points"])
        + f"\n【受信メール】\n{v['original']}\n"
    )


def summary_prompt(v: dict) -> str:
    style = {
        "箇条書き": "箇条書きで",
        "1段落": "1つの段落で",
        "要点+結論": "「要点(箇条書き)」と「結論(1文)」の2部構成で",
    }[v["style"]]
    return (
        f"以下の文章を{v['length']}字程度で、{style}要約してください。"
        "原文にない情報は加えないでください。\n\n"
        f"【原文】\n{v['text']}\n"
    )


def proofread_prompt(v: dict) -> str:
    return (
        "以下の文章を校正・推敲してください。\n"
        "出力は次の2部構成にしてください。\n"
        "## 修正後の文章\n(修正済みの全文)\n"
        "## 主な修正点\n(変更箇所とその理由を箇条書きで)\n\n"
        + _opt("重視する点", v["focus"])
        + f"\n【原文】\n{v['text']}\n"
    )


def rewrite_prompt(v: dict) -> str:
    return (
        f"以下の文章を「{v['tone']}」の文体に書き換えてください。"
        "意味・事実は変えないでください。\n\n"
        f"【原文】\n{v['text']}\n"
    )


def translate_prompt(v: dict) -> str:
    return (
        f"以下の文章を{v['target']}に翻訳してください。"
        "自然で読みやすい表現にし、固有名詞や数値は正確に保ってください。\n\n"
        f"【原文】\n{v['text']}\n"
    )


def sns_prompt(v: dict) -> str:
    return (
        f"以下の内容を元に、{v['platform']}向けの投稿文を{v['count']}パターン作成してください。"
        "各パターンは切り口を変え、「### パターンN」の見出しで区切ってください。\n\n"
        + _opt("文体", v["tone"])
        + _opt("ハッシュタグ", v["hashtag"])
        + f"\n【内容】\n{v['text']}\n"
    )


def title_prompt(v: dict) -> str:
    return (
        f"以下の内容に合うタイトル案を{v['count']}個、番号付きリストで提案してください。"
        "クリックしたくなる表現・検索されやすい表現・簡潔な表現をバランス良く混ぜてください。\n\n"
        + _opt("文体", v["tone"])
        + f"\n【内容】\n{v['text']}\n"
    )


def expand_prompt(v: dict) -> str:
    return (
        "以下のメモ・箇条書きを、読みやすい文章に膨らませてください。\n\n"
        + _opt("用途", v["purpose"])
        + _opt("文体", v["tone"])
        + _opt("目標文字数", f'{v["length"]}字程度')
        + f"\n【メモ】\n{v['text']}\n"
    )


# --- ツール一覧 -------------------------------------------------------------

TOOLS: list[Tool] = [
    Tool(
        id="blog", icon="📝", name="ブログ記事",
        description="テーマから構成付きのブログ記事を書きます。",
        fields=[
            Field("topic", "テーマ / タイトル案", "text", placeholder="例: 在宅ワークの集中力を上げる方法"),
            Field("audience", "ターゲット読者", "text", placeholder="例: 20代のリモートワーカー"),
            Field("keywords", "キーワード(カンマ区切り)", "text"),
            Field("tone", "文体", "select", TONES, "丁寧"),
            Field("length", "目標文字数", "slider", default=2000, min=500, max=6000, step=250),
            Field("notes", "補足・含めたい内容", "area"),
        ],
        build_prompt=blog_prompt,
    ),
    Tool(
        id="email", icon="✉️", name="メール返信",
        description="受信メールと要点から返信文を作ります。",
        fields=[
            Field("original", "受信メール", "area", placeholder="返信したいメールを貼り付け"),
            Field("points", "返信で伝えたい要点", "area", placeholder="例: 日程はOK、資料は明日送る"),
            Field("tone", "文体", "select", TONES, "フォーマット(ビジネス)"),
        ],
        build_prompt=email_prompt,
    ),
    Tool(
        id="summary", icon="📄", name="要約",
        description="長い文章を短くまとめます。",
        fields=[
            Field("text", "要約したい文章", "area"),
            Field("style", "形式", "select", ["箇条書き", "1段落", "要点+結論"], "箇条書き"),
            Field("length", "目標文字数", "slider", default=300, min=50, max=1500, step=50),
        ],
        build_prompt=summary_prompt,
    ),
    Tool(
        id="proofread", icon="🔍", name="校正・推敲",
        description="誤字脱字・不自然な表現を直し、修正点も示します。",
        fields=[
            Field("text", "校正したい文章", "area"),
            Field("focus", "重視する点(任意)", "text", placeholder="例: 読みやすさ、敬語の正確さ"),
        ],
        build_prompt=proofread_prompt,
    ),
    Tool(
        id="rewrite", icon="🎭", name="文体変換",
        description="意味を変えずに文体・トーンを書き換えます。",
        fields=[
            Field("text", "書き換えたい文章", "area"),
            Field("tone", "変換後の文体", "select", TONES, "丁寧"),
        ],
        build_prompt=rewrite_prompt,
    ),
    Tool(
        id="translate", icon="🌐", name="翻訳",
        description="自然な表現で翻訳します。",
        fields=[
            Field("text", "翻訳したい文章", "area"),
            Field("target", "翻訳先", "select", ["日本語", "英語", "中国語(簡体字)", "韓国語", "フランス語", "スペイン語"], "英語"),
        ],
        build_prompt=translate_prompt,
    ),
    Tool(
        id="sns", icon="📣", name="SNS投稿",
        description="内容から投稿文を複数パターン作ります。",
        fields=[
            Field("text", "投稿したい内容", "area"),
            Field("platform", "プラットフォーム", "select", ["X(Twitter) 140字以内", "Instagram", "LinkedIn", "Threads"], "X(Twitter) 140字以内"),
            Field("tone", "文体", "select", TONES, "フレンドリー"),
            Field("hashtag", "ハッシュタグ", "select", ["つける", "つけない"], "つける"),
            Field("count", "パターン数", "slider", default=3, min=1, max=5),
        ],
        build_prompt=sns_prompt,
    ),
    Tool(
        id="title", icon="💡", name="タイトル案",
        description="記事や動画のタイトル候補を出します。",
        fields=[
            Field("text", "内容・概要", "area"),
            Field("tone", "文体", "select", TONES, "フレンドリー"),
            Field("count", "案の数", "slider", default=10, min=3, max=20),
        ],
        build_prompt=title_prompt,
    ),
    Tool(
        id="expand", icon="🌱", name="メモ→文章化",
        description="箇条書きやメモを自然な文章に膨らませます。",
        fields=[
            Field("text", "メモ・箇条書き", "area"),
            Field("purpose", "用途(任意)", "text", placeholder="例: 社内報、ブログ、報告書"),
            Field("tone", "文体", "select", TONES, "丁寧"),
            Field("length", "目標文字数", "slider", default=800, min=200, max=3000, step=100),
        ],
        build_prompt=expand_prompt,
    ),
]

TOOLS_BY_ID = {t.id: t for t in TOOLS}
