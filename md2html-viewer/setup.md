# md2html-viewer 導入手順（別 PC 編）

Markdown を書くと右側に即座に HTML プレビューが出る、2 ペインの簡易エディタです。
このフォルダの **`md2html-viewer.exe` 1 本**で動きます。Python は不要です。

---

## 1. 必要要件

| 項目 | 内容 |
|---|---|
| OS | Windows 10 / 11（64bit） |
| WebView2 Runtime | **必須**。Edge を使う PC ならたいてい入っています |
| Python | 不要 |

WebView2 が入っているかの確認（PowerShell）:

```powershell
Get-ChildItem "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017215-FE20-4188-BAE3-EA02E9E6F15F}" -EA SilentlyContinue
```

何も出なければ未インストールです。次の公式インストーラを一度入れてください。

- Microsoft Edge WebView2 Runtime: [https://developer.microsoft.com/microsoft-edge/webview2/](https://developer.microsoft.com/microsoft-edge/webview2/)

---

## 2. 導入（コピーするだけ）

インストールプログラムはありません。好きな場所に置くだけで使えます。

```powershell
# 例: C:\Tools\md2html-viewer に置く
New-Item -ItemType Directory C:\Tools\md2html-viewer -Force | Out-Null
Copy-Item .\md2html-viewer.exe C:\Tools\md2html-viewer\
```

起動:

```powershell
C:\Tools\md2html-viewer\md2html-viewer.exe            # 空文書で起動
C:\Tools\md2html-viewer\md2html-viewer.exe D:\notes\hogehoge.md
```

デスクトップにショートカットを作るなら、エクスプローラーで exe を
右クリック → **その他** → **ショートカットの作成**、または:

```powershell
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut("$env:USERPROFILE\Desktop\md2html-viewer.lnk")
$sc.TargetPath = "C:\Tools\md2html-viewer\md2html-viewer.exe"
$sc.Save()
```

> **置き場所のヒント**: exe を自分のドキュメントフォルダなど「常に置く場所」に
> 置くと、まだ保存していない文書で相対パスの画像を開いたときの基準がそこになります。
> （一度保存した `.md` で開く場合は、その `.md` のあるフォルダが基準になります）

---

## 3. `.md` を関連付ける（任意）

### 方法 A: GUI で（簡単・戻しやすい）

1. `.md` ファイルを右クリック → **アプリを開く** → **他のアプリを選ぶ**
2. **この PC 上でアプリを探す** → `md2html-viewer.exe` を指定
3. 「常にこのアプリを使う」にチェック

### 方法 B: セットアッププログラムを使う（推奨）

同じフォルダの **`setup.cmd` をダブルクリック**するだけです。

```
setup.cmd                     ← .md を md2html-viewer.exe に関連付ける
setup.cmd uninstall           ← 解除（設定フォルダは残します）
setup.cmd uninstall clean     ← 解除 ＋ %APPDATA%\md2html-viewer も削除
setup.cmd clean               ← 設定フォルダだけを削除
```

`clean` を付けると設定フォルダ（`settings.json` など）を**削除前に中身を表示して**確認を求めます。
**取り戻せません。** 文書ファイルはここには無いので、消えるのは設定だけです。

- `HKCU` のみに書き込みます。**管理者権限は不要**
- 書き込む内容（実際に確認したドライラン出力）:

```
HKCU\Software\Classes\.md                                = md2html.viewer
HKCU\Software\Classes\md2html.viewer                     = Markdown ビューア
HKCU\Software\Classes\md2html.viewer\shell\open\command  = "<フォルダ>\md2html-viewer.exe" "%1"
```

アイコンは `md2html-viewer.exe` 本体に埋め込まれているものを使います。
（以前の版が `DefaultIcon` に `markdown.ico` を書いていた場合は、次に setup を
実行したときに自動で削除します）

- レジストリに書く前に内容を表示して確認を求めます。事前に中身だけ見たいときは
  `setup.cmd -DryRun`
- WebView2 Runtime が無い PC では、**同じフォルダに `MicrosoftEdgeWebview2Setup.exe` が存在していれば、自動でそのインストーラを起動して WebView2 のインストール画面を呼び出します**。後は画面の指示に従ってください。存在しない場合はダウンロード URL を表示します

### 方法 C: .reg を直接使う

別マシンにスクリプトを置きたくない場合。`<PATH>` を実際のパスに書き換えて
ダブルクリックします（バックスラッシュは 2 本必要）。

```
Windows Registry Editor Version 5.00

[HKEY_CURRENT_USER\Software\Classes\.md]
@="md2html.viewer"

[HKEY_CURRENT_USER\Software\Classes\md2html.viewer\shell\open\command]
@="\"<PATH>\\md2html-viewer.exe\" \"%1\""
```

解除は「設定 → アプリ → 既定のアプリ」から、または
`HKEY_CURRENT_USER\Software\Classes\.md` の既定値を削除します。

---

## 4. 設定ファイルの場所

設定（テーマ・左右幅・文字サイズなど）はここに保存されます。

```
%APPDATA%\md2html-viewer\settings.json
```

- 設定を初期化したいときは、この `settings.json` を消す（または `setup.cmd clean`）
- **文書そのものはここに保存されません。** 保存は Ctrl+S した先だけ

---

## 5. 使い方メモ（最低限）

| 操作 | 方法 |
|---|---|
| 開く / 保存 / 別名保存 | `Ctrl+O` / `Ctrl+S` / `Ctrl+Shift+S` |
| HTML として書き出す | ツールバーの **HTML 出力** |
| ライト / ダーク | 🌙 ボタン（`auto → light → dark` の順） |
| 左右のペイン入替 | **⇄ 入替** ボタン |
| 文字サイズ | `A−` / `A＋`、**Shift を押しながら**だとエディタ側。**`Ctrl` + ホイール**だとカーソル下のペインが即変更 |
| 閉じるとき | 未保存なら「はい(Y) 保存して閉じる / いいえ(N) 破棄 / キャンセル」 |

画像は同じフォルダの相対パスで書けばプレビューに出ます。
リンククリックは画面を書き換えず、ブラウザや関連付けアプリで開きます。

---

## 6. アンインストール

プログラムファイルは無いです。次だけで消えます。

1. `md2html-viewer.exe` を削除
2. 設定が残っていれば `%APPDATA%\md2html-viewer` フォルダを削除
3. 関連付けたなら「設定 → アプリ → 既定のアプリ」で `.md` を他のアプリに戻す

---

## 7. うまくいかないとき

| 症状 | 対処 |
|---|---|
| ダブルクリックで起動しない | WebView2 Runtime が無い可能性。1 章を確認 |
| SmartScreen が「アプリを実行できません」と出す | **詳細情報 → 実行**。この exe は署名していないため毎回出ます。社内で配るなら署名を推奨 |
| ウイルス対策ソフトに隔離される | PyInstaller の単一ファイル exe は誤検知されることがあります。除外設定、またはビルド側で `--onedir` にする |
| ウィンドウは開くが右側が真っ白 | 入力中の Markdown が壊れていないか確認。コンソール（後述のデバッグ起動）にエラーが出ます |
| 画像だけ出ない | `.md` からの相対パスを再確認。`Ctrl+O` で開いた場合のみ相対解決の基準がそのファイルのフォルダになります |

### デバッグ起動（エラーを見たいとき）

```powershell
$env:MDV_DEBUG = "1"
.\md2html-viewer.exe
```

開発者ツールが開き、JavaScript のエラーが見られます。

---

## 8. exe を再ビルドしたいとき（開発環境のみ）

Python 3.12 と `pywebview`、`pyinstaller` が入った PC で、
`mdviewer.py` と `md2html.py` が同じフォルダにある状態から:

```powershell
pip install pywebview pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name md2html-viewer mdviewer.py
```

`dist\md2html-viewer.exe` が出来上がります。ビルド作業用の
`build\` フォルダと `md2html-viewer.spec` ができますが、配布には要りません。

---

## 補足: exe 単体で動く理由

`mdviewer.py` は `from md2html import CSS, convert` を静的 import しているため、
PyInstaller がビルド時に `md2html.py` を捕捉して exe 内に取り込みます。
実行時に外側の `md2html.py` を探しには行きません。
