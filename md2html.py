# -*- coding: utf-8 -*-
"""Markdown → シンプルな HTML（依存パッケージなし・標準ライブラリのみ）。

使い方:
    python md2html.py README.md                    # README.html ができる
    python md2html.py README.md docs/readme.html   # 出力先を指定
    python md2html.py note.md out.html --title "メモ" --lang ja
    python md2html.py note.md --mode dark          # 最初からダーク（読者は切替可）
    python md2html.py note.md --mode light         # 最初からライト（読者は切替可）
    python md2html.py note.md --no-toggle          # 切替ボタンを付けない
    python md2html.py note.md --css theme.css      # デザインだけを差し替え（切替機構も無し）
    python md2html.py note.md --fragment           # <html> 無しの中身だけ（埋め込み用）
    type note.md | python md2html.py - -           # 標準入力 → 標準出力

表示モード（既定 --mode auto）:
    · 右上に ☀ / 🌙 のボタンが出る。押すと切り替わり、ブラウザに記憶される
    · 記憶が無い間は OS の「ダークモード」設定に追随する
    · --css を指定した場合は内蔵スタイルを使わないので、トグルもつきません

対応する記法:
    # 見出し（# 〜 ######） / --- 罫線 / 段落 / **太字** / *斜体* / `コード`
    - ・* ・1. で始まる行（リスト。入れ子は未対応）
    | セル | セル | の表（1行目が見出し）
    > 引用
    ``` で囲んだコードブロック（``` 以降の言語名は無視）
    [テキスト](URL) と ![代替テキスト](画像パス)
    （それ以外の Markdown — 注釈、作業リスト、Mermaid、数式など — は変換しません）

Python から使うこともできます:
    from md2html import convert, PAGE, CSS
    html_text = PAGE % {"lang": "ja", "title": "メモ", "css": CSS,
                        "theme_head": "", "theme_btn": "", "body": convert(src)}
"""
import argparse
import html
import io
import os
import re
import sys

CSS = """
:root {
  color-scheme: light;
  --ink: #1c2430; --ink2: #5a6779; --h3: #2a3546; --strong: #12233d;
  --bg: #f6f8fb; --paper: #ffffff; --line: #e3e8f0;
  --blue: #2f6df6; --red: #d43c3c;
  --code-bg: #eef2f8; --code-ink: #1f3b73;
  --pre-bg: #101a2b; --pre-ink: #e8eefb;
  --th-bg: #f2f5fa; --stripe: #fafbfd;
  --bq-bg: #fdf4f4; --bq-ink: #6a3030;
  --btn-bg: #f2f5fa; --btn-line: #dfe6f0; --btn-ink: #2a3546;
  --shadow: 0 1px 3px rgba(20,30,50,.05);
}
html.dark {
  color-scheme: dark;
  --ink: #dfe6f1; --ink2: #98a6ba; --h3: #c9d4e3; --strong: #f2f6fb;
  --bg: #0f141b; --paper: #161d27; --line: #2a3441;
  --blue: #7aa2ff; --red: #ff7b6f;
  --code-bg: #202b3b; --code-ink: #bcd2ff;
  --pre-bg: #0b1119; --pre-ink: #d9e4f5;
  --th-bg: #1d2635; --stripe: #19212c;
  --bq-bg: #2a1c1c; --bq-ink: #eab9b1;
  --btn-bg: #1d2635; --btn-line: #3a4759; --btn-ink: #cfd9e6;
  --shadow: 0 1px 3px rgba(0,0,0,.5);
}
* { box-sizing: border-box; }
body { margin: 0; padding: 32px 20px 80px; color: var(--ink); background: var(--bg);
  font: 15px/1.75 "Hiragino Kaku Gothic ProN", "Yu Gothic UI", "Meiryo", system-ui, sans-serif;
  transition: background-color .18s, color .18s; }
main { max-width: 880px; margin: 0 auto; background: var(--paper); border: 1px solid var(--line);
  border-radius: 14px; padding: 34px 38px 44px; box-shadow: var(--shadow); }
h1 { font-size: 27px; margin: 0 0 6px; letter-spacing: .01em; }
h2 { font-size: 20px; margin: 34px 0 12px; padding-bottom: 7px; border-bottom: 2px solid var(--line); }
h3 { font-size: 16.5px; margin: 24px 0 8px; color: var(--h3); }
h4, h5, h6 { font-size: 15px; margin: 18px 0 6px; color: var(--h3); }
p { margin: 10px 0; }
a { color: var(--blue); }
hr { border: none; border-top: 1px solid var(--line); margin: 28px 0; }
ul, ol { margin: 10px 0; padding-left: 22px; }
li { margin: 4px 0; }
img { max-width: 100%; height: auto; }
/* 日本語を含むコードのためのフォント順。
   SFMono / Consolas / Osaka-Mono はいずれも日本語グリフを持たない。
   画面ではブラウザが暗黙にフォールバックするが、**印刷では fall back せず豆腐になる**
   （実測: 印刷プレビューでコードブロック内の日本語だけ化けた）。
   → 日本語を持つ固定ピッチフォンドを明示して、画面と印刷の見えを揃える。 */
code { font: 13px/1.7 "SFMono-Regular", Consolas, "Osaka-Mono",
       "MS Gothic", "Meiryo", monospace;
  background: var(--code-bg); padding: 1px 5px; border-radius: 4px; color: var(--code-ink); }
pre { background: var(--pre-bg); color: var(--pre-ink); padding: 14px 16px; border-radius: 9px; overflow-x: auto; }
pre code { background: none; color: inherit; padding: 0; font-size: 12.8px; }
table { border-collapse: collapse; width: 100%; margin: 14px 0; font-size: 14px; }
th, td { border: 1px solid var(--line); padding: 8px 11px; text-align: left; vertical-align: top; }
th { background: var(--th-bg); font-weight: 700; }
tr:nth-child(even) td { background: var(--stripe); }
blockquote { margin: 14px 0; padding: 10px 16px; border-left: 4px solid var(--red);
  background: var(--bq-bg); border-radius: 0 8px 8px 0; color: var(--bq-ink); }
blockquote p { margin: 0; }
strong { color: var(--strong); }
.md-theme { position: fixed; top: 14px; right: 14px; z-index: 9;
  border: 1px solid var(--btn-line); background: var(--btn-bg); color: var(--btn-ink);
  border-radius: 999px; padding: 6px 12px; font-size: 15px; line-height: 1; cursor: pointer; }
.md-theme:hover { border-color: var(--blue); }
@media print {
  .md-theme { display: none; }
  /* 印刷/PDF では日本語の自動フォールバックが効かず、コード内の日本語だけ別字になることがある。
     印刷時だけは本文と同じ日本語フォントに固定して回避する。 */
  pre, code { font-family: "Yu Gothic UI", Meiryo, "Hiragino Kaku Gothic ProN", "MS PGothic", sans-serif; }
}
"""

# 最初の描画より前にクラスを当てる（白→黒のちらつきを防ぐ）＋ボタンの挙動
THEME_HEAD = """<script>
(function () {
  var KEY = '%(key)s', DEF = '%(mode)s';
  function stored() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function isDark() {
    var s = stored();
    if (s) return s === 'dark';
    if (DEF !== 'auto') return DEF === 'dark';
    return !!(window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches);
  }
  function apply() {
    var d = isDark();
    document.documentElement.classList.toggle('dark', d);
    var b = document.querySelector('.md-theme');
    if (b) {
      b.textContent = d ? '\u2600' : '\U0001F319';
      b.title = d ? 'ライト表示にする' : 'ダーク表示にする';
      b.setAttribute('aria-pressed', d ? 'true' : 'false');
    }
  }
  document.documentElement.classList.toggle('dark', isDark());   /* 初回描画前 */
  window.__mdTheme = { apply: apply, key: KEY };
  document.addEventListener('DOMContentLoaded', function () {
    apply();
    var b = document.querySelector('.md-theme');
    if (b) b.addEventListener('click', function () {
      var d = !document.documentElement.classList.contains('dark');
      try { localStorage.setItem(KEY, d ? 'dark' : 'light'); } catch (e) { }
      apply();
    });
    if (window.matchMedia) {   /* 未選択の間だけ OS の切替に追随する */
      try {
        var mq = matchMedia('(prefers-color-scheme: dark)');
        var f = function () { if (!stored()) apply(); };
        if (mq.addEventListener) mq.addEventListener('change', f);
        else if (mq.addListener) mq.addListener(f);
      } catch (e) { }
    }
  });
})();
</script>"""

THEME_BTN = '<button class="md-theme" aria-pressed="false" title="ダーク表示にする">🌙</button>'

# ===========================================================================
# 構文強調表示（bat / sh / bash / json / ini / powershell）
#   HTML 出力にもビューアにも同じものを入れる（一元管理）。
#   on / off は <html data-hl="off"> で決める。JS は自分で <span> を組み直すので、
#   加工前の文字列を dataset.raw に取っておいて off のときに戻せる。
# ===========================================================================
HL_CSS = """
pre code .c { color:#9fb0c3; font-style:italic; }
pre code .k { color:#8fb4ff; font-weight:600; }
pre code .v { color:#ffa99a; }
pre code .s { color:#7fd8a6; }
pre code .n { color:#e0b070; }
/* コードブロックを触る（コピー用ボタン）: 通常は伏せて、マウスを載せたときだけ出す */
pre { position: relative; }
pre > .md-copy { position:absolute; top:6px; right:6px; z-index:2; padding:2px 9px;
  font:12px/1.6 system-ui, sans-serif; color:inherit; background:rgba(127,127,127,.16);
  border:1px solid rgba(127,127,127,.35); border-radius:6px; cursor:pointer;
  opacity:0; transition:opacity .12s ease; }
pre:hover > .md-copy, pre > .md-copy:focus { opacity:1; }
pre > .md-copy:hover { background:rgba(127,127,127,.30); }
@media print {
  pre code .c { color:#4d5a6b; }
  pre code .k { color:#133d9c; }
  pre code .v { color:#9c1f1f; }
  pre code .s { color:#0f5c34; }
  pre code .n { color:#6b3a00; }
  pre > .md-copy { display:none; }
}
"""

HL_JS = r"""
var HL_RULES = {
  bat: [
    ['c', /^(?:rem\b|::)[^\n]*/i],
    ['s', /^"[^"]*"/],
    ['v', /^%[^%\s]*%|^![A-Za-z_][A-Za-z0-9_]*!|^~[~dp][A-Za-z0-9]?(?::[tadx]=)?[^%\s]*%?/],
    ['k', /^@(?:echo|setlocal|endlocal|exit|call|goto|if|for|set|title|pushd|popd)\b/i],
    ['k', /^\.bat\b|^\.cmd\b/i],
    ['n', /^\/[A-Za-z]\b/]
  ],
  sh: [
    ['c', /^#[^\n]*/],
    ['s', /^"[^"]*"|^'[^']*'/],
    ['v', /^\$\{[^}]*\}|^\$[A-Za-z_][A-Za-z0-9_]*|^\$[-?#$!0-9]/],
    ['k', /^(?:if|then|else|elif|fi|for|in|do|done|while|until|case|esac|function|local|export|set|echo|exit|return|continue|break)\b/],
    // 素の識別子。これを最後に食わせないと、1 文字ずつ進んだ地点で
    // main の末尾 "in" や done の途中がキーワードに化ける
    ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
  ],
  bash: [
    ['c', /^#[^\n]*/],
    ['s', /^"[^"]*"|^'[^']*'/],
    // $( … ) のコマンド置換も変数に含める（sh 側は $name まで）
    ['v', /^\$\{[^}]*\}|^\$\([^)]*\)|^\$[A-Za-z_][A-Za-z0-9_]*|^\$[-?#$!0-9]/],
    ['k', /^(?:if|then|else|elif|fi|for|in|do|done|while|until|case|esac|function|local|export|set|echo|exit|return|continue|break|declare|typeset|readonly|unset|source|alias|unalias|shift|trap|select|coproc|eval|printf|test|time)\b/],
    // [[ ]] は bash 固有の語（sh 側は角括弧を塗らない）
    ['k', /^\[\[|^\]\]/],
    ['p', /^[A-Za-z_][A-Za-z0-9_]*/]
  ],
  json: [
    ['c', /^\/\*[\s\S]*?\*\/|^\/\/[^\n]*/],
    ['k', /^"[^"]*"(?=\s*:)/],
    ['s', /^"[^"]*"/],
    ['v', /^(?:true|false|null)\b/],
    ['n', /^-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/]
  ],
  ini: [
    ['c', /^[;#][^\n]*/],
    ['k', /^\[[^\]\n]*\]/],
    ['v', /^[A-Za-z0-9_.\-]+(?=\s*=)/],
    ['s', /^"[^"]*"|^'[^']*'/],
    ['n', /^-?\d+(?:\.\d+)?/]
  ],
  powershell: [
    ['c', /^<#[\s\S]*?#>|^#[^\n]*/],
    ['s', /^'[^']*'|^"(?:[^"`]|`[\s\S])*"/],
    ['v', /^\$[\{(][^\n]*?[\)\}]|^\$[A-Za-z_][A-Za-z0-9_:]*/],
    ['v', /^\$(?:true|false|null)\b/i],
    ['k', /^(?:function|filter|param|begin|process|end|if|elseif|else|for|foreach|while|do|switch|return|break|continue|try|catch|finally|throw|in|class|enum|trap|exit|workflow)\b/i],
    ['k', /^-(?:eq|ne|gt|lt|ge|le|like|notlike|match|notmatch|replace|contains|notcontains|in|not|and|or|xor|f|is|isnot)\b/i],
    ['k', /^(?:Get|Set|New|Remove|Add|Write|Read|Test|Invoke|Start|Stop|Restart|Install|Uninstall|Import|Export|Select|Where|ForEach|Sort|Group|Format|Out|ConvertTo|ConvertFrom|Copy|Move|Rename|Clear|Show|Send|Wait|Use)-[A-Z][A-Za-z0-9]*\b/],
    // 引数（--mode / --no-toggle / -Raw）。長い方から優先で、-- が 1 本ずつ分解されるのを防ぐ
    ['v', /^--[A-Za-z][A-Za-z0-9-]*|^-[A-Za-z][A-Za-z0-9-]*/],
    // 素の単語・パス（md2html.py / themes\plain.css など）。これを最後に食わせると
    // 単語の途中がキーワード（in / do / if）に化けなくなる
    ['p', /^[A-Za-z_][A-Za-z0-9_.\-\\]*/]
  ]
};
// フェンスに書かれやすい別名
HL_RULES.ps1 = HL_RULES.powershell;
HL_RULES.pwsh = HL_RULES.powershell;
function hlEsc(t) {
  return t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
function hlRun(text, rules) {
  var out = '', rest = text, hit, i, m;
  while (rest.length) {
    hit = null;
    for (i = 0; i < rules.length; i++) {
      m = rules[i][1].exec(rest);
      if (m && m[0].length) { hit = [rules[i][0], m[0]]; break; }
    }
    if (!hit) { out += hlEsc(rest.charAt(0)); rest = rest.slice(1); continue; }
    out += '<span class="' + hit[0] + '">' + hlEsc(hit[1]) + '</span>';
    rest = rest.slice(hit[1].length);
  }
  return out;
}
function hlBlocks(root) {
  return (root || document).querySelectorAll('pre code[class^="language-"]');
}
function hlEnabled() {
  return document.documentElement.getAttribute('data-hl') !== 'off';
}
function hlApply(root) {
  var blocks = hlBlocks(root);
  for (var i = 0; i < blocks.length; i++) {
    var b = blocks[i];
    if (b.dataset.hl) continue;                    // 加工済みをもう一度触らない（無限ループ防止）
    var lang = b.className.replace('language-', '').split(/\s+/)[0];
    var rules = HL_RULES[lang];
    if (rules) {
      b.dataset.raw = b.textContent;               // off のときに戻す元
      b.dataset.hl = lang;
      b.innerHTML = hlRun(b.dataset.raw, rules);
    }
  }
}
function hlClear(root) {
  var blocks = hlBlocks(root);
  for (var i = 0; i < blocks.length; i++) {
    var b = blocks[i];
    if (!b.dataset.hl) continue;
    b.textContent = b.dataset.raw;
    delete b.dataset.hl;
    delete b.dataset.raw;
  }
}
function hlRefresh() {
  if (hlEnabled()) { hlApply(document); hlCopyAdd(); } else { hlClear(document); hlCopyOff(); }
}
/* ---- コピー用ボタン（コードブロックにマウスを載せると浮かぶ） ----
   強調表示の仕組みと同じスクリプトに入れているので、--no-highlight や
   highlight.js を外したファイルではボタンも出ない（軽量なまま）。 */
function hlCopyAdd() {
  var pres = document.querySelectorAll('pre');
  for (var i = 0; i < pres.length; i++) {
    var p = pres[i];
    if (p.querySelector(':scope > .md-copy')) continue;
    var b = document.createElement('button');
    b.className = 'md-copy';
    b.type = 'button';
    b.textContent = '⧉ コピー';
    b.setAttribute('aria-label', 'このコードをコピー');
    p.appendChild(b);
  }
}
function hlCopyOff() {
  var bs = document.querySelectorAll('pre > .md-copy');
  for (var i = 0; i < bs.length; i++) { bs[i].parentNode.removeChild(bs[i]); }
}
function hlCopyText(t) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(t).then(null, function () { hlCopyFallback(t); });
    return;
  }
  hlCopyFallback(t);
}
function hlCopyFallback(t) {
  var ta = document.createElement('textarea');
  ta.value = t;
  ta.style.position = 'fixed'; ta.style.left = '-9999px';
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand('copy'); } catch (err) {}
  document.body.removeChild(ta);
}
document.addEventListener('click', function (e) {
  var b = e.target.closest ? e.target.closest('button.md-copy') : null;
  if (!b) return;
  var code = b.parentNode.querySelector('code');
  hlCopyText(code ? code.textContent : '');
  b.textContent = 'コピーしました';
  setTimeout(function () { b.textContent = '⧉ コピー'; }, 1200);
});
window.mdhl = {
  on: function () { document.documentElement.setAttribute('data-hl', 'on'); hlRefresh(); },
  off: function () { document.documentElement.setAttribute('data-hl', 'off'); hlRefresh(); }
};
function hlWatch() {
  hlRefresh();
  var p = document.getElementById('preview');
  if (!p || p.dataset.hlwatch) return;
  p.dataset.hlwatch = '1';
  // プレビューは打ち込みのたびに描き直されるので、変化を見張って再適用する
  new MutationObserver(function () { hlRefresh(); }).observe(p, { childList: true, subtree: true });
}
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', hlWatch);
} else { hlWatch(); }
"""

# ---------------------------------------------------------------------------
# 出力 HTML 用の「使う言語だけ」の規則に絞る処理
#   highlight.js は 20 言語分で 25 KB 近いので、そのまま全言語を HTML に埋めると
#   コードが少し有るだけの文書まで重くなる。md 側で ```python 等に使われた言語名を
#   数え上げ、その言語（と別名の参照先）に関係する規則塊だけを残す。
#     ・内蔵（6 言語）を使うときは 6 言語分より大きくならない
#     ・ハイライト OFF（--no-highlight / 🎨 強調 OFF）なら CSS+JS とも付けない
#   ビューアのプレビューは、打ち込み中に新しい言語が増えるので**絞らない**（build_html 側）。
# ---------------------------------------------------------------------------

HL_OBJ_RE = re.compile(r"^  ([A-Za-z0-9_$]+): \[$")
HL_SET_RE = re.compile(r"^HL_RULES(\.[A-Za-z0-9_$]+|\['[^']+'\]) = ")
HL_NAME_RE = re.compile(r"HL_RULES(?:\.([A-Za-z0-9_$]+)|\['([^']+)'\])")


def used_langs(md):
    """Markdown のフェンスで使われている言語名（```python なら python）。

    convert() とまったく同じ数え方にする（` の 3 個で開け閉め、info string の
    先頭語だけを見る。それ以外の語はつけない）。"""
    langs, opened = [], False
    for raw in md.replace("\r\n", "\n").split("\n"):
        s = raw.strip()
        if not s.startswith("```"):
            continue
        if not opened:
            opened = True
            tail = s[3:].strip().split()
            lang = re.sub(r"[^A-Za-z0-9_+#-]", "", tail[0]) if tail else ""
            if lang and lang not in langs:
                langs.append(lang)
        else:
            opened = False
    return langs


def _hl_units(js):
    """JS を規則塊に割る。[(開始行, 終了行, 名前)]（行は 0 オリジン、終了行含む）。

    規則の書き方は 3 通りあって、それぞれ閉じ方が違う:
      ・内蔵の連想配列      `  bat: [` … `  ],`（最後だけ `  ]`）
      ・代入                `HL_RULES.python = [` … `];`
      ・別名・1 行          `HL_RULES.rb = HL_RULES.ruby;`（`cpp = c.concat([` … `]);` も）
    """
    lines = js.split("\n")
    units, i, n = [], 0, len(lines)
    while i < n:
        obj = HL_OBJ_RE.match(lines[i])
        st = None if obj else HL_SET_RE.match(lines[i])
        m = obj or st
        if not m:
            i += 1
            continue
        name = (m.group(1) or "").strip(".[]'")
        if lines[i].rstrip().endswith(";"):
            units.append((i, i, name))
            i += 1
            continue
        ends = ("],", "]") if obj else ("];", "]);")
        j = i + 1
        while j < n and lines[j].strip() not in ends:
            j += 1
        units.append((i, min(j, n - 1), name))
        i = j + 1
    return units


def hl_prune(js, langs):
    """js（内蔵 HL_JS や highlight.js）から、langs に必要な規則塊だけを残す。

    別名は参照先を一緒に残す（```ts → HL_RULES.ts + HL_RULES.typescript）。
    プレビューや実行部分（hlRun / mdhl / コピーボタン）は規則塊でないので常に残る。"""
    lines = js.split("\n")
    units = _hl_units(js)
    wanted = set(langs)
    grow = True
    while grow:                              # ts → typescript のように参照を辿る
        grow = False
        for a, b, name in units:
            if name in wanted:
                for g in HL_NAME_RE.finditer("\n".join(lines[a:b + 1])):
                    ref = g.group(1) or g.group(2)
                    if ref not in wanted:
                        wanted.add(ref)
                        grow = True
    drop = set()
    for a, b, name in units:
        if name in wanted:
            continue
        drop.update(range(a, b + 1))
        k = a - 1                        # 規則の直上に付いた説明コメントも道連れに
        if k >= 0 and lines[k].strip().endswith("*/"):
            while k >= 0:                # /* … */ の 1 行以上の塊
                drop.add(k)
                if lines[k].lstrip().startswith("/*"):
                    break
                k -= 1
        while k >= 0 and lines[k].lstrip().startswith("//"):
            drop.add(k)
            k -= 1
    return "\n".join(l for i, l in enumerate(lines) if i not in drop)

PAGE = ('<!DOCTYPE html>\n<html lang="%(lang)s"%(hl_attr)s>\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>%(title)s</title>\n%(theme_head)s\n<style>%(css)s%(hl_css)s</style>\n</head>\n<body>\n'
        '%(theme_btn)s\n<main>\n%(body)s\n</main>\n%(hl_js)s</body>\n</html>\n')

SEP_LINE = re.compile(r"^\|[\s:|-]+\|$")
HEAD_RE = re.compile(r"^(#{1,6})\s+(.*)$")
OL_RE = re.compile(r"^\d+[.)]\s+")


def inline(s):
    """1行分のインライン記法を HTML にする（コード内は触らない）。"""
    s = html.escape(s, quote=False)
    keep = []

    def stash(frag):
        keep.append(frag)
        return "\x00%d\x00" % (len(keep) - 1)

    s = re.sub(r"`([^`]+)`", lambda m: stash("<code>%s</code>" % m.group(1)), s)
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)",
               lambda m: stash('<img alt="%s" src="%s">' % (m.group(1), m.group(2))), s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
               lambda m: stash('<a href="%s">%s</a>' % (m.group(2), m.group(1))), s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    # 「2 * 3 * 4」のような掛け算より日本語の *斜体* を優先する（\w は日本語にも効くので使わない）
    s = re.sub(r"(?<!\*)\*([^*\n]+?)\*(?!\*)", r"<em>\1</em>", s)
    for i, frag in enumerate(keep):
        s = s.replace("\x00%d\x00" % i, frag)
    return s


def _cells(line):
    """表の1行をセルに割る。セル内の `\\|`（エスケープした縦棒）では割らない。"""
    line = line.strip().strip("|")
    parts = re.split(r"(?<!\\)\|", line)
    return [c.strip().replace("\\|", "|") for c in parts]


def convert(md):
    """Markdown 文字列 → 本文（<main> の中身）だけの HTML 文字列。"""
    out, para, ul, ol, table, pre = [], [], [], [], [], False
    pre_lang, pre_lines = "", []

    def flush(keep_ul=False, keep_ol=False, keep_table=False):
        if para:
            out.append("<p>%s</p>" % inline(" ".join(para)))
            del para[:]
        if ul and not keep_ul:
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % inline(x) for x in ul))
            del ul[:]
        if ol and not keep_ol:
            out.append("<ol>%s</ol>" % "".join("<li>%s</li>" % inline(x) for x in ol))
            del ol[:]
        if table and not keep_table:
            head, rows = table[0], table[1:]
            out.append("<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (
                "".join("<th>%s</th>" % inline(c) for c in head),
                "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % inline(c) for c in r)
                        for r in rows)))
            del table[:]

    for raw in md.replace("\r\n", "\n").split("\n"):
        if raw.strip().startswith("```"):
            flush()
            if pre:
                # 1 要素にまとめて出す: 行をばらばらに足すと `"\n".join(out)` の影響で
                # <code> の直後と </code> の直前に改行が入り、**コードブロックの上下に
                # 空の 1 行**（虚無の余白）が現れる。`<pre>` 内なので実際に表示されてしまう。
                tag = '<pre><code class="language-%s">' % pre_lang if pre_lang else "<pre><code>"
                out.append("%s%s</code></pre>" % (
                    tag, html.escape("\n".join(pre_lines), quote=False)))
                pre = False
                pre_lines = []
            else:
                # ```python などの言語名（info string）は、今は <code> の class に入れるだけ。
                # 実際の構文強調表示は行わない（後から highlight.js 等を差し込める下地）。
                lang = raw.strip()[3:].strip().split()[0] if raw.strip()[3:].strip() else ""
                pre_lang = re.sub(r"[^A-Za-z0-9_+#-]", "", lang)
                pre_lines = []
                pre = True
            continue
        if pre:
            pre_lines.append(raw)
            continue
        s = raw.strip()
        if not s:
            flush()
            continue
        if s.startswith("|"):
            flush(keep_table=True)
            if not SEP_LINE.match(s):
                table.append(_cells(s))
            continue
        if s.startswith(("- ", "* ")) and not s.startswith("---"):
            flush(keep_ul=True)
            ul.append(s[2:])
            continue
        if OL_RE.match(s):
            flush(keep_ol=True)
            ol.append(OL_RE.sub("", s))
            continue
        flush()
        m = HEAD_RE.match(s)
        if m:
            n = len(m.group(1))
            out.append("<h%d>%s</h%d>" % (n, inline(m.group(2)), n))
        elif s in ("---", "***", "___"):
            out.append("<hr>")
        elif s.startswith(">"):
            out.append("<blockquote><p>%s</p></blockquote>" % inline(s.lstrip("> ").strip()))
        else:
            para.append(s)
    flush()
    if pre:                                   # とじ ``` が無いまま文末になった場合も閉じる
        tag = '<pre><code class="language-%s">' % pre_lang if pre_lang else "<pre><code>"
        out.append("%s%s</code></pre>" % (tag, html.escape("\n".join(pre_lines), quote=False)))
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Markdown を単一の HTML に変換します（標準ライブラリのみ）。")
    p.add_argument("src", help="入力 .md（'-' で標準入力）")
    p.add_argument("dst", nargs="?", help="出力 .html（省略時は 入力.html、'-' で標準出力）")
    p.add_argument("--title", help="HTML の <title>（省略時は最初の # 見出し、無ければファイル名）")
    p.add_argument("--lang", default="ja", help="html 要素の lang 属性（既定: ja）")
    p.add_argument("--css", help="既定のスタイルの代わりに使う .css ファイル（内蔵のモード切替は付きません）")
    p.add_argument("--mode", choices=("auto", "light", "dark"), default="auto",
                   help="初期の表示モード（既定 auto = OS に追随。読者の切替はブラウザに記憶されます）")
    p.add_argument("--no-toggle", action="store_true",
                   help="☀ / 🌙 の切替ボタンを付けない")
    p.add_argument("--fragment", action="store_true",
                   help="<html> の外枠を付けず、本文だけ出力する")
    p.add_argument("--no-highlight", action="store_true",
                   help="コードの構文強調表示（CSS+JS）を付けない。HTML が小さくなる")
    p.add_argument("--hl-js", metavar="PATH",
                   help="内蔵の強調表示スクリプト（bat / sh / bash / json / ini / powershell）の代わりに"
                        "読み込む JS ファイル（md2html-viewer\\highlight.js など。他の言語も塗れる）")
    p.add_argument("--hl-full", action="store_true",
                   help="強調表示の規則を全言語ぶん埋め込む（既定は .md で使っている言語だけ）")
    a = p.parse_args(argv)

    text = sys.stdin.read() if a.src == "-" else open(a.src, encoding="utf-8").read()
    body = convert(text)

    title = a.title
    if not title:
        m = re.search(r"^#\s+(.+)$", text, re.M)
        title = m.group(1).strip() if m else (
            "README" if a.src == "-" else os.path.splitext(os.path.basename(a.src))[0])

    # --css のときは内蔵スタイルを使わない＝モード切替機構もつけない（テーマ側の責任）
    builtin = not a.css
    css = open(a.css, encoding="utf-8").read() if a.css else CSS
    use_theme = builtin and not a.no_toggle and not a.fragment
    theme_head = THEME_HEAD % {"mode": a.mode, "key": "md2html-theme"} if use_theme else ""
    theme_btn = THEME_BTN if use_theme else ""

    if a.fragment:
        result = body
    else:
        # 強調表示:既定 ON。--no-highlight で CSS+JS を丸ごと外すと HTML が軽くなる。
        # --hl-js を付けた場合は、内蔵（6 言語）の代わりにそのファイル（言語を増やせる highlight.js）を埋め込む。
        # 既定では、この .md で実際に使っている言語の規則だけを残して軽くする（--hl-full で全言語）。
        hl_css = "" if a.no_highlight else HL_CSS
        if a.no_highlight:
            hl_js = ""
        else:
            rules = open(a.hl_js, encoding="utf-8").read() if a.hl_js else HL_JS
            if not a.hl_full:
                rules = hl_prune(rules, used_langs(text))
            hl_js = "<script>\n%s\n</script>\n" % rules
        result = PAGE % {"lang": a.lang, "title": html.escape(title), "css": css,
                         "theme_head": theme_head, "theme_btn": theme_btn, "body": body,
                         "hl_attr": "", "hl_css": hl_css, "hl_js": hl_js}

    if a.dst in (None, "-"):
        if a.dst is None and a.src != "-" and not a.fragment:
            out = os.path.splitext(a.src)[0] + ".html"
            open(out, "w", encoding="utf-8").write(result)
            print("%s → %s（%d バイト）" % (a.src, out, len(result.encode("utf-8"))))
        else:
            # 標準入力、標準出力指定、--fragment はファイルを作らずに出す
            try:
                sys.stdout.reconfigure(encoding="utf-8")
            except (AttributeError, io.UnsupportedOperation):
                pass          # 呼び出し側が stdout を差し替えている場合がある
            sys.stdout.write(result)
    else:
        d = os.path.dirname(a.dst)
        if d:
            os.makedirs(d, exist_ok=True)
        open(a.dst, "w", encoding="utf-8").write(result)
        print("%s → %s（%d バイト）" % (a.src, a.dst, len(result.encode("utf-8"))))


if __name__ == "__main__":
    main()
