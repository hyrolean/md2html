# 構文強調表示のサンプル（37 言語）

フェンスに書ける言語名: `bat` / `sh` / `bash` / `json` / `ini` / `python` / `powershell` /
`typescript` / `javascript` / `java` / `csharp` / `pascal` / `go` / `ruby` / `perl` /
`php` / `cobol` / `vb` / `plsql` / `c` / `cpp` / `xml`（`html`）/ `rust` / `kotlin` / `haskell` / `r` / `zig` / `lisp` / `fortran` / `sql` / `makefile` / `scala` / `swift` / `yaml` / `diff` / `lua`

変換器はコードブロックに言語名を付けるだけで、色は後から差し込んだ軽量ハイライトが決めています。
同じ内容を HTML 側 (`highlight-demo.html`) で色付き表示しています。
（exe 内蔵は `bat` / `sh` / `bash` / `json` / `ini` / `powershell` の 6 つだけ。それ以外は同梱の
`md2html-viewer\highlight.js` 側に入っていて、そのファイルを書き換えれば再ビルド不要で増やせます）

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

## Bash

```bash
#!/usr/bin/env bash
# ビルド -> 配置の一連（コマンド置換・[[ ]]・declare・trap の確認用）
set -euo pipefail
IFS=$'\n\t'

readonly BUILD_DIR="$PWD/build"
readonly VERSION="$(git describe --tags)"
declare -A TARGETS=([cli]=md2html.py [viewer]=mdviewer.py)
trap 'echo "failed at line $LINENO" >&2' ERR

build() {
  local name="$1" src="${TARGETS[$name]}"
  printf '%-8s <- %s\n' "$name" "$src"
  python -m py_compile "$src"
}

for name in "${!TARGETS[@]}"; do
  if [[ -f "${TARGETS[$name]}" ]]; then
    build "$name"
  else
    echo "missing: ${TARGETS[$name]}" >&2
    exit 1
  fi
done

source ./env.sh
echo "ok: $(ls -1 "$BUILD_DIR" | wc -l) files"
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

## TypeScript

```typescript
// 型注釈・interface / type / enum・ジェネリクス・async/await の確認用
import { readFile, writeFile } from "fs/promises";

type Mode = "dark" | "light" | "auto";

interface Config {
  theme: Mode;
  font: number;
  paths: string[];
  syncScroll?: boolean;
}

const DEFAULTS: Readonly<Config> = {
  theme: "auto",
  font: 16,
  paths: ["docs", "notes"],
};

enum ExitCode {
  Ok = 0,
  NotFound = 4,
}

class Converter {
  private readonly cache = new Map<string, string>();

  constructor(private base: string) {}

  async run(files: string[]): Promise<number> {
    for (const f of files) {
      const text = await readFile(`${this.base}/${f}`, "utf8");
      this.cache.set(f, text.replace(/\.md$/, ".html"));
      console.log(`convert ${f} (${text.length} chars)`);
    }
    return ExitCode.Ok;
  }
}

function pick<K extends keyof Config>(cfg: Config, key: K): Config[K] {
  return cfg[key];
}

async function main(): Promise<void> {
  const cfg: Config = { ...DEFAULTS, theme: pick(DEFAULTS, "theme") };
  const code = await new Converter("/srv").run(cfg.paths);
  if (code !== ExitCode.Ok) throw new Error(`exit ${code} / 0x10 / 1_000`);
  await writeFile("out.json", JSON.stringify({ size: 1.25e3, n: 42n }));
}

main();
```

## JavaScript

```javascript
// 組み込み・テンプレートリテラル・BigInt / 16 進の確認用
import fs from "node:fs";

const DEFAULTS = { theme: "auto", font: 16, paths: ["docs", "notes"] };

class Reader {
  constructor(base) {
    this.base = base;
    this.cache = new Map();
  }

  async readAll(files) {
    for (const f of files) {
      const text = fs.readFileSync(`${this.base}/${f}`, "utf8");
      this.cache.set(f, text);
      console.log(`read ${f} (${text.length} chars)`);
    }
    return this.cache.size;
  }
}

function pick(obj, key) {
  return obj[key];
}

(async () => {
  const n = await new Reader("/srv").readAll(DEFAULTS.paths);
  const limit = 0xff_10, ratio = 1.5e3, big = 9007199254740991n;
  if (n === 0) throw new Error("empty");
  console.log(JSON.stringify({ n, limit, ratio, theme: pick(DEFAULTS, "theme") }));
})();
```

## Java

```java
// 型名・アノテーション・列挙・数値表記の確認用
package com.example.demo;

import java.util.*;
import java.io.IOException;

public final class Runner implements Runnable {
    private static final String NAME = "demo";
    private final List<String> items = new ArrayList<>();

    public Runner(String... init) {
        Collections.addAll(items, init);
    }

    @Override
    public void run() {
        for (String s : items) {
            if (s == null || s.isEmpty()) {
                continue;
            }
            System.out.println(String.format("%s=%d", NAME, s.length()));
        }
    }

    public static void main(String[] args) throws IOException {
        Map<String, Integer> scores = new HashMap<>();
        scores.put("taro", 120);
        scores.put("hanako", 300);

        long mask = 0xFF_FF_l;
        double ratio = 1_000.5e-2;
        int count = scores.values().stream().mapToInt(Integer::intValue).sum();

        new Runner(args).run();
        System.out.printf("count=%d mask=%x ratio=%.2f%n", count, mask, ratio);
    }
}
```

## C#

```csharp
// 型・補間文字列・async / await・数値表記の確認用
using System.Text;

namespace Demo
{
    public sealed class Runner : IRunnable
    {
        private const string Name = "demo";
        private readonly List<int> _items = new List<int>();

        public Runner(params int[] init) => _items.AddRange(init);

        public async Task<int> RunAsync(string[] args)
        {
            foreach (var a in args)
            {
                Console.WriteLine($"len={a.Length} of {a}");
            }
            await Task.Delay(50);
            return _items.Sum();
        }
    }
}

long mask = 0xFF_FF;
decimal ratio = 1_000.5m;
```

## Pascal

```pascal
{ ブロックコメント }
(* もう一つ *)
unit Demo;

interface

uses SysUtils, Classes;

type
  TPlayer = class(TObject)
  private
    FName: string;
    FScore: Integer;
  public
    constructor Create(const AName: string; AScore: Integer);
    function Summary: string; override;
  end;

implementation

constructor TPlayer.Create(const AName: string; AScore: Integer);
begin
  FName := AName;   // 代入は :=
  FScore := AScore;
end;

function TPlayer.Summary: string;
begin
  Result := Format('%s: %d', [FName, FScore]);
end;

procedure ShowAll(const L: TList);
var
  i: Integer;
begin
  for i := 0 to L.Count - 1 do
    if i mod 2 = 0 then
      WriteLn(TPlayer(L[i]).Summary);
end;

end.
```

## Go

```go
// パッケージ・構造体・ゴルーチン・型名の確認用
package main

import (
	"fmt"
	"strings"
	"sync"
)

type Config struct {
	Theme string
	Font  int
	Paths []string
}

func Run(cfg *Config) (int, error) {
	var mu sync.Mutex
	count := 0
	for i, p := range cfg.Paths {
		if strings.TrimSpace(p) == "" {
			continue
		}
		go func(i int, path string) {
			mu.Lock()
			defer mu.Unlock()
			count++
			fmt.Printf("%d: %s\n", i, path)
		}(i, p)
	}
	if count == 0 {
		return 0, fmt.Errorf("no paths")
	}
	return count, nil
}

const mask = 0xFF_FF
```

## Ruby

```ruby
# シンボル・補間文字列・例外処理の確認用
require "json"

module Demo
  class Runner
    attr_reader :name

    def initialize(name, items = [])
      @name  = name
      @items = items
    end

    def run(limit: 10)
      @items.each_with_index do |item, i|
        next if item.nil? || item.empty?

        puts "#{@name}: #{item} (#{i})"
        break if i >= limit
      end
    rescue StandardError => e
      warn "failed: #{e}"
      raise
    end
  end
end

runner = Demo::Runner.new("demo", %w[a b c])
puts({ ok: true, name: runner.name }.to_json)
```

## Perl

```perl
#!/usr/bin/env perl
# $ / @ / % 変数とファイル処理の確認用
use strict;
use warnings;

sub collect {
    my ($dir, $ext) = @_;
    my @files;

    opendir(my $dh, $dir) or die "cannot open $dir: $!";
    foreach my $name (sort readdir($dh)) {
        next if $name =~ /^[.]/;
        push @files, "$dir/$name" if $name =~ /\Q$ext\E$/;
    }
    closedir($dh);

    return @files;
}

my %opts  = (font => 16, theme => "auto");
my @list  = collect("./docs", ".md");
my $count = scalar(@list);

printf("done: %d files (font=%d)\n", $count, $opts{font});
```

## PHP

```php
<?php
// 名前空間・型注釈・$ 変数・定数の確認用
namespace App\Service;

use RuntimeException;

interface Converter
{
    public function run(array $files, bool $dry = false): int;
}

final class Runner implements Converter
{
    private const LIMIT = 0x10;

    public function __construct(
        private readonly string $base,
    ) {}

    public function run(array $files, bool $dry = false): int
    {
        $out = [];
        foreach ($files as $i => $f) {
            if ($f === null || $f === '') {
                continue;
            }
            $out[] = sprintf('%s/%s (%d)', $this->base, $f, $i);
            if (isset($out[$i]) && !$dry && $i < self::LIMIT) {
                echo $out[$i], PHP_EOL;
            }
        }
        return count($out);
    }
}

try {
    $n = (new Runner('/srv'))->run(['a.md', 'b.md']);
} catch (RuntimeException $e) {
    fwrite(STDERR, 'failed: ' . $e->getMessage() . "\n");
    exit(1);
}
```

## COBOL

```cobol
       IDENTIFICATION DIVISION.
       PROGRAM-ID. MD2HTML.
      *> 自由形のコメント（行頭の * だけではコメントにしません）
       ENVIRONMENT DIVISION.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-COUNT          PIC S9(9) COMP-5 VALUE 0.
       01  WS-NAME           PIC X(32) VALUE SPACES.
       01  WS-FILES.
           05  WS-FILE       PIC X(64) OCCURS 10 TIMES.

       PROCEDURE DIVISION.
       MAIN-SECTION.
           MOVE 0 TO WS-COUNT.
           PERFORM VARYING WS-I FROM 1 BY 1 UNTIL WS-I > 10
               IF WS-FILE(WS-I) NOT = SPACES
                   ADD 1 TO WS-COUNT
               END-IF
           END-PERFORM.

           IF WS-COUNT > 0
               DISPLAY "count=" WS-COUNT
           ELSE
               DISPLAY "empty"
           END-IF.

           MOVE FUNCTION LENGTH(FUNCTION TRIM(WS-NAME))
             TO WS-COUNT.
           GOBACK.
```

## Visual Basic（VBA / VBScript）

```vb
Option Explicit

' モジュール変数と定数
Private Const MAX_ITEMS As Long = 1000
Private col As Collection

' Excel マクロ風。' の後ろは全部コメント、REM でも同じ
Public Function CollectFiles(ByVal folderPath As String, _
                             Optional ext As String = ".md") As Collection
    Dim fso As Object, f As Object
    Dim result As New Collection

    Set fso = CreateObject("Scripting.FileSystemObject")

    For Each f In fso.GetFolder(folderPath).Files
        If Right(f.Name, Len(ext)) = ext Then
            result.Add f.Path
        ElseIf f.Name = "skip.txt" Then
            Debug.Print "skip: " & f.Path
        End If
    Next f

    On Error GoTo Failed
    MsgBox "取得 " & result.Count & " 件 (" & Format(Now, "yyyy/mm/dd hh:nn") & ")", _
           vbInformation, "md2html"

    Set CollectFiles = result
    Exit Function
Failed:
    Err.Raise vbObjectError + 5, , Err.Description
End Function
```

## SQL

```sql
-- 今月の成約を件数と金額で並べる（DB 非依存の素の SQL）
# MySQL 風の行コメントも塗る
/* ブロックコメント
   は複数行またぐ */
SET @report_month = '2026-12';

WITH monthly AS (
    SELECT o.id,
           c."Customer Name"              AS customer,
           date_trunc('month', o.made_at) AS month,
           sum(o.amount)                  AS total,
           COUNT(*)                       AS hits
    FROM   orders AS o
    JOIN   customers AS c ON c.id = o.customer_id
    WHERE  o.made_at >= '2026-12-01'
      AND  o.status <> 'cancelled'
      AND  c.region IN ('kanto', 'kansai')
      AND  o.customer_id = $1
    GROUP  BY 1, 2, 3
    HAVING sum(o.amount) > 10000
)
SELECT customer, month, total,
       ROW_NUMBER() OVER (PARTITION BY month ORDER BY total DESC) AS rnk
FROM   monthly
WHERE  total IS NOT NULL
  AND  hits >= :min_hits
ORDER  BY month ASC, total DESC
LIMIT  20 OFFSET 0;

CREATE TABLE IF NOT EXISTS audit_log (
    id       BIGSERIAL PRIMARY KEY,
    note     VARCHAR(120)  NULL,
    body     JSONB         DEFAULT '{}'::jsonb,
    created  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE OR REPLACE FUNCTION one() RETURNS int LANGUAGE sql AS $fn$ SELECT 1; $fn$;
```

## PL/SQL

```plsql
-- Oracle パッケージ本体。-- から行末まで、/* */ は範囲コメント
CREATE OR REPLACE PACKAGE BODY demo AS

  g_limit  CONSTANT PLS_INTEGER := 100;
  TYPE t_names IS TABLE OF VARCHAR2(64) INDEX BY PLS_INTEGER;

  FUNCTION run(p_dir IN  VARCHAR2,
               p_out OUT VARCHAR2) RETURN NUMBER IS
    v_count NUMBER := 0;
    CURSOR c_files IS
      SELECT path FROM docs WHERE dir = p_dir ORDER BY path;
  BEGIN
    FOR rec IN c_files LOOP
      IF rec.path IS NULL THEN
        CONTINUE;
      ELSIF LENGTH(rec.path) > g_limit THEN
        RAISE_APPLICATION_ERROR(-20001, 'it''s too long: ' || rec.path);
      ELSE
        v_count := v_count + 1;
        DBMS_OUTPUT.PUT_LINE('convert ' || rec.path || ' (' || v_count || ')');
      END IF;
    END LOOP;

    UPDATE docs SET done = 1 WHERE dir = p_dir;
    SELECT COUNT(*) INTO v_count FROM docs WHERE dir = p_dir;
    COMMIT;

    p_out := 'ok: ' || v_count;
    RETURN v_count;
  EXCEPTION
    WHEN NO_DATA_FOUND THEN
      ROLLBACK;
      RETURN -1;
    WHEN OTHERS THEN
      ROLLBACK;
      RAISE;
  END run;

END demo;
```

## XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!-- md2html-viewer の設定例。コメントも塗ります -->
<!DOCTYPE config SYSTEM "config.dtd">
<config version="2" lang="ja">
  <theme mode="auto" follow-os="true" />
  <folders>
    <folder path="D:\notes" recursive="1" />
    <folder path="N:\GitHub\md2html" recursive="0" />
  </folders>
  <note>角括弧は &lt; と &gt;、アンパサンドは &amp; のように実体で書きます</note>
  <raw><![CDATA[ if (a < b && b < c) { emit(a); } ]]></raw>
</config>
```

## HTML

```html
<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <title>md2html-viewer</title>
</head>
<body>
  <!-- ナビゲーション -->
  <nav class="bar" data-hl="on">
    <a href="index.html" class="active">ホーム</a>
    <a href='setup.html'>導入</a>
  </nav>
  <p>実体は &lt; &gt; &copy; のように拾います。</p>
  <img src="logo.svg" alt="logo">
</body>
</html>
```

## Rust

```rust
use std::collections::HashMap;

/// ドキュメント台帳
#[derive(Debug, Clone)]
pub struct Registry<'a> {
    items: HashMap<&'a str, Entry>,
    limit: usize,
}

impl<'a> Registry<'a> {
    pub fn new(limit: usize) -> Self {
        Self { items: HashMap::new(), limit }
    }

    // 1 件登録（埋まっていたら false を返す）
    pub fn add(&mut self, key: &'a str, path: String) -> Result<bool, String> {
        if self.items.len() >= self.limit {
            return Err(format!("limit reached: {}", self.limit));
        }
        Ok(self.items.insert(key, Entry { path }).is_none())
    }
}

fn main() {
    let mut reg = Registry::new(3);
    let readme = "README.md";
    let raw = r"パターン \d+ はそのまま";
    let mark = 'あ';
    println!("[{:#06x} / {}] {}", 0xff_u32, 1_000usize, readme);
    for (i, x) in [1u32, 2, 3].iter().enumerate() {
        println!("{i}: {x}");
    }
}
```

## Kotlin

```kotlin
package demo

import java.io.File
import kotlin.math.max

/** 与えられた順にタスクを流す。失敗は Result に閉じ込める */
@Suppress("unused")
data class Task(val name: String, val weight: Int = 1) {
    val tag get() = "task:" + name.lowercase()
    override fun toString(): String = tag
}

sealed interface State {
    object Idle : State
    data class Running(val at: Long) : State
}

fun runAll(tasks: List<Task>, limit: Int = 10): Result<Int> = runCatching {
    var done = 0
    for ((i, t) in tasks.withIndex()) {
        if (i >= limit) break
        when {
            t.weight <= 0 -> continue
            else -> println("${t.tag} -> ${t.weight * 2}")
        }
        done++
    }
    done
}

fun main() {
    val raw = """
        C:\tmp\md2html   // raw 文字列なのでバックスラッシュそのまま
    """.trimIndent()
    val chars = 'あ'
    val mask = 0xFF_FF
    val big = 1_000_000L
    val ratio = 1.5f
    val kind = Task::class
    listOf(Task("build"), Task("docs")).map(Task::name).forEach(::println)
    require(raw.isNotEmpty()) { "raw is empty" }
}
```

## Haskell

```haskell
{-# LANGUAGE OverloadedStrings #-}
module Demo.Runner where

-- 与えられた順に流して、成功件数を返す
import Data.Text (Text, pack)
import System.IO (hPutStrLn, stderr)

data Status = Ok Int | Failed String deriving (Show, Eq)

class Run a where
  runAll :: a -> [String] -> IO Status

instance Run [String] where
  runAll cmds items = do
    let picked = take 3 (filter (not . null) items)
    mapM_ (\c -> putStrLn (c ++ " -> ok")) picked
    pure (Ok (length picked))

main :: IO ()
main = do
  status <- runAll ["build", "test"] ["a", "", "b"]
  case status of
    Ok n     -> putStrLn ("done " ++ show n)
    Failed e -> hPutStrLn stderr e
```

## R

```r
#!/usr/bin/env Rscript
library(ggplot2)

# フォルダ内の md を数えるだけの関数
count_md <- function(dir, min.size = 0L, verbose = TRUE) {
  files <- list.files(dir, pattern = "[.]md$")
  if (!length(files)) {
    message("no markdown in ", dir)
    return(NA_integer_)
  }
  for (i in seq_along(files)) {
    if (i %% 2 == 0) next
    cat(sprintf("%-24s %8d B\n", files[i], file.info(file.path(dir, files[i]))$size))
  }
  invisible(sum(file.info(file.path(dir, files))$size))
}

df <- data.frame(name = c("README", "setup"), size = c(120, 3.5e3))
print(summary(df))
p <- ggplot(df, aes(x = name, y = size)) + geom_point(color = "tomato")
```

## Zig

```zig
const std = @import("std");

pub const Config = struct {
    theme: []const u8 = "auto",
    font: u16 = 16,
    sync_scroll: bool = true,
};

// 1 行ずつ数えるだけ
pub fn count(src: []const u8) usize {
    var total: usize = 0;
    for (std.mem.splitScalar(u8, src, 0x0A)) |line| {
        if (line.len == 0) continue;
        total += 1;
    }
    return total;
}

pub fn main() !void {
    var arena = std.heap.ArenaAllocator.init(std.heap.page_allocator);
    defer arena.deinit();
    const mask: u32 = 0xFF_FF;
    const bits: u8 = 0b1010_0101;
    std.debug.print("ok {d} {b}\n", .{ mask, bits });
}
```

## Lisp

```lisp
;;; Markdown を数えるだけのサンプル（Common Lisp）
#| ブロックコメントも塗る |#
(defparameter *md-dir* "./docs" "対象フォルダ")

(defun count-md (dir &optional (min-size 0) (verbose t))
  "DIR 内の .md を数えて、verbose なら 1 行ずつ出す"
  (let* ((files (remove-if-not #'(lambda (f) (md-file-p f))
                               (directory dir)))
         (total (length files)))
    (dolist (f files)
      (when verbose
        (format t "~a~6d~%" f (1+ total))))
    (values total #x2A #o17 #b1010 3/4 1.5e3 nil)))

(defmacro with-dir ((d) &body body)
  `(let ((*md-dir* ,d)) ,@body))
```

## FORTRAN

```fortran
! Markdown を数えるだけのサンプル（Fortran 95）
module md_stats
  implicit none
  private

  integer, parameter :: max_files = 1_000
contains

  function count_md(dir, min_size) result(n)
    character(len=*), intent(in)  :: dir
    integer, intent(in)           :: min_size
    integer                       :: n, i
    logical                       :: verbose = .true.
    real(8), allocatable          :: buf(:)

    n = 0
    allocate(buf(max_files), stat=i)
    do i = 1, min(max_files, 10)
      if (mod(i, 2) == 0) cycle
      n = n + i
    end do

    if (verbose) write(*, '(A,I0)') 'files = ', n
    print *, 1.0d0, 2.5e-3, 3_dp
    deallocate(buf)
  end function count_md
end module md_stats
```

## Makefile

```makefile
# 実行行は Tab 始まり。コメントは # で拾います
CC      := gcc
CFLAGS  := -Wall -Wextra -O2
PREFIX  ?= /usr/local
SRCS    := $(wildcard *.c)
OBJS    := $(SRCS:.c=.o)
PROG    = md2html$(EXE)

.PHONY: all clean install

all: $(PROG)

$(PROG): $(OBJS)
	$(CC) $(CFLAGS) -o $@ $^   # リンク

.c.o:
	$(CC) $(CFLAGS) -c $< -o $@

install: all
	mkdir -p $(DESTDIR)$(PREFIX)/bin
	cp $(PROG) $(DESTDIR)$(PREFIX)/bin/$(PROG)

clean:
	rm -f $(OBJS) $(PROG)

ifeq ($(OS),Windows_NT)
EXE = .exe
else
EXE =
endif
```

## YAML

```yaml
# GitHub Actions の例（キー・アンカー・タグ・複数行の確認用）
version: '3.9'
language: ja

services:
  web:
    image: nginx:1.27
    ports:
      - "8080:80"
    environment: &base_env
      TZ: Asia/Tokyo
      DEBUG: "false"
    command: >
      nginx -g 'daemon off;'
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost/"]
      timeout: 10s
  worker:
    <<: *base_env
    replicas: !!int 4
    debug: null
---
name: last document
```

## diff

```diff
diff --git a/md2html.py b/md2html.py
index 3f1c2ab..9d4e7f0 100644
--- a/md2html.py
+++ b/md2html.py
@@ -416,6 +416,9 @@ def used_langs(md):
 def hl_prune(js, langs):
-    wanted = set(langs)
+    wanted = set(langs)
+    # 別名（py -> python）も参照先といっしょに残す
+    wanted |= {ALIAS[x] for x in langs if x in ALIAS}
     grow = True
```

## Lua

```lua
--[[ 設定を読み込んで
     1 行ずつ塗る確認用 ]]
local M = {}
local VERSION = 0x1_2F          -- 16 進
local SCALE = 1.5e-3

function M.load(path)
  local fh, err = io.open(path, "r")
  if not fh then error("open failed: " .. err) end

  local t = {}
  for i, line in ipairs(fh:lines()) do
    local k, v = line:match("^(%w+)%s*=%s*(.+)$")
    if k and v ~= "" then
      t[k] = tonumber(v) or v
    end
  end
  fh:close()
  return setmetatable(t, { __index = M.defaults })
end

M.run = function(self, ...)
  print(string.format("%s: %d", self.name, select("#", ...)))
  return self.enabled and pairs(M.items) or nil
end

return M
```

## Swift

```swift
import Foundation
import UIKit

@available(iOS 16.0, *)
final class RecipeStore: ObservableObject {
    @Published private(set) var recipes: [Recipe] = []
    @objc lazy var cache = URL(fileURLWithPath: "/tmp/recipe")

    private let limit = 1_000_000
    private let mask: UInt = 0xFF_FF
    private let ratio = 3.14e-2

    init(seed: [Recipe] = []) {
        self.recipes = seed
    }

    // 名前で絞り込み（補間とガードの確認用）
    func search(_ word: String) async throws -> [Recipe] {
        guard !word.isEmpty else {
            throw RecipeError.emptyQuery
        }
        let hits = recipes
            .filter { $0.name.localizedCaseInsensitiveContains(word) }
            .compactMap { $0.validated() }
            .sorted { $0.time < $1.time }

        print("found \(hits.count) of \(recipes.count)")
        return Array(hits.prefix(limit))
    }

    deinit {
        NotificationCenter.default.removeObserver(self)
    }
}

extension Array where Element: Recipe {
    var totalMinutes: Int { reduce(0) { $0 + $1.minutes } }
}
```

## Scala

```scala
// 行コメントと /* ブロックコメント */
/** Scaladoc：オブジェクトの説明 */
package demo

import scala.concurrent.Future
import scala.concurrent.ExecutionContext.Implicits.global

sealed trait Shape
case class Circle(r: Double) extends Shape
case class Rect(w: Double, h: Double) extends Shape

object Stats {
  private val names: List[String] = List("alpha", "beta", "gamma")

  @scala.annotation.tailrec
  def loop(xs: List[Int], acc: Int = 0): Int = xs match {
    case Nil      => acc
    case x :: rest if x > 0 => loop(rest, acc + x)
    case _ :: rest          => loop(rest, acc)
  }

  def report(prefix: String, n: Int = 3): Future[String] = {
    val raw = "tab\t区切り\\パス"
    val tri = """
      |raw 文字列（補間も効く）: ${names.size} 件
      |""".stripMargin
    val fmt = f"$prefix%-8s = $n%03d"
    val ws  = s"16 進 0xFF_FF と 1_000_000L、1.5f、2.0d"
    Future { (names.take(n).map(_.toUpperCase) :+ fmt).mkString(",") }
  }

  def areas(shapes: Seq[Shape]): Map[String, Double] =
    shapes.map {
      case Circle(r)       -> "circle" -> math.Pi * r * r
      case Rect(w, h)      -> "rect"   -> w * h
    }.groupBy(_._1).map { case (k, vs) => k -> vs.map(_._2).sum }

  // Scala 3：extension / given / enum
  extension (s: String) def shout: String = s.toUpperCase + "!"

  enum Color:
    case Red, Green, Blue

  given ordering: Ordering[Int] = Ordering.Int.reverse
}
```
