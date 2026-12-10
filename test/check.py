# -*- coding: utf-8 -*-
"""md2html.py の変換結果を文字列で検査する。実行:  python test\\check.py

同じフォルダの mdtest.md を変換して、出てほしい HTML / 出てほしくない HTML を突き合わせます。
続けて、表示モード（ダーク）まわりの CLI オプションも実際に動かして確認します。
全部通ると「md2html 検査: N 項目中 N 項目 OK」が出て、終了コードは 0 です。
"""
import contextlib
import io
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True            # __pycache__ を作らせない
sys.path.insert(0, os.path.dirname(HERE))          # 1つ上の md2html.py を使う
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import md2html  # noqa: E402
from md2html import convert, CSS  # noqa: E402

html = convert(open(os.path.join(HERE, "mdtest.md"), encoding="utf-8").read())

MUST = [
    "<h1>md2html テスト</h1>",
    "<h4>h4</h4>",
    "<strong>太字</strong>",
    "<em>斜体</em>",
    "<code>インラインコード</code>",
    '<a href="https://example.com/?a=1&amp;b=2">リンク</a>',
    '<img alt="テスト画像" src="../demo/sample.svg">',
    "<td>縦棒 | のエスケープ</td>",      # セル内の \| は割らない
    "<ul><li>箇条書き A</li>",
    "<ul><li>記号を * で書いた列表記</li>",
    "<ol><li>番号リスト 一</li>",
    "<table><thead><tr><th>もの</th><th>说明</th></tr></thead>",
    "<code>run.py</code>",
    "&lt;script&gt;alert(1)&lt;/script&gt;",
    "<blockquote><p>引用文。",
    '<pre><code class="language-python">',   # info string は class にする（強調表示はしない）
    "<pre><code>",                            # 言語名なしは今までどおり
    'x = "**bold** ではない"',          # コードブロックの中はそのまま
    'link = "[これも](リンクではない)"',
    "a &lt; b and c &gt; d",
    "&lt;/html&gt;",
    "&lt;b&gt;生のHTMLタグ&lt;/b&gt;",
    "<hr>",
]
MUST_NOT = [
    "<script>alert(1)</script>",        # エスケープされていない HTML は出てはいけない
    "<b>生のHTMLタグ</b>",
    "<p><pre>",                          # 段落の中にブロックが混ざらない
    "</p><pre>",
    "<ul><ul>",                          # リストが勝手に入れ子にならない
    "<p>| ",                             # 表が行として残っていない
    'bad"info',                          # info string はサニタイズして属性を壊さない
    'class="language- bad',              # 言語名に空白が混ざらない
]

bad = []
for s in MUST:
    if s not in html:
        bad.append("見つからない: %s" % s)
for s in MUST_NOT:
    if s in html:
        bad.append("出てはいけない: %s" % s)

# ---------------- 表示モード（ライト / ダーク） ----------------
n = len(MUST) + len(MUST_NOT)


def need(cond, msg):
    """1項目追加。条件が偽なら FAIL 行き。"""
    global n
    n += 1
    if not cond:
        bad.append(msg)


tmp = tempfile.mkdtemp(prefix="md2html-check-")
try:
    src = os.path.join(tmp, "t.md")
    with open(src, "w", encoding="utf-8") as f:
        f.write("# タイトル\n\n本文です。\n")

    def build(*args):
        """src を out.html に変換して、そのパスを返す。"""
        dst = os.path.join(tmp, "out.html")
        if os.path.exists(dst):
            os.remove(dst)
        with contextlib.redirect_stdout(io.StringIO()):
            md2html.main([src, dst] + list(args))
        return dst

    # 既定 / --mode
    for flag, wants in (("auto", ["md2html-theme", "DEF = 'auto'", '<button class="md-theme"']),
                        ("dark", ["DEF = 'dark'", '<button class="md-theme"']),
                        ("light", ["DEF = 'light'"])):
        out = open(build("--mode", flag), encoding="utf-8").read()
        for w in wants:
            need(w in out, "--mode %s: 見つからない %s" % (flag, w))

    out = open(build("--no-toggle"), encoding="utf-8").read()
    need('class="md-theme"' not in out and "__mdTheme" not in out,
         "--no-toggle: ボタンまたはスクリプトが残っている")
    need("html.dark" in out, "--no-toggle: CSS の html.dark は残っているはず")

    csspath = os.path.join(tmp, "mine.css")
    with open(csspath, "w", encoding="utf-8") as f:
        f.write("body { color: @css-marker; }\n")
    out = open(build("--css", csspath), encoding="utf-8").read()
    need("@css-marker" in out, "--css: 差し替えたスタイルが出ていない")
    need("__mdTheme" not in out and 'class="md-theme"' not in out and "html.dark" not in out,
         "--css: 内蔵のモード切替（トグル・html.dark）が付いてはいけない")

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        md2html.main([src, "--fragment"])
    out = buf.getvalue()
    need("<!DOCTYPE" not in out and "md-theme" not in out, "--fragment: 外枠やトグルが混んでいる")
    need("<h1>タイトル</h1>" in out, "--fragment: 本文が出ているはず")

    # CSS 自体の作り（トークンと dark の両方が無いと上書きできない）
    for w in ("--paper:", "--bg:", "html.dark {", "color-scheme: dark", ".md-theme"):
        need(w in CSS, "CSS: %s が無い" % w)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

for line in bad:
    print("FAIL %s" % line)
print("md2html 検査: %d 項目中 %d 項目 OK" % (n, n - len(bad)))
sys.exit(1 if bad else 0)
