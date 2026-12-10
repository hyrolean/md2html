# 構文強調表示のサンプル（bat / sh）

`language-bat` / `language-sh` の class だけを吐くようになっていたので、
軽量なハイライトを後から差し込めるか試すための実演です。
同じ内容を HTML 側 (`highlight-demo.html`) で色付き表示しています。

## バッチファイル

```bat
@echo off
rem ASCII only on purpose: cmd.exe parses .cmd with the system code page.
setlocal
set "DST=N:\GitHub\md2html"

if /i "%~1"=="-n" (
  echo dry run only
  goto :eof
)

for %%F in (*.md) do (
  call :convert "%%F"
)

echo copied %ERRORLEVEL% files -> %DST%
endlocal
exit /b 0

:convert
  echo   %~1
  exit /b 0
```

## シェルスクリプト

```sh
#!/usr/bin/env bash
# markdown をまとめて HTML に変換する
set -euo pipefail

SRC="${1:-./docs}"
OUT="$SRC/html"
count=0

convert() {
  local f="$1"
  md2html "$f" > "${f%.md}.html"
}

for f in "$SRC"/*.md; do
  [[ -f "$f" ]] || continue
  convert "$f"
  count=$((count + 1))
done

if [ "$count" -eq 0 ]; then
  echo "no markdown found in $SRC" >&2
  exit 1
fi

echo "done: $count files -> $OUT"
```

## JSON

```json
{
  "theme": "auto",
  "font": 16,
  "sync_scroll": true,
  "path": null,
  "size": 1.25e3
}
```

## INI

```ini
; md2html-viewer の設定例
[general]
theme = dark
font  = 16

[paths]
last = "D:\\notes\\hogehoge.md"
```

## Python

```python
#!/usr/bin/env python3
# Markdown を HTML に変換する（デコレータと f-string の確認用）
import os
import sys

DEFAULT_FONT = 16


def timed(func):
    """デコレータ: 実行時間を表示するだけ"""
    def wrapper(*args, **kw):
        print(f"call {func.__name__}({len(args)} args)")
        return func(*args, **kw)
    return wrapper


@timed
def collect(root, ext=".md"):
    out = []
    for name in sorted(os.listdir(root)):
        if name.endswith(ext) and not name.startswith("_"):
            out.append(os.path.join(root, name))
    return out


if __name__ == "__main__":
    files = collect(sys.argv[1] if len(sys.argv) > 1 else ".")
    print(None, True, 1.25e3, len(files))
```

