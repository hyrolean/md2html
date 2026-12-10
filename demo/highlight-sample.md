# 構文強調表示のサンプル（bat / sh / json / ini / python / powershell / c / cpp）

`language-bat` / `language-sh` / `language-json` / `language-ini` / `language-python` /
`language-powershell` / `language-c` / `language-cpp`
の class だけを吐くようになっていたので、
軽量なハイライトを後から差し込めるか試すための実演です。
同じ内容を HTML 側 (`highlight-demo.html`) で色付き表示しています。
（`c` / `cpp` は exe 内蔵ではなく、同梱の `md2html-viewer\highlight.js` 側の追加です）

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

## PowerShell

```powershell
# md2html をまとめて流す（$ 変数・動詞-名詞・パラメータの確認用）
param(
    [string]$Src = "./docs",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$files = Get-ChildItem -Path $Src -Filter *.md -File | Sort-Object Name

foreach ($f in $files) {
    $out = [IO.Path]::ChangeExtension($f.FullName, ".html")
    Write-Host "convert $($f.Name) -> $out" -ForegroundColor Green
    if (-not $DryRun) {
        md2html $f.FullName -o $out
    }
}

<#
  ブロックコメントも色を付ける
  $null 比較と -eq / -like の演算子
#>
if ($files.Count -eq 0) {
    Write-Warning "no markdown found in $Src"
    exit 1
}

Write-Output ("done: {0} files" -f $files.Count)
```

## C

```c
/* マージソート風の見本（プリプロセッサ・文字列・数値・キーワードの確認用） */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_NAME 32
#define PI 3.14159f

typedef struct {
    char name[MAX_NAME];
    int  score;
} Player;

static int cmp_player(const void *a, const void *b)
{
    const Player *pa = (const Player *)a;
    const Player *pb = (const Player *)b;
    return pb->score - pa->score;   /* 点数の降順 */
}

int main(int argc, char **argv)
{
    Player list[3] = { {"taro", 120}, {"hanako", 300}, {"jiro", 0x2c} };
    FILE *fp = fopen("out.txt", "w");
    if (fp == NULL) {
        fprintf(stderr, "cannot open\n");
        return 1;
    }
    qsort(list, 3, sizeof(Player), cmp_player);
    for (int i = 0; i < 3; ++i) {
        fprintf(fp, "%s\t%d\n", list[i].name, list[i].score);
    }
    fclose(fp);
    printf("done: %s (argc=%d)\n", argv[0], argc);
    return 0;
}
```

## C++

```cpp
// std:: とテンプレート、class / auto / nullptr の確認用
#include <iostream>
#include <string>
#include <vector>
#include <algorithm>

namespace demo {

template <typename T>
class Counter {
public:
    explicit Counter(const std::string &label) : label_(label) {}

    void add(T value) { data_.push_back(value); }
    std::size_t size() const noexcept { return data_.size(); }

    T total() const {
        T sum{};
        for (const auto &v : data_) sum += v;
        return sum;
    }

private:
    std::string label_;
    std::vector<T> data_;
};

}  // namespace demo

int main()
{
    demo::Counter<int> c("scores");
    for (int i = 1; i <= 5; ++i) c.add(i * 10);

    std::vector<std::string> names = {"taro", "hanako", "jiro"};
    std::sort(names.begin(), names.end());

    if (names.empty() == false) {
        std::cout << "total=" << c.total()
                  << " first=" << names.front() << std::endl;
    }
    int *p = nullptr;
    delete p;
    return 0;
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

