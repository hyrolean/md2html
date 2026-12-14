# -*- coding: utf-8 -*-
"""ドキュメント（README 類）を HTML に書き出す小道具。

md2html.py 本体はリンクを書き換えません（Markdown を HTML にするだけの道具なので）。
一方で手元で README.html を開いて setup.md のリンクをクリックすると、
Markdown の生テキストが開いてしまいます。
そこで **HTML 出力だけ**、同じフォルダの .md へのリンクを .html に書き換えます。
Markdown 自体は setup.md のままなので、GitHub 上では従来どおり描画されます。

使い方:  python mk_docs.py
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# (変換元 Markdown, 出力 HTML)
DOCS = [
    ("README.md", "README.html"),
    (os.path.join("md2html-viewer", "setup.md"),
     os.path.join("md2html-viewer", "setup.html")),
    (os.path.join("md2html-viewer", "README.md"),
     os.path.join("md2html-viewer", "README.html")),
]

# href="setup.md" → href="setup.html"（外部 URL・アンカー・mailto は触らない）
LINK = re.compile(r'(href=")(?!https?:|#|mailto:)([^"<>]*?)\.md(")')

# 強調表示スクリプト（全言語入り）。無いときは md2html.py の内蔵（6 言語）で生成する
HLJS = os.path.join("md2html-viewer", "highlight.js")


def main():
    os.chdir(HERE)
    py = sys.executable
    for src, dst in DOCS:
        if not os.path.exists(src):
            print("スキップ（見つからず）: %s" % src)
            continue
        # md2html.py 本体の内蔵は 6 言語（bat / sh / bash / json / ini / powershell）だけ。
        # ドキュメントには言語を増やせる highlight.js を埋め込んで、全言語で描画する。
        cmd = [py, "md2html.py", src, dst]
        if os.path.exists(HLJS):
            cmd += ["--hl-js", HLJS]
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode:
            print("[失敗] %s\n%s" % (src, (r.stderr or r.stdout).strip()))
            return 1
        with open(dst, encoding="utf-8") as f:
            html = f.read()
        html, n = LINK.subn(r"\1\2.html\3", html)
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
        print("%-28s → %-32s %6d バイト（リンク書き換え %d 件）"
              % (src, dst, os.path.getsize(dst), n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
