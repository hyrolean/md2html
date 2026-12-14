# -*- coding: utf-8 -*-
"""md2html ビューア — 左に Markdown、右にライブ HTML プレビューを出す 2 ペインエディタ。

使い方:
    python mdviewer.py                    # 空文書で起動
    python mdviewer.py README.md          # ファイルを指定して起動
    md2html-viewer.exe                    # exe 版も同じ

作っている内容は 0.2 秒後に右側へ反映されます（同じフォルダの md2html.py の変換をそのまま使用）。
"""
import base64
import ctypes
import json
import mimetypes
import os
import re
import sys
import webbrowser
from urllib.parse import quote, unquote, urlsplit

import webview

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from md2html import CSS, HL_CSS, HL_JS, convert, hl_prune, used_langs  # noqa: E402

APP_NAME = "md2html-viewer"
APP_VERSION = "0.3.1"     # version_info.txt の FileVersion / ProductVersion と揃える
# pywebview 6 の parse_file_type は "説明 (*.a;*.b)" 形式のみ可（"説明|*.a" 形式は不可）
FILE_TYPES = ["Markdown (*.md;*.markdown;*.mdown;*.txt)",
              "すべてのファイル (*.*)"]
DEFAULTS = {
    "theme": "auto",        # auto | light | dark
    "split": 50,            # 左ペインの幅（%）
    "font": 15,             # プレビュー文字サイズ（px）
    "editor_font": 14,      # エディタ文字サイズ（px）
    "sync_scroll": True,    # スクロール同期
    "wide": False,          # プレビューを全幅にする
    "wrap": True,           # エディタを折り返す
    "reverse": False,       # 左右のペインを入れ替える（エディタを右に）
    "view_only": False,     # 単一ペイン（md ビュアーのみ）。True でエディタ非表示・読み取り専用
    "highlight": True,      # コードの構文強調表示。OFF にするとプレビューと HTML 出力の両方から外れる
    "find_case": False,     # プレビュー内検索で大文字／小文字を区別する（a/A ボタン）
    "find_all": False,      # 検索の全一致をまとめて強く涂るか（全ボタン）
    "ed_find_case": False,  # エディタ内検索で大文字／小文字を区別する（a/A ボタン）
    "ed_find_word": False,  # エディタ内検索で単語単位にマッチする（語 ボタン）
    "ed_find_from": False,  # すべて置換を現在位置から進行方向だけにする（✅ 現在位置から）
    "ed_find_dir": 1,       # エディタ内検索の既定の向き（1 = 次へ ▼、-1 = 前へ ▲）。▲▼で変えて保存
}


def app_dir():
    """exe（またはスクリプト）の置かれているフォルダ。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def settings_path():
    base = os.environ.get("APPDATA") or app_dir()
    return os.path.join(base, APP_NAME, "settings.json")


# ===========================================================================
# 構文強調表示
#   ・規則と CSS/JS の本体は md2html.py（HL_CSS / HL_JS）。ビューアと HTML 出力で
#     二重管理にならないように、ここでは読むだけにしている。
#     内蔵しているのは bat / sh / bash / json / ini / powershell の 6 言語だけ。
#   ・exe と同じフォルダに highlight.css / highlight.js を置くと、起動時にそれを読み
#    に行って**上書き**します（再ビルド不要）。
#     highlight.js は内蔵規則をまるごと置き換えるので、実配布の highlight.js には
#     上の 6 言語 + python / typescript / javascript / java / csharp / pascal / go /
#     ruby / perl / php / cobol / vb / plsql / c / cpp を全部書き込んであります。
#   ・JS は #preview を MutationObserver で見ているので、打ち込み後の再描画でも効きます。
#   ・on / off は <html data-hl> と window.mdhl.on()/off() で切り替える。
# ===========================================================================


def read_override(name):
    """exe と同じフォルダの上書き用ファイルを読む。無ければ None。"""
    path = os.path.join(app_dir(), name)
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def highlight_assets():
    css = read_override("highlight.css") or HL_CSS
    js = read_override("highlight.js") or HL_JS
    # 埋め込む先が <script> なので、中身に </script があると HTML が壊れる。定番の予防。
    js = js.replace("</script", "<\\/script")
    return css, js


def dialog_dir(path):
    """ファイルダイアログの初期フォルダ。パスが無ければアプリのあるフォルダ。"""
    return os.path.dirname(path) if path else app_dir()


# 画像を data: URI にインライン化する上限（これを越えるファイルは file:/// のまま）
INLINE_MAX = 8 * 1024 * 1024


class Api:
    """JavaScript 側（window.pywebview.api.*）から呼ばれる関数のかたまり。"""

    def __init__(self):
        self.path = None
        self.text = ""
        self.dirty = False
        # 注意: js_api に公開するオブジェクトに Window をそのまま入れると（例 self.window）、
        # pywebview が dir() で総なめして WebView2 の COM プロパティを UI スレッド外から
        # 読みに行き、"Error while processing window.native..." が無限に出る。
        # アンダースコア始まりは走査対象外になるので、必ず _window で持つこと。
        self._window = None
        self.settings = dict(DEFAULTS)
        self._img_cache = {}
        self._load_settings()

    # ---- 設定 ----------------------------------------------------------
    def _load_settings(self):
        try:
            with open(settings_path(), encoding="utf-8") as f:
                data = json.load(f)
            for k in DEFAULTS:
                if k in data:
                    self.settings[k] = data[k]
        except (OSError, ValueError):
            pass

    def get_settings(self):
        return {"settings": self.settings, "path": self.path, "text": self.text}

    def set_setting(self, key, value):
        if key in DEFAULTS:
            self.settings[key] = value
            try:
                os.makedirs(os.path.dirname(settings_path()), exist_ok=True)
                with open(settings_path(), "w", encoding="utf-8") as f:
                    json.dump(self.settings, f, ensure_ascii=False, indent=2)
            except OSError:
                pass
        return True

    # ---- 変換 ----------------------------------------------------------
    def render(self, md):
        """Markdown 本文 → プレビュー用の HTML 文字列。"""
        self.text = md or ""                        # 終了時の「保存して閉じる」用に保持
        try:
            body = convert(md or "")
        except Exception as exc:                       # 変換に失敗しても落とさない
            return "<p style='color:#d43c3c'>変換に失敗しました: %s</p>" % exc
        return self._fix_paths(body)

    def _data_uri(self, path):
        """画像を base64 の data: URI に。大きすぎる・読めないものは None（＝ file:/// へ）。"""
        try:
            st = os.stat(path)
        except OSError:
            return None
        if not os.path.isfile(path) or st.st_size > INLINE_MAX:
            return None
        key = (path, st.st_mtime_ns, st.st_size)
        cached = self._img_cache.get(key)
        if cached:
            return cached
        mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if not mime.startswith("image/"):
            return None
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError:
            return None
        uri = "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))
        if len(self._img_cache) > 200:                # 際限なく膨らまないように
            self._img_cache.clear()
        self._img_cache[key] = uri
        return uri

    def _fix_paths(self, body):
        """相対パスの画像・リンクを編集中のファイル基準で解決する。

        · img / source の画像 → data: URI にインライン化（WebView2 は about:blank 起点
          なので file:// のサブリソースを弾いてしまうため）
        · それ以外（a href など）→ スペース・日本語・# を安全に扱う file:/// URL
        · 置換は img/a/iframe/source/script/link のタグ内部だけに適用し、
          コードブロック内の类似文字列を巻き込まない
        """
        base = os.path.dirname(self.path) if self.path else app_dir()

        def to_attr(tag, m):
            attr, src = m.group(1), m.group(2)
            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", src) or src.startswith("#"):
                return m.group(0)
            p = src.replace("/", os.sep)
            p = p if os.path.isabs(p) else os.path.join(base, p)
            p = os.path.abspath(p)
            if attr == "src" and tag in ("img", "source"):
                uri = self._data_uri(p)
                if uri:
                    return '%s="%s"' % (attr, uri)
            return '%s="%s"' % (attr, "file:///" + quote(p.replace("\\", "/"), safe="/:"))

        def fix_tag(tag_m):
            tag = re.match(r"<(\w+)", tag_m.group(0)).group(1).lower()
            return re.sub(r'\b(src|href)="([^"]*)"', lambda m: to_attr(tag, m), tag_m.group(0))

        return re.sub(r"<(?:img|a|iframe|source|script|link)\b[^>]*>", fix_tag, body)

    def open_link(self, href):
        """プレビュー内のリンク処理。アプリの画面は絶対に移動させない。
        # で始まるアンカーは JS 側でプレビュー内スクロールにするため、ここには届きません。"""
        href = (href or "").strip()
        if not href:
            return {"error": "空のリンクです"}
        if href.startswith("file:"):
            path = urlsplit(href).path                  # file:///H:/x/y.md → /H:/x/y.md
            path = unquote(path.replace("/", os.sep))
            if len(path) > 2 and path[0] == os.sep and path[2] == ":":
                path = path[1:]                         # Windows の先頭スラッシュを外す
            if not os.path.exists(path):
                return {"error": "見つかりません: %s" % path}
            try:
                os.startfile(path)                       # 関連付けアプリで開く（.md も含む）
            except OSError as exc:
                return {"error": str(exc)}
            return {"ok": path}
        try:
            webbrowser.open(href)                      # http(s)・mailto 等は既定のブラウザへ
        except Exception as exc:
            return {"error": str(exc)}
        return {"ok": href}

    # ---- ファイル操作 --------------------------------------------------
    def open_path(self, path):
        try:
            with open(path, encoding="utf-8-sig") as f:
                text = f.read()
        except UnicodeDecodeError:
            with open(path, encoding="cp932") as f:
                text = f.read()
        except OSError as exc:
            return {"error": str(exc)}
        self.path = os.path.abspath(path)
        self.text = text
        self.dirty = False
        self._title()
        return {"path": self.path, "text": text}

    def open_dialog(self):
        res = self._window.create_file_dialog(webview.OPEN_DIALOG,
                                            directory=dialog_dir(self.path),
                                            file_types=FILE_TYPES)
        if res:
            return self.open_path(res[0] if isinstance(res, (list, tuple)) else res)
        return None

    def new_file(self):
        self.path = None
        self.text = ""
        self.dirty = False
        self._title()
        return {"path": None}

    def save(self, text):
        if not self.path:
            return self.save_as(text)
        return self._write(text, self.path)

    def save_as(self, text):
        res = self._window.create_file_dialog(webview.SAVE_DIALOG,
                                            directory=dialog_dir(self.path),
                                            save_filename=os.path.basename(self.path or "untitled.md"),
                                            file_types=FILE_TYPES)
        if not res:
            return None
        path = res[0] if isinstance(res, (list, tuple)) else res
        if not os.path.splitext(path)[1]:
            path += ".md"
        out = self._write(text, path)
        if out and not out.get("error"):
            self.path = os.path.abspath(path)
            self._title()
        return out

    def _write(self, text, path):
        try:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        except OSError as exc:
            return {"error": str(exc)}
        self.dirty = False
        self.text = text
        self._title()            # ← Ctrl+S でタイトルバーの " *" を消す(ここを通さないといつまでも残った)
        return {"path": path, "bytes": len(text.encode("utf-8"))}

    def set_dirty(self, flag):
        self.dirty = bool(flag)
        self._title()
        return True

    def _title(self):
        name = os.path.basename(self.path) if self.path else "無題"
        if self._window:
            self._window.set_title("%s%s — %s %s" % (name, " *" if self.dirty else "",
                                                      APP_NAME, APP_VERSION))

    # ---- ドラッグ＆ドロップ --------------------------------------------
    # pywebview の DOM イベント（window.dom.window.event('drop', ...)）で拾うと
    # WebView2 が "ContextMenu: ... Cannot set properties of undefined" を
    # 無限に垂れ流す（実機で確認）。なので DOM API は使わず、JS の FileReader に委ねる。

    # ---- 出力 ----------------------------------------------------------
    def export_html(self, text, mode="auto"):
        """プレビューを単一の .html として書き出す（md2html.py と同じ見た目）。

        mode は JS 側の「いま見えている色」(light / dark)。md2html.py の
        テーマ機構をそのまま載せるので、読者はボタンで切り替えられる。
        """
        mode = mode if mode in ("light", "dark") else "auto"
        res = self._window.create_file_dialog(webview.SAVE_DIALOG,
                                            directory=dialog_dir(self.path),
                                            save_filename=os.path.splitext(
                                                os.path.basename(self.path or "untitled.md"))[0] + ".html",
                                            file_types=["HTML (*.html)"])
        if not res:
            return None
        path = res[0] if isinstance(res, (list, tuple)) else res
        if not os.path.splitext(path)[1]:
            path += ".html"
        try:
            from md2html import PAGE, THEME_HEAD, THEME_BTN
            # auto: 切り替えボタンを付ける（受け手が好みを上書きできる）
            # light/dark: 明示的に選んだのでボタンは付けない。localStorage の
            #             古い値に負けないよう、毎回違うキーを使って固定する。
            if mode == "auto":
                key, btn = "md2html-theme", THEME_BTN
            else:
                key, btn = "md2html-theme-fixed-" + mode, ""
            hl_css, hl_js = highlight_assets()
            if not self.settings.get("highlight", True):      # 🎨 強調 OFF で書き出し
                hl_css, hl_js = "", ""
            else:
                # 書き出す HTML には、この文書で使っている言語の規則だけを残す
                # （プレビュー側の build_html は、打ち込み中に新しい言語が増えるので全言語のまま）
                hl_js = "<script>\n%s\n</script>\n" % hl_prune(hl_js, used_langs(text or ""))
            html_doc = PAGE % {"lang": "ja", "title": _title_of(text, path),
                               "css": CSS,
                               "theme_head": THEME_HEAD % {"mode": mode, "key": key},
                               "theme_btn": btn,
                               "hl_attr": "", "hl_css": hl_css, "hl_js": hl_js,
                               "body": convert(text or "")}
            with open(path, "w", encoding="utf-8") as f:
                f.write(html_doc)
        except OSError as exc:
            return {"error": str(exc)}
        return {"path": path, "mode": mode}

    def save_current(self):
        """終了確認の「保存して閉じる」用。保存先が未定なら閉じない方針なので False。"""
        if not self.path:
            return False
        out = self._write(self.text, self.path)
        return bool(out) and not out.get("error")

    def confirm_close(self):
        """✕ 押下時のネイティブ確認。True で閉じる、False で続行（= 閉じる操作を拒否）。"""
        if not self.dirty:
            return True
        MB_YESNOCANCEL, MB_ICONWARNING = 0x00000003, 0x00000030
        hwnd = getattr(self._window, "handle", None) if self._window else None
        text = ("未保存の変更があります。\n\n"
                "［はい(Y)］ 保存して閉じる\n"
                "［いいえ(N)］ 変更を捨てて閉じる\n"
                "［キャンセル］ 閉じない") if self.path else \
               ("未保存の文書です（まだ一度も保存していません）。\n\n"
                "［はい(Y)］ は使えません — 先に Ctrl+S で保存してください\n"
                "［いいえ(N)］ 変更を捨てて閉じる\n"
                "［キャンセル］ 閉じない")
        try:
            ans = ctypes.windll.user32.MessageBoxW(hwnd, text, APP_NAME,
                                                   MB_YESNOCANCEL | MB_ICONWARNING)
        except Exception:                              # 出せない環境で閉じられ無くしてはならない
            return True
        if ans == 2:                                   # IDCANCEL
            return False
        if ans == 6:                                   # IDYES
            return self.save_current()
        return True                                    # IDNO


def _title_of(text, fallback):
    m = re.search(r"^#\s+(.+)$", text or "", re.M)
    return m.group(1).strip() if m else os.path.splitext(os.path.basename(fallback))[0]


# ===========================================================================
# UI
# ===========================================================================
HTML = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<style>
@@CSS@@
/* ---- アプリ本体（md2html のスタイルを上書きする部分） ---- */
html, body { height: 100%; }
body { margin: 0; padding: 0; display: flex; flex-direction: column; overflow: hidden;
  background: var(--bg); color: var(--ink);
  font: 13px/1.6 "Yu Gothic UI", "Meiryo", system-ui, sans-serif; }
header { display: flex; align-items: center; gap: 6px; padding: 6px 10px; flex-wrap: wrap;
  background: var(--paper); border-bottom: 1px solid var(--line); }
header button, header select { border: 1px solid var(--btn-line); background: var(--btn-bg);
  color: var(--btn-ink); border-radius: 7px; padding: 4px 10px; font-size: 12.5px; cursor: pointer;
  font-family: inherit; }
header button:hover { border-color: var(--blue); }
/* ユーザーが意思で選んでいる状態（ホバー解除後も残り続ける囲い） */
header button.on { border-color: var(--blue); font-weight: 600;
  box-shadow: 0 0 0 1px var(--blue), 0 0 0 4px color-mix(in srgb, var(--blue) 22%, transparent); }
header .sep { width: 1px; height: 20px; background: var(--line); margin: 0 3px; }
header .grow { flex: 1; }
header .label { color: var(--ink2); font-size: 12px; }
main.app { flex: 1; display: flex; min-height: 0; max-width: none; margin: 0; padding: 0;
  border: none; border-radius: 0; background: none; box-shadow: none; }
main.app.rev { flex-direction: row-reverse; }        /* #editor は flex-basis のまま右側になる */
#editor { flex: 0 0 @@SPLIT@@; min-width: 120px; display: flex; min-height: 0; position: relative;
  background: var(--paper); }
#md { flex: 1; width: 100%; resize: none; border: none; outline: none; padding: 16px 18px;
  position: relative; z-index: 1;      /* 涂りレイヤー #edhl より前に（文字はちゃんと上に） */
  background: transparent; color: var(--ink); border-right: 1px solid var(--line);
  font: @@EFONT@@px/1.7 Consolas, "Osaka-Mono", "Yu Gothic UI", monospace; tab-size: 4; }
main.app.rev #md { border-right: none; border-left: 1px solid var(--line); }
#md.nowrap { white-space: pre; overflow-x: auto; }
#md::selection { background: var(--blue); color: #fff; }   /* 検索で飛んだ語をはっきり見せる */
/* エディタ側の一致涂り。textarea はフォーカスを失うと選択が見えにくいので、
   文字の下に矩形を置く（淡い青＝他の一致、濃い青＋囲い＝現在地）。 */
#edhl { position: absolute; top: 0; left: 0; right: 0; bottom: 0; z-index: 0;
  pointer-events: none; overflow: hidden; }
#edhl i { position: absolute; display: block; border-radius: 2px;
  background: color-mix(in srgb, var(--blue) 26%, transparent); }
#edhl i.cur { background: color-mix(in srgb, var(--blue) 62%, transparent);
  box-shadow: 0 0 0 1px var(--blue); }
/* 置換の行が開いているとき、すべて置換が実際に書き換える一致を琥珀で塗ります。
   青＝検索の一致、琥珀＝置換される、なので、塗れているぶんだけが変わります。
   ✅ 現在位置から ON では進行方向（▼/▲）側だけが琥珀になります。 */
:root { --repl: #a8500a; }                        /* 明色：こげ茶がかりの琥珀 */
html.dark { --repl: #f2a63a; }                    /* 暗色：文字が淡いので明るい琥珀 */
#edhl i.tgt { background: color-mix(in srgb, var(--repl) 40%, transparent); }
#edhl i.cur.tgt { background: color-mix(in srgb, var(--repl) 66%, transparent);
  box-shadow: 0 0 0 1px var(--blue); }            /* 現在地の囲いは青のまま残す */
#splitter { flex: 0 0 6px; cursor: col-resize; background: var(--line); }
#splitter:hover, #splitter.on { background: var(--blue); }
/* 単一ペイン（md ビュアーのみ）: エディタと仕切りを消してプレビューをフル幅に */
main.app.view #editor, main.app.view #splitter { display: none; }
main.app.view #preview-wrap { flex: 1 1 auto; }
#preview-wrap { flex: 1 1 auto; overflow: auto; min-width: 120px; }
#preview-wrap main { display: block; max-width: 880px; margin: 18px auto; padding: 24px 30px 40px;
  background: var(--paper); border: 1px solid var(--line); border-radius: 14px; }
#preview-wrap.wide main { max-width: none; margin: 14px; }
/* プレビュー内検索（Firefox の検索バー風）。ペインしたちに下から出します。
   sticky にしているので、本文をいくらスクロールしてもペインの下に張り付いたまま。 */
#preview-wrap { position: relative; display: flex; flex-direction: column; }
/* 検索バーを閉じるとプレビュー面にフォーカスを移します（↑↓ / PageUp・Down が効くように）。
   ペイン全体の囲いは見苦しいので出しません。 */
#preview-wrap:focus { outline: none; }
#preview-wrap > main { flex: 0 0 auto; }     /* 本文は潰さない。バーは margin-top:auto で下へ押す */
#find { position: sticky; bottom: 12px; z-index: 30; display: none; align-items: center; gap: 5px;
  width: fit-content; max-width: calc(100% - 24px); margin: auto 14px 0 auto; padding: 6px 8px;
  background: var(--paper); border: 1px solid var(--line); border-radius: 10px;
  box-shadow: 0 8px 26px rgba(0,0,0,.30); font-size: 13px; }
#find.on { display: flex; }
#find-q, #ed-q, #ed-r { width: 230px; border: 1px solid var(--btn-line); background: var(--bg);
  color: var(--ink); border-radius: 7px; padding: 4px 8px; font-size: 13px; font-family: inherit; outline: none; }
#find-q:focus, #ed-q:focus, #ed-r:focus { border-color: var(--blue); }
#find.miss #find-q, #edfind.miss #ed-q { border-color: var(--red); }
#find-n, #ed-n { min-width: 66px; text-align: right; color: var(--ink2); font-size: 12px; }
#find-n.none, #ed-n.none { color: var(--red); }
#find button, #edfind button { border: 1px solid var(--btn-line); background: var(--btn-bg);
  color: var(--btn-ink); border-radius: 6px; padding: 3px 8px; font-size: 13px; cursor: pointer;
  font-family: inherit; }
#find button:hover, #edfind button:hover { border-color: var(--blue); }
#find-case, #ed-case, #ed-word { font-size: 12px; }   /* 他よりひとまわり小さく */
#find button.on, #edfind button.on { border-color: var(--blue); background: color-mix(in srgb, var(--blue) 16%, var(--btn-bg));
  color: var(--ink); font-weight: 600; box-shadow: 0 0 0 1px var(--blue);
}                                            /* ON（区別する）は囲い＋下地。文字を青にしないのはコントラスト不足 */
#edfind button.dir { border-color: var(--blue);
  background: color-mix(in srgb, var(--blue) 9%, var(--btn-bg)); }
                                     /* ▲▼は記憶した向きにうすい囲いだけ（.on のような主張はしない） */
/* エディタ内の検索・置換（Windows 11 のメモ帳風）。ペイン上部に出します。
   textarea は涂れないので、一致箇所を選択して見せるのはメモ帳と同じです。 */
#edfind { position: absolute; top: 8px; right: 16px; z-index: 25; display: none;
  flex-direction: column; gap: 6px; padding: 7px 8px; background: var(--paper);
  border: 1px solid var(--line); border-radius: 10px; box-shadow: 0 8px 26px rgba(0,0,0,.30);
  font-size: 13px; max-width: calc(100% - 32px); }
#edfind.on { display: flex; }
#edfind > div { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
                                   /* 幅が狭いときはボタン行を折り返す。バーは offsetHeight で
                                      本文の押し下げと涂りを出しているので、高さが増いても追随します */
#edfind .lbl { color: var(--ink2); font-size: 12px; }
#ed-q, #ed-r { width: 170px; }
#ed-n { min-width: 62px; }
#edfind:not(.rep) #ed-rep { display: none; }        /* ▾（または Ctrl+H）で置換の行を出す */
#edfind .ph { visibility: hidden; pointer-events: none; }
                                   /* ▾ 1 つぶん空けて 2 行目の列を 1 行目に揃える（幅を書かない） */
#edfind .ck { display: inline-flex; align-items: center; gap: 4px; padding: 3px 4px; font-size: 12px;
  color: var(--ink2); cursor: pointer; user-select: none; white-space: nowrap; }
#edfind .ck input { accent-color: var(--blue); width: 15px; height: 15px; margin: 0; }
#edfind .ck.on { color: var(--ink); font-weight: 600; }
                                   /* ✅ 現在位置から。文字ごとラベルなので、文字に触れても切り替わります
                                      （padding ぶんも含めてタップ領域。行は flex なので高さの指定は不要） */

mark.mdfind { background: color-mix(in srgb, var(--blue) 30%, transparent); color: inherit; border-radius: 2px; }
mark.mdfind.cur { background: var(--blue); color: #fff; }
/* 全ボタン ON: 一致をみんな現在地と同じ強さで涂り、現在地だけは輪郭で示す */
html.showall mark.mdfind { background: var(--blue); color: #fff; }
html.showall mark.mdfind.cur { box-shadow: 0 0 0 2px color-mix(in srgb, var(--ink) 72%, transparent); }
footer { display: flex; gap: 14px; align-items: center; padding: 4px 12px; font-size: 11.5px;
  color: var(--ink2); background: var(--paper); border-top: 1px solid var(--line); }
footer b { color: var(--ink); font-weight: 600; }
/* ---- 印刷（Ctrl+P / 🖨 印刷）: プレビューだけ用纸に载せるようにする ---- */
@page { margin: 16mm 15mm; }
@media print {
  html, body { height: auto !important; overflow: visible !important; display: block; background: #fff; }
  header, footer, #editor, #splitter, #drop, #find { display: none !important; }
  mark.mdfind, mark.mdfind.cur, html.showall mark.mdfind, html.showall mark.mdfind.cur {
    background: transparent; color: inherit; box-shadow: none;
  }
  main.app { display: block; }
  #preview-wrap { flex: none !important; overflow: visible !important; min-width: 0; }
  #preview-wrap main { max-width: none; margin: 0; padding: 0; border: none; border-radius: 0; box-shadow: none; }
  /* 暗色モードのまま印刷すると、ブラウザは既定で背景を落とすため
     「濃い地 × 淡い字」が「白地 × 淡い字」になって読めなくなる。
     → 印刷時は強制的に明色側の色に置き換える。 */
  html.dark {
    color-scheme: light;
    --ink: #1c2430; --ink2: #5a6779; --h3: #2a3546; --strong: #12233d;
    --bg: #ffffff; --paper: #ffffff; --line: #d5dbe4;
    --blue: #1a4fd0; --red: #b02525;
    --code-bg: #eef2f8; --code-ink: #1f3b73;
    --pre-bg: #f4f6fa; --pre-ink: #12233d;
    --th-bg: #f2f5fa; --stripe: #fafbfd;
    --bq-bg: #fdf4f4; --bq-ink: #6a3030;
  }
  pre { background: #f4f6fa !important; color: #12233d !important; white-space: pre-wrap; word-wrap: break-word; }
  /* 印刷/PDF では日本語フォントの自動フォールバックが効かず、
     コード用（Latin monospace）のまま描かれて日本語だけ別字に化ける。
     → 印刷時だけは本文と同じ日本語フォントに固定する（等幅感は落ちるが読める）。 */
  pre, code {
    font-family: "Yu Gothic UI", Meiryo, "Hiragino Kaku Gothic ProN", "MS PGothic", sans-serif !important;
    font-size: 12.5px;
  }
  pre, code, table, blockquote, img { break-inside: avoid; }
  h1, h2, h3 { break-after: avoid; }
}
#drop { position: fixed; inset: 0; display: none; place-items: center; z-index: 20;
  background: rgba(47,109,246,.14); border: 3px dashed var(--blue); font-size: 20px; color: var(--blue); }
/* 右クリックのショートメニュー（WebView2 標準メニューは使わない） */
#ctx, #ctxf { position: fixed; z-index: 40; min-width: 190px; display: none; padding: 4px;
  background: var(--paper); border: 1px solid var(--line); border-radius: 8px;
  box-shadow: 0 6px 22px rgba(0,0,0,.28); font-size: 13px; }
#ctx div, #ctxf div { padding: 6px 10px; border-radius: 5px; cursor: default; white-space: nowrap; }
#ctx div:hover, #ctxf div:hover { background: var(--code-bg); }
#ctx div.off, #ctxf div.off { color: var(--ink2); cursor: default; background: none; }
#ctx hr, #ctxf hr { margin: 4px 6px; border: 0; border-top: 1px solid var(--line); }
#ctx kbd, #ctxf kbd { float: right; margin-left: 18px; color: var(--ink2); font: 11px Consolas, monospace; }
#ctxf { min-width: 240px; }
/* 構文強調表示の色（内置、または exe と同じフォルダの highlight.css で上書き） */
@@HLCSS@@
</style>
</head>
<body>
<header>
  <button id="b-new" title="新規 (Ctrl+N)">新規</button>
  <button id="b-open" title="開く (Ctrl+O)／右クリックで開きなおす">開く</button>
  <button id="b-save" title="保存 (Ctrl+S)">保存</button>
  <button id="b-saveas" title="名前を付けて保存 (Ctrl+Shift+S)">別名保存</button>
  <button id="b-html" title="現在のプレビューを .html で書き出す">HTML 出力</button>
  <button id="b-print" title="プレビューを印刷（Ctrl+P）。プリンタ設定ダイアログを表示します">🖨 印刷</button>
  <span class="sep"></span>
  <button id="b-theme" title="ライト／ダーク切替">🌙</button>
  <button id="b-sync" title="左右のスクロールを同期">⇅ 同期</button>
  <button id="b-wrap" title="エディタの折り返し">↩ 折返し</button>
  <button id="b-wide" title="プレビューを全幅にする">⇔ 全幅</button>
  <button id="b-hl" title="コードの構文強調表示を ON/OFF（プレビューと HTML 出力の両方に効きます）">🎨 強調</button>
  <button id="b-swap" title="左右のペインを入れ替える">⇄ 入替</button>
  <button id="b-view" title="ビューのみ／2 ペインを切替（F2）">👁 ビュー</button>
  <span class="sep"></span>
  <span class="label">表示</span>
  <button id="b-minus" title="文字を小さく（Shift で押すとエディタ／Ctrl+ホイールでも可）">A−</button>
  <button id="b-plus" title="文字を大きく（Shift で押すとエディタ／Ctrl+ホイールでも可）">A＋</button>
  <span class="grow"></span>
  <span class="label" id="hint">Ctrl+S 保存 / Tab でインデント / Ctrl+ホイール 文字サイズ / F2 ビューのみ / Ctrl+F 検索 / Ctrl+H 置換</span>
</header>
<main class="app">
  <div id="editor"><div id="edhl"></div><textarea id="md" spellcheck="false" placeholder="# ここに Markdown を入力"></textarea>
    <div id="edfind">
      <div>
        <button id="ed-exp" title="置換の行を出す（Ctrl+H）">▾</button>
        <span class="lbl">検索</span>
        <input id="ed-q" type="text" spellcheck="false">
        <button id="ed-case" title="大文字／小文字を区別する">a/A</button>
        <button id="ed-word" title="単語単位でマッチする（needle なら needleword を除く）">語</button>
        <span id="ed-n"></span>
        <button id="ed-prev" title="前へ（Shift+Enter / Shift+F3）">▲</button>
        <button id="ed-next" title="次へ（Enter / F3）">▼</button>
        <button id="ed-x" title="閉じる（Esc）">✖</button>
      </div>
      <div id="ed-rep">
        <button class="ph" tabindex="-1" aria-hidden="true">▾</button>
        <span class="lbl">置換</span>
        <input id="ed-r" type="text" spellcheck="false">
        <button id="ed-do" title="この一致を置換して次へ（Enter）">置換</button>
        <button id="ed-all" title="すべて置換（1 回の Ctrl+Z で戻せます）">すべて置換</button>
        <label class="ck" id="ed-from-l" title="チェックすると、すべて置換が現在位置より進行方向（▼/▲）の一致だけを置き換えます（末尾から先頭には回り込みません）"><input id="ed-from" type="checkbox">現在位置から</label>
      </div>
    </div>
  </div>
  <div id="splitter" title="ドラッグで幅を調整"></div>
  <div id="preview-wrap" tabindex="-1"><main id="preview"></main>
    <div id="find">
      <input id="find-q" type="text" placeholder="検索" spellcheck="false">
      <button id="find-case" title="大文字／小文字を区別する">a/A</button>
      <span id="find-n"></span>
      <button id="find-all" title="全一致をまとめて強調表示">全</button>
      <button id="find-prev" title="前へ（Shift+Enter / Shift+F3）">▲</button>
      <button id="find-next" title="次へ（Enter / F3）">▼</button>
      <button id="find-x" title="閉じる（Esc でも閉じられます）">✖</button>
    </div>
  </div>
</main>
<footer>
  <span id="f-file">無題</span>
  <span id="f-count"></span>
  <span id="f-caret"></span>
  <span class="grow"></span>
  <span id="f-msg"></span>
</footer>
<div id="drop">ここに .md ファイルをドロップ</div>
<div id="ctx">
  <div data-act="undo">もとに戻す<kbd>Ctrl+Z</kbd></div>
  <div data-act="redo">やり直し<kbd>Ctrl+Shift+Z</kbd></div>
  <hr>
  <div data-act="cut">切り取り<kbd>Ctrl+X</kbd></div>
  <div data-act="copy">コピー<kbd>Ctrl+C</kbd></div>
  <div data-act="paste">貼り付け<kbd>Ctrl+V</kbd></div>
  <div data-act="del">削除<kbd>Del</kbd></div>
  <hr>
  <div data-act="all">すべて選択<kbd>Ctrl+A</kbd></div>
  <hr data-when="pv">
  <hr data-when="md">
<div data-act="findmd" data-when="md">検索<kbd>Ctrl+F</kbd></div>
<div data-act="repl" data-when="md">置換<kbd>Ctrl+H</kbd></div>
<div data-act="findnext" data-when="md">次を検索<kbd>F3</kbd></div>
<div data-act="find" data-when="pv">検索<kbd>Ctrl+F</kbd></div>
<div data-act="findnext" data-when="pv">次を検索<kbd>F3</kbd></div>
</div>
<div id="ctxf">
  <div data-fact="reload">開きなおす</div>
</div>

<script>
var api = null, S = {path:null, dirty:false}, timer = null, busy = false, queued = null;

function $(id) { return document.getElementById(id); }
function apiCall(name) {
  var args = Array.prototype.slice.call(arguments, 1);
  if (!api || !api[name]) return Promise.resolve(null);
  return api[name].apply(api, args);
}
function msg(t) { $('f-msg').textContent = t; if (t) setTimeout(function(){ if ($('f-msg').textContent===t) $('f-msg').textContent=''; }, 4000); }

/* ---- 変換（打ち込み停止 0.2 秒後。重い入力は最新の分だけ反映） ---- */
function schedule() { setDirty(true); clearTimeout(timer); timer = setTimeout(function () { render(); edHl(); }, 200); }
function render() {
  if (busy) { queued = true; return; }
  busy = true;
  var text = $('md').value;
  apiCall('render', text).then(function (html) {
    $('preview').innerHTML = html || '';
    /* 本文が入れ替わるとマーキングは消える。構文強調（MutationObserver）が終ってから
       塗り直さないと、コードブロックの中の <mark> を強調側に壊されるので一拍置く。 */
    if (findOpen()) setTimeout(function () { findRun(true); }, 80);
    busy = false;
    if (queued) { queued = false; render(); }
    count(); caret();
  }, function () { busy = false; });
}
function setDirty(f) {
  if (S.dirty === f) return;
  S.dirty = f; apiCall('set_dirty', f); titleFile();
}
function titleFile() {
  var name = S.path ? S.path.replace(/\\\\/g,'/').split('/').pop() : '無題';
  var el = $('f-file');
  el.textContent = name + (S.path ? '  —  ' + S.path : '') + (S.dirty ? '  ✩ 未保存' : '');
  el.title = S.path || '';
}
function count() {
  var t = $('md').value, lines = t.split('\\n').length;
  var words = (t.match(/[A-Za-z0-9_.\\-]+/g) || []).length;
  $('f-count').textContent = lines + ' 行 / ' + t.length + ' 字 / 英単語 ' + words;
}

/* ---- テーマ ---- */
function caret() {
  var el = $('md'), s = el.selectionStart || 0, e = el.selectionEnd || 0;
  var before = el.value.slice(0, s);
  var line = before.split('\\n').length;
  var col = s - (before.lastIndexOf('\\n') + 1) + 1;
  var txt = 'Ln ' + line + ', Col ' + col;
  if (e > s) {
    var sel = el.value.slice(s, e);
    txt += '   選択 ' + sel.split('\\n').length + ' 行 / ' + sel.length + ' 字';
  }
  $('f-caret').textContent = txt;
}

function applyTheme() {
  var t = S.settings.theme;
  var dark = t === 'dark' || (t === 'auto' && matchMedia && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.classList.toggle('dark', dark);
  var b = $('b-theme');
  b.textContent = dark ? '☀' : '🌙';
  /* auto は囲いなし（＝OSまかせで、ユーザーの明示的な意思ではない）。
     light / dark は囲いを出して、そのモードを選んでいることを示す。HTML 出力もこの値を使う。 */
  b.classList.toggle('on', t === 'light' || t === 'dark');
  b.title = { auto: '表示モード: OS に追随（HTML出力もOSに依存）',
              light: '表示モード: ライト固定（HTML出力もライト初期値）',
              dark: '表示モード: ダーク固定（HTML出力もダーク初期値）' }[t] || '表示モード';
}

/* ---- ファイル ---- */
function show(res) {
  if (!res) return;
  if (res.error) { msg('開けません: ' + res.error); return; }
  if (res.path !== undefined) S.path = res.path;
  if (res.text !== undefined) { $('md').value = res.text; uReset(); }
  S.dirty = false; titleFile(); render();
}

/* ---- リンク（アプリの画面を移動させない） ---- */
$('preview').addEventListener('click', function (e) {
  var a = e.target.closest ? e.target.closest('a') : null;
  if (!a) return;
  e.preventDefault();                                  // WebView2 のページ遷移を止める
  var href = a.getAttribute('href') || '';
  if (href.charAt(0) === '#') {                        // アンカーはプレビュー内をスクロール
    var el = $('preview').querySelector('[id="' + href.slice(1).replace(/"/g, '\\"') + '"]');
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    return;
  }
  apiCall('open_link', href).then(function (r) {
    if (r && r.error) msg('開けません: ' + r.error);
  });
});

/* ---- 初期化 ---- */
function init() {
  api = window.pywebview ? window.pywebview.api : null;
  if (!api) return;
  api.get_settings().then(function (r) {
    S.settings = r.settings;
    if (r.path !== undefined) S.path = r.path;
    if (r.text) { $('md').value = r.text; uReset(); }
    S.dirty = false; titleFile();
    document.documentElement.style.setProperty('--split', S.settings.split + '%');
    $('editor').style.flexBasis = S.settings.split + '%';
    $('preview-wrap').style.fontSize = S.settings.font + 'px';
    $('md').style.fontSize = S.settings.editor_font + 'px';
    $('preview-wrap').classList.toggle('wide', !!S.settings.wide);
    $('md').classList.toggle('nowrap', !S.settings.wrap);
    $('b-sync').style.borderColor = S.settings.sync_scroll ? 'var(--blue)' : '';
    $('b-wrap').style.borderColor = S.settings.wrap ? 'var(--blue)' : '';
    $('b-wide').style.borderColor = S.settings.wide ? 'var(--blue)' : '';
    applyRev();
    applyView();
    applyTheme();
    applyFind();
    render();
    applyHl();          // render 後（ブロックが存在してから）に ON/OFF を反映する
  });
}
function applyRev() {
  document.querySelector('main.app').classList.toggle('rev', !!S.settings.reverse);
  $('b-swap').style.borderColor = S.settings.reverse ? 'var(--blue)' : '';
  $('b-swap').textContent = S.settings.reverse ? '⇄ 入替✓' : '⇄ 入替';
}
/* ---- 単一ペイン（md ビュアーのみ） ---- */
function applyView() {
  var v = !!S.settings.view_only;
  document.querySelector('main.app').classList.toggle('view', v);
  $('md').readOnly = v;                       // 隠れても打ち込みが抜けないように二重に止める
  if (v && document.activeElement === $('md')) $('md').blur();
  var b = $('b-view');
  b.style.borderColor = v ? 'var(--blue)' : '';
  b.textContent = v ? '👁 ビュー✓' : '👁 ビュー';
  /* 保存はビューのままでも効かせる（見ながら「これでいい！」で Ctrl+S できる）。
     打てないだけで、開いている文書を書くこと自体は壊さない。 */
}
function toggleView() {
  S.settings.view_only = !S.settings.view_only;
  apiCall('set_setting', 'view_only', S.settings.view_only);
  applyView();
  msg(S.settings.view_only ? 'ビューのみに切り替えました（F2 で戻ります）'
                           : '2 ペインに戻しました');
}
window.addEventListener('pywebviewready', init);
/* ---- イベント ---- */
$('md').addEventListener('input', schedule);
['input', 'keyup', 'click', 'select', 'focus'].forEach(function (ev) {
  $('md').addEventListener(ev, caret);            // キャレット位置をステータスバーへ
});
$('md').addEventListener('keydown', function (e) {
  if ((e.ctrlKey || e.metaKey) && !e.altKey) {          // undo / redo は自前スタックに束ねる
    // やり直しは Ctrl+Shift+Z に統一（Ctrl+Y は他のアプリの習慣とぶつかりやすいので触らない）
    if (e.key.toLowerCase() === 'z') { e.preventDefault(); e.shiftKey ? uRedo() : uUndo(); return; }
  }
  if (e.key === 'Escape' && edOpen()) { edHide(); return; }   // エディタにいるまま Esc で閉じる
  if (e.key === 'Tab') {           // Tab はスペース 4 つ（Shift+Tab で戻す）
    e.preventDefault();
    var el = e.target, s = el.selectionStart, en = el.selectionEnd;
    uProgram(function () {
      if (!e.shiftKey) { el.setRangeText('    ', s, en, 'end'); }
      else {
        var ls = el.value.lastIndexOf('\\n', s - 1) + 1;
        if (el.value.substr(ls, 4) === '    ') { el.setRangeText('', ls, ls + 4, 'end'); }
      }
    });
    schedule();
  }
});
document.addEventListener('keydown', function (e) {
  if (e.key === 'F2') { e.preventDefault(); toggleView(); return; }   // Ctrl とは無関係で使える
  if (e.key === 'F3') {                                          // 開いているバー側の次へ・前へ
    e.preventDefault();
    /* 向きは記憶したほうへ（Shift で逆）。エディタのバーが閉いていても、
       このセッションに語が残っていれば、そちらを追います（スピードメニューと同じ）。 */
    var fd = e.shiftKey ? -EF.dir : EF.dir;
    if (edOpen()) edStep(fd);
    else if (!findOpen() && $('ed-q').value && edUsable()) edFollow(fd);
    else findAgain(e.shiftKey);
    return;
  }
  if (!(e.ctrlKey || e.metaKey)) return;
  var k = e.key.toLowerCase();
  /* Ctrl+F は見ているペイン側を開く（エディタなら上のバー、プレビューなら下のバー） */
  if (k === 'f') { e.preventDefault(); document.activeElement === $('md') ? edShow() : showFind(); return; }
  if (k === 'h') { e.preventDefault(); edShow(true); return; }        // 置換まで開く（メモ帳と同じ）
  if (k === 's') { e.preventDefault(); e.shiftKey ? saveAs() : save(); }
  else if (k === 'o') { e.preventDefault(); apiCall('open_dialog').then(show); }
  else if (k === 'n') { e.preventDefault(); if (!S.dirty || confirm('変更を破棄して新規にしますか？')) { apiCall('new_file').then(function (r) { S.path = null; $('md').value=''; uReset(); S.dirty=false; titleFile(); render(); }); } }
  else if (k === 'p') { e.preventDefault(); printDoc(); }
  else if (k === 'arrowdown' || k === 'arrowup') {
    if (e.target === $('md')) return;          // エディタ内ならカーソル移動に譲る
    e.preventDefault();
    $('preview-wrap').scrollTop += (k === 'arrowdown' ? 60 : -60);
  }
});
/* ---- エディタ内の検索・置換（Windows 11 のメモ帳風） ----
   textarea なので涂ることはできず、一致箇所を選択して見せます（メモ帳と同じ挙動）。
   置換は自前 undo（uProgram）に通すので、Ctrl+Z でまとめて元に戻せます。 */
var EF = { idx: [], at: -1, timer: null, rects: [], cs: false, ww: false,
           live: false, dir: 1, rg: null };  /* live = 検索を開始したか／dir = 記憶した向き（1 ▼, -1 ▲）
           rg = すべて置換が対象にする索引の範囲 [lo, hi)。涂りの色だけ変えるのに使います */
function edOpen() { return $('edfind').classList.contains('on'); }
function edUsable() { return !!$('editor').offsetParent; }   // ビューのみではエディタ側を出さない
function edInfo(t, none) {
  var n = $('ed-n');
  n.textContent = t;
  n.classList.toggle('none', !!none);
  $('edfind').classList.toggle('miss', !!none);
}
/* 語（単語マッチ）の境界。前後がこの「単語の文字」なら単語の途中とみなします。
   ES5 のままにしたいので \\p{L} は使わず、コード範囲で書きました（漢字・かな・ハングル・
   全角英数・欧文／キリル／ギリシア／タイなど。空白と記号は境界なので素で除けます）。 */
function edWordChar(k) {                       // 単語の文字かどうか（コード範囲で判定）
  /* ES5 のまま。Unicode の文字クラスには頼らず、数値で書きます（この HTML 文字列の中ではバックスラッシュ付きのエスケープが Python 側に吸収される余地があるため）。
     漢字・かな・半角カナ・ハングル・全角英数も「単語の文字」なので、日本語でも
     「日本語」の中の「日本」は単語の途中になります。空白と記号は境界。 */
  return (k >= 48 && k <= 57) || (k >= 65 && k <= 90) || k === 95 || (k >= 97 && k <= 122) ||
         (k >= 0xc0 && k <= 0x2ff) || (k >= 0x370 && k <= 0x4ff) || (k >= 0xe01 && k <= 0xe7f) ||
         (k >= 0x3040 && k <= 0x30ff) || (k >= 0x3400 && k <= 0x4dbf) || (k >= 0x4e00 && k <= 0x9fff) ||
         (k >= 0xac00 && k <= 0xd7af) || (k >= 0xf900 && k <= 0xfaff) || (k >= 0xff10 && k <= 0xff19) ||
         (k >= 0xff21 && k <= 0xff3a) || (k >= 0xff41 && k <= 0xff5a) || (k >= 0xff66 && k <= 0xff9f);
}
/* 検索の開始位置。キャレット（選択の先頭）から数えて、▼ は以降の最初、
   ▲ はその直前。見つからなければ周回して、それぞれ末尾・先頭からにします。 */
function edNearCaret(pos, d) {
  var j, n = EF.idx.length;
  if (d >= 0) {
    for (j = 0; j < n; j++) { if (EF.idx[j] >= pos) return j; }
    return n - 1;
  }
  for (j = n - 1; j >= 0; j--) { if (EF.idx[j] < pos) return j; }
  return 0;
}
function edRun(keep, fromPos, noSel) {             // 位置を数え直す（涂らないので索引だけ）
  var ta = $('md'), q = $('ed-q').value, v = ta.value, was = EF.at, i, from = 0, j;
  EF.idx = []; EF.at = -1;
  if (!q) { edInfo('', false); edHl(); return; }
  /* a/A: プレビューと同じ。区別しないときは両端を小文字化して拾う。
     小文字化しても長さも位置も変わらないので、索引も涂りもそのまま使えます。 */
  var hay = EF.cs ? v : v.toLowerCase(), nd = EF.cs ? q : q.toLowerCase();
  while ((i = hay.indexOf(nd, from)) >= 0) {
    /* 語 ON: 前後が単語の文字なら単語の途中なので数えない（needle なら needleword を除く）。
       charCodeAt は範囲外なら NaN なので、先頭・末尾はそのまま境界になります。
       小文字化済みの hay から拾うので、a/A とも噛み合います。 */
    if (!EF.ww || (!edWordChar(hay.charCodeAt(i - 1)) &&
                   !edWordChar(hay.charCodeAt(i + q.length)))) EF.idx.push(i);
    from = i + q.length;
  }
  if (!EF.idx.length) { edInfo('一致なし', true); edHl(); return; }
  if (!EF.live || noSel) {           // 開始前（バーを開いた直後）と、本文を打っている最中
    /* キャレットは動かさない。件数だけ出し、涂りは現在地なしで全件を淡く見せます。
       開始は Enter・▲▼・スピードメニューのときだけ。前に打った語で
       開いた途端にキャレットが飛ぶのが、いちばん紛らわしかったので。 */
    EF.at = EF.live ? ((was >= 0 && was < EF.idx.length) ? was : 0) : -1;
    edInfo(EF.at >= 0 ? (EF.at + 1) + ' / ' + EF.idx.length + ' 件'
                      : EF.idx.length + ' 件', false);
    edHl();
    return;
  }
  var at = 0;
  if (typeof fromPos === 'number') {               // 置換のあとは、そこ以降の次の一致へ
    for (j = 0; j < EF.idx.length; j++) { if (EF.idx[j] >= fromPos) { at = j; break; } }
  } else if (keep && was > 0) {
    at = Math.min(was, EF.idx.length - 1);
  } else {
    at = edNearCaret(ta.selectionStart, EF.dir);   // 開始：先頭ではなくキャレット位置から
  }
  edGoto(at);
}
function edGoto(i) {
  if (!EF.idx.length) return;
  var ta = $('md'), n = EF.idx.length, q = $('ed-q').value.length;
  i = ((i % n) + n) % n;                           // 周回（末尾の次は先頭へ）
  EF.at = i;
  // ここではフォーカスを動かさない。検索欄に打っている途中でエディタに
  // 飛ばれると続きを入力できない（メモ帳もジャンプでフォーカスを奪わない）。
  ta.setSelectionRange(EF.idx[i], EF.idx[i] + q);
  edReveal();                                      // 見せ位置は自分で決める
  edHl();                                          // 涂りも現在地に合わせる
  caret();
  edInfo((i + 1) + ' / ' + n + ' 件', false);
}
/* textarea は涂れないので一致は「選択」で見せる。その行がバーの裏や画面外に
   出ないよう、ミラー div で行の位置をはかってからスクロールする
   （setSelectionRange 任せだと、ページがフォーカスを持たない時に動かない）。 */
var EDHL_MAX = 300000;                                 /* 本文がこれを超えたら現在地だけ涂る */
var EDHL_N = 1500;                                     /* 一致が多すぎても現在地だけ */
function edMirror(ta, cs) {                            /* textarea と同じ組み方の隠し玉 */
  var m = document.createElement('div');
  /* clientWidth は padding 込み。content-box のまま同じ幅を渡すとミラーだけ
     左右の余白ぶん広くなり、長い行の折返し位置がずれて下へいくほど狂う。
     border-box を明記して内容幅を textarea とぴったり揃える。 */
  m.style.cssText = 'position:absolute;left:-9999px;top:0;visibility:hidden;box-sizing:border-box;' +
    (ta.classList.contains('nowrap') ? 'white-space:pre;'
                                    : 'white-space:pre-wrap;word-wrap:break-word;') +
    'font-family:' + cs.fontFamily + ';font-size:' + cs.fontSize +
    ';font-weight:' + cs.fontWeight + ';line-height:' + cs.lineHeight +
    ';letter-spacing:' + cs.letterSpacing + ';tab-size:' + cs.tabSize +
    ';padding:' + cs.paddingTop + ' ' + cs.paddingRight + ' ' + cs.paddingBottom + ' ' + cs.paddingLeft +
    ';width:' + ta.clientWidth + 'px';
  return m;
}
function edHl() {                                      /* 一致の位置をはかり直す */
  var ta = $('md'), hl = $('edhl'), i;
  EF.rects = [];
  EF.rg = edRepTgt();                                  /* 置換の行が開いていれば琥珀の範囲 */
  if (!edOpen() || !EF.idx.length) { hl.innerHTML = ''; return; }
  var q = $('ed-q').value, text = ta.value, cs = window.getComputedStyle(ta);
  var has = EF.at >= 0;                            /* 開始前は現在地なし。淡い涂りだけ */
  var cur = has ? EF.at : 0;
  var only = text.length > EDHL_MAX || EF.idx.length > EDHL_N;   /* 重いとき现在是やむを得ない */
  /* ミラーは本文をそのまま 1 本のテキストノードにし、そこに Range を張る。
     <span> を差し込むと折返し位置が本文と微妙にずれることがある。 */
  var m = edMirror(ta, cs);
  m.textContent = only ? text.slice(0, EF.idx[cur] + q.length) : text;
  var node = m.firstChild;
  if (!node) { hl.innerHTML = ''; return; }
  document.body.appendChild(m);
  var base = m.getBoundingClientRect(), rng = document.createRange();
  var lh = parseFloat(cs.lineHeight) || 0, padT = parseFloat(cs.paddingTop) || 0;
  var padB = parseFloat(cs.paddingBottom) || 0;
  /* textarea は行の高さを 1/64px に切り詰めて積むが、div（ミラー）は素の小数の
     まま。26px なら line-height 44.2px に対して textarea は 44.1875px なので、
     0.0125px/行の差が 1000 行で 1 行分以上（実測 +15px）に育つ。
     そこで実測したコンテンツ高の比をとって 1 段の実長 pitch に揃える。
     ※ ミラーは本文末尾の改行を 1 段数えないので、そのぶんだけ足して揃える。
        本文を途中で切る重いモードでは実測できないので等倍のままにする。 */
  var tail = text.length && text.charCodeAt(text.length - 1) === 10 ? lh : 0;
  var A = ta.scrollHeight - padT - padB, B = m.scrollHeight - padT - padB + tail;
  /* kk: 同じ関数の at0() が矩形ループで k を使うので、ぶつからない名前にする */
  var kk = (!only && A > 0 && B > 0) ? A / B : 1;
  if (kk < 0.9 || kk > 1.1) { kk = 1; }
  var pitch = lh > 0 ? lh * kk : 0;
  function at0(p, isCur, mi) {
    rng.setStart(node, p);
    rng.setEnd(node, p + q.length);
    var rs = rng.getClientRects(), k, r, up;
    for (k = 0; k < rs.length; k++) {
      r = rs[k];
      /* Range が返すのは文字の高さ（ascent + descent）だけで line-height ではない。
         差分の半分だけ上へ戻し、塗りは行ボックスいっぱいにしておく。
         こうしないと半リーディングぶん矩形が下にずれて見える。 */
      up = Math.max(0, (lh - r.height) / 2);
      /* 余白より上にあるぶんだけを下ろす（base はミラーの枠の上端） */
      var y = padT + (r.top - base.top - padT - up) * kk;
      EF.rects.push([y, r.left - base.left,
                     Math.max(r.height, pitch), r.width, isCur, mi]);
    }
  }
  if (only) at0(EF.idx[cur], has, cur);
  else for (i = 0; i < EF.idx.length; i++) at0(EF.idx[i], has && i === cur, i);
  document.body.removeChild(m);
  edHlMove();
}
function edHlMove() {                                  /* スクロールは矩形を動かすだけ */
  var ta = $('md'), hl = $('edhl'), n = EF.rects.length, kids = hl.children, i, r, d, cls;
  if (kids.length !== n) {                             /* 数が変わるときだけ作り直す */
    hl.innerHTML = '';
    for (i = 0; i < n; i++) hl.appendChild(document.createElement('i'));
  }
  for (i = 0; i < n; i++) {
    r = EF.rects[i]; d = kids[i];
    cls = r[4] ? 'cur' : '';
    /* 置換される一致だけ琥珀（.tgt）。範囲は すべて置換 と同じ edRepRange() です */
    if (EF.rg && r[5] >= EF.rg[0] && r[5] < EF.rg[1]) cls += (cls ? ' ' : '') + 'tgt';
    d.className = cls;
    d.style.cssText = 'top:' + (r[0] - ta.scrollTop) + 'px;left:' + (r[1] - ta.scrollLeft) +
                      'px;height:' + r[2] + 'px;width:' + r[3] + 'px';
  }
}
function edReveal() {
  var ta = $('md'), cs = window.getComputedStyle(ta);
  var m = edMirror(ta, cs), sp = document.createElement('span');
  m.appendChild(document.createTextNode(ta.value.slice(0, ta.selectionStart)));
  m.appendChild(sp);
  document.body.appendChild(m);
  var top = sp.offsetTop - ta.scrollTop;                   /* textarea の上端からの位置 */
  document.body.removeChild(m);
  var pad = $('edfind').offsetHeight + 16, view = ta.clientHeight;
  if (top < pad) ta.scrollTop = Math.max(0, ta.scrollTop + top - pad);
  else if (top > view - 30) ta.scrollTop = ta.scrollTop + top - view + 60;
}
var EDPAD0 = null;                                 /* #md の本来の padding-top（基準） */
function edPad() {                                 /* バーを開いている分だけ上に余白をあける */
  var ta = $('md'), saved;
  if (EDPAD0 === null) {                           /* 上書き前の値を 1 回だけ覚えておく */
    saved = ta.style.paddingTop;
    ta.style.paddingTop = '';
    EDPAD0 = parseFloat(getComputedStyle(ta).paddingTop) || 16;
    ta.style.paddingTop = saved;
  }
  ta.style.scrollPaddingTop = ta.style.paddingTop =
    edOpen() ? (EDPAD0 + $('edfind').offsetHeight + 8) + 'px' : '';
  edHl();                                          /* 余白ぶん本文が動くので涂りも数え直す */
}
function edSetDir(d, save) {                       // 向きを記憶。ボタンにうすく囲いを付ける
  EF.dir = d < 0 ? -1 : 1;
  $('ed-next').classList.toggle('dir', EF.dir > 0);
  $('ed-prev').classList.toggle('dir', EF.dir < 0);
  if (save) queueSave('ed_find_dir', EF.dir);      /* 起動時の復元で保存はしない */
}
function edStep(d) {
  if (!EF.live) {                                  // ここから検索開始（Enter か ▲▼）
    EF.live = true;
    /* 開始位置はキャレット。前回の一致が選択として残っていれば、そこから続きを
       数えます（▼ で同じ一致を拾うと、押しても動かないように見えるので）。
       索引がまだなら edRun の中で同じきまりで飛びます。 */
    if (!EF.idx.length) { edRun(false); return; }
    edGoto(edNearCaret(d >= 0 ? $('md').selectionEnd : $('md').selectionStart, d));
    return;
  }
  if (!EF.idx.length) { edRun(false); return; }
  edGoto(EF.at + d);
}
/* バーを閉じたまま次／前へ（スピードメニュー・F3）。このセッションに語が
   無ければバーを開いて打ちもらします。涂りはバーが開いているときだけなので、
   エディタ本来の選択で見せ、件数は下のステータスバーに出します。 */
function edFollow(d) {
  if (!edUsable()) { findAgain(d < 0); return; }
  if (!$('ed-q').value) { edShow(); return; }
  var ta = $('md');
  EF.live = false; edRun(false);                   // 索引を作り直す（閉じているので涂らない）
  if (!EF.idx.length) { msg('一致なし: ' + $('ed-q').value); return; }
  EF.live = true;
  /* 選択が前回の一致なら、その続きから（▼ で同じ場所に留まらないように） */
  edGoto(edNearCaret(d >= 0 ? ta.selectionEnd : ta.selectionStart, d));
  $('md').focus();                                 /* 選択をはっきり見せて、そのまま打てるように */
  msg((EF.at + 1) + ' / ' + EF.idx.length + ' 件: ' + $('ed-q').value);
}
function edRep(on) {                               // 置換の行を出す / 隠す（▾ の向きも変える）
  $('edfind').classList.toggle('rep', on);
  $('ed-exp').textContent = on ? '▴' : '▾';
  $('ed-exp').title = on ? '置換の行を隠す' : '置換の行を出す（Ctrl+H）';
  edPad();                                         /* 行が増えたぶんバーが伸びるので余白も */
  edRepRefresh();                                  /* 行を出した／隠したで琥珀も出す／消す */
}
function edShow(rep) {
  if (!edUsable()) { showFind(); return; }
  hideFind();                                      // 二つのバーは同時に開かない
  var ta = $('md');
  $('edfind').classList.add('on');
  if (typeof rep === 'boolean') edRep(rep);
  var sel = ta.value.slice(ta.selectionStart, ta.selectionEnd).trim();
  if (sel && sel.length <= 80 && sel.indexOf('\\n') < 0) $('ed-q').value = sel;   // 選んだ語をそのまま
  edPad();
  $('ed-q').focus(); $('ed-q').select();
  /* ここでは検索を始めない。開始するのは Enter か ▲▼ を押したときだけ。
     edRun は索引と件数だけ作って、涂りに現在地は出ません。 */
  EF.live = false;
  edRun(false);
}
function edHide() {
  var was = edOpen();
  $('edfind').classList.remove('on');
  EF.live = false;                                 /* 閉じたら未開始に。語は次を開いたときのため残す */
  edPad();
  edHl();                                          // 涂りも消す
  edInfo('', false);
  var a = document.activeElement;
  if (a === $('ed-q') || a === $('ed-r') || a === $('ed-x')) a.blur();
  /* ✖ / Esc で閉じたら本文（エディタ）にフォーカスを戻します。
     そのまま打ち直せ、↑↓ でもとの位置へ戻れます（閉じたあとフォーカスが
     ボタンや body に残っていると、Ctrl+F がプレビュー側を開いてしまいます）。 */
  if (was && edUsable()) $('md').focus();
}
function edReplace() {                             // 現在の一致を置換して次へ
  var q = $('ed-q').value;
  if (!q) return;
  /* 未開始（現在地なし）なら、キャレット位置から開始してから置き換えます */
  if (EF.at < 0 || !EF.idx.length) {
    edStep(EF.dir);
    if (EF.at < 0 || !EF.idx.length) return;
  }
  var ta = $('md'), r = $('ed-r').value, p = EF.idx[EF.at];
  uProgram(function () { ta.setRangeText(r, p, p + q.length, 'end'); });
  schedule(); caret();
  edRun(false, p + r.length);                      // 置換した語には戻らない
}
function edRepRange() {                            /* すべて置換が対象にする索引の範囲 [lo, hi) */
  var ta = $('md'), n = EF.idx.length, a0 = EF.at, k, pos;
  if (!n) return null;
  if (!$('ed-from').checked) return [0, n];            /* チェックなし＝全か所 */
  /* ✅ 現在位置から: 進行方向（EF.dir）側だけ。▼ なら現在地〜末尾、▲ なら先頭〜現在地で、
     末尾から先頭には回り込みません。未開始（現在地が無い）ときはキャレットを基準にします。
     このときジャンプはしません。 */
  if (a0 < 0) {
    pos = EF.dir >= 0 ? ta.selectionEnd : ta.selectionStart;
    a0 = -1;
    if (EF.dir >= 0) {
      for (k = 0; k < n; k++) { if (EF.idx[k] >= pos) { a0 = k; break; } }
    } else {
      for (k = n - 1; k >= 0; k--) { if (EF.idx[k] < pos) { a0 = k; break; } }
    }
    if (a0 < 0) return null;                           /* 進行方向に一致なし */
  }
  return EF.dir < 0 ? [0, a0 + 1] : [a0, n];
}
function edRepTgt() {                              /* 置換の行が開いているときだけ範囲を返す */
  if (!edOpen() || !$('edfind').classList.contains('rep') || !$('ed-q').value) return null;
  return edRepRange();
}
function edRepRefresh() {                          /* はかり直さず、涂りの色だけ塗り替える */
  EF.rg = edRepTgt();
  edHlMove();
}
function edReplaceAll() {                          // すべて置換は 1 回の undo で戻せる
  var ta = $('md'), q = $('ed-q').value, r = $('ed-r').value;
  if (!q) return;
  if (!EF.idx.length) { edRun(false); if (!EF.idx.length) return; }
  /* 索引（EF.idx）どおりに置き換えます。以前は split(q).join(r) で全文をやって
     いて、それだと a/A を区別しない既定で Needle のような大文字混じりの一致が
     置き換わらず残り、「件数は 4 なのに 3 か所しか変わらない（最後が取り残される）」
     になっていました。語 ON では逆に、数えていない単語の途中まで書き換えます。
     どちらもあり得るのは、見ている索引と実際の置換が別物だったからなので、
     ここは索引を通します（重なった一致は数えないので、from を超えたら飛ばします）。 */
  /* ✅ 現在位置から: チェックが入っていたら、進行方向（EF.dir）側の範囲だけ置き換えます。
     ▼ なら現在地〜末尾、▲ なら先頭〜現在地で、**末尾から先頭には回り込みません**。
     未開始（現在地が無い）ときはキャレットを基準にします。このときジャンプはしません。
     基準より先に（前に）一致が無ければ、何もしません（空の undo を残さないため）。 */
  var v = ta.value, parts = [], from = 0, i, p, n = 0;
  var out = 0, ls = -1;                             /* out = 新しい本文の長さ、ls = 直前の置換の新位置 */
  var lim = $('ed-from').checked, rg = edRepRange();
  /* 範囲は涂り（琥珀）とまったく同じ edRepRange()。だから、塗れているぶんだけが変わります。
     範囲がからっぽのときは何も触りません（空の undo を残さないため）。 */
  if (!rg) {
    if (lim) msg('現在位置より' + (EF.dir < 0 ? '前' : '先') + 'に一致はありません');
    return;
  }
  var lo = rg[0], hi = rg[1];
  for (i = lo; i < hi; i++) {
    p = EF.idx[i];
    if (p < from) continue;
    parts.push(v.slice(from, p), r);
    /* 新しい本文では置換語がどこへ出るか。置き換えるたびに数えて、いちばん最後の場所を覚えます。 */
    ls = out + (p - from);
    out = ls + r.length;
    from = p + q.length;
    n++;
  }
  parts.push(v.slice(from));
  uProgram(function () { ta.value = parts.join(''); });
  schedule();
  /* キャレットは 置き換えた最後の項目のエッジ で停止させます。
       ▼（前方置換）なら置換語のうしろ  … abc|
       ▲（後方置換）なら置換語のまえ  … |abc
     ここを先頭（や末尾）の一致へ巻き戻すと、どこまで置換が完了したのか分からなくなるので。 */
  var cp = n > 0 ? (EF.dir < 0 ? ls : ls + r.length) : -1;
  if (cp >= 0) { ta.setSelectionRange(cp, cp); edReveal(); }
  caret();
  /* ここから先は「停止」です。涂りの現在地（濃い青＋囲い）は付けません。
     置き換えの終わりはキャレットそのものなので、よその一致を現在地にしてしまうと
     どこまで終わったのか分からなくなります。▲▼ はこのキャレットから続きを探します。 */
  EF.live = false;
  edRun(true, undefined, true);                    /* 索引と件数だけ作り直す（現在地へ跳ばさない） */
  msg(n + ' か所を置換しました' +
      (lim ? '（現在位置から' + (EF.dir < 0 ? ' 前へ）' : ' 次へ）') : ''));
}
$('ed-q').addEventListener('input', function () {
  clearTimeout(EF.timer);
  /* 打っただけでは検索を始めません（キャレットを動かしません）。
     件数と淡い涂りだけその場で塗り直し、開始は Enter か ▲▼ のときです。 */
  EF.timer = setTimeout(function () { EF.live = false; edRun(false); }, 120);
});
$('ed-q').addEventListener('keydown', function (e) {
  /* Enter は記憶した向きへ（Shift で逆）。向きを変えるのは ▲▼ ボタンです。 */
  if (e.key === 'Enter') { e.preventDefault(); edStep(e.shiftKey ? -EF.dir : EF.dir); }
  else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); edHide(); }
});
$('ed-r').addEventListener('keydown', function (e) {
  if (e.key === 'Enter') { e.preventDefault(); edReplace(); }
  else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); edHide(); }
});
/* バーのボタンを押しても入力欄のフォーカスを奪わない（メモ帳と同じ）。
   押した瞬間（mousedown）を止めるだけで、クリック自体は届きます。 */
$('edfind').addEventListener('mousedown', function (e) {
  if (e.target !== $('ed-q') && e.target !== $('ed-r')) e.preventDefault();
});
$('ed-exp').onclick = function () {
  edRep(!$('edfind').classList.contains('rep'));
  var a = document.activeElement;
  if (a !== $('ed-q') && a !== $('ed-r')) $('ed-q').focus();
};
/* a/A: 大文字／小文字を区別。押したらその場で絞り込み直し、ON は設定に保存します。
    プレビュー側の a/A とは別に覚える（プレビューで見ている語と、本文で探している語は別）。 */
$('ed-case').onclick = function () {
  EF.cs = !EF.cs;
  this.classList.toggle('on', EF.cs);
  queueSave('ed_find_case', EF.cs);
  edRun(true);
};
/* 語: 単語単位でマッチ。押したらその場で絞り込み直し、ON は設定に保存します。
     索引を作り直すだけなので、涂り・件数・▲▼・置換はそのまま追随します。 */
$('ed-word').onclick = function () {
  EF.ww = !EF.ww;
  this.classList.toggle('on', EF.ww);
  queueSave('ed_find_word', EF.ww);
  edRun(true);
};
$('ed-prev').onclick = function () { edSetDir(-1, 1); edStep(-1); };
$('ed-next').onclick = function () { edSetDir(1, 1); edStep(1); };
$('ed-x').onclick = edHide;
$('ed-do').onclick = function () { edReplace(); };
$('ed-all').onclick = edReplaceAll;
/* ✅ 現在位置から: ON にすると すべて置換 が進行方向側だけになります（周回しない）。
     置き換えの規則を変えるのは edReplaceAll の 1 箇所だけで、涂り・件数は影響しません。
     ON は ed_find_from に保存して次回も引き継ぎます。 */
$('ed-from').onchange = function () {
  $('ed-from-l').classList.toggle('on', this.checked);
  queueSave('ed_find_from', this.checked);
  edRepRefresh();                                  /* 今から置換われる範囲をすぐ見せる */
};
$('md').addEventListener('scroll', edHlMove);       // 涂りは本文に張り付いたまま
/* ✅ 現在位置から ON でまだ検索していないとき、置換対象はキャレットより先（前）なので、
   キャレットを動かしたら色もそちらへ移します。既存の矩形のクラスだけ塗り替えるので軽く、
   測りはやりません。開始後（現在地あり）はキャレットと無関係なので走りません。 */
document.addEventListener('selectionchange', function () {
  if (edOpen() && $('edfind').classList.contains('rep') &&
      $('ed-from').checked && EF.at < 0) edRepRefresh();
});
$('md').addEventListener('input', function () {    // 打ち込みで位置がずれるので数え直す
  if (edOpen()) { clearTimeout(EF.timer); EF.timer = setTimeout(function () { edRun(true, undefined, true); }, 220); }
});

/* ---- プレビュー内検索（Firefox 風のボトムバー） ----
   対象はプレビュー本文だけ。構文強調の <span> を壊さないように、テキストノードを
   <mark class="mdfind"> に割る方式にしています（閉じる／打ち直すときは元に戻す）。
   エディタ側の検索は別の想定（ダイアログ）なので、ここでは触りません。 */
var F = { hits: [], at: -1, cur: null, timer: null, cs: false, all: false };
function findOpen() { return $('find').classList.contains('on'); }
function findInfo(t, none) {
  var n = $('find-n');
  n.textContent = t;
  n.classList.toggle('none', !!none);
  $('find').classList.toggle('miss', !!none);
}
function findClear() {
  var pv = $('preview'), marks = pv.querySelectorAll('mark.mdfind'), i, m, p;
  for (i = 0; i < marks.length; i++) {
    m = marks[i]; p = m.parentNode;
    if (!p) continue;                       // 先の unwrap で親ごと外れている
    while (m.firstChild) p.insertBefore(m.firstChild, m);
    p.removeChild(m);
  }
  pv.normalize();                           // 分断されたテキストノードを戻しておく
  F.hits = []; F.at = -1; F.cur = null;
}
function findRun(keep) {
  var q = $('find-q').value;
  findClear();
  if (!q) { findInfo('', false); return; }
  var cs = !!F.cs;                                /* a/A: 大文字／小文字を区別するか */
  var needle = cs ? q : q.toLowerCase(), pv = $('preview');
  var walker = document.createTreeWalker(pv, NodeFilter.SHOW_TEXT, {
    acceptNode: function (n) {
      if (!n.nodeValue || !n.nodeValue.replace(/\\s/g, '')) return NodeFilter.FILTER_REJECT;
      var tag = n.parentNode ? n.parentNode.nodeName : '';
      if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'MARK') return NodeFilter.FILTER_REJECT;
      return (cs ? n.nodeValue : n.nodeValue.toLowerCase()).indexOf(needle) >= 0
             ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
    }
  });
  var nodes = [], n;
  while ((n = walker.nextNode())) nodes.push(n);       // 走査中に DOM を書き換えない
  nodes.forEach(function (tn) {
    var v = tn.nodeValue, l = cs ? v : v.toLowerCase(), frag = document.createDocumentFragment(), from = 0, i;
    while ((i = l.indexOf(needle, from)) >= 0) {
      if (i > from) frag.appendChild(document.createTextNode(v.slice(from, i)));
      var mk = document.createElement('mark');
      mk.className = 'mdfind';
      mk.textContent = v.substr(i, q.length);
      frag.appendChild(mk);
      F.hits.push(mk);
      from = i + q.length;
    }
    if (from < v.length) frag.appendChild(document.createTextNode(v.slice(from)));
    if (tn.parentNode) tn.parentNode.replaceChild(frag, tn);
  });
  if (!F.hits.length) { findInfo('一致なし', true); return; }
  var at = keep && F.at > 0 ? Math.min(F.at, F.hits.length - 1) : 0;
  findGoto(at, !keep);
}
function findGoto(i, scroll) {
  if (!F.hits.length) return;
  var n = F.hits.length;
  i = ((i % n) + n) % n;                     // 周回（末尾から次へ → 先頭へ）
  if (F.cur) F.cur.classList.remove('cur');
  F.at = i; F.cur = F.hits[i];
  F.cur.classList.add('cur');
  if (scroll !== false) F.cur.scrollIntoView({ behavior: 'smooth', block: 'center' });
  findInfo((i + 1) + ' / ' + n + ' 件', false);
}
function showFind() {
  edHide();                                       /* エディタ側のバーとはどちらか一方だけ */
  var bar = $('find'), q = $('find-q');
  bar.classList.add('on');
  var sel = String(window.getSelection() || '').trim();
  if (sel && sel.length <= 80 && sel.indexOf('\\n') < 0) q.value = sel;   // 選んだ語をそのまま
  q.focus(); q.select();
  findRun(false);
}
function hideFind() {
  var was = findOpen();
  $('find').classList.remove('on');
  findClear();
  findInfo('', false);
  var a = document.activeElement;
  if (a === $('find-q') || a === $('find-x')) a.blur();
  /* 閉じたらプレビュー面にフォーカスを移します（スクロールするのはこの面なので、
     閉じたあとそのまま ↑↓ / PageUp・Down / F3 が効きます）。位置は動かしません。 */
  if (was) $('preview-wrap').focus({ preventScroll: true });
}
function findStep(d) {
  if (!F.hits.length) { findRun(false); return; }
  findGoto(F.at + d, true);
}
function findAgain(back) {                 // F3 / Shift+F3（バーが閉じていたら開く）
  if (!findOpen()) { showFind(); return; }
  findStep(back ? -1 : 1);
}
$('find-q').addEventListener('input', function () {
  clearTimeout(F.timer);
  F.timer = setTimeout(function () { findRun(false); }, 120);
});
$('find-q').addEventListener('keydown', function (e) {
  if (e.key === 'Enter') { e.preventDefault(); findStep(e.shiftKey ? -1 : 1); }
  else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); hideFind(); }
});
$('find-prev').onclick = function () { findStep(-1); };
$('find-next').onclick = function () { findStep(1); };
$('find-x').onclick = hideFind;
$('find-case').onclick = function () {                /* a/A: 区別の ON/OFF（押したらその場で再検索） */
  F.cs = !F.cs;
  this.classList.toggle('on', F.cs);
  queueSave('find_case', F.cs);                       /* 設定に保存 → 次回起動時も同じ状態 */
  findRun(true);
};
$('find-all').onclick = function () {                 /* 全: 涂りだけ変えるので再検索は不要 */
  F.all = !F.all;
  applyAll();
  queueSave('find_all', F.all);                       /* 設定に保存 → 次回起動時も同じ状態 */
};
function applyAll() {                                 /* ボタンは a/A と同じ囲い＋下地、本文は html.showall */
  $('find-all').classList.toggle('on', F.all);
  document.documentElement.classList.toggle('showall', F.all);
}
function applyFind() {                                /* 起動時：保存された a/A・全 の状態を戻す */
  F.cs = !!S.settings.find_case;
  F.all = !!S.settings.find_all;
  $('find-case').classList.toggle('on', F.cs);
  EF.cs = !!S.settings.ed_find_case;                 /* エディタ側の a/A は別々に覚える */
  $('ed-case').classList.toggle('on', EF.cs);
  EF.ww = !!S.settings.ed_find_word;                 /* 語（単語マッチ）もエディタだけ */
  $('ed-word').classList.toggle('on', EF.ww);
  edSetDir(S.settings.ed_find_dir === -1 ? -1 : 1);   /* 向き（▼/▲）も前回のを。既定は次へ */
  $('ed-from').checked = !!S.settings.ed_find_from;   /* ✅ 現在位置から */
  $('ed-from-l').classList.toggle('on', $('ed-from').checked);
  applyAll();
}

/* ---- 右クリックのショートメニュー（テキスト操作） ----
   WebView2 標準のメニューだと「印刷」「辞書」「Back」などが混ざるため、
   エディタ／プレビューでは自前の短いメニューを出す。 */
var ctxOn = null;                       // 対象（'md' = エディタ、'pv' = プレビュー）
function ctxSel() { var el = $('md'); return el.selectionEnd - el.selectionStart; }
/* エディタの undo / redo は自前スタックで管理する。
   ネイティブのヒストリは中を読めない（queryCommandEnabled は常に true）ので、
   「効くのか分からない」状態になってしまう。そこで編集直前の状態をこちらで保存し、
   Ctrl+Z / Ctrl+Shift+Z もこのスタックに束ねて、履歴の深さを常に正確に知っているようにする。 */
var U = { hist: [], redo: [], prev: null, kind: '', t0: 0 };
function uSnap() { var m = $('md'); return { v: m.value, s: m.selectionStart, e: m.selectionEnd }; }
function uReset() { U.hist = []; U.redo = []; U.prev = uSnap(); U.kind = ''; U.t0 = 0; }
/* キャレットを動かしただけ（まだ打っていない）の位置を「編集直前」に書き写す。
   これが無いと、ファイルを開いてから最初に編集したとき、
   「開いた直後の位置（＝終端）」へ戻されて気持ち悪い。→ 入力を始めた直前に戻す。 */
function uSel() {
  var m = $('md');
  if (!U.prev || U.prev.v !== m.value) return;         // 本文が変わっていれば触らない
  if (document.activeElement && document.activeElement !== m) return;
  U.prev.s = m.selectionStart; U.prev.e = m.selectionEnd;
}
document.addEventListener('selectionchange', uSel);
['keyup', 'click', 'mouseup', 'select', 'focus'].forEach(function (ev) {
  $('md').addEventListener(ev, uSel);                  // selectionchange が出ない場合の保険
});
function uMergeable(t) {                    // まとめる対象（連打を 1 回に戻す）
  return t === 'insertText' || t === 'deleteContentBackward' || t === 'deleteContentForward';
}
$('md').addEventListener('input', function (e) {
  var cur = uSnap(), now = Date.now(), t = e.inputType || '';
  if (!U.prev) { U.prev = cur; return; }
  var co = uMergeable(t) && U.kind === t && U.hist.length && (now - U.t0) < 700;
  if (!co) {                                // まとめられない編集 → 新しい段階として積む
    U.hist.push(U.prev);
    var lim = cur.v.length > 60000 ? 60 : 200;   // 大きなファイルでは記憶を押さえる
    while (U.hist.length > lim) U.hist.shift();
    U.redo = [];
    U.kind = t;
  }
  U.t0 = now; U.prev = cur;
});
function uApply(h) {
  var m = $('md');
  m.value = h.v;
  m.setSelectionRange(Math.min(h.s, h.v.length), Math.min(h.e, h.v.length));
  U.prev = uSnap(); U.kind = ''; U.t0 = 0;
  schedule(); caret(); m.focus();
}
function uProgram(fn) {          // JS から value を書き換える編集（input が飛ばないので手動で積む）
  if (!U.prev) { fn(); return; }
  U.hist.push(U.prev);
  while (U.hist.length > (U.prev.v.length > 60000 ? 60 : 200)) U.hist.shift();
  U.redo = []; U.kind = ''; U.t0 = 0;
  fn();
  U.prev = uSnap();
}
function uUndo() {
  if (!U.hist.length) { msg('もとに戻すはありません'); return; }
  U.redo.push(uSnap());
  uApply(U.hist.pop());
}
function uRedo() {
  if (!U.redo.length) { msg('やり直すものではありません'); return; }
  U.hist.push(uSnap());
  uApply(U.redo.pop());
}
function ctxHide() { $('ctx').style.display = 'none'; $('ctxf').style.display = 'none'; }
function ctxPlace(m, e) {                      // 画面外にはみ出さない
  m.style.display = 'block';
  m.style.left = Math.min(e.clientX, window.innerWidth - m.offsetWidth - 6) + 'px';
  m.style.top = Math.min(e.clientY, window.innerHeight - m.offsetHeight - 6) + 'px';
}
function ctxShow(e, on) {
  ctxOn = on;
  var m = $('ctx'), t = ctxSel();
  var sel = on === 'md' ? t : String(window.getSelection()).length;
  var has = sel > 0;
  Array.prototype.forEach.call(m.children, function (d) {
    var act = d.dataset.act;
    /* data-when の付いた項目（プレビュー専用の「検索」など）は、そのペインのときだけ出す */
    if (d.dataset.when) { d.style.display = d.dataset.when === on ? '' : 'none'; if (!act) return; }
    if (!act) return;
    var off = (act === 'cut' || act === 'del' || act === 'copy') && !has
           || act === 'undo' && (on !== 'md' || !U.hist.length)
           || act === 'redo' && (on !== 'md' || !U.redo.length)
           || act === 'paste' && on !== 'md';
    d.classList.toggle('off', off);
  });
  ctxPlace(m, e);
}
/* ---- 開きなおす（開くボタンの右クリック） ---- */
function reloadFile() {
  if (!S.path) return;
  if (S.dirty && !confirm('変更を破棄して開き直しますか？')) return;
  return apiCall('open_path', S.path).then(function (r) {
    if (r && r.error) { msg('開き直せません: ' + r.error); return; }
    show(r);
    msg('開き直しました');
  });
}
document.addEventListener('contextmenu', function (e) {
  if (e.target === $('md')) { e.preventDefault(); ctxShow(e, 'md'); }
  else if ($('preview-wrap').contains(e.target)) { e.preventDefault(); ctxShow(e, 'pv'); }
  else if ($('b-open').contains(e.target) && S.path) {          // 開くボタン（ファイルが開いているときだけ）
    e.preventDefault();
    ctxPlace($('ctxf'), e);
  }
  else { ctxHide(); }                        // ツールバー等では何もしない（標準動作）
});
document.addEventListener('mousedown', ctxHide);
window.addEventListener('blur', ctxHide);
window.addEventListener('resize', ctxHide);
window.addEventListener('resize', edHl);   /* 幅が変わると組みも変わる */
document.addEventListener('keydown', function (e) { if (e.key === 'Escape') ctxHide(); });
$('ctx').addEventListener('mousedown', function (e) {
  var d = e.target.closest ? e.target.closest('div[data-act]') : null;
  if (!d || d.classList.contains('off')) return;
  e.preventDefault();                        // メニューが消えてエディタの選択が消えるのを防ぐ
  var act = d.dataset.act, md = $('md');
  ctxHide();
  if (ctxOn === 'pv') {
    if (act === 'find') { showFind(); return; }
    if (act === 'findnext') { findAgain(e.shiftKey); return; }
    if (act === 'copy') { ctxCopyText(String(window.getSelection())); }
    else if (act === 'all') { var r = document.createRange(); r.selectNodeContents($('preview'));
                              var s = getSelection(); s.removeAllRanges(); s.addRange(r); }
    return;
  }
  if (act === 'findmd') { edShow(); return; }        // エディタ側の検索・置換（上のバー）
  if (act === 'repl') { edShow(true); return; }
  /* 次を検索：バーを閉じていても、このセッションの語でキャレットを追う */
  if (act === 'findnext') { edFollow(e.shiftKey ? -EF.dir : EF.dir); return; }
  md.focus();
  if (act === 'undo') { uUndo(); }
  else if (act === 'redo') { uRedo(); }
  else if (act === 'cut' || act === 'copy') {
    if (!document.execCommand(act) && act === 'copy') { ctxCopyText(md.value.slice(md.selectionStart, md.selectionEnd)); }
    if (act === 'cut') schedule();
  }
  else if (act === 'del') { if (ctxSel()) { document.execCommand('delete'); schedule(); } }
  else if (act === 'all') { md.select(); }
  else if (act === 'paste') {
    if (!navigator.clipboard || !navigator.clipboard.readText) { msg('貼り付けは Ctrl+V を使ってください'); return; }
    navigator.clipboard.readText().then(function (t) {
      if (t) { document.execCommand('insertText', false, t); schedule(); }
    }, function () { msg('貼り付けは Ctrl+V を使ってください'); });
  }
});
$('ctxf').addEventListener('mousedown', function (e) {
  var d = e.target.closest ? e.target.closest('div[data-fact]') : null;
  if (!d) return;
  e.preventDefault();
  ctxHide();
  if (d.dataset.fact === 'reload') reloadFile();
});
function ctxCopyText(t) {
  if (!t) return;
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(t).then(function () { msg('コピーしました'); },
                                          function () { msg('コピーできませんでした'); });
    return;
  }
  var ta = document.createElement('textarea');
  ta.value = t; document.body.appendChild(ta); ta.select();
  document.execCommand('copy'); document.body.removeChild(ta);
  msg('コピーしました');
}
/* 印刷: WebView2 のプリンタ設定ダイアログ（プレビュー付き）が出る。
   「印刷」で継続、「キャンセル」で何も出力されない。用紙はプレビューのみ。 */
function printDoc() {
  try { window.print(); msg('印刷ダイアログを表示しました'); }
  catch (e) { msg('印刷できません: ' + e); }
}
function save() { apiCall('save', $('md').value).then(function (r) { if (r && !r.error) { S.dirty = false; if (r.path) S.path = r.path; titleFile(); msg('保存しました'); } else if (r && r.error) msg(r.error); }); }
function saveAs() { apiCall('save_as', $('md').value).then(function (r) { if (r && !r.error) { S.dirty = false; if (r.path) S.path = r.path; titleFile(); msg('保存しました'); } else if (r && r.error) msg(r.error); }); }

$('b-new').onclick = function () { if (!S.dirty || confirm('変更を破棄して新規にしますか？')) { apiCall('new_file').then(function(){ S.path=null; $('md').value=''; uReset(); S.dirty=false; titleFile(); render(); }); } };
$('b-open').onclick = function () { var go = function(){ apiCall('open_dialog').then(show); }; if (S.dirty && !confirm('変更を破棄して開きますか？')) return; go(); };
$('b-save').onclick = save;
$('b-saveas').onclick = saveAs;
$('b-print').onclick = printDoc;
$('b-html').onclick = function () {
  /* 書き出しの初期色は「表示モード」の設定そのもの。
     auto なら受け取り手の OS / ブラウザ設定に追随するのが親切なので既定は auto。 */
  var m = S.settings.theme || 'auto';
  apiCall('export_html', $('md').value, m).then(function (r) {
    var lbl = { auto: '自動（OS に追随）', light: 'ライト', dark: 'ダーク' }[r && r.mode] || r && r.mode;
    if (r && r.path) msg('出力: ' + r.path + '（初期色: ' + lbl + '）');
    else if (r && r.error) msg(r.error);
  });
};
$('b-theme').onclick = function () {
  var order = ['auto','light','dark'], i = order.indexOf(S.settings.theme);
  S.settings.theme = order[(i + 1) % 3];
  apiCall('set_setting', 'theme', S.settings.theme);
  applyTheme(); msg('表示モード: ' + ({auto:'OS に追随',light:'ライト',dark:'ダーク'})[S.settings.theme]);
};
$('b-sync').onclick = function () { S.settings.sync_scroll = !S.settings.sync_scroll; apiCall('set_setting','sync_scroll',S.settings.sync_scroll); this.style.borderColor = S.settings.sync_scroll ? 'var(--blue)' : ''; };
$('b-wrap').onclick = function () { S.settings.wrap = !S.settings.wrap; apiCall('set_setting','wrap',S.settings.wrap); $('md').classList.toggle('nowrap', !S.settings.wrap); this.style.borderColor = S.settings.wrap ? 'var(--blue)' : ''; edHl(); };
$('b-wide').onclick = function () { S.settings.wide = !S.settings.wide; apiCall('set_setting','wide',S.settings.wide); $('preview-wrap').classList.toggle('wide', S.settings.wide); this.style.borderColor = S.settings.wide ? 'var(--blue)' : ''; };
$('b-swap').onclick = function () { S.settings.reverse = !S.settings.reverse; apiCall('set_setting','reverse',S.settings.reverse); applyRev(); msg(S.settings.reverse ? 'エディタを右に移動しました' : 'エディタを左に戻しました'); };
$('b-view').onclick = toggleView;
/* 構文強調表示の ON/OFF。プレビュー（いまの画面）と HTML 出力（書き出し）の両方に効く。 */
function applyHl() {
  var on = S.settings.highlight !== false;
  if (window.mdhl) { on ? window.mdhl.on() : window.mdhl.off(); }
  /* 強調の ON/OFF はコードブロックの中を組み直して <mark> を消すので、検索中なら塗り直す */
  if (findOpen()) setTimeout(function () { findRun(true); }, 0);
  $('b-hl').style.borderColor = on ? 'var(--blue)' : '';
  $('b-hl').textContent = on ? '🎨 強調✓' : '🎨 強調';
}
$('b-hl').onclick = function () {
  S.settings.highlight = S.settings.highlight === false;
  apiCall('set_setting', 'highlight', S.settings.highlight);
  applyHl();
  msg(S.settings.highlight ? '構文強調表示 ON' : '構文強調表示 OFF（HTML 出力が軽くなります）');
};
$('b-minus').onclick = function (e) { e.shiftKey ? setEFont(S.settings.editor_font - 1) : setSize(S.settings.font - 1); };
$('b-plus').onclick  = function (e) { e.shiftKey ? setEFont(S.settings.editor_font + 1) : setSize(S.settings.font + 1); };
function setSize(px) { px = Math.max(10, Math.min(30, px)); S.settings.font = px; $('preview-wrap').style.fontSize = px + 'px'; queueSave('font', px); msg('表示サイズ: ' + px + 'px'); }
function setEFont(px) { px = Math.max(10, Math.min(30, px)); S.settings.editor_font = px; $('md').style.fontSize = px + 'px'; queueSave('editor_font', px); msg('エディタサイズ: ' + px + 'px'); edHl(); }

/* ---- Ctrl + ホイール = カーソル下ペインの文字サイズをリアルタイムに ----
   WebView2 自身のページズーム（Ctrl+ホイールでも効く）より先に処理したいので capture: true。
   preventDefault しないとアプリのズームと二重に変化する。 */
var saveTimers = {};
function queueSave(key, val) {           /* 見かけは即反映、settings.json への書き込みはまとめる */
  if (saveTimers[key]) clearTimeout(saveTimers[key]);
  saveTimers[key] = setTimeout(function () { saveTimers[key] = null; apiCall('set_setting', key, val); }, 250);
}
function overEditor(ev) {
  var el = document.elementFromPoint(ev.clientX, ev.clientY);
  if (!el) return null;
  if (el.closest && el.closest('#md')) return 'editor';
  if (el.closest && el.closest('#preview-wrap')) return 'preview';
  return null;                            /* ヘッダ・フッタ上は無視（スクロールを奪わない） */
}
document.addEventListener('wheel', function (ev) {
  if (!ev.ctrlKey) return;
  var pane = overEditor(ev);
  if (!pane) return;
  ev.preventDefault();
  var step = ev.deltaY < 0 ? 1 : -1;      /* ホイール奥へ＝大きく */
  if (step > 0) { pane === 'editor' ? setEFont(S.settings.editor_font + 1) : setSize(S.settings.font + 1); }
  else          { pane === 'editor' ? setEFont(S.settings.editor_font - 1) : setSize(S.settings.font - 1); }
}, { capture: true, passive: false });

/* ---- スクロール同期 ---- */
var syncing = 0;
function link(a, b, ratioA, ratioB) {
  a.addEventListener('scroll', function () {
    if (!S.settings.sync_scroll || syncing > 0) return;
    syncing++;
    var r = ratioA(a);
    var max = (b.scrollHeight - b.clientHeight);
    b.scrollTop = max > 0 ? r * max : 0;
    setTimeout(function () { syncing--; }, 40);
  });
}
link($('md'), $('preview-wrap'),
     function (e) { return e.scrollHeight > e.clientHeight ? e.scrollTop / (e.scrollHeight - e.clientHeight) : 0; });
link($('preview-wrap'), $('md'),
     function (e) { return e.scrollHeight > e.clientHeight ? e.scrollTop / (e.scrollHeight - e.clientHeight) : 0; });

/* ---- 仕切りドラッグ ---- */
(function () {
  var sp = $('splitter'), dragging = false;
  sp.addEventListener('mousedown', function () { dragging = true; sp.classList.add('on'); document.body.style.cursor = 'col-resize'; });
  document.addEventListener('mousemove', function (e) {
    if (!dragging) return;
    var raw = e.clientX / window.innerWidth * 100;
    var pct = S.settings.reverse ? 100 - raw : raw;   // 入替時はエディタが右側
    pct = Math.max(15, Math.min(85, pct));
    $('editor').style.flexBasis = pct + '%';
    S.settings.split = Math.round(pct);
  });
  document.addEventListener('mouseup', function () {
    if (!dragging) return;
    dragging = false; sp.classList.remove('on'); document.body.style.cursor = '';
    apiCall('set_setting', 'split', S.settings.split);
    edHl();                                        /* 幅が変わったので涂りも数え直す */
  });
})();

/* ---- ドラッグ＆ドロップ ---- */
/* WebView2 では JS からフルパスが取れない（pywebview の DOM API を使うと
   WebView2 が ContextMenu エラーを無限出力するため使えない）。
   なのでドロップした内容は FileReader で読み、パスは復元できない旨を明示する。
   相対パスの画像・リンクが必要なら、開くボタン（Ctrl+O）を使ってください。 */
window.addEventListener('dragover', function (e) { e.preventDefault(); $('drop').style.display = 'grid'; });
window.addEventListener('dragleave', function () { $('drop').style.display = 'none'; });
window.addEventListener('drop', function (e) {
  e.preventDefault(); $('drop').style.display = 'none';
  var f = e.dataTransfer.files && e.dataTransfer.files[0];
  if (!f) return;
  if (S.dirty && !confirm('変更を破棄して開きますか？')) return;
  var p = f.pywebviewFullPath || f.path || null;
  if (p) { apiCall('open_path', p).then(show); return; }
  var rd = new FileReader();
  rd.onload = function () { $('md').value = rd.result; S.path = null; S.dirty = true; titleFile(); schedule(); render();
    msg('内容だけ読み込みました（' + f.name + '）。相対パスの画像・リンクが必要なら Ctrl+O で開いてください'); };
  rd.onerror = function () { msg('ファイルを読み込めません'); };
  rd.readAsText(f);
});
</script>
<script>
@@HLJS@@
</script>
</body>
</html>
"""


def build_html(start_split=50, editor_font=14):
    hl_css, hl_js = highlight_assets()          # 内蔵デフォルト、または exe 隣 highlight.* で上書き
    return (HTML.replace("@@CSS@@", CSS)
                .replace("@@SPLIT@@", "%d%%" % start_split)
                .replace("@@EFONT@@", str(editor_font))
                .replace("@@HLCSS@@", hl_css)
                .replace("@@HLJS@@", hl_js))


def main():
    api = Api()
    argv = [a for a in sys.argv[1:] if not a.startswith("-")]
    start = argv[0] if argv else None
    if start:
        r = api.open_path(start)
        if r.get("error"):
            print("開けません: %s" % r["error"])

    window = webview.create_window(
        title="%s %s" % (APP_NAME, APP_VERSION), html=build_html(api.settings["split"], api.settings["editor_font"]),
        js_api=api, width=1280, height=820, min_size=(640, 400), text_select=True)
    api._window = window
    window.events.loaded += api._title
    window.events.closing += api.confirm_close        # ハンドラが False を返すと閉じる操作が中止される
    webview.start(gui="edgechromium", debug=bool(os.environ.get("MDV_DEBUG")))


if __name__ == "__main__":
    main()
