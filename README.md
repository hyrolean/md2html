# md2html

Markdown 1ファイルを、**CSSを内蔵した単一のHTML**に書き出すだけの小さなツールです。
Python が入っていれば動き、**追加のインストールは不要**（標準ライブラリのみ）です。

- 読みやすい日本語用の既定スタイル（フォント・表・コードブロック・引用）
- ファイル1個（`md2html.py`）なので、どこにでもコピーして使えます
- 外部スクリプト・ネットワーク接続なし

---

## 使い方

```powershell
# 一番よく使う形。README.md → README.html ができる
python md2html.py README.md

# 出力先を指定する
python md2html.py note.md docs\note.html

# 別名・テーマを変えて作る
python md2html.py note.md out.html --title "メモ" --css themes\dark.css

# HTML の外枠を外して本文だけ（他のページに差し込みたいとき）
python md2html.py note.md --fragment

# 標準入力 → 標準出力（他のコマンドとつなぐ）
Get-Content note.md -Raw | python md2html.py - -
```

Windows では同梱のラッパーで `python` を省けます。

```powershell
md2html.bat README.md
```

### オプション

| オプション | 意味 |
| --- | --- |
| `src` | 入力 `.md`。`-` にすると標準入力から読みます |
| `dst` | 出力 `.html`。省略すると `入力の名前.html`。`-` にすると標準出力 |
| `--title` | `<title>` の内容。省略時は最初の `# 見出し`、それも無ければファイル名 |
| `--lang` | `<html lang="…">`。既定は `ja` |
| `--css` | 既定スタイルの代わりに使う `.css` ファイル（同梱の `themes\` を使えます。**このオプションをつけた出力には内蔵のモード切替は付きません**） |
| `--mode` | 初期の表示モード `auto` / `light` / `dark`。既定は `auto`（OS の設定に追随） |
| `--no-toggle` | ☀ / 🌙 の切替ボタンを付けない |
| `--fragment` | `<html>`・`<head>`・`<style>` を付けないで本文だけ出力します（標準出力） |
| `--no-highlight` | コードの構文強調表示（CSS+JS）を付けません。出力が軽くなります |
| `--hl-js` | 内蔵の強調表示スクリプトの代わりに読み込む JS ファイル。内蔵は **`bat` / `sh` / `bash` / `json` / `ini` / `powershell` の 6 言語だけ**なので、それ他（`python` / `typescript` / `php` / `vb` / `plsql` / `xml` / `html` / `rust` / `kotlin` / `haskell` / `r` / `zig` / `lisp` / `fortran` / `sql` / `makefile` など）も塗りたいときは `--hl-js md2html-viewer\highlight.js` とします |
| `--hl-full` | 既定は Markdown のフェンスで**使っている言語だけ**の規則を埋め込みます。これを付けると全言語ぶんを埋め込みます（後から言語名を足す予定の文書など） |
| `--help` | 使い方を表示 |

---

## 変換される記法

| 書き方 | 出力 |
| --- | --- |
| `#` 〜 `######` | `<h1>` 〜 `<h6>` |
| 空行で区切った文字列 | `<p>`（文中の改行1つは1行にまとめます） |
| `**太字**` / `*斜体*` | `<strong>` / `<em>` |
| `` `コード` `` | `<code>`（**中身はそのまま**。`**` や `[]( )` も変換しません） |
| `-` ・ `*` で始まる行 | `<ul><li>` |
| `1.` `2)` で始まる行 | `<ol><li>` |
| `\| セル \| セル \|`（2行目が `\| --- \| --- \|`） | `<table>`（1行目が見出し） |
| `>` で始まる行 | `<blockquote>` |
| ` ``` ` で囲む | `<pre><code>`（``` の後ろの言語名は無視。中身はそのまま） |
| `[テキスト](URL)` | `<a href>` |
| `![代替テキスト](画像のパス)` | `<img alt>` |
| `---` / `***` だけの行 | `<hr>` |

`<` や `&` は必ずエスケープするので、本文中の `<script>` や `<b>` は**文字として表示**され、タグとしては動きません。
URL と画像パスは**そのまま**出力します。HTML と同じ位置関係にファイルを置いてください（`img/`、`shots/` など）。

## 変換されないもの（素通しになります）

リストの**入れ子**・注釈（`[^1]`）・作業リスト（`- [ ]`）・Mermaid・数式・テーブルセル内の複数行・目次や見出しアンカー・`<details>` などの生HTMLブロック。
完全な Markdown 実装ではないので、凝った文書は GitHub やエディタのプレビューで確認してください。

---

## ライト / ダーク表示（既定でつきます）

既定スタイルには**ライト・ダークの両方**が入っていて、出力ページの**右上に ☀ / 🌙 ボタン**が出ます。

```powershell
python md2html.py note.md                          # 初期は OS の設定に追随（auto）＋切替ボタン
python md2html.py note.md --mode dark              # 最初はダーク（読者はボタンで変えられます）
python md2html.py note.md --mode light             # 最初はライト
python md2html.py note.md --no-toggle              # ボタンを付けない
python md2html.py note.md --mode dark --no-toggle  # ダーク固定（刷り込み・印刷配付用）
```

- 読者がボタンを押すと、選んだモードがそのブラウザに**記憶**されます（`localStorage` のキー `md2html-theme`）
- まだ一度も押していない間は、**OS のダークモード設定に追随**します
- ページ読み込み時にクラスを当てるので、白から黒へ切り替わるちらつきは出ません
- ボタンは**印刷時に出てきません**（`@media print` で非表示）
- 色はすべて CSS 変数です。`html.dark { … }` の塊を書き換えれば配色を丸ごと変えられます

実際の見え方は `demo\demo.html`（auto・ボタンあり）と `demo\demo_dark.html`（--mode dark）で確認できます。

### CSS だけを差し替える

既定スタイルを使わず、CSS だけを別のファイルに差し替えられます。
**この場合、内蔵のモード切替（ボタン・`html.dark`）は付きません。** ダークにもしたいときは、差し替え先の CSS 側に `html.dark { … }` を用意してください。

```powershell
python md2html.py note.md out.html --css themes\dark.css     # 暗色
python md2html.py note.md out.html --css themes\plain.css    # 装飾なし（印刷・組み込み用）
```

自分で作る場合は、`themes\plain.css` をコピーして書き換えるのが手軽です。
HTML は `<main>` の中に本文が入るので、`main { max-width: 880px; }` あたりが効きます。

## Python から使う

```python
import sys
sys.path.insert(0, r"H:\Scratch\md2html")     # md2html.py のあるフォルダ
from md2html import convert, PAGE, CSS, THEME_HEAD, THEME_BTN

body = convert(open("a.md", encoding="utf-8").read())
html = PAGE % {"lang": "ja", "title": "A", "css": CSS,
               "theme_head": THEME_HEAD % {"mode": "auto"},   # 不要なら ""
               "theme_btn": THEME_BTN,                        # 不要なら ""
               "body": body}
open("a.html", "w", encoding="utf-8").write(html)
```

`PAGE` の `theme_head` / `theme_btn` は空文字にすれば外せます（`--css` 相当）。

---

## 自分の環境で確かめる

```powershell
python test\check.py          # 「md2html 検査: 45 項目中 45 項目 OK」が出れば正常
```

`test\mdtest.md` を変換して、見出し・表・リスト・引用・コードブロック・リンク・画像・
HTMLタグのエスケープなどを文字列で突き合わせる自己検査です。
続けて `--mode` / `--no-toggle` / `--css` / `--fragment` の出力も実際に作って確かめます。

## ファイル構成

```
md2html.py            ツール本体（単一ファイル・標準ライブラリのみ）
md2html.bat           Windows 用の薄いラッパー（py があればそれを使う）
README.md             この説明書
README.html           この説明書のHTML（このツール自身で作ったもの）
demo\demo.md          対応記法の見本
demo\demo.html        demo.md を既定スタイルで変換したもの（☀/🌙 ボタンあり）
demo\demo_dark.html   同じものを --mode dark で作ったもの（最初は暗い）
demo\demo_plain.html  同じものを --css themes\plain.css で作ったもの（切替なし）
themes\dark.css       差し替え用テーマ（暗色）
themes\plain.css      差し替え用テーマ（装飾なし）
test\mdtest.md        検査用の材料
test\check.py         検査スクリプト
```

## つまったとき

| 症状 | 対処 |
| --- | --- |
| `python が認識されません` | `py -3 md2html.py ...` で試す。どちらも無ければ Python をインストール（3.8 以上。開発・検証は 3.12 / Windows） |
| 標準出力が文字化けする（Windows） | 出力をファイルに書き出すか、先に `$env:PYTHONIOENCODING="utf-8"` |
| 画像が表示されない | `![](画像パス)` は**そのままで出力**されます。HTML からの相対パスになっているか確認 |
| 表が崩れる | 2行目の `\| --- \|` が全列分あるか、表の前後に空行があるか確認 |
| リストが1項目ずつバラける | 項目の間に**空行を入れない**でください（空行があると別リストになります） |
| 段落がくっつく | 段落の間は空行を1つ入れてください |
| 凝った記法が消えた/崩れた | 上記「変換されないもの」に該当します。素のHTMLを直接書くか、Markdown本体側を単純化してください |

---

免責: 自己利用用です。出力HTMLの見た目は予告なく変えることがあります。
