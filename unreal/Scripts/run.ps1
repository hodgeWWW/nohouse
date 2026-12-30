<#
Builds No House in Unreal, takes its picture, and writes down how it went.

  -Play      only start the game
  -Pack      make the zip that friends download and GitHub offers as an update
  -Engine    folder of the engine, if it cannot be found
  -Yes       install missing compiler parts without asking
#>
param([switch]$Play, [switch]$Pack, [switch]$Yes, [string]$Engine = '')

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$Root = Split-Path -Parent $PSScriptRoot
$Project = Join-Path $Root 'NoHouse.uproject'
$Reports = Join-Path $Root 'Reports'
# Playing must not push the last report aside.
$Out = Join-Path $Reports $(if ($Play) { 'play' } elseif ($Pack) { 'pack' } else { 'latest' })
$Summary = New-Object System.Collections.ArrayList
$Utf8 = New-Object System.Text.UTF8Encoding($false)

function Say($text, $color = 'Gray') {
    Write-Host $text -ForegroundColor $color
    [void]$Summary.Add([string]$text)
    [IO.File]::WriteAllLines((Join-Path $Out 'summary.txt'), [string[]]$Summary, $Utf8)
}

# The last word: always leaves a report behind.
function Done($ok, $text) {
    if ($ok) { Say "`n[完成] $text" 'Green' } else { Say "`n[停在这里] $text" 'Yellow' }
    if ($Pack) { if (-not $ok) { Say '日志在 Reports\pack 文件夹里，告诉 Claude“打包停住了”就行。' } }
    elseif (-not $Play) { Say '日志和截图都在 Reports\latest 文件夹里，告诉 Claude“跑完了”就行。' }
    if ($ok) { exit 0 } else { exit 1 }
}

# Runs a console program, shows what it says and keeps it.
function Run($exe, $list, $log) {
    $w = New-Object IO.StreamWriter($log, $false, $Utf8)
    try { & $exe @list 2>&1 | ForEach-Object { $line = "$_"; $w.WriteLine($line); Write-Host $line } } finally { $w.Close() }
    return
}

function Is-Engine($dir) { return [bool]($dir -and (Test-Path -LiteralPath (Join-Path $dir 'Engine\Build\Build.version')) -and (Test-Path -LiteralPath (Join-Path $dir 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'))) }

function Find-Engine {
    $places = New-Object System.Collections.ArrayList
    $saved = Join-Path $Root 'Saved\engine.txt'
    if ($Engine) { [void]$places.Add($Engine) }
    if (Test-Path -LiteralPath $saved) { [void]$places.Add((Get-Content -LiteralPath $saved -Raw).Trim()) }
    Get-ChildItem 'HKLM:\SOFTWARE\EpicGames\Unreal Engine' -ErrorAction SilentlyContinue | ForEach-Object { $d = $_.GetValue('InstalledDirectory'); if ($d) { [void]$places.Add($d) } }
    $list = Join-Path "$env:ProgramData" 'Epic\UnrealEngineLauncher\LauncherInstalled.dat'
    if (Test-Path -LiteralPath $list) {
        try { (Get-Content -LiteralPath $list -Raw | ConvertFrom-Json).InstallationList | Where-Object { $_.AppName -like 'UE_*' } | ForEach-Object { [void]$places.Add($_.InstallLocation) } } catch {}
    }
    foreach ($d in (Get-PSDrive -PSProvider FileSystem -ErrorAction SilentlyContinue)) {
        foreach ($a in (Get-ChildItem -LiteralPath $d.Root -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'unreal|epic|^UE_' })) {
            [void]$places.Add($a.FullName)
            Get-ChildItem -LiteralPath $a.FullName -Directory -ErrorAction SilentlyContinue | ForEach-Object { [void]$places.Add($_.FullName) }
        }
    }
    $found = @($places | Where-Object { Is-Engine $_ } | Select-Object -Unique | ForEach-Object {
        $v = Get-Content -LiteralPath (Join-Path $_ 'Engine\Build\Build.version') -Raw | ConvertFrom-Json
        [pscustomobject]@{ Dir = $_.TrimEnd('\'); Name = "$($v.MajorVersion).$($v.MinorVersion).$($v.PatchVersion)"; Minor = [int]$v.MinorVersion }
    })
    # The code is written for 5.9.
    $best = $found | Sort-Object @{ e = { $_.Minor -eq 9 }; Descending = $true }, @{ e = 'Minor'; Descending = $true } | Select-Object -First 1
    if ($best) {
        New-Item -ItemType Directory -Force (Split-Path $saved) | Out-Null
        [IO.File]::WriteAllText($saved, $best.Dir, $Utf8)
    }
    return $best
}

# Is version V inside a range such as "14.51.0-14.51.99999"?
function In-Range($v, $range) {
    $a, $b = $range -split '-'
    return ([version]$v -ge [version]$a) -and ([version]$v -le [version]$b)
}

function Read-Tools($sdk) {
    $pf = ${env:ProgramFiles(x86)}
    $where = Join-Path $pf 'Microsoft Visual Studio\Installer\vswhere.exe'
    $studios = @()
    if (Test-Path -LiteralPath $where) { try { $studios = @(& $where -products '*' -all -prerelease -format json | Out-String | ConvertFrom-Json) } catch {} }
    $good = @(); $bad = @()
    foreach ($s in $studios) {
        foreach ($t in (Get-ChildItem -LiteralPath (Join-Path $s.installationPath 'VC\Tools\MSVC') -Directory -ErrorAction SilentlyContinue)) {
            $cl = Join-Path $t.FullName 'bin\Hostx64\x64\cl.exe'
            if (-not (Test-Path -LiteralPath $cl)) { continue }
            # The folder keeps the name of the first release. As the engine does, ask the compiler itself.
            $f = (Get-Item -LiteralPath $cl).VersionInfo
            $v = if ($f.ProductMajorPart) { "$($f.ProductMajorPart).$($f.ProductMinorPart).$($f.ProductBuildPart)" } else { $t.Name }
            $ok = ([version]$v -ge [version]$sdk.MinimumVisualCppVersion) -and -not (@($sdk.BannedVisualCppVersions) | Where-Object { In-Range $v $_ })
            if ($ok) { $good += $v } else { $bad += $v }
        }
    }
    # The SDK may be on any drive. The engine finds it through these keys.
    $roots = @(Join-Path $pf 'Windows Kits\10')
    foreach ($hive in 'HKLM:\SOFTWARE\WOW6432Node', 'HKLM:\SOFTWARE', 'HKCU:\SOFTWARE') {
        $roots += (Get-ItemProperty "$hive\Microsoft\Windows Kits\Installed Roots" -ErrorAction SilentlyContinue).KitsRoot10
        $roots += (Get-ItemProperty "$hive\Microsoft\Microsoft SDKs\Windows\v10.0" -ErrorAction SilentlyContinue).InstallationFolder
    }
    $kits = @($roots | Where-Object { $_ } | ForEach-Object { Get-ChildItem -LiteralPath (Join-Path $_ 'Include') -Directory -ErrorAction SilentlyContinue } | Where-Object { $_.Name -match '^10\.' -and (Test-Path -LiteralPath (Join-Path $_.FullName 'um\windows.h')) -and [version]$_.Name -ge [version]$sdk.MinVersion } | ForEach-Object { $_.Name } | Select-Object -Unique)
    $net = @(Get-ChildItem -LiteralPath (Join-Path $pf 'Windows Kits\NETFXSDK') -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^4\.(6|7|8)' } | ForEach-Object { $_.Name })
    return [pscustomobject]@{ Studios = $studios; Good = $good; Bad = $bad; Kits = $kits; Net = $net; Ready = ($good.Count -gt 0 -and $kits.Count -gt 0 -and $net.Count -gt 0) }
}

function Say-Tools($t) {
    foreach ($s in $t.Studios) { Say "  Visual Studio: $($s.displayName) $($s.installationVersion)" }
    if (-not $t.Studios.Count) { Say '  Visual Studio: 没有（VS Code 是另一个软件，里面没有编译器）' 'Yellow' }
    Say "  C++ 编译器: $(if ($t.Good.Count) { $t.Good -join ', ' } else { '没有能用的' })$(if ($t.Bad.Count) { '（装了但虚幻不能用: ' + ($t.Bad -join ', ') + '）' })"
    Say "  Windows SDK: $(if ($t.Kits.Count) { $t.Kits -join ', ' } else { '没有' })"
    Say "  .NET Framework SDK: $(if ($t.Net.Count) { $t.Net -join ', ' } else { '没有' })"
}

# Visual Studio 2022 Community is free for open source. The parts are the ones the engine itself asks for.
# It goes on drive DISK. Some shared parts still end up on C.
function Install-Tools($t, $sdk, $disk) {
    $parts = @('Microsoft.VisualStudio.Workload.NativeDesktop', 'Microsoft.VisualStudio.Component.VC.Tools.x86.x64', 'Microsoft.Net.Component.4.8.SDK', 'Microsoft.Net.Component.4.8.TargetingPack', 'Microsoft.VisualStudio.Component.Windows11SDK.26100')
    $parts += @($sdk.VisualStudio2022SuggestedComponents | Where-Object { $_ -match 'x86\.x64$' })
    $add = @($parts | Select-Object -Unique | ForEach-Object { '--add'; $_ })
    $old = $t.Studios | Where-Object { $_.installationVersion -like '17.*' } | Select-Object -First 1
    if ($old) {
        $setup = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\setup.exe'
        $list = @('modify', '--installPath', "`"$($old.installationPath)`"") + $add + @('--passive', '--norestart')
    } else {
        $setup = Join-Path $env:TEMP 'vs_community_2022.exe'
        Say '  正在从微软下载 Visual Studio 安装器……'
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        try { Invoke-WebRequest -UseBasicParsing 'https://aka.ms/vs/17/release/vs_community.exe' -OutFile $setup } catch { Say "  下载失败: $($_.Exception.Message)" 'Red'; return }
        $sign = Get-AuthenticodeSignature -LiteralPath $setup
        if ($sign.Status -ne 'Valid' -or $sign.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { Say '  下载到的文件没有微软的有效签名，不运行它。' 'Red'; return }
        $list = $add + @('--installPath', "${disk}:\VisualStudio\2022", '--path', "cache=${disk}:\VisualStudio\Cache", '--path', "shared=${disk}:\VisualStudio\Shared", '--passive', '--norestart', '--wait')
    }
    Say '  请在弹出的窗口里点“是”。安装窗口会自己走完，中间不用操作，请等它结束。' 'Cyan'
    try { $p = Start-Process -FilePath $setup -ArgumentList $list -Verb RunAs -PassThru -Wait } catch { Say "  没有启动安装: $($_.Exception.Message)" 'Yellow'; return }
    # The installer hands over to another process, so wait until that is gone too.
    Start-Sleep -Seconds 5
    while (Get-Process -Name 'setup', 'vs_installer', 'vs_installershell' -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '*Visual Studio*' }) { Start-Sleep -Seconds 5 }
    Say "  安装器结束，代码 $($p.ExitCode)（3010 表示需要重启电脑）"
}

function Start-Game($dir, $more, $log) {
    $list = @("`"$Project`"", '-game', '-windowed', '-ResX=1920', '-ResY=1080', '-ForceRes', '-nosplash', '-NoLoadingScreen', "`"-abslog=$log`"") + $more
    return Start-Process -FilePath (Join-Path $dir 'Engine\Binaries\Win64\UnrealEditor.exe') -ArgumentList $list -PassThru
}

# ---------------------------------------------------------------------------

if (-not $Play -and -not $Pack -and (Test-Path -LiteralPath $Out)) {
    # Keep the one before.
    $prev = Join-Path $Reports 'previous'
    if (Test-Path -LiteralPath $prev) { Remove-Item -LiteralPath $prev -Recurse -Force -ErrorAction SilentlyContinue }
    Move-Item -LiteralPath $Out -Destination $prev -ErrorAction SilentlyContinue
}
New-Item -ItemType Directory -Force $Out | Out-Null

Say "No House 虚幻版  $(Get-Date -Format 'yyyy-MM-dd HH:mm')" 'Cyan'
if ($Root -match '[^\x21-\x7E]') { Done $false "文件夹路径里有中文或空格，虚幻会编译失败: $Root`n请把整个文件夹移到像 E:\nohouse-git\unreal 这样的位置。" }

Say "`n[1/5] 找虚幻引擎" 'Cyan'
$ue = Find-Engine
if (-not $ue) { Done $false '没有找到装好的虚幻引擎。请在 Epic 启动器的“虚幻引擎 - 库”里确认 5.9 已经安装完成。' }
Say "  找到虚幻 $($ue.Name): $($ue.Dir)" 'Green'
if ($ue.Minor -ne 9) { Say '  代码是按 5.9 写的，别的版本可能编译不过。' 'Yellow' }

# Everything large stays on the engine's drive, away from C.
$disk = $ue.Dir.Substring(0, 1)
${env:UE-LocalDataCachePath} = "${disk}:\UnrealCache"
New-Item -ItemType Directory -Force ${env:UE-LocalDataCachePath} | Out-Null

if ($Play) {
    if (-not (Test-Path -LiteralPath (Join-Path $Root 'Binaries\Win64\UnrealEditor-NoHouse.dll'))) { Done $false '还没有编译过，请先双击 Start.bat。' }
    [void](Start-Game $ue.Dir @() (Join-Path $Out 'game.log'))
    Done $true '游戏正在打开。进游戏后按 F11 切换全屏。'
}

if ($Pack) {
    if (-not (Test-Path -LiteralPath (Join-Path $Root 'Saved\imported.json'))) { Done $false '还没有导入过模型，请先双击 Start.bat。' }
    $ini = Get-Content -LiteralPath (Join-Path $Root 'Config\DefaultGame.ini') -Raw
    $version = [regex]::Match($ini, 'ProjectVersion=([\d.]+)').Groups[1].Value
    Say "`n[2/3] 打包 $version 版（第一次大约半小时到一小时，窗口会一直滚字）" 'Cyan'
    $work = "${disk}:\UnrealCache\NoHousePack"
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
    $log = Join-Path $Out 'pack.log'
    Run (Join-Path $ue.Dir 'Engine\Build\BatchFiles\RunUAT.bat') @('BuildCookRun', "-project=$Project", '-noP4', '-platform=Win64', '-clientconfig=Shipping', '-build', '-cook', '-stage', '-pak', '-package', '-prereqs', '-nodebuginfo', '-utf8output', '-unattended', "-stagingdirectory=$work") $log
    $code = $LASTEXITCODE
    $game = Join-Path $work 'Windows'
    if ($code -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $game 'NoHouse.exe'))) {
        Select-String -LiteralPath $log -Pattern 'error C\d+|LogCook: Error|ERROR:|fatal error' | Select-Object -First 12 | ForEach-Object { Say "  $($_.Line.Trim())" 'Red' }
        Done $false "打包没有通过（代码 $code）。这是我要修的，不用你处理。"
    }
    foreach ($f in 'LICENSE', 'NOTICES.txt') { $p = Join-Path (Split-Path $Root) $f; if (Test-Path -LiteralPath $p) { Copy-Item -LiteralPath $p $game } }
    Say "`n[3/3] 压缩" 'Cyan'
    $to = Join-Path $Root 'Release'
    New-Item -ItemType Directory -Force $to | Out-Null
    $zip = Join-Path $to "NoHouse-$version-windows.zip"
    if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip -Force }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    Rename-Item -LiteralPath $game 'NoHouse'
    [IO.Compression.ZipFile]::CreateFromDirectory((Join-Path $work 'NoHouse'), $zip, 'Optimal', $true)
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
    Done $true "打包好了: Release\NoHouse-$version-windows.zip（$([math]::Round((Get-Item -LiteralPath $zip).Length / 1MB)) MB）。发布时标签填 v$version，把这个 zip 拖上去。"
}

Say "`n[2/5] 电脑和编译工具" 'Cyan'
try {
    $os = Get-CimInstance Win32_OperatingSystem
    Say "  系统: $($os.Caption) $($os.Version)，内存 $([math]::Round($os.TotalVisibleMemorySize / 1MB)) GB"
    Say "  处理器: $((Get-CimInstance Win32_Processor | Select-Object -First 1).Name)"
    foreach ($g in (Get-CimInstance Win32_VideoController)) { Say "  显卡: $($g.Name)，驱动 $($g.DriverVersion)" }
    foreach ($n in @($Root.Substring(0, 1), $ue.Dir.Substring(0, 1), 'C') | Select-Object -Unique) { Say "  $n 盘剩余: $([math]::Round((Get-PSDrive $n).Free / 1GB)) GB" }
} catch { Say "  读不到配置: $($_.Exception.Message)" }
$sdk = Get-Content -LiteralPath (Join-Path $ue.Dir 'Engine\Config\Windows\Windows_SDK.json') -Raw | ConvertFrom-Json
$tools = Read-Tools $sdk
Say-Tools $tools
if (-not $tools.Ready) {
    Say '  缺少编译工具。可以现在自动安装微软的 Visual Studio 2022 社区版（免费），大约占用 10 GB。' 'Yellow'
    Say "  主体会装到 ${disk}:\VisualStudio。少量公共部分仍会放在 C 盘。"
    $go = $Yes -or ((Read-Host '  现在安装吗？输入 Y 再按回车') -match '^[Yy]')
    if (-not $go) { Done $false '没有安装编译工具。装好后再双击一次 Start.bat。' }
    Install-Tools $tools $sdk $disk
    $tools = Read-Tools $sdk
    Say-Tools $tools
    if (-not $tools.Ready) { Done $false '编译工具还不齐。如果安装器要求重启，请重启电脑后再双击一次 Start.bat。' }
}

Say "`n[3/5] 编译（第一次大约几分钟）" 'Cyan'
$log = Join-Path $Out 'build.log'
Run (Join-Path $ue.Dir 'Engine\Build\BatchFiles\Build.bat') @('NoHouseEditor', 'Win64', 'Development', "-Project=$Project", '-WaitMutex', '-NoHotReloadFromIDE') $log
$code = $LASTEXITCODE
$ubt = Join-Path $env:LOCALAPPDATA 'UnrealBuildTool\Log.txt'
if (Test-Path -LiteralPath $ubt) { Copy-Item -LiteralPath $ubt (Join-Path $Out 'build_details.log') -ErrorAction SilentlyContinue }
if ($code -ne 0 -or -not (Test-Path -LiteralPath (Join-Path $Root 'Binaries\Win64\UnrealEditor-NoHouse.dll'))) {
    Select-String -LiteralPath $log -Pattern '(: |^)(fatal )?error|ERROR:' | Select-Object -First 12 | ForEach-Object { Say "  $($_.Line.Trim())" 'Red' }
    Done $false "编译没有通过（代码 $code）。这是我要修的，不用你处理。"
}
Say '  编译通过' 'Green'

Say "`n[4/5] 把四个场景、人物和声音导入虚幻（这一次大约十几到四十分钟）" 'Cyan'
$note = Join-Path $Root 'Saved\import_report.json'
if (Test-Path -LiteralPath $note) { Remove-Item -LiteralPath $note -Force }
Run (Join-Path $ue.Dir 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe') @($Project, '-run=pythonscript', "-script=$(Join-Path $PSScriptRoot 'import_scenes.py')", '-unattended', '-nopause', '-nosplash', '-stdout', '-FullStdOutLogOutput', '-AllowCommandletRendering') (Join-Path $Out 'import.log')
if (-not (Test-Path -LiteralPath $note)) { Done $false "导入没有跑完（代码 $LASTEXITCODE）。这是我要修的，不用你处理。" }
Copy-Item -LiteralPath $note $Out
$r = Get-Content -LiteralPath $note -Raw | ConvertFrom-Json
Say "  新导入 $($r.done) 项，沿用 $($r.kept) 项，失败 $(@($r.failed).Count) 项"
@($r.failed) | Select-Object -First 5 | ForEach-Object { Say "  失败: $($_.what)" 'Yellow' }

Say "`n[5/5] 打开游戏拍照，拍完自动关闭" 'Cyan'
Say '  第一次要编译着色器，画面可能停住或发黑很久（10 到 60 分钟），这是正常的，请不要关掉或最小化它，也先别开别的游戏。'
$log = Join-Path $Out 'game.log'
$p = Start-Game $ue.Dir @('-unattended', "`"-NoHouseShot=$Out`"") $log
$until = (Get-Date).AddMinutes(90)
while (-not $p.HasExited -and (Get-Date) -lt $until) { Start-Sleep -Seconds 3; Write-Host '.' -NoNewline }
Write-Host ''
if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force; Say '  一个半小时还没拍完，已经关掉。' 'Yellow' }
$crash = Get-ChildItem -LiteralPath (Join-Path $Root 'Saved\Crashes') -Directory -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
if ($crash -and $crash.LastWriteTime -gt $p.StartTime) {
    New-Item -ItemType Directory -Force (Join-Path $Out 'crash') | Out-Null
    Get-ChildItem -LiteralPath $crash.FullName -File | Where-Object { $_.Length -lt 20MB } | Copy-Item -Destination (Join-Path $Out 'crash')
    Say '  游戏崩溃了，已经收集崩溃报告。' 'Yellow'
}
# A material that does not compile is replaced by a grey chequered one, and nothing else tells.
$broken = @()
if (Test-Path -LiteralPath $log) { $broken = @(Select-String -LiteralPath $log -Pattern 'Failed to compile Material (\S+)' | ForEach-Object { ($_.Matches[0].Groups[1].Value -split '\.')[-1] } | Select-Object -Unique) }
if ($broken.Count) { Say "  有 $($broken.Count) 个材质没有编译成功: $($broken -join ', ')。这是我要修的，告诉 Claude 就行。" 'Yellow' }
if (-not (Test-Path -LiteralPath (Join-Path $Out 'result.json'))) { Say '  照片没有拍完，游戏窗口就关了。下次请等它自己关闭。' 'Yellow' }
$pictures = @(Get-ChildItem -LiteralPath $Out -Filter '*.png')
if (Test-Path -LiteralPath (Join-Path $Out 'result.json')) {
    $g = Get-Content -LiteralPath (Join-Path $Out 'result.json') -Raw | ConvertFrom-Json
    Say "  模型 $($g.meshes) 个，发牌核心: $(if ($g.core) { '正常' } else { '没有加载' })，每帧毫秒: $((@($g.ms_per_frame.PSObject.Properties | ForEach-Object { [math]::Round($_.Value, 1) }) | Measure-Object -Minimum -Maximum | ForEach-Object { "$($_.Minimum) 到 $($_.Maximum)" }))"
}
if (-not $pictures.Count) { Done $false '没有拍到照片。这是我要修的，不用你处理。' }
Done $true "拍到 $($pictures.Count) 张照片。想自己进去看看，可以双击 Play.bat。"
