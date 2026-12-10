#Requires -Version 5.1
<#
  md2html-viewer セットアップ / 解除  (HKCU のみ・管理者不要)

  関連付け      .md            → md2html.viewer
  起動コマンド  "md2html-viewer.exe" "%1"
  アイコン      exe 本体に埋め込み済み（markdown.ico は使いません）

  使い方
    setup.cmd                    関連付けを行う
    setup.cmd uninstall          関連付けを解除する
    setup.cmd uninstall clean    解除に加え %APPDATA%\md2html-viewer も削除する
    setup.cmd -DryRun            レジストリに何も書かずに行内容だけ表示
#>
[CmdletBinding()]
param(
    [switch]$Uninstall,
    [switch]$Clean,
    [switch]$DryRun,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$here   = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe    = Join-Path $here 'md2html-viewer.exe'
$progid = 'md2html.viewer'

$mdKey    = 'HKCU:\Software\Classes\.md'
$clsKey   = "HKCU:\Software\Classes\$progid"
$cmdKey   = "$clsKey\shell\open\command"

function Write-Line($t) { Write-Host "   $t" }

function Ensure-Key($path) {
    if ($DryRun) { Write-Line "reg key   $path"; return }
    if (-not (Test-Path $path)) { New-Item -Path $path -Force | Out-Null }
}

function Set-Default($path, $value) {
    if ($DryRun) { Write-Line "reg add   $path = $value"; return }
    Ensure-Key $path
    Set-ItemProperty -Path $path -Name '(Default)' -Value $value
}

function Get-Default($path) {
    if (-not (Test-Path $path)) { return $null }
    $v = (Get-ItemProperty -Path $path -Name '(Default)' -EA SilentlyContinue).'(Default)'
    if ([string]::IsNullOrWhiteSpace($v)) { return $null }
    return $v
}

function Test-WebView2 {
    $paths = @(
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017215-FE20-4188-BAE3-EA02E9E6F15F}',
        'HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017215-FE20-4188-BAE3-EA02E9E6F15F}',
        'HKCU:\Software\Microsoft\EdgeUpdate\Clients\{F3017215-FE20-4188-BAE3-EA02E9E6F15F}'
    )
    foreach ($p in $paths) {
        if (Test-Path $p) {
            $pv = (Get-ItemProperty -Path $p -EA SilentlyContinue).pv
            if ($pv -and $pv -ne '0.0.0.0') { return $pv }
        }
    }
    # レジストリに pv を持たない環境もあるので、フォルダも見る（この PC がそうだった）
    foreach ($d in @("${env:ProgramFiles(x86)}\Microsoft\EdgeWebView\Application",
                     "$env:ProgramFiles\Microsoft\EdgeWebView\Application")) {
        if ($d -and (Test-Path $d)) {
            $v = Get-ChildItem -Path $d -Directory -EA SilentlyContinue |
                 Where-Object { $_.Name -match '^\d+\.\d+\.\d+\.\d+$' } |
                 Sort-Object Name -Descending | Select-Object -First 1
            if ($v) { return $v.Name }
        }
    }
    return $null
}
function Update-IconCache {
    if ($DryRun) { Write-Line 'ie4uinit.exe -show'; return }
    try { Start-Process -FilePath "$env:SystemRoot\System32\ie4uinit.exe" -ArgumentList '-show' -WindowStyle Hidden -EA SilentlyContinue } catch { }
}

# %APPDATA%\md2html-viewer （settings.json など）。ここ以外を消さないための関数。
function Remove-AppData {
    if (-not $env:APPDATA) { Write-Line 'APPDATA が未取得なのでスキップしました'; return }
    $dir = Join-Path $env:APPDATA 'md2html-viewer'
    # 何かの拍子に APPDATA がずれても、この名前以外を消さないよう最終チェック
    if ((Split-Path -Leaf $dir) -ne 'md2html-viewer') {
        Write-Line "想定外のパスなので削除しません: $dir"
        return
    }
    if (-not (Test-Path $dir)) { Write-Line "設定フォルダは見当たりません（すでに消えています）"; return }
    Write-Line "削除対象 : $dir"
    Get-ChildItem -Path $dir -Force -EA SilentlyContinue | ForEach-Object { Write-Line "  - $($_.Name)" }
    if ($DryRun) { Write-Line '*** ドライランなので削除していません ***'; return }
    if (-not $Force) {
        $ans = Read-Host '  設定フォルダを削除しますか？（取り戻せません）[y/N]'
        if ($ans -notmatch '^[yY]') { Write-Line '設定フォルダは残しました。'; return }
    }
    Remove-Item -Path $dir -Recurse -Force
    if (Test-Path $dir) { Write-Line "削除できませんでした: $dir" -foregroundcolor Yellow }
    else { Write-Line '設定フォルダを削除しました' }
}

Write-Host ''
Write-Host '  md2html-viewer セットアップ'
Write-Host '  ------------------------------------------------------------'
Write-Line "置く場所 : $here"

if ($DryRun) { Write-Line '*** ドライラン（レジストリには何も書きません）***'; Write-Host '' }

# ---------------- 解除 ----------------
if ($Uninstall) {
    if (-not $Force -and -not $DryRun) {
        $ans = Read-Host '  関連付けを解除しますか？ [y/N]'
        if ($ans -notmatch '^[yY]') { Write-Host '  中止しました。'; exit 0 }
    }
    $cur = Get-Default $mdKey
    if ($cur -eq $progid) {
        if ($DryRun) { Write-Line "reg delete $mdKey /ve" }
        else { Remove-ItemProperty -Path $mdKey -Name '(Default)' -Force -EA SilentlyContinue; Write-Line '.md の既定値を削除しました' }
    } elseif ($cur) {
        Write-Line ".md は他のアプリ（$cur）に関連付いているので触りませんでした"
    }
    if (Test-Path $clsKey) {
        if ($DryRun) { Write-Line "reg delete $clsKey" }
        else { Remove-Item -Path $clsKey -Recurse -Force; Write-Line "$progid を削除しました" }
    } else {
        Write-Line "$progid は見当たりません（すでに解除済み）"
    }
    Update-IconCache
    Write-Host ''
    Write-Line '完了。.md を別のアプリで開き直すと既定が再設定されます。'
    if ($Clean) {
        Write-Host ''
        Write-Line '設定フォルダも削除します（clean）:'
        Remove-AppData
    } else {
        Write-Line 'アプリ本体や %APPDATA%\md2html-viewer は残っています。'
        Write-Line '設定まで消すなら:  setup.cmd uninstall clean'
    }
    Write-Host ''
    exit 0
}

# 解除なしの clean だけでも動かす（setup.cmd clean）
if ($Clean) {
    Write-Line '設定フォルダを削除します（clean）:'
    Remove-AppData
    Write-Host ''
    exit 0
}

# ---------------- 導入 ----------------
if (-not (Test-Path $exe)) {
    Write-Host ''
    Write-Host "  [エラー] md2html-viewer.exe が見つかりません: $exe" -ForegroundColor Red
    Write-Host '           このスクリプトと同じフォルダに置いてください。'
    exit 1
}
$cur = Get-Default $mdKey
Write-Line ".md の現在 : $(if ($cur) { $cur } else { '(未設定 / Windows の既定)' })"
Write-Host ''

if (-not $Force -and -not $DryRun) {
    $ans = Read-Host '  この内容で .md を関連付けますか？ [y/N]'
    if ($ans -notmatch '^[yY]') { Write-Host '  中止しました。何も変更していません。'; exit 0 }
}

Set-Default $mdKey   $progid
Set-Default $clsKey  'Markdown ビューア'
Set-Default $cmdKey  "`"$exe`" `"%1`""

# 以前の版が書いた DefaultIcon（markdown.ico 指定）が残っているとそちらが優先される
$staleIcon = "$clsKey\DefaultIcon"
if (Test-Path $staleIcon) {
    if ($DryRun) { Write-Line "reg delete $staleIcon" }
    else {
        Remove-Item -Path $staleIcon -Recurse -Force
        Write-Line '古い DefaultIcon を削除しました（exe 埋め込みのアイコンを使うため）'
    }
}

Update-IconCache

$wv = Test-WebView2
Write-Host ''
if ($wv) {
    Write-Line "WebView2 Runtime : 導入済み ($wv)"
} else {
    Write-Line 'WebView2 Runtime : 見つかりません（これがないとアプリが起動しません）'
    $edge = Join-Path $here 'MicrosoftEdgeWebview2Setup.exe'
    if (Test-Path $edge) {
        if ($DryRun) {
            Write-Line "start $edge"
        } else {
            Write-Line '同じフォルダの MicrosoftEdgeWebview2Setup.exe を起動します...'
            Start-Process -FilePath $edge
        }
    } else {
        Write-Line 'https://developer.microsoft.com/microsoft-edge/webview2/ から導入してください'
    }
}

Write-Host '  ------------------------------------------------------------'
Write-Line "ダブルクリック開き : $exe"
Write-Line "アイコン           : exe 本体に埋め込み済み（関連付けでは未使用）"
Write-Host ''
Write-Line '解除 : setup.cmd uninstall'
Write-Line '設定 : %APPDATA%\md2html-viewer\settings.json'
Write-Host ''
