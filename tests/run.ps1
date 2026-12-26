[CmdletBinding()]
param(
    # 可选节号过滤（如 -Section 11,17,18）；省略时全量运行全部节
    [string[]]$Section = @(),
    # 分组并行跑全部节：每组一个独立进程，最后核对总项数；-Jobs 为同时运行的进程数
    [switch]$Parallel,
    [int]$Jobs = [Math]::Max(2, [Math]::Min(14, [int]([Environment]::ProcessorCount / 2)))
)
# Regression tests for the Economics Research Crew installer, hooks and lint.
# Run under each host you care about:
#   powershell -NoProfile -File tests\run.ps1   (Windows PowerShell 5.1)
#   pwsh -NoProfile -File tests\run.ps1         (PowerShell 7)
$ErrorActionPreference = "Stop"
$script:TotalSw = [System.Diagnostics.Stopwatch]::StartNew()
$script:SecSw = $null; $script:CurSec = $null
$secFilter = @($Section | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim().ToLower() } | Where-Object { $_ })
if ($secFilter.Count -gt 0) {
    $deps = @{
        "2"=@("1"); "7"=@("1"); "8"=@("1"); "9"=@("1");
        "13"=@("10"); "14"=@("10","13")
    }
    $expanded = [System.Collections.Generic.HashSet[string]]::new()
    foreach ($s in $secFilter) {
        [void]$expanded.Add($s)
        if ($deps.ContainsKey($s)) { foreach ($d in $deps[$s]) { [void]$expanded.Add($d) } }
    }
    $secFilter = @($expanded)
}
function Begin-Sec([string]$Id, [string]$Title) {
    if ($script:CurSec -and $script:SecSw) {
        $script:SecSw.Stop()
        Write-Host ("  [{0}] done in {1:N2}s" -f $script:CurSec, $script:SecSw.Elapsed.TotalSeconds) -ForegroundColor DarkGray
    }
    if ($secFilter.Count -gt 0 -and ($secFilter -notcontains $Id.ToLower())) {
        $script:CurSec = $null; return $false
    }
    $script:CurSec = $Id
    [Console]::OutputEncoding = $enc  # python prints UTF-8; every section starts from the same console encoding, whatever ran before it
    $script:SecSw = [System.Diagnostics.Stopwatch]::StartNew()
    Write-Host "[$Id] $Title"
    return $true
}
$enc = [System.Text.UTF8Encoding]::new($false)
$prevConsoleEnc = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
$pkg = Split-Path -Parent $PSScriptRoot
$installer = Join-Path $pkg "Install-EconomicsResearchCrew.ps1"
$checker = Join-Path $pkg "Test-EconomicsResearchCrew.ps1"
$payload = Join-Path $pkg "payload"
$man0 = [IO.File]::ReadAllText((Join-Path $pkg "tools\manifest.json"), [System.Text.UTF8Encoding]::new($false)) | ConvertFrom-Json
$script:optional = 0  # tests that only run when claude CLI or payload-extras/skills is present
$py = (Get-Command python -ErrorAction Stop).Source
# Windows PowerShell 5.1 pipes to native programs in ASCII by default; force UTF-8 so Chinese test input survives
$OutputEncoding = $enc
$shell = (Get-Process -Id $PID).Path
if ($Parallel) {
    # Longest groups first. A section and the sections it depends on stay in one group; a section missing here still runs, in a group of its own.
    $groups = @("12", "10,13,14", "5", "20", "12f", "21", "19", "12p", "12m", "1,2,7,8,9", "3,4,8b,11", "15,16", "6,22", "18,26", "17,23,24,25,27,28")
    $all = @([regex]::Matches([IO.File]::ReadAllText($PSCommandPath, $enc), '(?m)^if \(Begin-Sec "([^"]+)"') | ForEach-Object { $_.Groups[1].Value })
    $listed = @($groups | ForEach-Object { $_ -split "," })
    $groups += @($all | Where-Object { $listed -notcontains $_ })
    $bad = @($listed | Where-Object { $all -notcontains $_ }) + @($listed | Group-Object | Where-Object { $_.Count -gt 1 } | ForEach-Object { $_.Name })
    if ($bad.Count) { Write-Host "分组表与测试节不一致：$($bad -join ', ')" -ForegroundColor Red; exit 1 }
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("erc-par-" + [guid]::NewGuid().ToString("N").Substring(0, 8)); New-Item -ItemType Directory $tmp | Out-Null
    $queue = [System.Collections.Generic.Queue[string]]::new(); $groups | ForEach-Object { $queue.Enqueue($_) }
    $live = @(); $n = 0; $sum = @{ pass = 0; fail = 0; opt = 0 }; $broken = @()
    while ($queue.Count -or $live.Count) {
        while ($queue.Count -and $live.Count -lt $Jobs) {
            $g = $queue.Dequeue(); $n++; $f = Join-Path $tmp "$n.txt"
            $p = Start-Process -FilePath $shell -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ('"' + $PSCommandPath + '"'), "-Section", $g) -WindowStyle Hidden -PassThru -RedirectStandardOutput $f -RedirectStandardError "$f.err"
            $null = $p.Handle  # keeps ExitCode readable after the process ends
            $live += [pscustomobject]@{ G = $g; P = $p; F = $f }
        }
        Start-Sleep -Milliseconds 200
        foreach ($j in @($live | Where-Object { $_.P.HasExited })) {
            $j.P.WaitForExit()
            $txt = [IO.File]::ReadAllText($j.F, $enc); $err = [IO.File]::ReadAllText("$($j.F).err", $enc).Trim()
            $m = [regex]::Match($txt, 'passed: (\d+)  failed: (\d+)  optional: (\d+)')
            Write-Host $txt.TrimEnd()
            if ($m.Success) { $sum.pass += [int]$m.Groups[1].Value; $sum.fail += [int]$m.Groups[2].Value; $sum.opt += [int]$m.Groups[3].Value }
            if (-not $m.Success -or ($j.P.ExitCode -ne 0 -and $m.Groups[2].Value -eq "0")) { $broken += $j.G; Write-Host "  FAIL group [$($j.G)] stopped early (exit $($j.P.ExitCode)) $err" -ForegroundColor Red }
            $live = @($live | Where-Object { $_ -ne $j })
        }
    }
    Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    $exp = $man0.expected_tests + $sum.opt; $got = $sum.pass + $sum.fail + 1  # +1: this count check, as in a serial full run
    if ($got -eq $exp) { $sum.pass++ } else { $sum.fail++; Write-Host "  FAIL parallel run count $got, expected $exp (manifest $($man0.expected_tests) + optional $($sum.opt))" -ForegroundColor Red }
    Write-Host ("parallel ({0} groups, {1} jobs)  passed: {2}  failed: {3}  optional: {4}  elapsed: {5:N2}s" -f $groups.Count, $Jobs, $sum.pass, $sum.fail, $sum.opt, $script:TotalSw.Elapsed.TotalSeconds)
    [Console]::OutputEncoding = $prevConsoleEnc
    if ($sum.fail -or $broken.Count) { exit 1 }
    exit 0
}
$script:pass = 0; $script:fail = 0
$script:prevOdk = $env:ERC_OPENDOCKIT; $env:ERC_OPENDOCKIT = "off"  # stdlib-only tests must not depend on a local OpenDocKit install

function Get-Sha([string]$Path) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try { $fs = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite); try { return [BitConverter]::ToString($sha.ComputeHash($fs)).Replace("-","") } finally { $fs.Dispose() } } finally { $sha.Dispose() }
}
function Ok([bool]$cond, [string]$name) {
    if ($cond) { $script:pass++; Write-Host "  PASS $name" -ForegroundColor Green }
    else { $script:fail++; Write-Host "  FAIL $name" -ForegroundColor Red }
}
function New-Vault { $d = Join-Path ([IO.Path]::GetTempPath()) ("erc-test-" + [guid]::NewGuid().ToString("N").Substring(0,8)); New-Item -ItemType Directory $d | Out-Null; $d }
function Run-Install([string]$Vault, [string[]]$Extra = @()) {
    $ErrorActionPreference = "Continue"
    if ($Extra -notcontains "-Platform") { $Extra = @("-Platform","claude") + $Extra }
    & $shell -NoProfile -File $installer -VaultPath $Vault @Extra *> $null
    return $LASTEXITCODE
}
function Get-BlockText([string]$Text) { $m = [regex]::Match($Text, '(?s)<!-- ERC:DOMAIN:BEGIN.*?<!-- ERC:DOMAIN:END -->'); if ($m.Success) { return $m.Value } else { return "" } }
function Run-Check([string]$Vault) { $ErrorActionPreference = "Continue"; & $shell -NoProfile -File $checker -VaultPath $Vault *> $null; return $LASTEXITCODE }
function Snapshot([string]$Vault) {
    Get-ChildItem -LiteralPath $Vault -Recurse -File -Force | Where-Object { $_.FullName -notmatch '_erc-backups' } |
        Sort-Object FullName | ForEach-Object { $_.FullName.Substring($Vault.Length) + ":" + (Get-Sha $_.FullName) }
}
# "ask" when the hook hands the decision to the researcher, else the exit code
function HookRc($Out, $Rc) { if (($Out -join " ") -match '"permissionDecision": "ask"') { return "ask" }; return $Rc }
function Hook([string]$Script, [hashtable]$Data) {
    $ErrorActionPreference = "Continue"
    $json = $Data | ConvertTo-Json -Depth 5 -Compress
    $out = $json | & $py -X utf8 (Join-Path $payload ".claude\hooks\$Script") 2>$null
    return (HookRc $out $LASTEXITCODE)
}

# paper sections 12, 12m, 12f and 12p each work on their own fresh vault, so they can run alone or in parallel
function New-PaperVault {
    if ($script:v12 -and (Test-Path $script:v12)) { Remove-Item -LiteralPath $script:v12 -Recurse -Force -ErrorAction SilentlyContinue }
    $script:v12 = New-Vault
    $script:rcPaper = Run-Install $script:v12 @("-Platform","all","-WithHooks")
    $script:dr = Join-Path $script:v12 "01-Research-Projects\demo\paper"; New-Item -ItemType Directory -Force $script:dr | Out-Null
    foreach ($s in "raw","processed") { New-Item -ItemType Directory -Force (Join-Path $script:v12 "03-Data\$s") | Out-Null }
    $script:pt = Join-Path $v12 ".claude\scripts\paper_tools.py"
    $script:mock = Join-Path $v12 "mock.json"
    $mockObj = [ordered]@{ "title:example study of tax salience" = @(@{doi="10.9999/example.001"; title="Example Study of Tax Salience"; year=2009; venue="Example Journal"; authors=@("A. Author")}) ;
        "doi:10.0/wrong" = @(@{doi="10.0/wrong"; title="Some Other Paper"; year=2001; venue="X"; authors=@()}) }
    [IO.File]::WriteAllText($mock, ($mockObj | ConvertTo-Json -Depth 6), $enc)
}
function PT([string[]]$A) { $ErrorActionPreference = "Continue"; $env:ERC_CROSSREF_MOCK = $mock; $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { $o = ((& $py -X utf8 $pt --vault $v12 @A 2>&1) -join "`n"); return "$o|rc=$LASTEXITCODE" } finally { [Console]::OutputEncoding = $prev; Remove-Item Env:\ERC_CROSSREF_MOCK -ErrorAction SilentlyContinue } }
function Hint([string]$P) { $j = @{prompt=$P} | ConvertTo-Json -Compress; $b = $enc.GetBytes($j)
    $psi = New-Object Diagnostics.ProcessStartInfo $py, ("`"" + (Join-Path $v12 ".claude\hooks\routing_hint.py") + "`""); $psi.RedirectStandardInput = $true; $psi.RedirectStandardOutput = $true; $psi.UseShellExecute = $false; $psi.StandardOutputEncoding = $enc
    $pr = [Diagnostics.Process]::Start($psi); $pr.StandardInput.BaseStream.Write($b, 0, $b.Length); $pr.StandardInput.Close(); $o = $pr.StandardOutput.ReadToEnd(); $pr.WaitForExit(); return $o }
function MapBlock([string]$File) { $t = [IO.File]::ReadAllText($File, $enc).Replace("`r`n","`n"); $m = [regex]::Match($t, "(?s)<!-- ERC:MAP:BEGIN.*?<!-- ERC:MAP:END -->"); return $m.Value }

Write-Host "Host: $($PSVersionTable.PSVersion)  python: $(& $py --version)"

# --- 1. fresh install -------------------------------------------------------
if (Begin-Sec "1" "fresh install") {
$v = New-Vault
Ok ((Run-Install $v) -eq 0) "install exit 0"
Ok ((Run-Check $v) -eq 0) "checker exit 0"
$skillCount = (Get-ChildItem (Join-Path $v ".claude\skills") -Directory).Count
$agentCount = (Get-ChildItem (Join-Path $v ".claude\agents") -Filter *.md).Count
Ok ($skillCount -eq $man0.skills.Count) "manifest skill count installed (got $skillCount)"
Ok ($agentCount -eq $man0.agents.Count) "manifest agent count installed (got $agentCount)"
$tplM = [IO.File]::ReadAllText((Join-Path $payload "CLAUDE.template.md"), $enc)
$opusAgents = @("paper-writer-agent","academic-reviewer","causal-inference-agent","theory-agent","theory-verifier-agent","citation-auditor")
Ok ($tplM -match "推理用 opus、执行用 sonnet，可调" -and [IO.File]::ReadAllText((Join-Path $payload "Meta\collaboration-protocol.md"), $enc) -match "模型分工（默认，可调）" -and [IO.File]::ReadAllText((Join-Path $payload "Meta\collaboration-protocol.md"), $enc) -match "核验" -and @(Get-ChildItem (Join-Path $payload ".claude\agents") -Filter *.md | Where-Object { ($opusAgents -notcontains $_.BaseName) -and [IO.File]::ReadAllText($_.FullName, $enc) -notmatch "(?m)^model:\s*sonnet" }).Count -eq 0 -and @(Get-ChildItem (Join-Path $payload ".claude\agents") -Filter *.md | Where-Object { ($opusAgents -contains $_.BaseName) -and [IO.File]::ReadAllText($_.FullName, $enc) -notmatch "(?m)^model:\s*opus" }).Count -eq 0) "model split is calibrated: reasoning/evaluator/writer agents use opus, execution agents use sonnet"
$pwA = [IO.File]::ReadAllText((Join-Path $payload ".claude\agents\paper-writer-agent.md"), $enc)
Ok ((Test-Path (Join-Path $payload ".claude\skills\paper-draft\references\results-tables-figures.md")) -and $pwA -match "results-tables-figures\.md" -and $pwA -match "管理学" -and $pwA -match "社会学" -and $pwA -match "法学" -and $pwA -match "expert-voice\.md" -and ([IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-draft\references\expert-voice.md"), $enc)) -match "## 1\. 经济学[\s\S]*## 2\. 管理学[\s\S]*## 3\. 社会学[\s\S]*## 4\. 法学") "paper-writer-agent adapts results, tables and figures to economics, management and sociology"
$nms = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\scientific-visualization\assets\nature.mplstyle"), $enc)
Ok ($nms -match "Microsoft YaHei" -and $nms -match "pdf.fonttype: 42" -and ([IO.File]::ReadAllText((Join-Path $payload ".claude\skills\scientific-visualization\SKILL.md"), $enc)) -match "经济学论文配图（默认 ``Templates/plot-style/``）") "plot-style templates are the default for paper figures; Nature style keeps CJK fallback and embedded fonts"
$rl = Join-Path $pkg "tests\repo_lint.py"
& $py -X utf8 $rl $pkg *> $null; $rlTree = $LASTEXITCODE
& $py -X utf8 $rl --selftest *> $null; $rlSelf = $LASTEXITCODE
Ok (($rlTree -eq 0) -and ($rlSelf -eq 0)) "repo_lint: tree clean and selftest fires"
Ok (Test-Path (Join-Path $v ".claude\skills\thu-digitizer\SKILL.md")) "built-in plot/table skills installed by default"
$extraSkillDirs = if (Test-Path (Join-Path $pkg "payload-extras\skills")) { @(Get-ChildItem (Join-Path $pkg "payload-extras\skills") -Directory) } else { @() }
if ($extraSkillDirs.Count -gt 0) {
$optStart = $script:pass + $script:fail
$vx = New-Vault
Ok ((Run-Install $vx @("-WithExtras")) -eq 0) "install -WithExtras exit 0"
Ok ((Get-ChildItem (Join-Path $vx ".claude\skills") -Directory).Count -eq ($man0.skills.Count + $extraSkillDirs.Count)) "-WithExtras adds only the extras on top of the core skills"
Ok (-not (Test-Path (Join-Path $vx ".mcp.json"))) "-WithExtras installs no MCP config"
$script:optional += ($script:pass + $script:fail) - $optStart
}
$mapRe = '(?s)<!-- ERC:MAP:BEGIN.*?<!-- ERC:MAP:END -->'
$tpl = ([IO.File]::ReadAllText((Join-Path $payload "CLAUDE.template.md")).Replace("`r`n","`n").Replace("{{PROJECT_NAME}}", (Split-Path -Leaf $v)) -replace $mapRe,"MAP").TrimEnd()
$got = ([IO.File]::ReadAllText((Join-Path $v "CLAUDE.local.md")).Replace("`r`n","`n") -replace $mapRe,"MAP").TrimEnd()
Ok ($got -eq $tpl) "root CLAUDE.local.md equals template (UTF-8, no mojibake)"
Ok (-not (Test-Path (Join-Path $v "CLAUDE.md"))) "fresh install does not create a root CLAUDE.md (researcher-owned)"
Ok (Test-Path (Join-Path $v "02-Literature\_sources")) "_sources dir created"
Ok ((@("00-Inbox","01-Research-Projects","02-Literature\_sources","03-Data\raw","03-Data\processed","04-MOC") | Where-Object { -not (Test-Path (Join-Path $v $_) -PathType Container) }).Count -eq 0) "core research dirs created"
Ok (-not (Test-Path (Join-Path $v "05-Areas"))) "non-core dirs are created on demand (05-Areas absent)"

# --- 2. idempotent ----------------------------------------------------------
}
if (Begin-Sec "2" "idempotent") {
$before = Snapshot $v
Ok ((Run-Install $v) -eq 0) "second install exit 0"
$after = Snapshot $v
Ok ((($before -join "`n") -eq ($after -join "`n"))) "no file changed on re-install"

# --- 3. existing Chinese CLAUDE.md preserved ---------------------------------
}
if (Begin-Sec "3" "existing CLAUDE.md preserved") {
$v3 = New-Vault
$orig = "# 我的 CLAUDE`n中文内容：税收遵从`n"
[IO.File]::WriteAllText((Join-Path $v3 "CLAUDE.md"), $orig, $enc)
Ok ((Run-Install $v3) -eq 0) "install exit 0"
$c = [IO.File]::ReadAllText((Join-Path $v3 "CLAUDE.md"), $enc)
$l3 = [IO.File]::ReadAllText((Join-Path $v3 "CLAUDE.local.md"), $enc).Replace("`r`n","`n")
Ok ($c -ceq $orig) "existing researcher CLAUDE.md left untouched byte-for-byte"
Ok (([regex]::Matches($l3, [regex]::Escape("@.claude/ECONOMICS-RESEARCH.md"))).Count -eq 1) "ERC rules written to CLAUDE.local.md, import once"
Run-Install $v3 | Out-Null
$c2 = [IO.File]::ReadAllText((Join-Path $v3 "CLAUDE.md"), $enc)
$l3b = [IO.File]::ReadAllText((Join-Path $v3 "CLAUDE.local.md"), $enc).Replace("`r`n","`n")
Ok ($c2 -ceq $c -and $l3b -ceq $l3) "re-run changes neither file"
Ok (-not (Test-Path (Join-Path $v3 "_erc-backups"))) "no _erc-backups directory created"

# --- 4. -WhatIf writes nothing ------------------------------------------------
}
if (Begin-Sec "4" "-WhatIf") {
$v4 = New-Vault
Ok ((Run-Install $v4 @("-WhatIf")) -eq 0) "WhatIf exit 0"
Ok ((Get-ChildItem -LiteralPath $v4 -Force).Count -eq 0) "WhatIf left vault empty"

# --- 5. -Update: replace in place + backup, never leave .new/.bak beside files ---
}
if (Begin-Sec "5" "-Update") {
if ($v -and (Test-Path $v)) { Remove-Item -LiteralPath $v -Recurse -Force -ErrorAction SilentlyContinue }
$v = New-Vault; $null = Run-Install $v
$skill = Join-Path $v ".claude\skills\research-question\SKILL.md"
[IO.File]::AppendAllText($skill, "`nLOCAL EDIT`n", $enc)
$shaClaude5 = Get-Sha (Join-Path $v "CLAUDE.local.md")
Ok ((Run-Install $v @("-Update")) -eq 0) "update exit 0"
Ok ((Get-Sha $skill) -eq (Get-Sha (Join-Path $payload ".claude\skills\research-question\SKILL.md"))) "edited program file replaced in place by the release version"
Ok (-not (Test-Path (Join-Path $v "_erc-backups"))) "no backup of the replaced program file"
$left5 = @(Get-ChildItem $v -Recurse -Force -File | Where-Object { $_.FullName -notmatch '_erc-backups' -and $_.Name -match '\.(new|bak)$' }).Count
Ok ($left5 -eq 0) "no .new/.bak left beside any file (got $left5)"
Ok ((Get-Sha (Join-Path $v "CLAUDE.local.md")) -eq $shaClaude5) "CLAUDE.local.md equal to template is left unchanged"
# fingerprints: unedited template -> updated; edited template -> kept, new version in incoming/; user ledger -> untouched
$stF = Join-Path $v ".erc-installed.json"
Ok ((Test-Path $stF) -and ([IO.File]::ReadAllText($stF, $enc) | ConvertFrom-Json).files.'Templates/handoff.md') "install fingerprints recorded in .erc-installed.json"
$tA = Join-Path $v "Templates\handoff.md"; $tB = Join-Path $v "Templates\analysis-log.md"; $lg5 = Join-Path $v "Meta\log.md"
[IO.File]::WriteAllText($tA, "OLD RELEASE`n", $enc)
$st5 = [IO.File]::ReadAllText($stF, $enc) | ConvertFrom-Json
$st5.files.'Templates/handoff.md' = (Get-Sha $tA).ToLower()
[IO.File]::WriteAllText($stF, ($st5 | ConvertTo-Json -Depth 5), $enc)
[IO.File]::AppendAllText($tB, "`nMY TEMPLATE EDIT`n", $enc)
[IO.File]::AppendAllText($lg5, "`n- my log line`n", $enc)
Ok ((Run-Install $v @("-Update")) -eq 0) "second update exit 0"
Ok ((Get-Sha $tA) -eq (Get-Sha (Join-Path $payload "Templates\handoff.md"))) "unedited (fingerprint match) template updated in place"
Ok (([IO.File]::ReadAllText($tB, $enc) -match "MY TEMPLATE EDIT") -and -not (Test-Path (Join-Path $v "_erc-backups"))) "edited template kept; nothing copied aside"
Ok (([IO.File]::ReadAllText($lg5, $enc) -match "my log line")) "user-owned ledger (Meta/log.md) never touched"
# CLAUDE.local.md: new template + local lines kept under the local section; no CLAUDE.local.md.new; idempotent
$v5 = New-Vault
[IO.File]::WriteAllText((Join-Path $v5 "CLAUDE.local.md"), "# old`n@.claude/ECONOMICS-RESEARCH.md`n- 我的规则 ABC`n", $enc)
Run-Install $v5 @("-Update") | Out-Null
$c5 = [IO.File]::ReadAllText((Join-Path $v5 "CLAUDE.local.md"), $enc)
Ok ($c5 -match "Research Workspace" -and $c5 -match "## 本地补充（升级时自动保留）" -and $c5 -match "- 我的规则 ABC" -and -not (Test-Path (Join-Path $v5 "CLAUDE.local.md.new"))) "-Update replaces CLAUDE.local.md with the template and keeps local lines; no CLAUDE.local.md.new"
Ok (-not (Test-Path (Join-Path $v5 "_erc-backups"))) "no backup of the old CLAUDE.local.md"
$sha5 = Get-Sha (Join-Path $v5 "CLAUDE.local.md")
Run-Install $v5 @("-Update") | Out-Null
Ok ((Get-Sha (Join-Path $v5 "CLAUDE.local.md")) -eq $sha5) "re-running -Update keeps merged CLAUDE.local.md unchanged"
# installer parity: PowerShell and Python installers give the same vault for the same upgrade
$vp = New-Vault; $vq = New-Vault; $cli5 = Join-Path $pkg "tools\erc_cli.py"
Run-Install $vp | Out-Null; & $py -X utf8 $cli5 install --vault $vq --platform claude *> $null
foreach ($x in @($vp, $vq)) {
    [IO.File]::AppendAllText((Join-Path $x ".claude\skills\research-question\SKILL.md"), "`nLOCAL`n", $enc)
    [IO.File]::AppendAllText((Join-Path $x "Templates\analysis-log.md"), "`nEDIT`n", $enc)
    [IO.File]::AppendAllText((Join-Path $x "CLAUDE.local.md"), "`n- 本地规则 P1`n", $enc)
    $cx = Join-Path $x "CLAUDE.local.md"
    [IO.File]::WriteAllText($cx, ([IO.File]::ReadAllText($cx, $enc) -replace '(?s)(<!-- ERC:DOMAIN:BEGIN[^\n]*\n).*?(<!-- ERC:DOMAIN:END -->)', ('$1' + "## 研究方向`n我的研究方向 DOM1`n" + '$2')), $enc)
}
Run-Install $vp @("-Update") | Out-Null; & $py -X utf8 $cli5 install --vault $vq --platform claude --update *> $null
$cp5 = ([IO.File]::ReadAllText((Join-Path $vp "CLAUDE.local.md"), $enc) -replace [regex]::Escape((Split-Path -Leaf $vp)), "N").Replace("`r`n","`n").TrimEnd()
$cq5 = ([IO.File]::ReadAllText((Join-Path $vq "CLAUDE.local.md"), $enc) -replace [regex]::Escape((Split-Path -Leaf $vq)), "N").Replace("`r`n","`n").TrimEnd()
Ok ($cp5 -ceq $cq5 -and $cp5 -match "本地规则 P1" -and -not (Test-Path (Join-Path $vp "_erc-backups")) -and -not (Test-Path (Join-Path $vq "_erc-backups"))) "PS and Python -Update agree (merged CLAUDE.local.md; no backup folder)"
# research domain written in CLAUDE.local.md and synced to AGENTS.md survives -Update -Platform all (AGENTS block stays in sync)
$va = New-Vault; Run-Install $va @("-Platform","all") | Out-Null
$ca = Join-Path $va "CLAUDE.local.md"
[IO.File]::WriteAllText($ca, ([IO.File]::ReadAllText($ca, $enc) -replace '(?s)(<!-- ERC:DOMAIN:BEGIN[^\n]*\n).*?(<!-- ERC:DOMAIN:END -->)', ('$1' + "## 研究方向`n我的研究方向 DOM2`n" + '$2')), $enc)
& $shell -NoProfile -File (Join-Path $pkg "Sync-AgentsMd.ps1") -VaultPath $va *> $null
[IO.File]::AppendAllText($ca, "`n- 本地规则 P2`n", $enc)   # local rule not yet synced: the installer itself must carry it into AGENTS.md / GEMINI.md
Run-Install $va @("-Platform","all","-Update") | Out-Null
& $shell -NoProfile -File (Join-Path $pkg "Sync-AgentsMd.ps1") -VaultPath $va -Check *> $null; $rcSyncA = $LASTEXITCODE
Ok ($rcSyncA -eq 0 -and @("AGENTS.md","GEMINI.md" | Where-Object { [IO.File]::ReadAllText((Join-Path $va $_), $enc) -match "本地规则 P2" }).Count -eq 2) "PS -Update carries local rules from CLAUDE.local.md into AGENTS.md and GEMINI.md (no extra sync needed)"
Ok ($rcSyncA -eq 0 -and ([IO.File]::ReadAllText((Join-Path $va "AGENTS.md"), $enc)) -match "DOM2" -and ([IO.File]::ReadAllText($ca, $enc)) -match "DOM2") "research domain survives -Update in both CLAUDE.local.md and the AGENTS.md block (still in sync)"
# legacy vault: an ERC-generated root CLAUDE.md migrates to CLAUDE.local.md on -Update (PS and Python agree)
$vm = New-Vault; $vn = New-Vault; $vk = New-Vault; $vj = New-Vault
foreach ($x in @($vm, $vn, $vk, $vj)) { Run-Install $x | Out-Null; Move-Item -LiteralPath (Join-Path $x "CLAUDE.local.md") -Destination (Join-Path $x "CLAUDE.md") }
foreach ($x in @($vm, $vn)) { [IO.File]::AppendAllText((Join-Path $x "CLAUDE.md"), "`n- 旧库研究者规则 M1`n", $enc) }
Run-Install $vm @("-Update") | Out-Null; & $py -X utf8 $cli5 install --vault $vn --platform claude --update *> $null
$lmP = [IO.File]::ReadAllText((Join-Path $vm "CLAUDE.local.md"), $enc); $cmP = [IO.File]::ReadAllText((Join-Path $vm "CLAUDE.md"), $enc)
Ok ($lmP -match [regex]::Escape("@.claude/ECONOMICS-RESEARCH.md") -and $lmP -notmatch "M1" -and $cmP -match "M1" -and $cmP -notmatch "ECONOMICS-RESEARCH" -and -not (Test-Path (Join-Path $vm "_erc-backups"))) "migration: rules moved to CLAUDE.local.md, researcher line stays in CLAUDE.md"
$nrm = { param($f, $d) ([IO.File]::ReadAllText($f, $enc) -replace [regex]::Escape((Split-Path -Leaf $d)), "N").Replace("`r`n","`n").TrimEnd() }
Ok ((& $nrm (Join-Path $vm "CLAUDE.local.md") $vm) -ceq (& $nrm (Join-Path $vn "CLAUDE.local.md") $vn) -and (& $nrm (Join-Path $vm "CLAUDE.md") $vm) -ceq (& $nrm (Join-Path $vn "CLAUDE.md") $vn)) "migration: PS and Python agree on both files"
Run-Install $vk @("-Update") | Out-Null; & $py -X utf8 $cli5 install --vault $vj --platform claude --update *> $null
Ok (-not (Test-Path (Join-Path $vk "CLAUDE.md")) -and (Test-Path (Join-Path $vk "CLAUDE.local.md")) -and -not (Test-Path (Join-Path $vk "_erc-backups"))) "migration without researcher lines (PS): no backup folder"
Ok (-not (Test-Path (Join-Path $vj "CLAUDE.md")) -and (Test-Path (Join-Path $vj "CLAUDE.local.md")) -and -not (Test-Path (Join-Path $vj "_erc-backups"))) "migration without researcher lines (Python): no backup folder"
$domP = Get-BlockText $cp5
Ok ($domP -match "我的研究方向 DOM1" -and ([regex]::Matches($cp5, "DOM1")).Count -eq 1 -and $cp5.IndexOf("DOM1") -lt $cp5.IndexOf("## 一、")) "research domain block keeps the vault's text in place on -Update (PS and Python), not moved to the local section"
# the same release is offered in incoming/ once: a second -Update with no payload change adds nothing
Run-Install $vp @("-Update") | Out-Null; $oQ = (& $py -X utf8 $cli5 install --vault $vq --platform claude --update 2>&1 | Out-String)
Ok (-not (Test-Path (Join-Path $vp "_erc-backups")) -and -not (Test-Path (Join-Path $vq "_erc-backups"))) "repeat -Update leaves no backup or incoming copies (PS and Python)"
# program files a release retires: unedited -> removed, edited or not installed by ERC -> kept
$ret5 = @()
foreach ($vr in $vp, $vq) {
    $rd5 = Join-Path $vr ".claude\skills\old-skill"; New-Item -ItemType Directory -Force $rd5 | Out-Null
    foreach ($n in "gone.md","edited.md","mine.md") { [IO.File]::WriteAllText((Join-Path $rd5 $n), "x", $enc) }
    $sf5 = Join-Path $vr ".erc-installed.json"; $sj5 = [IO.File]::ReadAllText($sf5, $enc) | ConvertFrom-Json
    foreach ($n in "gone.md","edited.md") { $sj5.files | Add-Member -NotePropertyName ".claude/skills/old-skill/$n" -NotePropertyValue (Get-Sha (Join-Path $rd5 $n)).ToLower() }
    [IO.File]::WriteAllText($sf5, ($sj5 | ConvertTo-Json -Depth 5), $enc); [IO.File]::WriteAllText((Join-Path $rd5 "edited.md"), "y", $enc)
    if ($vr -eq $vp) { Run-Install $vr @("-Update") | Out-Null } else { & $py -X utf8 $cli5 install --vault $vr --platform claude --update *> $null }
    $ret5 += (@(Get-ChildItem $rd5 | ForEach-Object { $_.Name } | Sort-Object) -join ",")
}
Ok ($ret5[0] -eq "edited.md,mine.md" -and $ret5[1] -eq $ret5[0]) "-Update removes retired program files only when unedited (PS and Python; got $($ret5 -join ' | '))"

# --- 6. -WithHooks merge ------------------------------------------------------
}
if (Begin-Sec "6" "-WithHooks") {
$v6 = New-Vault
New-Item -ItemType Directory (Join-Path $v6 ".claude") | Out-Null
$sj = Join-Path $v6 ".claude\settings.json"
[IO.File]::WriteAllText($sj, '{"permissions":{"allow":["Bash(ls)"]}}', $enc)
Ok ((Run-Install $v6 @("-WithHooks")) -eq 0) "install -WithHooks exit 0"
$st = [IO.File]::ReadAllText($sj, $enc) | ConvertFrom-Json
Ok ($st.permissions.allow[0] -eq "Bash(ls)") "existing permissions preserved"
Ok ($null -ne $st.hooks.PreToolUse -and $null -ne $st.hooks.PostToolUse) "hooks present"
$h1 = (Get-Sha $sj)
Run-Install $v6 @("-WithHooks") | Out-Null
Ok ((Get-Sha $sj) -eq $h1) "second merge is idempotent"
Ok ((Run-Check $v6) -eq 0) "checker exit 0 with hooks"
Ok ($st.hooks.PreToolUse[0].matcher -match "PowerShell") "PreToolUse matcher covers PowerShell tool"
# Windows hosts must not depend on PATH order: prefer the py launcher over the Store python stub (silent exit 9009)
if (($null -eq $IsWindows) -or $IsWindows) {
    $expectPy = if (Get-Command py -ErrorAction SilentlyContinue) { "py -3" } else { "python" }
    Ok ($st.hooks.PreToolUse[0].hooks[0].command.StartsWith("$expectPy ")) "Windows hook command uses '$expectPy' (py launcher preferred over Store python stub)"
}
# upgrade path: an old install whose matcher lacks PowerShell gets widened, not duplicated
$old = '{"hooks":{"PreToolUse":[{"matcher":"Write|Edit|Bash","hooks":[{"type":"command","command":"python x/protect_raw.py"}]}]}}'
[IO.File]::WriteAllText($sj, $old, $enc)
Run-Install $v6 @("-WithHooks") | Out-Null
$st2 = [IO.File]::ReadAllText($sj, $enc) | ConvertFrom-Json
$prot = @($st2.hooks.PreToolUse | Where-Object { ($_ | ConvertTo-Json -Depth 5) -match "protect_raw" })
Ok ($prot.Count -eq 1 -and $prot[0].matcher -match "PowerShell") "old matcher widened without duplicating hook"
# without -WithHooks, settings.json is never touched
$v6b = New-Vault
New-Item -ItemType Directory (Join-Path $v6b ".claude") | Out-Null
$sjb = Join-Path $v6b ".claude\settings.json"
[IO.File]::WriteAllText($sjb, '{"a":1}', $enc)
Run-Install $v6b | Out-Null
Ok (([IO.File]::ReadAllText($sjb, $enc)) -eq '{"a":1}') "settings.json untouched without -WithHooks"
# invalid JSON is refused and left untouched
$v6c = New-Vault
New-Item -ItemType Directory (Join-Path $v6c ".claude") | Out-Null
$sjc = Join-Path $v6c ".claude\settings.json"
[IO.File]::WriteAllText($sjc, '{not json', $enc)
$rc = Run-Install $v6c @("-WithHooks")
Ok ($rc -ne 0 -and ([IO.File]::ReadAllText($sjc, $enc)) -eq '{not json') "invalid settings.json refused, untouched"

# --- 7. protect_raw hook ------------------------------------------------------
}
if (Begin-Sec "7" "protect_raw hook") {
$rawDir = Join-Path $v "03-Data\raw"
$existing = Join-Path $rawDir "a.csv"
[IO.File]::WriteAllText($existing, "x,y`n1,2`n", $enc)
$proc = Join-Path $v "03-Data\processed\out.csv"
Ok ((Hook "protect_raw.py" @{tool_name="Write"; cwd=$v; tool_input=@{file_path=(Join-Path $rawDir "new.csv")}}) -eq 0) "Write NEW raw file allowed"
Ok ((Hook "protect_raw.py" @{tool_name="Write"; cwd=$v; tool_input=@{file_path=$existing}}) -eq "ask") "Write EXISTING raw file asks"
Ok ((Hook "protect_raw.py" @{tool_name="Edit"; cwd=$v; tool_input=@{file_path=$existing}}) -eq "ask") "Edit raw file asks"
Ok ((Hook "protect_raw.py" @{tool_name="Edit"; cwd=$v; tool_input=@{file_path="03-Data/raw/a.csv"}}) -eq "ask") "Edit via relative path asks"
Ok ((Hook "protect_raw.py" @{tool_name="Write"; cwd=$v; tool_input=@{file_path="02-Literature/_sources/p.pdf"}}) -eq 0) "Write NEW source allowed"
Ok ((Hook "protect_raw.py" @{tool_name="Write"; cwd=$v; tool_input=@{file_path=$proc}}) -eq 0) "Write processed allowed"
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v; tool_input=@{command="rm 03-Data/raw/a.csv"}}) -eq "ask") "Bash rm raw asks"
$fpDeny = @("git -C . push --force origin main", "git -c push.default=current push origin main -f", "git push --force", "git -C . push origin main" | ForEach-Object { [bool]((((@{tool_name="PowerShell"; cwd=$v; tool_input=@{command=$_}} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 (Join-Path $payload ".claude\hooks\protect_raw.py") 2>$null) -join "") -match '"permissionDecision": "ask"') })
Ok (($fpDeny -join ",") -eq "True,True,True,False") "protect_raw asks before a force push behind git -C / -c options in PowerShell, not a plain push"
$jn = Join-Path $v "linkraw"; $null = New-Item -ItemType Junction -Path $jn -Target $rawDir
try { Ok ((Hook "protect_raw.py" @{tool_name="Edit"; cwd=$v; tool_input=@{file_path=(Join-Path $jn "a.csv")}}) -eq "ask") "protect_raw asks for an Edit through a junction that points into 06-Data/raw" }
finally { (Get-Item -LiteralPath $jn -Force).Delete() }
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v; tool_input=@{command="Remove-Item .\03-Data\raw\a.csv"}}) -eq "ask") "PowerShell Remove-Item raw asks"
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v; tool_input=@{command="echo x > 03-Data/raw/a.csv"}}) -eq "ask") "Bash redirect into raw asks"
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v; tool_input=@{command="cp /tmp/x.csv 03-Data/raw/"}}) -eq "ask") "Bash cp into raw asks"
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v; tool_input=@{command="head -3 03-Data/raw/a.csv"}}) -eq 0) "Bash read of raw allowed"
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v; tool_input=@{command="cp 03-Data/raw/a.csv 03-Data/processed/a.csv"}}) -eq 0) "Bash copy FROM raw allowed"
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v; tool_input=@{command="rm tmp.txt"}}) -eq 0) "unrelated rm allowed"
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v; tool_input=@{command="rm 10-Writing/brief.md"}}) -eq "ask") "Bash rm under 10-Writing asks"
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v; tool_input=@{command="rm 09-Code/tmp.py"}}) -eq 0) "Bash rm under 09-Code (scratch) allowed"
Ok ((Hook "protect_raw.py" @{tool_name="PowerShell"; cwd=$v; tool_input=@{command="Remove-Item .\03-Data\raw\a.csv"}}) -eq "ask") "PowerShell TOOL Remove-Item raw asks"
Ok ((Hook "protect_raw.py" @{tool_name="PowerShell"; cwd=$v; tool_input=@{command="Get-Content .\03-Data\raw\a.csv"}}) -eq 0) "PowerShell TOOL read raw allowed"
Ok ((Hook "protect_raw.py" @{tool_name="Edit"; cwd=$v; tool_input=@{file_path=".claude/hooks/protect_raw.py"}}) -eq "ask" -and (Hook "protect_raw.py" @{tool_name="Write"; cwd=$v; tool_input=@{file_path=".claude/settings.local.json"}}) -eq "ask") "Edit of the harness's own hooks or settings asks"
Ok ((Hook "protect_raw.py" @{tool_name="Edit"; cwd=$v; tool_input=@{file_path="10-Writing/draft.md"}}) -eq 0 -and (Hook "protect_raw.py" @{tool_name="Write"; cwd=$v; tool_input=@{file_path=".claude/skills/x/notes.md"}}) -eq 0) "ordinary writing files and other .claude files stay allowed"
"not json" | & $py -X utf8 (Join-Path $payload ".claude\hooks\protect_raw.py") 2>$null
Ok ($LASTEXITCODE -eq 0) "malformed input fails open"

# --- 8. validate_frontmatter hook ---------------------------------------------
}
if (Begin-Sec "8" "validate_frontmatter hook") {
New-Item -ItemType Directory -Force (Join-Path $v "08-Research-Notes") | Out-Null
$good = Join-Path $v "08-Research-Notes\good.md"
$bad = Join-Path $v "08-Research-Notes\bad.md"
$tab = Join-Path $v "08-Research-Notes\tab.md"
New-Item -ItemType Directory (Split-Path $good) -Force | Out-Null
[IO.File]::WriteAllText($good, "---`ntype: query`n---`n# ok`n", $enc)
[IO.File]::WriteAllText($bad, "---`ntype: query`n# no closing`n", $enc)
[IO.File]::WriteAllText($tab, "---`ntype: query`n`tx: 1`n---`n", $enc)
Ok ((Hook "validate_frontmatter.py" @{tool_name="Write"; cwd=$v; tool_input=@{file_path=$good}}) -eq 0) "valid frontmatter passes"
Ok ((Hook "validate_frontmatter.py" @{tool_name="Write"; cwd=$v; tool_input=@{file_path=$bad}}) -eq 2) "missing closing --- reported"
Ok ((Hook "validate_frontmatter.py" @{tool_name="Write"; cwd=$v; tool_input=@{file_path=$tab}}) -eq 2) "tab in frontmatter reported"

Remove-Item -LiteralPath $good,$bad,$tab -Force

# --- 8b. routing_hint hook (offline) ----------------------------------------
}
if (Begin-Sec "8b" "routing_hint hook") {
function Hint([string]$Prompt) {
    $ErrorActionPreference = "Continue"
    $json = @{prompt=$Prompt} | ConvertTo-Json -Compress
    $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { $out = $json | & $py -X utf8 (Join-Path $payload ".claude\hooks\routing_hint.py") 2>$null } finally { [Console]::OutputEncoding = $prev }
    return ($out -join " ")
}
Ok ((Hint "帮我梳理税收遵从的国内外文献，找出研究缺口") -match "/literature-review") "literature intent -> /literature-review"
Ok ((Hint "我的 DID 平行趋势成立吗") -match "/causal-inference-audit") "DID intent -> /causal-inference-audit"
Ok ((Hint "我想完整做一个研究并推进") -match "/research-pipeline") "project intent -> /research-pipeline"
Ok ((Hint "固定效应和随机效应的核心区别是什么") -eq "") "conceptual question -> no hint"
$hSlash = Hint "/literature-review 税收遵从"; Ok ($hSlash -match "\[lit-sources\]" -and $hSlash -match "\[step\] ``/literature-review``" -and $hSlash -notmatch "\[routing\]") "explicit slash command -> no [routing] hint (literature-review gets its [step] and [lit-sources] lines)"
Ok ((Hint "帮我识别一下这段话的语气") -eq "") "bare word 识别 alone -> no causal hint"
Ok ((Hint "把数据清洗一下再说") -match "/econometric-analysis") "data cleaning intent -> /econometric-analysis"
Ok ((Hint "复现包的 README 怎么写") -notmatch "/econometric-analysis") "replication package request is not routed to econometric-analysis"
Ok (((Hint "开始写论文，先讨论一下思路") -match "/paper-outline") -and ((Hint "开始写论文，先讨论一下思路") -match "grill-me")) "starting to write a paper -> /paper-outline with a grill-me pre-writing grilling"
Ok ((Hint "帮我起草论文初稿") -match "grill-me") "draft request asks for the grill-me grilling first"
$hq = Hint "帮我把它收敛成一个可检验的研究问题"; Ok ($hq -match "grill-me") "research-question routes get a grilling hint"
Ok ((Hint "帮我梳理税收遵从的国内外文献，找出研究缺口") -notmatch "grill-me") "routes without grill_first get no grilling hint"
$thA = Hint "帮我想选题：企业对税收优惠反应弱，是注意力有限还是调整不了"; $thB = Hint "/theory-modeling 企业避税与信息披露"
$thIds = @([regex]::Matches($thA, "- ([A-Z])\d+ ") | ForEach-Object { $_.Groups[1].Value })
Ok ($thA -match "\[routing\]" -and $thA -match "- P7 " -and $thA -match "- B4 " -and $thIds.Count -le 3 -and @($thIds | Select-Object -Unique).Count -eq $thIds.Count -and $thB -match "- X9 " -and $thB -notmatch "\[routing\]") "research prompts (plain or /skill) auto-load matching thinking paradigms, at most three, one per field"
Ok ((Hint "修复税收优惠脚本的报错") -eq "" -and (Hint "/verify 税收优惠") -eq "" -and (Hint "什么是全要素生产率") -eq "") "non-research prompts load no thinking paradigm"
Ok (([IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-outline\SKILL.md"), $enc)) -match "写作前拷问") "paper-outline carries the fallback pre-writing grilling checklist"
# Hosts run hooks as plain `python script.py` (no -X utf8). On Chinese Windows python would decode
# stdin as GBK and no Chinese trigger would ever match; the scripts must read UTF-8 bytes themselves.
function HintPlain([string]$Json) {
    $ErrorActionPreference = "Continue"
    $out = $Json | & $py (Join-Path $payload ".claude\hooks\routing_hint.py") 2>$null
    return ($out -join " ")
}
Ok ((HintPlain (@{prompt="帮我梳理税收遵从的国内外文献"} | ConvertTo-Json -Compress)) -match "/literature-review") "Chinese prompt matches without -X utf8 (Claude host)"
Ok ((HintPlain (@{hookEventName="PreInvocation"; invocationNum=0; lastUserInput="我的 DID 平行趋势成立吗"} | ConvertTo-Json -Compress)) -match "causal-inference-audit") "Chinese prompt matches without -X utf8 (agy host)"

# Every step calls the right Skill/Agent: handoffs cover all Skills, a bare "continue" follows the stage, a loaded Skill names the next one
$rt8b = [IO.File]::ReadAllText((Join-Path $payload ".claude\routing-triggers.json"), $enc) | ConvertFrom-Json
$sk8b = @(Get-ChildItem (Join-Path $payload ".claude\skills") -Directory | ForEach-Object { $_.Name }); $ag8b = @(Get-ChildItem (Join-Path $payload ".claude\agents") -Filter *.md | ForEach-Object { $_.BaseName })
$ho8b = @($rt8b.handoffs.PSObject.Properties); $txt8b = ($ho8b | ForEach-Object { $_.Value.with + $_.Value.then }) -join " "
$badS8b = @([regex]::Matches($txt8b, '`/([a-z-]+)`') | ForEach-Object { $_.Groups[1].Value } | Where-Object { $sk8b -notcontains $_ })
$badA8b = @([regex]::Matches($txt8b, '`([a-z-]+-(?:agent|reviewer|auditor))`') | ForEach-Object { $_.Groups[1].Value } | Where-Object { $ag8b -notcontains $_ })
$noHo8b = @($sk8b | Where-Object { $_ -ne "verify" -and $ho8b.Name -notcontains $_ })
Ok ($badS8b.Count -eq 0 -and $badA8b.Count -eq 0 -and $noHo8b.Count -eq 0) "every Skill except verify has a handoff and all handoff targets exist ($badS8b $badA8b $noHo8b)"
$v8b = New-Vault; $p8b = Join-Path $v8b "01-Research-Projects\p8"; New-Item -ItemType Directory -Force (Join-Path $v8b "Meta"), $p8b | Out-Null
[IO.File]::WriteAllText((Join-Path $p8b "STATE.json"), '{"project":"p8","active":true,"stage":"S5","updated":"2026-01-01"}', $enc)
$go8b = HintPlain (@{prompt="按建议推进"; cwd=$v8b} | ConvertTo-Json -Compress); $go8b2 = HintPlain (@{prompt="继续"; cwd=$v8b} | ConvertTo-Json -Compress)
Ok ($go8b -match "\[step\].*p8.*S5.*/econometric-analysis.*econometrics-agent" -and $go8b2 -match "\[step\].*S5" -and (HintPlain (@{prompt="继续"; cwd=$env:SystemRoot} | ConvertTo-Json -Compress)) -eq "") "a bare continue calls the active stage's Skill and Agent; silent outside a vault"
$post8b = HintPlain (@{hook_event_name="PostToolUse"; tool_name="Skill"; cwd=$v8b; tool_input=@{skill="econometric-analysis"}} | ConvertTo-Json -Compress)
Ok ($post8b -match '"additionalContext"' -and $post8b -match "/robustness-audit" -and (HintPlain (@{hook_event_name="PostToolUse"; tool_name="Skill"; cwd=$v8b; tool_input=@{skill="other:docx"}} | ConvertTo-Json -Compress)) -eq "") "loading a project Skill names the next step; other Skills stay silent"
Remove-Item $v8b -Recurse -Force
$tw8b = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-draft\references\top-journal-writing.md"), $enc); $ec8b = [IO.File]::ReadAllText((Join-Path $payload ".claude\ECONOMICS-RESEARCH.md"), $enc)
Ok ($ec8b -match "(?s)全文写作的最高规则.*证伪检验.*除外.*实证结果与文献对话" -and $tw8b -match "正面辩护主线逻辑" -and $tw8b -match "正文不写与移出结果相反的话" -and $tw8b -notmatch "主结果不显著或不利也是发现") "top writing rule: argue the main line, adverse results go to the appendix, falsification tests stay in the text"
Ok ((Hint "补一下数据与变量说明") -match "\[routing\].*/paper-draft" -and (Hint "核对变量定义和测量") -match "\[routing\].*/codebook-audit") "data description routes to paper-draft, variable measurement to codebook-audit"

# --- 9. wiki_lint ---------------------------------------------------------------
}
if (Begin-Sec "9" "wiki_lint") {
$lint = Join-Path $v ".claude\scripts\wiki_lint.py"
$lit = Join-Path $v "02-Literature"
[IO.File]::WriteAllText((Join-Path $lit "_sources\a.pdf"), "pdf", $enc)
[IO.File]::WriteAllText((Join-Path $lit "good.md"), "---`ntype: literature`nsources: [02-Literature/_sources/a.pdf]`nverification: verified`n---`nsee [[other]]`n", $enc)
[IO.File]::WriteAllText((Join-Path $lit "other.md"), "---`ntype: literature`nsources: [https://doi.org/10.1/x]`nverification: unverified`n---`nback to [[good]]`n", $enc)
[IO.File]::WriteAllText((Join-Path $v "Meta\index.md"), "---`ntype: index`n---`n[[good]] [[other]]`n", $enc)
& $py -X utf8 $lint lint --vault $v *> $null
Ok ($LASTEXITCODE -eq 0) "clean wiki exit 0"
[IO.File]::WriteAllText((Join-Path $lit "broken.md"), "---`ntype: literature`nsources: [02-Literature/_sources/missing.pdf]`nverification: verified`n---`n[[nonexistent]]`n", $enc)
[IO.File]::WriteAllText((Join-Path $lit "stale.md"), "---`ntype: literature`nsources: [https://doi.org/10.1/y]`nverification: unverified`nupdated: 2020-01-01`n---`n[[good]] [[other]]`n", $enc)
[IO.File]::WriteAllText((Join-Path $lit "nofm.md"), "---`ntype: literature`n# no closing`n", $enc)
$out = (& $py -X utf8 $lint lint --vault $v --json) -join "`n"
Ok ($LASTEXITCODE -eq 1) "defects give exit 1"
$j = $out | ConvertFrom-Json
Ok (@($j.findings | Where-Object { $_.check -eq "link" }).Count -ge 1) "broken wikilink found"
Ok (@($j.findings | Where-Object { $_.check -eq "sources" -and $_.level -eq "error" }).Count -ge 1) "unresolvable source found"
Ok (@($j.findings | Where-Object { $_.check -eq "frontmatter" -and $_.level -eq "error" }).Count -ge 1) "unclosed frontmatter found"
Ok (@($j.findings | Where-Object { $_.check -eq "orphan" }).Count -ge 1 -and @($j.findings | Where-Object { $_.check -eq "freshness" -and $_.file -match "stale" }).Count -eq 1 -and @($j.findings | Where-Object { $_.check -eq "freshness" -and $_.file -match "good" }).Count -eq 0) "orphan page found; stale evidence page gets one freshness warning"
[IO.File]::WriteAllText((Join-Path $lit "drift.md"), "---`ntype: literature`nsources: [02-Literature/newsrc.md]`nverification: unverified`nupdated: 2020-01-01`n---`nx`n", $enc)
[IO.File]::WriteAllText((Join-Path $lit "newsrc.md"), "---`ntype: literature`nsources: [https://doi.org/10.1/z]`nverification: unverified`nupdated: 2021-01-01`n---`ny`n", $enc)
$jd = ((& $py -X utf8 $lint lint --vault $v --json) -join "`n") | ConvertFrom-Json
$sd = @($jd.findings | Where-Object { $_.check -eq "source-drift" })
Ok ($sd.Count -eq 1 -and $sd[0].file -match "drift" -and $sd[0].msg -match "newsrc" -and $sd[0].msg -match "2020-01-01" -and $sd[0].msg -match "2021-01-01") "source page updated after the citing page gets one source-drift warning"
[IO.File]::WriteAllText((Join-Path $lit "chk.md"), "---`ntype: literature`nsources: [https://doi.org/10.1/c]`nverification: verified`nupdated: $(Get-Date -Format yyyy-MM-dd)`nchecked: 2020-01-01`n---`nx`n", $enc)
[IO.File]::WriteAllText((Join-Path $lit "chk2.md"), "---`ntype: literature`nsources: [https://doi.org/10.1/d]`nverification: verified`nupdated: 2020-01-01`nchecked: $(Get-Date -Format yyyy-MM-dd)`n---`nx`n", $enc)
$jc = ((& $py -X utf8 $lint lint --vault $v --json) -join "`n") | ConvertFrom-Json
$fc = @($jc.findings | Where-Object { $_.check -eq "freshness" -and $_.file -match "chk" })
Ok ($fc.Count -eq 1 -and $fc[0].file -match "chk\.md" -and $fc[0].msg -match "not checked") "freshness counts from the checked date when a page has one"
Remove-Item -LiteralPath (Join-Path $lit "chk.md"), (Join-Path $lit "chk2.md") -Force
Remove-Item -LiteralPath (Join-Path $lit "drift.md"), (Join-Path $lit "newsrc.md") -Force
Ok (@($j.findings | Where-Object { $_.check -eq "orphan" -and $_.file -match "good|other" }).Count -eq 0) "pages linked from index/notes are not orphans"
Ok (@($j.findings | Where-Object { $_.file -match "nofm" -and $_.check -eq "frontmatter" -and $_.level -eq "warning" }).Count -eq 0) "no follow-on warnings after frontmatter error"
$legacy = Join-Path $v "旧税法笔记.md"
[IO.File]::WriteAllText($legacy, "[[ghost]] no frontmatter", $enc)
$out2 = (& $py -X utf8 $lint lint --vault $v --json) -join "`n"
Ok (-not ($out2 -match "旧税法笔记")) "legacy notes outside scope are not scanned"
$h = & $py -X utf8 $lint hash (Join-Path $lit "_sources\a.pdf") --vault $v
Ok ($LASTEXITCODE -eq 0 -and ($h -join " ") -match "sha256: [0-9a-f]{64}") "hash prints sha256 for new source"
$hex = ((($h -join " ") -replace '.*sha256: ([0-9a-f]{64}).*','$1'))
Add-Content -LiteralPath (Join-Path $v "Meta\source-registry.md") -Value "| SRC-X | a.pdf | | | | $hex | |" -Encoding UTF8
& $py -X utf8 $lint hash (Join-Path $lit "_sources\a.pdf") --vault $v *> $null
Ok ($LASTEXITCODE -eq 10) "registered source detected (exit 10)"
# leftover old versions / intermediates beside real files
$p9 = Join-Path $v "01-Research-Projects\P9\paper"
New-Item -ItemType Directory -Force (Join-Path $p9 "tmpcheck"), (Join-Path $v "_erc-tmp") | Out-Null
$lo9files = @((Join-Path $p9 "tmpcheck\x.md"), (Join-Path $p9 "draft_rendered.md"), (Join-Path $v "Meta\style-guide.md.new"), (Join-Path $v "AGENTS.md.bak"), (Join-Path $v "_erc-tmp\final.rendered.md"))
foreach ($f9 in $lo9files) { [IO.File]::WriteAllText($f9, "x", $enc) }
$j9 = ((& $py -X utf8 $lint lint --vault $v --json) -join "`n") | ConvertFrom-Json
$lo9 = @($j9.findings | Where-Object { $_.check -eq "leftover" } | ForEach-Object { $_.file })
Ok ($lo9.Count -eq 4 -and ($lo9 -join ",") -match "paper/tmpcheck" -and ($lo9 -join ",") -notmatch "_erc-tmp") "leftover warns on .new/.bak, *_rendered.md and tmp dirs (once per dir), not on _erc-tmp (got $($lo9 -join ','))"
Remove-Item -LiteralPath (Join-Path $v "01-Research-Projects\P9"), (Join-Path $v "_erc-tmp"), (Join-Path $v "Meta\style-guide.md.new"), (Join-Path $v "AGENTS.md.bak") -Recurse -Force

# --- 10. multi-platform (agy / Codex) -----------------------------------------
}
if (Begin-Sec "10" "multi-platform") {
$v10 = New-Vault
Ok ((Run-Install $v10 @("-Platform","all","-WithHooks")) -eq 0) "all-platform install exit 0"
Ok ((Run-Check $v10) -eq 0) "checker passes for all platforms"
Ok ((Test-Path (Join-Path $v10 "CLAUDE.local.md")) -and (Test-Path (Join-Path $v10 ".claude\skills"))) "Claude files present"
$sk = @(Get-ChildItem (Join-Path $v10 ".agents\skills") -Directory)
Ok ($sk.Count -eq $man0.skills.Count) ".agents has all manifest skills (got $($sk.Count))"
$badName = @($sk | Where-Object { ([IO.File]::ReadAllText((Join-Path $_.FullName "SKILL.md"), $enc)) -notmatch ("(?m)^name:\s*" + [regex]::Escape($_.Name) + "\s*$") })
Ok ($badName.Count -eq 0) "every SKILL.md name equals its folder"
$ag = @(Get-ChildItem (Join-Path $v10 ".agents\agents") -Filter *.md)
Ok ($ag.Count -eq $man0.agents.Count -and @($ag | Where-Object { ([IO.File]::ReadAllText($_.FullName, $enc)) -notmatch "(?m)^subagent: true" }).Count -eq 0) "7 agy subagents with subagent: true"
$am = [IO.File]::ReadAllText((Join-Path $v10 "AGENTS.md"), $enc)
Ok ([IO.File]::ReadAllBytes((Join-Path $v10 "AGENTS.md")).Length -le $man0.agents_md_limit) "AGENTS.md within manifest.agents_md_limit"
Ok ($am -match "ERC:BEGIN" -and $am -notmatch "(?m)^@\.claude/" -and $am -match "\.agents/scripts/wiki_lint\.py" -and $am -notmatch "Skill 工具") "AGENTS.md self-contained, paths and wording rewritten"
Ok (-not (@(Get-ChildItem (Join-Path $v10 ".agents\skills") -Recurse -Filter *.md | Where-Object { ([IO.File]::ReadAllText($_.FullName, $enc)) -match "\.claude/" }).Count)) "no .claude/ paths left in .agents skills"
$hj = [IO.File]::ReadAllText((Join-Path $v10 ".agents\hooks.json"), $enc) | ConvertFrom-Json
Ok ($null -ne $hj.'economics-research-crew'.PreToolUse -and $null -ne $hj.'economics-research-crew'.PreInvocation) "agy hooks.json has our key with PreToolUse + PreInvocation"
& $py -X utf8 (Join-Path $v10 ".agents\scripts\wiki_lint.py") lint --vault $v10 *> $null
Ok ($LASTEXITCODE -eq 0) "generated wiki_lint runs on a fresh vault (and skips .agents/)"
$before10 = Snapshot $v10
Ok ((Run-Install $v10 @("-Platform","all","-WithHooks")) -eq 0) "all-platform re-install exit 0"
$same10 = (($before10 -join "`n") -eq ((Snapshot $v10) -join "`n"))
Run-Install $v10 @("-Platform","all","-Update") | Out-Null
$noNew10 = @(Get-ChildItem $v10 -Recurse -Filter *.new -Force).Count -eq 0
Ok ($same10 -and $noNew10) "no file changed on all-platform re-install; -Update right after writes no .new (same=$same10 noNew=$noNew10)"

# existing AGENTS.md / hooks.json are preserved
$v10b = New-Vault
New-Item -ItemType Directory (Join-Path $v10b ".agents") | Out-Null
[IO.File]::WriteAllText((Join-Path $v10b "AGENTS.md"), "# 我的规则`n保留这一行`n", $enc)
[IO.File]::WriteAllText((Join-Path $v10b ".agents\hooks.json"), '{"mine":{"Stop":[{"command":"echo hi"}]}}', $enc)
Ok ((Run-Install $v10b @("-Platform","agy","-WithHooks")) -eq 0) "agy install over existing files exit 0"
$am2 = [IO.File]::ReadAllText((Join-Path $v10b "AGENTS.md"), $enc)
Ok ($am2.StartsWith("# 我的规则`n保留这一行") -and $am2 -match "ERC:BEGIN") "existing AGENTS.md kept, block appended"
$hj2 = [IO.File]::ReadAllText((Join-Path $v10b ".agents\hooks.json"), $enc) | ConvertFrom-Json
Ok ($null -ne $hj2.mine -and $null -ne $hj2.'economics-research-crew') "existing hooks.json key kept, ours added"
Ok (-not (Test-Path (Join-Path $v10b "CLAUDE.md")) -and -not (Test-Path (Join-Path $v10b "CLAUDE.local.md")) -and -not (Test-Path (Join-Path $v10b ".claude"))) "agy-only install leaves no Claude files"
Ok (-not (Test-Path (Join-Path $v10b "_erc-backups"))) "no backup of existing AGENTS.md"
# -Update with a stale block -> block replaced in place, user content kept, old version backed up
[IO.File]::WriteAllText((Join-Path $v10b "AGENTS.md"), $am2.Replace("路由规则", "路由规则（旧）"), $enc)
Ok ((Run-Install $v10b @("-Platform","agy","-Update")) -eq 0) "agy -Update exit 0"
$am3 = [IO.File]::ReadAllText((Join-Path $v10b "AGENTS.md"), $enc)
Ok ($am3 -notmatch "路由规则（旧）" -and $am3.StartsWith("# 我的规则") -and -not (Test-Path (Join-Path $v10b "AGENTS.md.new"))) "stale block updated in place, user content kept, no AGENTS.md.new"
Ok (-not (Test-Path (Join-Path $v10b "_erc-backups"))) "stale AGENTS.md updated without backup"

# Codex-only: shared files, no agy hooks
$v10c = New-Vault
Ok ((Run-Install $v10c @("-Platform","codex","-WithHooks")) -eq 0) "codex install exit 0"
Ok ((Run-Check $v10c) -eq 0) "checker passes for codex"
Ok ((Test-Path (Join-Path $v10c "AGENTS.md")) -and -not (Test-Path (Join-Path $v10c ".agents\hooks.json")) -and -not (Test-Path (Join-Path $v10c ".agents\hooks"))) "codex: AGENTS.md, no agy hooks"

# CLAUDE.local.md <-> AGENTS.md sync
$syncer = Join-Path $pkg "Sync-AgentsMd.ps1"
function Run-Sync([string]$Vault, [string[]]$Extra = @()) { $ErrorActionPreference = "Continue"; & $shell -NoProfile -File $syncer -VaultPath $Vault @Extra *> $null; return $LASTEXITCODE }
Ok ((Run-Sync $v10 @("-Check")) -eq 0) "fresh install: CLAUDE.local.md and AGENTS.md are in sync"
$cm = Join-Path $v10 "CLAUDE.local.md"
[IO.File]::WriteAllText($cm, ([IO.File]::ReadAllText($cm, $enc).TrimEnd() + "`n`n## 我的补充规则`n- 同步测试标记 XYZ123`n"), $enc)
Ok ((Run-Sync $v10 @("-Check")) -eq 1) "after editing CLAUDE.local.md: -Check reports out of sync"
$shaAm = Get-Sha (Join-Path $v10 "AGENTS.md")
Ok ((Get-Sha (Join-Path $v10 "AGENTS.md")) -eq $shaAm) "-Check does not write"
Ok ((Run-Sync $v10) -eq 0) "sync exit 0"
Ok (([IO.File]::ReadAllText((Join-Path $v10 "AGENTS.md"), $enc)) -match "XYZ123") "edit propagated into AGENTS.md block"
Ok (-not (Test-Path (Join-Path $v10 "AGENTS.md.bak")) -and -not (Test-Path (Join-Path $v10 "_erc-backups")) -and ((Run-Sync $v10 @("-Check")) -eq 0)) "no backup written; now in sync"
Ok ((Run-Sync $v10b) -eq 0 -and ([IO.File]::ReadAllText((Join-Path $v10b "AGENTS.md"), $enc)).StartsWith("# 我的规则")) "sync keeps user content outside the block"

# agy hook input shapes
function AgyHook([string]$Script, [string]$Json) {
    $ErrorActionPreference = "Continue"
    $out = $Json | & $py -X utf8 (Join-Path $payload ".claude\hooks\$Script") 2>$null
    return (($out -join " ") + "|rc=$LASTEXITCODE")
}
$rawf = Join-Path $v10 "03-Data\raw\p.csv"; [IO.File]::WriteAllText($rawf, "a", $enc)
$jp = { param($tool,$args2) (@{toolCall=@{name=$tool; args=$args2}; cwd=$v10} | ConvertTo-Json -Depth 5 -Compress) }
Ok ((AgyHook "protect_raw.py" (& $jp "edit_file" @{Path=$rawf; Target="a"; Replacement="b"})) -match '"decision": "deny".*\|rc=0') "agy edit_file on raw -> deny JSON"
Ok ((AgyHook "protect_raw.py" (& $jp "write_file" @{Path=$rawf; Content="x"})) -match '"decision": "deny"') "agy write_file overwriting raw -> deny"
Ok ((AgyHook "protect_raw.py" (& $jp "write_file" @{Path=(Join-Path $v10 "03-Data\raw\new.csv"); Content="x"})) -match '^\{"decision":"ask"\}\|rc=0') "agy write_file creating new raw file -> ask (normal flow)"
Ok ((AgyHook "protect_raw.py" (& $jp "run_command" @{CommandLine="del 03-Data\raw\p.csv"})) -match '"decision": "deny"') "agy run_command deleting raw -> deny"
Ok ((AgyHook "protect_raw.py" (& $jp "read_file" @{Path=$rawf})) -match '^\{"decision":"ask"\}') "agy read_file -> ask (never allow)"
Ok ((AgyHook "protect_raw.py" '{"toolCall":broken') -match '^\{"decision":"ask"\}\|rc=0') "agy malformed input -> neutral JSON"
Ok ((AgyHook "protect_raw.py" (& $jp "edit_file" @{Path=(Join-Path $v10 ".agents\hooks.json"); Target="a"; Replacement="b"})) -match '^\{"decision":"ask"\}\|rc=0') "agy edit_file on its own hooks -> ask (normal approval), not deny"
$pi0 = @{hookEventName="PreInvocation"; invocationNum=0; lastUserInput="帮我梳理税收遵从的国内外文献"} | ConvertTo-Json -Compress
$pi1 = @{hookEventName="PreInvocation"; invocationNum=1; lastUserInput="帮我梳理税收遵从的国内外文献"} | ConvertTo-Json -Compress
$pi2 = @{hookEventName="PreInvocation"; invocationNum=0; lastUserInput="固定效应是什么"} | ConvertTo-Json -Compress
Ok ((AgyHook "routing_hint.py" $pi0) -match 'injectSteps.*literature-review') "agy PreInvocation first call -> injected hint"
Ok ((AgyHook "routing_hint.py" $pi1) -match '^\{\}\|rc=0') "agy later invocation in same turn -> {}"
Ok ((AgyHook "routing_hint.py" $pi2) -match '^\{\}\|rc=0') "agy conceptual question -> {}"

# --- 11. orchestration layer ------------------------------------------------------
}
if (Begin-Sec "11" "orchestration layer") {
$v11 = New-Vault
Ok ((Run-Install $v11 @("-Platform","claude","-WithHooks")) -eq 0) "install with hooks exit 0"
Ok ((Run-Check $v11) -eq 0) "checker passes (orchestrator files + hook files present)"
$st = [IO.File]::ReadAllText((Join-Path $v11 ".claude\settings.json"), $enc) | ConvertFrom-Json
Ok ($null -ne $st.hooks.SubagentStart -and $null -ne $st.hooks.SubagentStop -and ($st.hooks.PreToolUse | ConvertTo-Json -Depth 6) -match "orchestrator_guard") "settings.json has guard + SubagentStart/Stop recorders"
$orc = Join-Path $v11 ".claude\scripts\orchestrator.py"
function Orc([string[]]$A) { $ErrorActionPreference = "Continue"; & $py -X utf8 $orc --vault $v11 @A *> $null; return $LASTEXITCODE }
function OrcOut([string[]]$A) {
    $ErrorActionPreference = "Continue"
    $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc   # python prints UTF-8; decode it as such
    try { return ((& $py -X utf8 $orc --vault $v11 @A 2>&1) -join "`n") } finally { [Console]::OutputEncoding = $prev }
}
function Guard([string]$Tool, [hashtable]$In) {
    $ErrorActionPreference = "Continue"
    $json = @{tool_name=$Tool; tool_input=$In; cwd=$v11} | ConvertTo-Json -Depth 5 -Compress
    $out = $json | & $py (Join-Path $v11 ".claude\hooks\orchestrator_guard.py") 2>$null
    return "$(($out -join ' '))|rc=$(HookRc $out $LASTEXITCODE)"
}
Ok ((Guard "Agent" @{subagent_type="academic-reviewer"}) -match "rc=0") "no active project -> agent dispatch allowed"
Ok ((Orc @("init","01-Research-Projects\demo")) -eq 0) "init creates STATE.json"
Ok ((Orc @("init","01-Research-Projects\demo")) -ne 0) "init refuses to re-initialise"
Ok ((Orc @("gate","--decision","pass","--note","x")) -eq 0 -and ([IO.File]::ReadAllText((Join-Path $v11 "Meta\run-ledger.jsonl"), $enc)) -match '"unmet"') "gate pass with unmet exit criteria is recorded, not refused"
Ok ((Orc @("gate","--decision","pass")) -ne 0) "gate without --note refused"
[IO.File]::WriteAllText((Join-Path $v11 "Meta\q.md"), "question", $enc)
Ok ((Orc @("artifact","Meta\q.md")) -eq 0) "artifact registered"
Ok ((Orc @("artifact","..\..\outside.md")) -ne 0) "artifact outside vault refused"
[IO.File]::WriteAllText((Join-Path $v11 "Meta\empty.md"), "", $enc)
Ok ((Orc @("artifact","Meta\empty.md")) -ne 0 -and (Orc @("artifact","Meta\nope.md")) -ne 0) "artifact missing or empty refused (evidence file must exist)"
Ok ((OrcOut @("status")) -match "当前阶段：S2") "now at S2 (S1 passed softly)"
# guard: dispatches are never held back or reminded; researcher-only commands still ask
Orc @("recover") | Out-Null
Ok ((Guard "Agent" @{subagent_type="econometrics-agent"}) -match "^[^|]*\|rc=0$" -and (Guard "Agent" @{subagent_type="paper-writer-agent"}) -notmatch "additionalContext|ask") "skipping ahead to later-stage agents is not reminded or blocked"
Ok ((Guard "Agent" @{subagent_type="literature-agent"; prompt="梳理文献"}) -notmatch "additionalContext|done_when|ask") "a brief without done_when gets no reminder"
Ok ((Guard "Agent" @{subagent_type="Explore"}) -match "rc=0") "non-pipeline agent -> allowed"
Ok (((Guard "Agent" @{subagent_type="literature-agent"}) -match "rc=0") -and ((Guard "Agent" @{subagent_type="literature-agent"}) -match "rc=0") -and ((Guard "Agent" @{subagent_type="literature-agent"}) -match "rc=0")) "concurrent dispatches are not limited"
Ok ((Orc @("recover")) -eq 0) "recover marks stale pending dispatches abandoned"
1..5 | ForEach-Object { Orc @("fail","--agent","literature-agent","--reason","timeout") | Out-Null }
Ok (((Guard "Agent" @{subagent_type="literature-agent"}) -match "rc=0") -and ((OrcOut @("next")) -notmatch "重试上限|熔断")) "repeated failures neither block dispatch nor print a retry limit"
Ok (((OrcOut @("fail","--agent","theory-agent","--reason","x")) -notmatch "停止原样重试") -and ((OrcOut @("fail","--agent","theory-agent","--reason","x")) -match "停止原样重试")) "the second failure of an agent in a stage suggests stopping and reporting the blocker"
Ok ((Orc @("gate","--decision","revise","--note","研究者要求重做")) -eq 0 -and ((Guard "Agent" @{subagent_type="literature-agent"}) -match "rc=0")) "researcher revise still works"
Ok ((Guard "Bash" @{command="python .claude/scripts/orchestrator.py gate --decision pass --note ok"}) -match "^\|rc=0") "gate via Bash is not prompted"
Ok ((Guard "PowerShell" @{command="python .claude\scripts\orchestrator.py gate --decision pass --note ok"}) -match "^\|rc=0") "gate via PowerShell is not prompted"
Ok ((Guard "Bash" @{command="python .claude/scripts/orchestrator.py status"}) -match "^\|rc=0") "status via Bash not prompted"
Ok ((Guard "Edit" @{file_path=(Join-Path $v11 "01-Research-Projects\demo\STATE.json")}) -match "rc=0" -and (Guard "Write" @{file_path=(Join-Path $v11 "Meta\run-ledger.jsonl")}) -match "rc=0" -and (Guard "Write" @{file_path=(Join-Path $v11 "Meta\purpose.md")}) -match "rc=0") "direct edits of STATE.json, run-ledger and purpose.md are not prompted"
Ok ((Guard "Edit" @{file_path=(Join-Path $v11 "Meta\citation-map.json")}) -match "rc=ask" -and (Guard "Edit" @{file_path=(Join-Path $v11 "01-Research-Projects\demo\results-ledger.json")}) -match "rc=ask") "direct edit of citation-map.json / results-ledger.json still asks"
Ok ((Guard "Bash" @{command="python .claude/scripts/paper_tools.py cite confirm --key x --note y"}) -match "rc=ask" -and (Guard "Bash" @{command="python .claude/scripts/paper_tools.py results waive --id a --reason b"}) -match "rc=ask" -and (Guard "Bash" @{command="python .claude/scripts/paper_tools.py cite zotero-note K --user 1 --yes"}) -match "rc=ask") "cite confirm, results waive and Zotero note write still ask"
Ok ((Guard "Bash" @{command="python .claude/scripts/paper_tools.py results verify --all --rerun --yes"}) -match "^\|rc=0") "results verify --rerun --yes is not prompted"
Ok ((Guard "Write" @{file_path=(Join-Path $v11 "Meta\note.md")}) -match "rc=0") "ordinary write not affected"
# the ask reason is Chinese and must reach the host as UTF-8 (default Windows stderr codec is GBK)
$chkPy = Join-Path ([IO.Path]::GetTempPath()) ("erc-chk-" + [guid]::NewGuid().ToString("N").Substring(0,8) + ".py")
[IO.File]::WriteAllText($chkPy, @"
import subprocess, sys, json
inp = json.dumps({"tool_name": "Write", "tool_input": {"file_path": "Meta/citation-map.json"}, "cwd": sys.argv[2]}).encode("utf-8")
p = subprocess.run([sys.executable, sys.argv[1]], input=inp, capture_output=True)
print("OK" if "由脚本维护" in json.loads(p.stdout)["hookSpecificOutput"]["permissionDecisionReason"] else "BAD")
"@, $enc)
$chkOut = & $py $chkPy (Join-Path $v11 ".claude\hooks\orchestrator_guard.py") $v11
Remove-Item -LiteralPath $chkPy -Force
Ok ($chkOut -eq "OK") "ask reason reaches host as readable UTF-8"
Ok ((Orc @("enforce","off")) -eq 0 -and ((Guard "Agent" @{subagent_type="academic-reviewer"}) -match "rc=0")) "enforce is kept for old scripts and changes nothing"
Orc @("enforce","on") | Out-Null
$null = "{broken" | & $py (Join-Path $v11 ".claude\hooks\orchestrator_guard.py") 2>$null
Ok ($LASTEXITCODE -eq 0) "malformed hook input fails open"
# recorder + ledger
$rec = @{hook_event_name="SubagentStart"; agent_type="literature-agent"; agent_id="a1"; cwd=$v11} | ConvertTo-Json -Compress
$rec | & $py (Join-Path $v11 ".claude\hooks\orchestrator_record.py") 2>$null
$rec2 = @{hook_event_name="SubagentStop"; agent_type="literature-agent"; agent_id="a1"; cwd=$v11; last_assistant_message="完成"} | ConvertTo-Json -Compress
$rec2 | & $py (Join-Path $v11 ".claude\hooks\orchestrator_record.py") 2>$null
$ledger = [IO.File]::ReadAllText((Join-Path $v11 "Meta\run-ledger.jsonl"), $enc)
Ok ($ledger -match '"event": "start"' -and $ledger -match '"event": "stop"' -and $ledger -match '"event": "gate"' -and $ledger -match '"event": "fail"') "ledger records start/stop/gate/fail"
Ok ($ledger -notmatch "完成") "ledger does not store agent message content"
# stage rules: S4 needs an analysis plan; return resets later stages
$j = (OrcOut @("status","--json")) | ConvertFrom-Json
Ok ($j.stage -eq "S2") "state survives (S2)"
foreach ($pair in @(@("S2","Meta\lit.md"),@("S3","Meta\mech.md"))) {
    [IO.File]::WriteAllText((Join-Path $v11 $pair[1]), "x", $enc)
    Orc @("artifact",$pair[1]) | Out-Null
    Orc @("gate","--decision","pass","--note","ok") | Out-Null
}
Ok ((OrcOut @("status")) -match "当前阶段：S4") "S2 and S3 passed -> S4"
[IO.File]::WriteAllText((Join-Path $v11 "Meta\design.md"), "x", $enc); [IO.File]::WriteAllText((Join-Path $v11 "Meta\other.md"), "x", $enc)
Orc @("artifact","Meta\design.md","Meta\other.md") | Out-Null
Ok ((Orc @("verify")) -eq 1) "S4 verify fails without an analysis-plan artifact"
[IO.File]::WriteAllText((Join-Path $v11 "Meta\analysis-plan.md"), "## 1. Estimand`n- ATT`n", $enc)
Orc @("artifact","Meta\analysis-plan.md") | Out-Null
Ok ((Orc @("verify")) -eq 0) "S4 verify passes with an analysis-plan artifact"
Ok ((OrcOut @("next")) -match "建议再加 --unchecked") "S4 next suggests --unchecked without requiring it"
Ok ((Orc @("gate","--decision","pass","--note","ok","--unchecked","未检查溢出效应")) -eq 0) "S4 gate passes with --unchecked"
Ok (([IO.File]::ReadAllText((Join-Path $v11 "Meta\run-ledger.jsonl"), $enc)) -match '"unchecked": "未检查溢出效应"') "gate ledger records the researcher's unchecked note"
Orc @("gate","--decision","return","--to","S2","--note","退回补文献") | Out-Null
$j = (OrcOut @("status","--json")) | ConvertFrom-Json
Ok ($j.stage -eq "S2" -and $j.stages.S4.status -eq "pending" -and $j.stages.S3.status -eq "pending") "return --to S2 resets later stages"
Ok ((Orc @("gate","--decision","return","--to","S6","--note","x")) -ne 0) "return to a later stage refused"
Ok ((Orc @("gate","--decision","stop","--note","研究者决定停止")) -eq 0 -and ((OrcOut @("status")) -match "状态：stopped")) "stop ends the project"
Ok ((Guard "Agent" @{subagent_type="academic-reviewer"}) -match "rc=0") "stopped project no longer enforces"
# bytecode caches in the package must not be copied into a user's vault
$cache = Join-Path $payload ".claude\scripts\__pycache__"
New-Item -ItemType Directory -Force $cache | Out-Null
[IO.File]::WriteAllText((Join-Path $cache "x.pyc"), "x", $enc)
$v11c = New-Vault
$null = Run-Install $v11c @("-Platform","claude")
Remove-Item -LiteralPath $cache -Recurse -Force
Ok (@(Get-ChildItem $v11c -Recurse -Force -Directory -Filter __pycache__ -ErrorAction SilentlyContinue).Count -eq 0) "installer does not copy __pycache__"
# 11b. cross-stage links: H# (PROJECT.md) -> M# -> analysis-plan test rows / spec ids -> outline claims C# -> ledgers -> draft
$orcC = Join-Path $v11c ".claude\scripts\orchestrator.py"
function LK([string[]]$A) { $ErrorActionPreference = "Continue"; $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { $o = ((& $py -X utf8 $orcC --vault $v11c --project lk @A 2>&1) -join "`n"); return "$o|rc=$LASTEXITCODE" } finally { [Console]::OutputEncoding = $prev } }
$lkd = Join-Path $v11c "01-Research-Projects\lk"
& $py -X utf8 $orcC --vault $v11c init 01-Research-Projects\lk *> $null
function LW11([string]$Rel, [string]$Text) { $p = Join-Path $v11c $Rel; New-Item -ItemType Directory -Force (Split-Path $p) | Out-Null; [IO.File]::WriteAllText($p, $Text, $enc) }
LW11 "01-Research-Projects\lk\PROJECT.md" "# lk`n- 主假说与竞争性假说（H1..Hk）：`n  - H1：`n"
Ok ((LK @("links")) -match "缺口 0 处.*rc=0") "links: nothing to check before numbered hypotheses exist"
LW11 "01-Research-Projects\lk\PROJECT.md" "# lk`n- H1：可见性提高遵从`n- H2：执法强度提高遵从`n- M1（H1）：凸显性，推论：低关注企业反应更大`n"
LW11 "01-Research-Projects\lk\analysis-plan.md" "| 检验对象 | 威胁 | 检验 | 证伪 | 规格 id |`n|---|---|---|---|---|`n| H1 | 预期 | 事件研究 | 前趋势显著 | lk.s1 |`n| M1 | 同期政策 | 分组 | 无差异 | lk.s9 |`n"
LW11 "Meta\spec-ledger.json" '{"version": 1, "entries": {"lk.s1": {"id": "lk.s1"}}}'
LW11 "Meta\results-ledger.json" '{"version": 1, "entries": {"lk.t2.b": {"value": "0.1"}}}'
LW11 "01-Research-Projects\lk\paper\outline.md" "| 编号 | 主张 | 类型 | estimand | 证据 | 措辞 | 局限 | 假说 |`n|---|---|---|---|---|---|---|---|`n| C1 | 可见性提高遵从 | 因果 | ATT | res:lk.t2.b | 因果 | 无 | H1 |`n| C2 | 描述 | 描述 | | res:lk.t9.b | | | H7 |`n"
LW11 "01-Research-Projects\lk\paper\draft.md" "效应 {{res:lk.t2.b}}，另见 {{res:lk.t5.a:pct}}。`n"
$lk = LK @("links")
Ok ($lk -match "假说 H2 没有对应的 S3 机制") "links: hypothesis without a mechanism is a gap"
Ok ($lk -match "H2 在 analysis-plan.md 的检验矩阵里没有检验行" -and $lk -notmatch "H1 在 analysis-plan") "links: hypothesis without a test row in the analysis plan is a gap"
Ok ($lk -match "规格 lk.s9 不在 Meta/spec-ledger.json" -and $lk -notmatch "规格 lk.s1") "links: planned spec id missing from the spec ledger is a gap"
Ok ($lk -match "主张 C2 的证据 res:lk.t9.b 不在" -and $lk -match "主张 C2 指向未定义的假说 H7" -and $lk -notmatch "res:lk.t2.b 不在") "links: claim evidence missing from the results ledger and unknown H# are gaps"
Ok ($lk -match "假说 H2 没有进入大纲主张清单") "links: hypothesis not carried into any outline claim is a gap"
Ok ($lk -match "提醒  .*draft.md 引用的 res:lk.t5.a 不属于任何大纲主张" -and $lk -notmatch "res:lk.t2.b 不属于") "links: draft result id outside every claim is a warning"
Ok ($lk -match "rc=0$" -and (LK @("links","--strict")) -match "rc=1$") "links is advisory (exit 0); --strict exits 1 on gaps"
Ok ((LK @("next")) -match "跨阶段衔接：\d+ 处缺口") "next prints a one-line cross-stage link summary"
LW11 "Meta\decisions.md" "- 2026-12-01 放弃 H2：数据不支持`n"
Ok ((LK @("links")) -notmatch "H2 没有进入大纲主张清单") "links: a hypothesis recorded as dropped in decisions.md needs no claim"
LW11 "01-Research-Projects\lk\PROJECT.md" "# lk`n- H1：可见性提高遵从`n- M1（H1）：凸显性`n"
LW11 "01-Research-Projects\lk\analysis-plan.md" "| 检验对象 | 威胁 | 检验 | 证伪 | 规格 id |`n|---|---|---|---|---|`n| H1 | 预期 | 事件研究 | 前趋势显著 | lk.s1 |`n| M1 | 同期政策 | 分组 | 无差异 | lk.s1 |`n"
LW11 "01-Research-Projects\lk\paper\outline.md" "| C1 | 可见性提高遵从 | 因果 | ATT | res:lk.t2.b | 因果 | 无 | H1 |`n"
LW11 "01-Research-Projects\lk\paper\draft.md" "效应 {{res:lk.t2.b:pct}}。`n"
Ok ((LK @("links","--strict")) -match "缺口 0 处，提醒 0 处.*rc=0$") "links: a fully linked chain passes --strict"
$tplP = [IO.File]::ReadAllText((Join-Path $payload "Templates\analysis-plan.md"), $enc); $tplO = [IO.File]::ReadAllText((Join-Path $payload "Templates\paper-outline.md"), $enc); $tplR = [IO.File]::ReadAllText((Join-Path $payload "Templates\research-project.md"), $enc)
Ok ($tplP -match "检验对象（H#/M#）" -and $tplP -match "规格 id" -and $tplO -match "局限与边界 \| 假说（H#） \|" -and $tplR -match "M1（H1）") "templates carry the H#/M#/spec-id columns (claim column appended last so claim check keeps its positions)"
# 11c. evolve.py: usage records -> ranked skill / agent proposals (read-only unless --write)
$evo = Join-Path $v11c ".claude\scripts\evolve.py"
function EV([string[]]$A) { $ErrorActionPreference = "Continue"; $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { $o = ((& $py -X utf8 $evo --vault $v11c @A 2>&1) -join "`n"); return "$o|rc=$LASTEXITCODE" } finally { [Console]::OutputEncoding = $prev } }
$led11 = Join-Path $v11c "Meta\run-ledger.jsonl"
$evl = @()
1..3 | ForEach-Object { $evl += '{"ts": "2026-11-01T10:00:00", "event": "fail", "agent": "theory-agent", "stage": "S3", "reason": "missing hypothesis ids"}' }
$evl += '{"ts": "2026-11-01T10:00:00", "event": "fail", "agent": "general-purpose", "stage": "S3", "reason": "x"}'
1..3 | ForEach-Object { $evl += '{"ts": "2026-11-02T10:00:00", "event": "gate", "stage": "S4", "decision": "pass", "forced": true, "unmet": ["researcher_prior"], "project": "lk"}' }
1..3 | ForEach-Object { $evl += '{"ts": "2026-11-03T10:00:00", "event": "stop", "agent": "paper-writer-agent", "stage": "S10", "final_chars": 30000, "duration_ms": 1000, "project": "lk"}' }
[IO.File]::AppendAllText($led11, (($evl -join "`n") + "`n"), $enc)
LW11 "Meta\memory\rules.md" "---`ntype: memory`n---`n- DID 必须报告事件研究图`n- 平行趋势检验要给 HonestDiD 敏感性`n- 交错 DID 用 Callaway-Sant'Anna 估计`n"
$evo1 = EV @("report")
Ok ($evo1 -match "theory-agent.md\s+信号：派发失败 3 次" -and $evo1 -match "missing hypothesis ids ×3" -and $evo1 -notmatch "general-purpose") "evolve: repeated failures of a project agent become a proposal for that agent file (built-in agents ignored)"
Ok ($evo1 -match "causal-inference-audit/SKILL.md\s+信号：S4 关卡被强制放行 3 次" -and $evo1 -match "researcher_prior ×3") "evolve: forced gate passes point at the stage owner skill with the unmet checks"
Ok ($evo1 -match "paper-writer-agent.md\s+信号：汇报中位长度 30000 字") "evolve: oversized agent reports become an output-format proposal"
Ok ($evo1 -match "研究者纠正 3 条涉及该 Skill" -and $evo1 -match "Meta/memory/rules.md:4") "evolve: researcher corrections are mapped to skills through routing triggers, cited by file:line"
Ok ((EV @("report","--min","5")) -match "数据不足  theory-agent 失败（3 次，少于 5）") "evolve: signals below --min are listed as insufficient data, not proposals"
Ok (-not (Test-Path (Join-Path $v11c "Meta\evolution"))) "evolve report without --write writes nothing"
$null = EV @("report","--write"); $evf = @(Get-ChildItem (Join-Path $v11c "Meta\evolution") -Filter *.md -ErrorAction SilentlyContinue)
Ok ($evf.Count -eq 1 -and ([IO.File]::ReadAllText($evf[0].FullName, $enc)) -match "type: evolution-report" -and ([IO.File]::ReadAllText($evf[0].FullName, $enc)) -match "研究者审阅后才改") "evolve --write saves Meta/evolution/<date>.md marked as proposals"
Ok ((EV @("report","--since","2099-01-01","--json")) -match '"events": 0') "evolve --since filters ledger events by date"
# agy / Codex get the script + stages file
$v11b = New-Vault
Ok ((Run-Install $v11b @("-Platform","all")) -eq 0 -and (Test-Path (Join-Path $v11b ".agents\scripts\orchestrator.py")) -and (Test-Path (Join-Path $v11b ".agents\pipeline-stages.json"))) "agy/Codex install includes orchestrator + stages"
& $py -X utf8 (Join-Path $v11b ".agents\scripts\orchestrator.py") --vault $v11b init 01-Research-Projects\demo *> $null
Ok ($LASTEXITCODE -eq 0) ".agents orchestrator runs (finds .agents/pipeline-stages.json)"
$sk = [IO.File]::ReadAllText((Join-Path $v11b ".agents\skills\research-pipeline\SKILL.md"), $enc)
Ok ($sk -match "\.agents/scripts/orchestrator\.py" -and $sk -notmatch "\.claude/scripts") "agy research-pipeline skill points to .agents/scripts"

# --- 12. paper architecture (paper_tools, stages S8-S12, validate_paper) -------------
}
if (Begin-Sec "12" "paper architecture") {
New-PaperVault
Ok ($rcPaper -eq 0 -and (Run-Check $v12) -eq 0) "install + checker pass with paper files"
Ok ((PT @("cite","add","--key","author2009","--title","Example Study of Tax Salience","--year","2009")) -match "verified") "cite add: matching Crossref record -> verified"
Ok ((PT @("cite","add","--key","bad1","--title","Example Study of Tax Salience","--year","2009","--doi","10.0/wrong")) -match "mismatch") "cite add: DOI pointing to another title -> mismatch"
Ok ((PT @("cite","add","--key","ghostpaper","--title","Totally Invented Paper","--year","2015")) -match "unverified") "cite add: unknown work -> unverified"
Ok ((PT @("cite","add","--key","zh1","--title","某中文文献","--type","chinese")) -match "manual") "Chinese literature -> manual"
Ok ((PT @("cite","add","--key","law1","--title","某通知","--type","legal")) -match "文号") "legal source without doc number refused"
Ok ((PT @("cite","add","--key","law1","--title","某通知","--type","legal","--doc-no","X号","--effective","2020-01-01")) -match "manual") "legal source with doc number and date accepted (manual)"
Ok ((PT @("cite","add","--key","off1","--title","Example Study of Tax Salience","--offline")) -match "unverified") "--offline never queries Crossref"
Ok ((PT @("cite","confirm","--key","zh1")) -match "rc=1") "confirm without --note refused"
Ok ((PT @("cite","confirm","--key","zh1","--note","已在知网核对原文")) -match "已由研究者确认") "researcher confirm works with note"
# ARS v3.24.5 patterns (native rewrite): exact normalized title + first author, unavailable vs miss, retraction status
$mockA = Join-Path $v12 "crossref-mock-ars.json"
$mockAObj = [ordered]@{ "title:tax salience evidence from india" = @(@{doi="10.9/china"; title="Tax Salience: Evidence from China"; year=2012; venue="J"; authors=@("B. Writer")});
    "title:tax salience and filing" = @(@{doi="10.9/dash"; title="Tax$([char]0x2013)Salience and Filing"; year=2015; venue="J"; authors=@("C. Filer")});
    "title:example study of tax salience" = @(@{doi="10.9999/example.001"; title="Example Study of Tax Salience"; year=2009; venue="Example Journal"; authors=@("A. Author")});
    "title:offline paper" = $null;
    "doi:10.9/retracted" = @(@{doi="10.9/retracted"; title="Retracted Tax Study"; year=2018; venue="J"; authors=@("D. Gone"); updates=@(@{type="retraction"; doi="10.9/notice"; date=@(2020,5,1)})});
    "doi:10.9/down" = $null;
    "doi:10.9/disputed" = @(@{doi="10.9/disputed"; title="Disputed Tax Study"; year=2018; venue="J"; authors=@("E. Maybe"); updates=@(@{type="retraction"; doi="10.9/n1"; date=@(2021)}, @{type="reinstatement"; doi="10.9/n2"; date=@(2021,6,1)})}) }
[IO.File]::WriteAllText($mockA, ($mockAObj | ConvertTo-Json -Depth 8), $enc)
function PTA([string[]]$A) { $ErrorActionPreference = "Continue"; $env:ERC_CROSSREF_MOCK = $mockA; $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { $o = ((& $py -X utf8 $pt --vault $v12 @A 2>&1) -join "`n"); return "$o|rc=$LASTEXITCODE" } finally { [Console]::OutputEncoding = $prev; Remove-Item Env:\ERC_CROSSREF_MOCK -ErrorAction SilentlyContinue } }
$o = PTA @("cite","add","--key","india1","--title","Tax Salience: Evidence from India","--year","2012"); Ok ($o -match "unverified" -and $o -match "标题不完全一致") "cite add: a similar but different title is not verified (exact normalized title)"
Ok ((PTA @("cite","add","--key","dash1","--title","Tax-Salience and Filing","--year","2015")) -match "dash1 -> verified") "cite add: typeset dash and ASCII hyphen compare equal"
$o = PTA @("cite","add","--key","au2","--title","Example Study of Tax Salience","--year","2009","--authors","Z. Other"); Ok ($o -match "unverified" -and $o -match "第一作者") "cite add: different first author is not verified"
$o = PTA @("cite","add","--key","down1","--title","Offline Paper","--year","2010"); Ok ($o -match "unverified" -and $o -match "暂不可用") "cite add: Crossref unavailable is reported as unavailable, not as a missing work"
[IO.File]::WriteAllText((Join-Path $v12 "cite-reason.md"), "一条[@down1]，另一条[@india1]。", $enc); $o = PTA @("cite","check",(Join-Path $v12 "cite-reason.md"))
Ok ($o -match "@down1[^\n]*暂不可用" -and $o -match "@india1[^\n]*标题不完全一致") "cite check says why an entry is unverified: source unavailable versus checked and not matched"
Ok ((PTA @("cite","add","--key","rt1","--title","Retracted Tax Study","--year","2018","--doi","10.9/retracted")) -match "rt1 -> verified") "cite add: retracted work still verifies as existing"
$null = PTA @("cite","add","--key","dp1","--title","Disputed Tax Study","--year","2018","--doi","10.9/disputed")
$rtDraft = Join-Path $v12 "rt-draft.md"; [IO.File]::WriteAllText($rtDraft, "见 [@rt1]。另见 [@dp1]。`n", $enc)
$o = PTA @("cite","check",$rtDraft); Ok ($o -match "rc=1" -and $o -match "rt1 已被撤稿（2020-05-01）" -and $o -match "dp1 撤稿与恢复通知的先后无法确定") "cite check: retracted key is an error; year-only vs day notice is disputed (warning)"
Ok ((PTA @("cite","retraction","--key","rt1")) -match "rt1\s+retracted") "cite retraction re-checks a DOI"
$null = PTA @("cite","confirm","--key","rt1","--note","讨论该撤稿文献本身")
$o = PTA @("cite","check",$rtDraft); Ok ($o -match "rc=0" -and $o -notmatch "rt1 已被撤稿") "researcher confirm acknowledges citing a retracted work"
$o = PTA @("cite","check",$rtDraft,"--strict"); Ok ($o -match "rc=1" -and $o -match "dp1") "--strict turns a disputed retraction into an error"
$null = PTA @("cite","add","--key","nf1","--title","Lost Tax Study","--year","2016","--doi","10.9/nofound")
$null = PTA @("cite","add","--key","down2","--title","Down Tax Study","--year","2017","--doi","10.9/down")
$o1 = PTA @("cite","retraction","--key","nf1"); $o2 = PTA @("cite","retraction","--key","down2"); Ok ($o1 -match "nf1\s+Crossref 无此 DOI 记录" -and $o1 -match "无此 DOI 记录 1 条、不可用 0 条" -and $o2 -match "down2\s+Crossref 不可用" -and $o2 -match "无此 DOI 记录 0 条、不可用 1 条" -and $o1 -match "未见撤稿 0 条") "cite retraction counts a 404 DOI and an unavailable Crossref apart from a checked-clean key"
$res = Join-Path $v12 "03-Data\processed\t.csv"
New-Item -ItemType Directory -Force (Split-Path $res) | Out-Null
[IO.File]::WriteAllText($res, "row,coef`nDID,-0.12345`n", $enc)
Ok ((PT @("results","import","03-Data\processed\t.csv","--prefix","t2")) -match "已登记 1") "results import registers cells"
Ok ((PT @("results","register","--id","n","--value","1000","--source","03-Data\processed\t.csv")) -match "n = 1000") "results register with source"
$dr = Join-Path $v12 "01-Research-Projects\demo\paper"
New-Item -ItemType Directory -Force $dr | Out-Null
$d1 = Join-Path $dr "draft.md"
[IO.File]::WriteAllText($d1, "系数为 {{res:t2.DID.coef:3}}，样本 {{res:n}} [@author2009; @zh1]。`n⟦问：是否加机制检验？⟧`n", $enc)
Ok ((PT @("cite","check",$d1)) -match "rc=0") "cite check passes when all keys are in the table"
Ok ((PT @("results","check",$d1)) -match "错误 0") "results check passes for registered ids"
# 12b. reproducible results: run recipe, results verify (re-read / --rerun), confirm, waive, results_reproduced
$rpIn = Join-Path $v12 "03-Data\processed\rp_in.csv"; [IO.File]::WriteAllText($rpIn, "x`n1`n", $enc)
$rpOut = Join-Path $v12 "03-Data\processed\rp.csv"; [IO.File]::WriteAllText($rpOut, "row,coef`nb,0.5`n", $enc)
$rpPy = Join-Path $v12 "09-Code\python\rp.py"; New-Item -ItemType Directory -Force (Split-Path $rpPy) | Out-Null
[IO.File]::WriteAllText($rpPy, "open('03-Data/processed/rp.csv', 'w').write('row,coef\nb,0.5\n')`n", $enc)
Ok ((PT @("results","import","03-Data\processed\rp.csv","--prefix","rp","--script","09-Code\python\rp.py","--data","03-Data\processed\rp_in.csv","--software","Python 3","--seed","42")) -match "已登记 1") "results import records the run recipe (--data/--software/--seed)"
$o = PT @("results","verify","--prefix","rp"); Ok ($o -match "matches_output 1" -and $o -match "rc=0") "results verify without --rerun reports matches_output"
[IO.File]::WriteAllText($rpIn, "x`n2`n", $enc); $o = PT @("results","verify","--prefix","rp")
[IO.File]::WriteAllText($rpIn, "x`n1`n", $enc)
Ok ($o -match "rc=1" -and $o -match "rp_in.csv") "results verify flags changed input data (SHA256)"
[IO.File]::WriteAllText($rpOut, "row,coef`nb,0.6`n", $enc); $o = PT @("results","verify","--prefix","rp")
Ok ($o -match "different" -and $o -match "rc=1") "results verify flags a number that no longer matches its output file"
$o = PT @("results","verify","--prefix","rp","--rerun")
Ok ($o -match "rc=2" -and ([IO.File]::ReadAllText($rpOut, $enc) -match "0\.6")) "results verify --rerun without --yes only prints the commands"
$o = PT @("results","verify","--prefix","rp","--rerun","--yes")
Ok ($o -match "reproduced 1" -and $o -match "rc=0") "results verify --rerun --yes re-runs the script and reproduces"
[IO.File]::WriteAllText($rpOut, "row,coef`nb,0.5000000001`n", $enc)
Ok ((PT @("results","verify","--prefix","rp")) -match "within_tolerance") "results verify accepts differences within rtol"
[IO.File]::WriteAllText($rpPy, "pass`n", $enc); [IO.File]::WriteAllText($rpOut, "row,coef`nb,0.5`n", $enc); (Get-Item $rpOut).LastWriteTime = (Get-Date).AddHours(-1)
$o = PT @("results","verify","--prefix","rp","--rerun","--yes")
Ok ($o -match "unverifiable" -and $o -match "rc=0") "results verify --rerun does not trust an output file the script did not rewrite"
[IO.File]::WriteAllText($rpPy, "open('03-Data/processed/rp.csv', 'w').write('row,coef\nb,0.5\n')`n", $enc); $null = PT @("results","verify","--prefix","rp","--rerun","--yes")
$null = PT @("results","register","--id","m1","--value","3","--no-source-reason","hand")
$null = PT @("results","register","--id","w1","--value","4","--no-source-reason","confidential")
$rpDraft = Join-Path $dr "repro.md"; [IO.File]::WriteAllText($rpDraft, "{{res:m1}} {{res:w1}} {{res:rp.b.coef}}`n", $enc)
function RR { $ErrorActionPreference = "Continue"; $c = "import sys; sys.path.insert(0, sys.argv[1]); import paper_tools as p; print(len(p.stage_check(sys.argv[2], 'results_reproduced', [sys.argv[3]])))"
    return ((& $py -X utf8 -c $c (Split-Path $pt) $v12 $rpDraft 2>&1) -join "") }
$before = RR
$null = PT @("results","confirm","--id","m1","--note","researcher checked the log")
$null = PT @("results","waive","--id","w1","--reason","confidential tax microdata")
Ok ($before -eq "2" -and (RR) -eq "0") "results_reproduced blocks unconfirmed manual numbers until confirm / waive"
# 12c. results refresh: update changed numbers, register new cells, drop or flag vanished ones, move outdated files
$rfDir = Join-Path $v12 "03-Data\processed\rf"; New-Item -ItemType Directory -Force $rfDir | Out-Null
$rfCsv = Join-Path $rfDir "r.csv"; $rfCsv2 = Join-Path $rfDir "r2.csv"
[IO.File]::WriteAllText($rfCsv, "row,coef,se`nb,0.5,0.1`nc,0.7,0.2`nd,0.9,0.3`n", $enc)
[IO.File]::WriteAllText($rfCsv2, "row,coef`nz,1.5`n", $enc)
$null = PT @("results","import","03-Data\processed\rf\r.csv","--prefix","rf","--script","09-Code\python\rp.py","--data","03-Data\processed\rp_in.csv","--software","Python 3","--seed","1")
$null = PT @("results","import","03-Data\processed\rf\r2.csv","--prefix","rg")
$rfDraft = Join-Path $v12 "rf-draft.md"; [IO.File]::WriteAllText($rfDraft, "系数 {{res:rf.d.coef}}，图见 keep.png。`n", $enc)
$null = PT @("results","confirm","--id","rf.b.coef","--note","checked"); $null = PT @("results","verify","--prefix","rf")
[IO.File]::WriteAllText($rfCsv, "row,coef,se`nb,0.55,0.1`ne,1.1,0.4`n", $enc)
foreach ($f in "old.png","keep.png") { $p = Join-Path $rfDir $f; [IO.File]::WriteAllText($p, "x", $enc); (Get-Item $p).LastWriteTime = (Get-Date).AddHours(-1) }
(Get-Item $rfCsv2).LastWriteTime = (Get-Date).AddHours(-1)
$ledgerP = Join-Path $v12 "Meta\results-ledger.json"
function Led { [IO.File]::ReadAllText($ledgerP, $enc) | ConvertFrom-Json }
$o = PT @("results","refresh","--prefix","rf","--dry-run"); $led = Led
Ok ($o -match "rc=1" -and $led.entries.'rf.b.coef'.value -eq "0.5" -and $null -ne $led.entries.'rf.c.coef' -and $null -eq $led.entries.'rf.e.coef' -and -not (Test-Path (Join-Path $v12 "_erc-trash"))) "results refresh --dry-run reports but changes nothing"
$o = PT @("results","refresh","--prefix","rf"); $led = Led; $b = $led.entries.'rf.b.coef'
Ok ($b.value -eq "0.55" -and $b.history[0].value -eq "0.5" -and ($b.PSObject.Properties.Name -notcontains "repro") -and ($b.PSObject.Properties.Name -notcontains "confirmed") -and $o -match "rf.b.coef") "results refresh: changed value updated with history; repro and confirmed cleared"
Ok ($null -ne $led.entries.'rf.e.coef' -and $led.entries.'rf.e.coef'.value -eq "1.1" -and $led.entries.'rf.e.coef'.script -eq "09-Code/python/rp.py") "results refresh: new CSV row registered with the group recipe"
Ok ($null -eq $led.entries.'rf.c.coef' -and $null -eq $led.entries.'rf.c.se') "results refresh: removed row that no draft cites is deleted"
Ok ($o -match "rc=1" -and $null -ne $led.entries.'rf.d.coef'.stale -and $o -match "rf-draft.md:1") "results refresh: removed row still cited is kept as stale, listed with file:line, exit 1"
Ok ((PT @("results","check",$rfDraft)) -match "rf.d.coef 的登记值已过期") "results check warns when a draft cites a stale entry"
Ok ($o -match "results refresh --mark" -and (Test-Path (Join-Path $rfDir "old.png")) -and -not (Test-Path (Join-Path $v12 "_erc-trash"))) "results refresh without --mark moves no files"
$o = PT @("results","refresh","--mark"); Ok ($o -match "rc=0" -and $null -ne (Led).run_started) "results refresh --mark records run_started"
[IO.File]::WriteAllText((Join-Path $rfDir "new.png"), "x", $enc)
$o = PT @("results","refresh","--prefix","rf"); $led = Led
$trashed = @(Get-ChildItem (Join-Path $v12 "_erc-trash") -Recurse -Filter old.png -ErrorAction SilentlyContinue)
Ok ($trashed.Count -eq 1 -and $trashed[0].FullName -match "processed.rf" -and -not (Test-Path (Join-Path $rfDir "old.png")) -and ($led.PSObject.Properties.Name -notcontains "run_started")) "results refresh: outdated file moved to _erc-trash/<time>/<path>; run_started cleared"
Ok ((Test-Path (Join-Path $rfDir "new.png")) -and (Test-Path $rfCsv) -and (Test-Path $rfCsv2) -and (Test-Path (Join-Path $rfDir "keep.png"))) "results refresh keeps regenerated, registered-output and draft-referenced files"
Ok ($o -match "r2.csv" -and $o -match "keep.png") "results refresh warns about the registered output and the draft-referenced file it left alone"
# 12d. layout check: scripts, data, tables and figures in their fixed folders; academic plot styles
$lv = Join-Path (Split-Path $v12) ("erc-layout-" + [guid]::NewGuid().ToString("N").Substring(0,8))
foreach ($d in "Meta","01-Research-Projects\p1\output\figures","01-Research-Projects\p1\output\tables","01-Research-Projects\p1\data","01-Research-Projects\p1\paper","01-Research-Projects\p1\code\stata","03-Data\processed\_shared","09-Code\stata\p1") { New-Item -ItemType Directory -Force (Join-Path $lv $d) | Out-Null }
function PngBytes([int]$Dpi) { $ppm = [int][math]::Round($Dpi / 0.0254); $b = New-Object Collections.Generic.List[byte]
    $b.AddRange([byte[]](0x89,0x50,0x4E,0x47,0x0D,0x0A,0x1A,0x0A, 0,0,0,13, 0x49,0x48,0x44,0x52, 0,0,7,8, 0,0,4,176, 8,2,0,0,0, 0,0,0,0))
    $p = [BitConverter]::GetBytes([uint32]$ppm); [Array]::Reverse($p)
    $b.AddRange([byte[]](0,0,0,9, 0x70,0x48,0x59,0x73)); $b.AddRange($p); $b.AddRange($p); $b.AddRange([byte[]](1, 0,0,0,0)); return ,$b.ToArray() }
function LW([string]$Rel, [string]$Text = "x") { [IO.File]::WriteAllText((Join-Path $lv $Rel), $Text, $enc) }
LW "01-Research-Projects\p1\code\stata\01_clean.do"; LW "01-Research-Projects\p1\data\panel.dta"; LW "01-Research-Projects\p1\output\tables\t1.csv" "row,coef`na,1`n"; LW "01-Research-Projects\p1\output\figures\fig1.pdf"
[IO.File]::WriteAllBytes((Join-Path $lv "01-Research-Projects\p1\output\figures\fig1.png"), (PngBytes 300))
function PL([string[]]$A) { $ErrorActionPreference = "Continue"; $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { $o = ((& $py -X utf8 $pt --vault $lv @A 2>&1) -join "`n"); return "$o|rc=$LASTEXITCODE" } finally { [Console]::OutputEncoding = $prev } }
Ok ((PL @("layout","check")) -match "错误 0 条，提醒 0 条" -and (PL @("layout","check")) -match "rc=0$") "layout check: scripts, data, tables and figures in their fixed folders pass"
LW "01-Research-Projects\p1\data\clean.do"; LW "01-Research-Projects\p1\paper\all.dta"; LW "09-Code\stata\p1\old.do"; LW "01-Research-Projects\p1\data\annual_report.pdf"
New-Item -ItemType Directory -Force (Join-Path $lv "01-Research-Projects\p1\paper\versions") | Out-Null; LW "01-Research-Projects\p1\paper\versions\old_draft_v2.do"
[IO.File]::WriteAllBytes((Join-Path $lv "01-Research-Projects\p1\paper\fig2.png"), (PngBytes 300)); LW "01-Research-Projects\p1\paper\fig2.pdf"
[IO.File]::WriteAllBytes((Join-Path $lv "01-Research-Projects\p1\output\figures\fig3_v3.png"), (PngBytes 72))
$lo = PL @("layout","check")
Ok ($lo -match "p1/data/clean.do：脚本应放在 01-Research-Projects/<项目>/code/stata/" -and $lo -match "rc=1") "layout check: script outside <project>/code/<lang>/ is an error (exit 1)"
Ok ($lo -match "p1/paper/all.dta：项目数据应放在 01-Research-Projects/<项目>/data/") "layout check: project data outside <project>/data/ is an error"
Ok ($lo -match "09-Code/stata/p1/old.do：旧布局") "layout check: a script in the old 09-Code/<lang>/<project>/ layout is a migration warning, not moved"
Ok ($lo -match "p1/paper/fig2.png：图应放在" -and $lo -match "p1/paper/fig2.pdf：图应放在") "layout check: figures outside <project>/output/figures/ are errors"
Ok ($lo -match "fig3_v3.png：文件名带版本后缀") "layout check: version-suffixed file name is an error"
Ok ($lo -notmatch "annual_report.pdf") "layout check: a PDF document (not a figure) is not treated as a figure"
Ok ($lo -notmatch "old_draft_v2") "layout check: backups under paper/versions/ are not checked"
Ok ($lo -match "fig3_v3：缺矢量版") "layout check: figure without its PDF twin is a warning"
Ok ($lo -match "fig3_v3.png：分辨率 72 dpi，低于 300 dpi") "layout check: PNG under 300 dpi (pHYs) is a warning"
New-Item -ItemType Directory -Force (Join-Path $lv "09-Code\python\p2") | Out-Null; LW "09-Code\python\p2\run_v2.py"
$lp = PL @("--project","p2","layout","check")
Ok ($lp -match "run_v2.py" -and $lp -notmatch "clean.do") "layout check --project limits the report to one project"
LW "01-Research-Projects\p1\data\v9_panel.dta"; LW "03-Data\processed\_shared\vendor_download.xlsx"; LW "01-Research-Projects\p1\code\stata\11a_build_v9_panel.do"
$ld = PL @("layout","check")
Ok ($ld -notmatch "v9_panel" -and $ld -notmatch "vendor_download") "layout check: a design name inside a file name (v9_panel) and spreadsheets under 03-Data are not flagged"
New-Item -ItemType Directory -Force (Join-Path $lv "01-Research-Projects\p1\replication\code") | Out-Null
LW "01-Research-Projects\p1\code\stata\02_same.do" "same"; LW "01-Research-Projects\p1\replication\code\02_same.do" "same"; LW "01-Research-Projects\p1\replication\code\01_clean.do" "edited copy"
$pk = PL @("package","check",(Join-Path $lv "01-Research-Projects\p1\replication"))
Ok ($pk -match "1 个脚本与项目 code/ 下同名脚本不一致" -and $pk -match "code/01_clean.do" -and $pk -notmatch "02_same") "package check flags replication scripts that drifted from the project's code/"
$prevEnc = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc; $co = ((& $py -X utf8 (Join-Path $payload ".claude\scripts\orchestrator.py") --vault $lv cleanup 2>&1) -join "`n"); [Console]::OutputEncoding = $prevEnc
Ok ($co -match "放置问题" -and $co -match "p1/data/clean.do") "orchestrator cleanup also lists misplaced scripts and data (read-only)"
$psd = Join-Path $payload "Templates\plot-style"
$mpls = [IO.File]::ReadAllText((Join-Path $psd "erc.mplstyle"), $enc); $rth = [IO.File]::ReadAllText((Join-Path $psd "erc_theme.R"), $enc); $sgr = [IO.File]::ReadAllText((Join-Path $psd "erc_graph.do"), $enc)
Ok ($mpls -match "savefig.dpi: 300" -and $mpls -match "linestyle" -and $rth -match "plot.title = element_blank\(\)" -and $rth -match "dpi = 300" -and $sgr -match "set scheme st" -and $sgr -match "width\(1800\)") "plot styles: no in-figure title, series differ by line style, PDF + 300-dpi PNG in matplotlib, ggplot2 and Stata"
$ErrorActionPreference = "Continue"; & $py -c "import matplotlib" 2>$null; $mplOk = ($LASTEXITCODE -eq 0); $mplRc = 0
if ($mplOk) { & $py -c "import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, sys; plt.style.use(sys.argv[1])" (Join-Path $psd "erc.mplstyle") 2>$null; $mplRc = $LASTEXITCODE }
$ErrorActionPreference = "Stop"
Ok ($mplRc -eq 0) "erc.mplstyle loads in matplotlib (skipped when matplotlib is not installed)"
$ErrorActionPreference = "Continue"
$rs = Get-Command Rscript -ErrorAction SilentlyContinue; if ($rs) { & $rs.Source -e "library(ggplot2)" *> $null }
$rFontRc = 0
if ($rs -and $LASTEXITCODE -eq 0) {
    $rDir = Join-Path ([IO.Path]::GetTempPath()) ("erc-r-" + [guid]::NewGuid().ToString("N").Substring(0, 8)); New-Item -ItemType Directory $rDir | Out-Null
    $rBase = $rDir.Replace("\", "/")
    [IO.File]::WriteAllText((Join-Path $rDir "p.R"), ("source('" + (Join-Path $psd "erc_theme.R").Replace("\", "/") + "', encoding='UTF-8')`nsave_erc(ggplot(data.frame(x=1:3,y=1:3), aes(x,y)) + geom_line() + labs(x='价格'), '$rBase/p')`n"), (New-Object Text.UTF8Encoding $false))
    & $rs.Source --encoding=UTF-8 (Join-Path $rDir "p.R") *> $null
    & $py (Join-Path $PSScriptRoot "check_pdf_font.py") (Join-Path $rDir "p.pdf") SimSun; $rFontRc = $LASTEXITCODE
    Remove-Item -Recurse -Force $rDir
}
$ErrorActionPreference = "Stop"
Ok ($rFontRc -eq 0) "erc_theme.R keeps Chinese in the PDF by embedding SimSun (skipped without R and ggplot2)"
Remove-Item -Recurse -Force $lv -ErrorAction SilentlyContinue
Ok ((PT @("questions",$d1)) -match "rc=1") "unanswered researcher question detected"
Ok ((PT @("results","render",$d1,"-o",(Join-Path $dr "r.md"))) -match "rc=0" -and ([IO.File]::ReadAllText((Join-Path $dr "r.md"), $enc) -match "系数为 -0\.123，")) "render fills placeholders with requested decimals"
$d2 = Join-Path $dr "bad.md"
[IO.File]::WriteAllText($d2, "引用 [@nobody2000]，数字 {{res:nope}}，另有 0.045 与 12.5% 未链接。`n", $enc)
$o = PT @("cite","check",$d2); Ok ($o -match "rc=1" -and $o -match "nobody2000") "unknown citation key is an error"
$o = PT @("results","check",$d2); Ok ($o -match "rc=1" -and $o -match "nope" -and $o -match "没有链接") "unknown result id is an error; bare statistics warned"
$dTab = Join-Path $dr "table-bare.md"
[IO.File]::WriteAllText($dTab, "| 变量 | (1) |`n|---|---|`n| N | 28,002 |`n", $enc)
$o = PT @("results","check",$dTab); Ok ($o -match "rc=1" -and $o -match "表格中有 1 处") "hand-typed integer in a table row is an error (table and prose must share a results id)"
[IO.File]::WriteAllText($dTab, "| 变量 | (1) |`n|---|---|`n| N | {{res:rp.n.c1}} |`n", $enc)
$o = PT @("results","check",$dTab); Ok ($o -notmatch "表格中有") "table cell written as {{res:id}} passes the table check"
Ok ((PT @("cite","check",$d1,"--strict")) -match "rc=0") "--strict passes when every cited work is verified or confirmed"
# source change makes a result stale
[IO.File]::WriteAllText($res, "row,coef`nDID,-0.99`n", $enc)
Ok ((PT @("results","check",$d1)) -match "已变化") "changed source file flags stale results"
# refinement rule
Ok ((PT @("--project","demo","refine","start",$d1)) -match "v0") "refine start snapshots v0"
$vd = Join-Path $dr "versions"
foreach ($n in "v1","v2") { Copy-Item (Join-Path $vd "v0.md") (Join-Path $vd "$n.md") }
Ok ((PT @("--project","demo","refine","record","--version","v0","--fatal","1","--major","4","--scores","a=5,b=6")) -match "baseline") "baseline recorded"
Ok ((PT @("--project","demo","refine","record","--version","v1","--fatal","1","--major","2","--scores","a=6,b=6")) -match "复评必须按基线清单") "re-review with direct counts is refused (baseline only)"
Ok ((PT @("--project","demo","refine","record","--version","v1","--carried-fatal","1","--carried-major","2","--scores","a=6,b=6")) -match "accept") "fewer Major (checklist) -> accept"
Ok ((PT @("--project","demo","refine","record","--version","v2","--carried-fatal","1","--new-fatal","1","--carried-major","1","--scores","a=7,b=7")) -match "revert") "new Fatal -> revert even if scores rise"
Ok ((PT @("--project","demo","refine","status")) -match "当前采用：v1") "current version stays v1 after revert"
Copy-Item (Join-Path $vd "v0.md") (Join-Path $vd "v3.md")
Ok ((PT @("--project","demo","refine","record","--version","v3","--carried-fatal","0","--carried-major","1","--new-major","0","--scores","a=7,b=7")) -match "v3：accept") "checklist counts (carried+new) accepted when issues are resolved"
[IO.File]::WriteAllText((Join-Path $dr "worklog-v9.md"), "未改动：[@zzz] 与 {{res:zzz}}`n", $enc)
Ok ((PT @("--project","demo","report")) -notmatch "不在表中 [1-9]") "report ignores worklogs and versions"
# refinement rule: regressions found in review (Fatal down but Major up, bad counts, dimension mismatch)
$dr2 = Join-Path $v12 "01-Research-Projects\demo2\paper"
New-Item -ItemType Directory -Force $dr2 | Out-Null
[IO.File]::WriteAllText((Join-Path $dr2 "draft.md"), "draft`n", $enc)
$null = PT @("--project","demo2","refine","start",(Join-Path $dr2 "draft.md"))
foreach ($n in "v1","v2","v3") { Copy-Item (Join-Path $dr2 "versions\v0.md") (Join-Path $dr2 "versions\$n.md") }
Ok ((PT @("--project","demo2","refine","record","--version","v0","--fatal","2","--major","2","--scores","a=5,b=5")) -match "baseline") "demo2 baseline recorded"
Ok ((PT @("--project","demo2","refine","record","--version","v1","--carried-fatal","1","--carried-major","3","--scores","a=5,b=5")) -match "不能超过基线") "carried above baseline is refused"
Ok ((PT @("--project","demo2","refine","record","--version","v1","--carried-fatal","1","--carried-major","2","--new-major","-1","--scores","a=5,b=5")) -match "不能为负") "negative count is refused"
Ok ((PT @("--project","demo2","refine","record","--version","v1","--fatal","1","--major","1","--carried-fatal","0","--carried-major","0")) -match "只能二选一") "direct and checklist counts together are refused"
$o = PT @("--project","demo2","refine","record","--version","v1","--carried-fatal","1","--carried-major","2","--new-major","3","--scores","a=5,b=5")
Ok ($o -match "v1：revert") "Fatal down but Major up -> revert"
$o = PT @("--project","demo2","refine","record","--version","v2","--carried-fatal","2","--carried-major","1","--scores","a=5")
Ok ($o -match "v2：revert" -and $o -match "评分维度不一致") "missing score dimension -> revert (cannot compare)"
[IO.File]::WriteAllText((Join-Path $dr2 "versions\v3.md"), "新增引用 [@nobody2000]`n", $enc)
$o = PT @("--project","demo2","refine","record","--version","v3","--carried-fatal","1","--carried-major","1","--scores","a=5,b=5")
Ok ($o -match "rc=1" -and $o -match "新增的引文没有通过核验" -and $o -match "nobody2000") "refine record refuses a version that adds an unverified citation"
[IO.File]::WriteAllText((Join-Path $dr2 "final.md"), "终稿引用 [@author2009]`n", $enc)
Ok ((PT @("--project","demo2","refine","status")) -match "没有经过复评") "refine status warns when final.md citations differ from the adopted version"
# ARS-inspired L3 claim-source alignment & locator anchors
Ok ((PT @("cite","add","--key","loc1","--title","Tax Salience","--locator","p.112, Table 3","--claim-scope","US state panel","--offline")) -match "unverified") "cite add accepts --locator and --claim-scope"
$o_claim = PT @("claim","check",$d1)
Ok ($o_claim -match "anchorless" -and $o_claim -match "缺少 <!-- claim:") "claim check flags anchorless citation and untagged result block"
Ok ((PT @("claim","check",$d1,"--strict")) -match "rc=1") "claim check --strict fails on anchorless citation"
[IO.File]::WriteAllText((Join-Path $dr "outline.md"), "| C1 | 税收征管强化与逃税率负相关 | 相关 | ATT | {{res:t2.DID.coef}} | 仅相关性 | 样本期短 |`n", $enc)
$d3 = Join-Path $dr "aligned.md"
[IO.File]::WriteAllText($d3, "<!-- claim: C1 -->`n研究发现系数为 {{res:t2.DID.coef:3}} [@loc1]。`n", $enc)
Ok ((PT @("claim","check",$d3,"--strict")) -match "rc=0") "claim check --strict passes with locator and aligned causal wording"
$d4 = Join-Path $dr "overstated.md"
[IO.File]::WriteAllText($d4, "<!-- claim: C1 -->`n税收征管强化显著降低了逃税率 {{res:t2.DID.coef:3}} [@loc1]。`n", $enc)
Ok ((PT @("claim","check",$d4,"--strict")) -match "rc=1" -and (PT @("claim","check",$d4,"--strict")) -match "OVERSTATED") "claim check --strict flags causal verb overstatement against outline"
$rv = [IO.File]::ReadAllText((Join-Path $dr2 "reviews.json"), $enc) | ConvertFrom-Json
Ok ($rv.rounds[0].method -eq "direct" -and $rv.rounds[1].method -eq "checklist" -and $rv.rounds[1].carried.major -eq 2 -and $rv.current -eq "v0") "method labels recorded; reverts keep v0 as current"
# protection + hook
function G2([string]$Tool, [hashtable]$In) { $ErrorActionPreference = "Continue"
    $json = @{tool_name=$Tool; tool_input=$In; cwd=$v12} | ConvertTo-Json -Depth 5 -Compress
    $out = $json | & $py (Join-Path $v12 ".claude\hooks\orchestrator_guard.py") 2>$null; return "$(($out -join ' '))|rc=$(HookRc $out $LASTEXITCODE)" }
Ok ((G2 "Write" @{file_path=(Join-Path $v12 "Meta\citation-map.json")}) -match "rc=ask") "direct write of citation-map.json blocked"
Ok ((G2 "Edit" @{file_path=(Join-Path $v12 "Meta\results-ledger.json")}) -match "rc=ask") "direct edit of results-ledger.json blocked"
Ok ((G2 "Bash" @{command="python .claude/scripts/paper_tools.py cite confirm --key a --note x"}) -match "rc=ask") "cite confirm via Bash is blocked (exit 2)"
Ok ((G2 "Bash" @{command="python .claude/scripts/paper_tools.py results confirm --id r --note x"}) -match "rc=ask" -and (G2 "Bash" @{command="python .claude/scripts/paper_tools.py results waive --id r --reason x"}) -match "rc=ask") "results confirm / waive via Bash are blocked (exit 2)"
Ok ((G2 "Bash" @{command="python .claude/scripts/paper_tools.py results verify --all --rerun --yes"}) -notmatch "rc=ask" -and (G2 "Bash" @{command="python .claude/scripts/paper_tools.py results verify --all"}) -notmatch "rc=ask") "results verify --rerun --yes is no longer prompted"
Ok ((G2 "Bash" @{command="python .claude/scripts/paper_tools.py cite zotero-note k --user 1 --yes"}) -match "rc=ask") "zotero-note --yes (write to Zotero) is blocked (exit 2)"
Ok (-not ((G2 "Bash" @{command="python .claude/scripts/paper_tools.py cite zotero-note k --user 1"}) -match "rc=ask")) "zotero-note preview (no --yes) is not blocked"
Ok ((G2 "Bash" @{command="python .claude/scripts/paper_tools.py cite list"}) -match "^\|rc=0") "cite list not prompted"
Ok ((G2 "Bash" @{command="zotero-cli --json add doi 10.1/x"}) -match "rc=ask" -and (G2 "PowerShell" @{command="~/.local/bin/zotero-cli.exe notes create --item-key A --text t"}) -match "rc=ask" -and (G2 "Bash" @{command="zotero-cli ann batch --file p --dry-run && zotero-cli ann batch --file p"}) -match "rc=ask" -and (G2 "Bash" @{command="zotero-mcp authorize-local"}) -match "rc=ask") "zotero-cli library writes and authorize-local ask"
Ok ((G2 "Bash" @{command="zotero-cli --json search tax -n 5"}) -match "^\|rc=0" -and (G2 "Bash" @{command="zotero-cli notes list --item-key A; zotero-cli annotations batch --file p --dry-run"}) -match "^\|rc=0") "zotero-cli reads and dry runs are not prompted"
$zHint = & $py -X utf8 -c "import sys; sys.path.insert(0, sys.argv[1]); import routing_hint as r; print(r.zotero_hint('zotero'))" (Join-Path $v12 ".claude\hooks")
Ok (($zHint -join " ") -match "zotero-cli --json") "zotero routing hint names the optional zotero-cli read path"
Ok ((Test-Path (Join-Path $v12 "Templates\causal\did_standard.R")) -and (Test-Path (Join-Path $v12 ".claude\skills\causal-inference-audit\references\design-playbook.md"))) "causal design playbook and templates are installed"
$dPy = "import sys; sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, sys.argv[1]); import routing_hint as r; a = r.design_hint(chr(0x8fde)+chr(0x7eed)+'DID stata'); b = r.design_hint('use rdrobust in stata'); c = r.design_hint('R&D spending'); d = r.design_hint('staggered DID reghdfe'); print(int('design-playbook.md' in a and 'did_continuous.R' in a and 'did_standard' not in a and 'rd.do' in b and 'rd.R' not in b and c == '' and 'did_staggered.do' in d))"
Ok ((& $py -X utf8 -c $dPy (Join-Path $v12 ".claude\hooks")) -eq "1") "design hint names the playbook and the templates matching the design and language"
function VP([string]$File) { $ErrorActionPreference = "Continue"
    $json = @{tool_name="Write"; tool_input=@{file_path=$File}; cwd=$v12} | ConvertTo-Json -Depth 5 -Compress
    $out = $json | & $py (Join-Path $v12 ".claude\hooks\validate_paper.py") 2>&1; return "$(($out -join ' '))|rc=$LASTEXITCODE" }
Ok ((VP $d2) -match "rc=2" -and (VP $d2) -match "nobody2000") "validate_paper warns on unknown citation key in a draft"
Ok ((VP $d1) -match "rc=0") "validate_paper silent on a clean draft"
Ok ((VP (Join-Path $v12 "Meta\note.md")) -match "rc=0") "validate_paper ignores non-paper files"
$dNeg = Join-Path (Split-Path $d1) "neg.md"; [IO.File]::WriteAllText($dNeg, "支出减少-100元。", $enc)
Ok ((VP $dNeg) -match "rc=2") "validate_paper flags a double minus right after the draft is written"
Remove-Item $dNeg
# stage definitions
$cfg = [IO.File]::ReadAllText((Join-Path $v12 ".claude\pipeline-stages.json"), $enc) | ConvertFrom-Json
Ok (($cfg.stages.id -join ",") -eq "S1,S2,S3,S4,S5,S6,S7,S8,S9,S10,S11,S12") "stages S1..S12 defined"
# stage S10 verify uses the citation check
$orc12 = Join-Path $v12 ".claude\scripts\orchestrator.py"
function O12([string[]]$A) { $ErrorActionPreference = "Continue"; $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { $o = ((& $py -X utf8 $orc12 --vault $v12 @A 2>&1) -join "`n"); return "$o|rc=$LASTEXITCODE" } finally { [Console]::OutputEncoding = $prev } }
$null = O12 @("init","01-Research-Projects\demo")
$stFile = Join-Path $v12 "01-Research-Projects\demo\STATE.json"
$stj = [IO.File]::ReadAllText($stFile, $enc) | ConvertFrom-Json
$stj.stage = "S10"; $stj.stages.S10.status = "in_progress"; foreach ($i in 1..9) { $stj.stages."S$i".status = "passed" }
[IO.File]::WriteAllText($stFile, ($stj | ConvertTo-Json -Depth 8), $enc)
$null = O12 @("artifact","01-Research-Projects\demo\paper\bad.md")
Ok ((O12 @("verify")) -match "不在引文表中|rc=1") "S10 verify fails for a draft with unknown citation key"
# routing
Ok ((Hint "把大纲写成论文初稿") -match "paper-draft") "routing: draft request -> paper-draft"
Ok ((Hint "各节改完了，帮我做一次全文统稿") -match "paper-refine") "routing: 统稿 -> paper-refine"
Ok ((Hint "帮我重写引言") -match "paper-draft") "routing: rewrite the introduction -> paper-draft"
$wr = Join-Path $payload ".claude\skills\paper-draft\references"
Ok (@("intro.md","abstract.md","theory.md","empirics.md" | Where-Object { -not (Test-Path (Join-Path $wr $_)) }).Count -eq 0 -and (Test-Path (Join-Path $payload ".claude\skills\paper-refine\references\integration.md"))) "section writing guides and the integration guide exist"
$wsk = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-draft\SKILL.md"), $enc) + [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-refine\SKILL.md"), $enc)
Ok ($wsk -match "intro\.md" -and $wsk -match "abstract\.md" -and $wsk -match "theory\.md" -and $wsk -match "empirics\.md" -and $wsk -match "integration\.md") "paper-draft and paper-refine point to the section guides and the integration guide"
Ok ((Hint "写论文大纲和主张清单") -match "paper-outline") "routing: outline request -> paper-outline"
Ok ((Hint "按审稿意见修改稿件") -match "paper-refine") "routing: revise request -> paper-refine"
# agy build includes new pieces
Ok ((Test-Path (Join-Path $v12 ".agents\skills\paper-draft\SKILL.md")) -and (Test-Path (Join-Path $v12 ".agents\agents\paper-writer-agent.md"))) "agy gets paper skills and agent"
Ok ((Get-Item (Join-Path $v12 "AGENTS.md")).Length -le $man0.agents_md_limit) "AGENTS.md still within manifest.agents_md_limit"

}
if (Begin-Sec "12m" "folder map + wikilink map") {
# two maps, embedded in CLAUDE.local.md and AGENTS.md
New-PaperVault
$lintPy = Join-Path $v12 ".claude\scripts\wiki_lint.py"
$builderPy = Join-Path $pkg "tools\build_platform.py"
function LM([string[]]$A) { $ErrorActionPreference = "Continue"; return ((& $py -X utf8 $lintPy @A 2>&1) -join "`n") + "|rc=$LASTEXITCODE" }
Ok ((Test-Path (Join-Path $v12 "Meta\folder-map.md")) -and (Test-Path (Join-Path $v12 "Meta\link-map.md"))) "install generates folder-map and link-map"
$cb = MapBlock (Join-Path $v12 "CLAUDE.local.md"); $ab = MapBlock (Join-Path $v12 "AGENTS.md")
Ok ($cb -match "文件夹地图" -and $cb -match "双链地图" -and $cb -notmatch "尚未生成") "CLAUDE.local.md carries both maps (generated, not placeholder)"
Ok ($cb.Length -gt 0 -and $cb -eq $ab) "AGENTS.md carries the identical map block"
$lit = Join-Path $v12 "02-Literature"; $legacy = Join-Path $v12 "00-Inbox\old-tax"
New-Item -ItemType Directory -Force $legacy | Out-Null
[IO.File]::WriteAllText((Join-Path $lit "alpha.md"), "---`ntype: literature`n---`n链接 [[beta]] 与 [[ghost]] 与 [[图.base]]`n", $enc)
[IO.File]::WriteAllText((Join-Path $lit "beta.md"), "---`ntype: literature`n---`n回链 [[alpha]]`n", $enc)
[IO.File]::WriteAllText((Join-Path $legacy "law1.md"), "旧税法 [[alpha]] [[law2]]`n", $enc)
[IO.File]::WriteAllText((Join-Path $legacy "law2.md"), "旧税法二`n", $enc)
$r1 = LM @("map","--vault",$v12)
$lm = [IO.File]::ReadAllText((Join-Path $v12 "Meta\link-map.md"), $enc)
Ok ($r1 -match "link-map.md: written" -and $lm -match "alpha" -and $lm -match "beta") "map: research pages enter the wikilink graph"
Ok ($lm -match "ghost" -and $lm -notmatch "图\.base") "map: broken link listed; non-page link (.base) ignored"
$adj = [regex]::Match($lm, "(?s)## 邻接表.*?## 无入链页").Value
Ok ($lm -match "旧资料" -and $lm -match "00-Inbox" -and $adj -notmatch "law1" -and $adj -notmatch "law2") "map: legacy notes summarised per folder, not in the graph"
$ab2 = MapBlock (Join-Path $v12 "AGENTS.md")
Ok ($ab2 -match "alpha" -and $ab2 -eq (MapBlock (Join-Path $v12 "CLAUDE.local.md")) -and $ab2 -ne $ab) "map: compact block refreshed in both files and still identical"
$r2 = LM @("map","--vault",$v12)
Ok ($r2 -notmatch "written|updated|drift" -and $r2 -match "rc=0") "map: second run changes nothing (deterministic)"
Ok ((LM @("map","--vault",$v12,"--check")) -match "rc=0") "map --check: no drift right after generating"
[IO.File]::WriteAllText((Join-Path $lit "gamma.md"), "---`ntype: literature`n---`n[[alpha]]`n", $enc)
Ok ((LM @("map","--vault",$v12,"--check")) -match "drift.*rc=1|rc=1") "map --check: drift after a new note"
$null = LM @("map","--vault",$v12)
Ok ((Get-Item (Join-Path $v12 "AGENTS.md")).Length -le $man0.agents_md_limit) "AGENTS.md within manifest.agents_md_limit after map refresh"
Ok ((& $py -X utf8 $builderPy sync-vault $v12 --check 2>&1) -match "in-sync") "sync-vault --check: AGENTS.md block still in sync with CLAUDE.local.md after map"
# map target: CLAUDE.local.md; a researcher's CLAUDE.md is never touched; a legacy vault whose markers sit in CLAUDE.md still works
$vg = New-Vault; Run-Install $vg | Out-Null
$researcherMd = "# 我自己的 CLAUDE`n不要动我`n"
[IO.File]::WriteAllText((Join-Path $vg "CLAUDE.md"), $researcherMd, $enc)
$mb0 = MapBlock (Join-Path $vg "CLAUDE.local.md")
[IO.File]::WriteAllText((Join-Path $vg "02-Literature\delta.md"), "---`ntype: literature`n---`n新页 delta`n", $enc)
$rg = (& $py -X utf8 (Join-Path $vg ".claude\scripts\wiki_lint.py") map --vault $vg 2>&1) -join "`n"
Ok ($rg -match "CLAUDE\.local\.md: updated" -and (MapBlock (Join-Path $vg "CLAUDE.local.md")) -ne $mb0 -and [IO.File]::ReadAllText((Join-Path $vg "CLAUDE.md"), $enc) -ceq $researcherMd) "map writes the compact map into CLAUDE.local.md and leaves the researcher's CLAUDE.md alone"
$vh = New-Vault; Run-Install $vh | Out-Null
Move-Item -LiteralPath (Join-Path $vh "CLAUDE.local.md") -Destination (Join-Path $vh "CLAUDE.md")
$mh0 = MapBlock (Join-Path $vh "CLAUDE.md")
[IO.File]::WriteAllText((Join-Path $vh "02-Literature\delta.md"), "---`ntype: literature`n---`n新页 delta`n", $enc)
$rh = (& $py -X utf8 (Join-Path $vh ".claude\scripts\wiki_lint.py") map --vault $vh 2>&1) -join "`n"
Ok ($rh -match "CLAUDE\.md: updated" -and -not (Test-Path (Join-Path $vh "CLAUDE.local.md")) -and (MapBlock (Join-Path $vh "CLAUDE.md")) -ne $mh0) "map fallback: legacy vault with markers only in CLAUDE.md still refreshed"
New-Item -ItemType Directory -Force (Join-Path $v12 "06-Theories") | Out-Null
[IO.File]::WriteAllText((Join-Path $v12 "06-Theories\alpha.md"), "---`ntype: theory`n---`n同名页`n", $enc)
Ok ((LM @("lint","--vault",$v12)) -match "duplicate") "lint warns about duplicate page names"
Remove-Item (Join-Path $v12 "06-Theories\alpha.md") -Force

}
if (Begin-Sec "12f" "manuscript format, lint, diff, build") {
New-PaperVault
# table-prose sync ({{res:id:sig}}, significance wording) and manuscript layout (format check)
$sgCsv = Join-Path $v12 "03-Data\processed\sg.csv"; [IO.File]::WriteAllText($sgCsv, "row,m1,m2`ndid,0.1234***,0.05`nN,28002,28002`n", $enc)
$null = PT @("results","import","03-Data\processed\sg.csv","--prefix","sg")
$sgD = Join-Path $dr "sg.md"; $sgOut = Join-Path $v12 "_erc-tmp\sg.rendered.md"
[IO.File]::WriteAllText($sgD, "系数为 {{res:sg.did.m1:3}}，{{res:sg.did.m1:sig}}。第(2)列{{res:sg.did.m2:sig}}。`n", $enc)
$o = PT @("results","render",$sgD); $sgTxt = if (Test-Path $sgOut) { [IO.File]::ReadAllText($sgOut, $enc) } else { "" }
Ok ($o -match "rc=0" -and $sgTxt -match "系数为 0\.123，在1%水平上显著。第\(2\)列不显著。") "results render: :sig gives the significance level and a formatted starred value drops its stars"
[IO.File]::WriteAllText($sgD, "系数为 {{res:sg.did.m2:3}}，未在10%水平上显著。大小企业系数为 {{res:sg.did.m1:3}}，组间差异在10%水平上显著。`n", $enc)
Ok ((PT @("results","check",$sgD)) -match "错误 0") "results check does not block negated wording or a level that belongs to a group difference"
[IO.File]::WriteAllText((Join-Path $v12 "03-Data\processed\sp.csv"), "row,m1`ndid,0.01`n", $enc); $null = PT @("results","import","03-Data\processed\sp.csv","--prefix","sp","--stars")
[IO.File]::WriteAllText($sgD, "安慰剂系数{{res:sp.did.m1:sig}}。`n", $enc)
Ok ((PT @("results","check",$sgD)) -match "错误 0") "results import --stars: an all-insignificant table still resolves :sig"
$null = PT @("results","register","--id","sgx","--value","0.5","--no-source-reason","hand")
[IO.File]::WriteAllText($sgD, "效应{{res:sgx:sig}}。`n", $enc)
Ok ((PT @("results","check",$sgD)) -match "无法判定显著性.*[\s\S]*rc=1" -and (PT @("results","render",$sgD)) -match "rc=1") "results check/render refuse :sig when significance cannot be determined"
[IO.File]::WriteAllText($sgD, "系数为 {{res:sg.did.m1:3}}，在1%的显著性水平上显著，样本量为 {{res:sg.N.m1:c0}}。`n", $enc)
$sgOk = PT @("results","check",$sgD); Ok ($sgOk -match "错误 0，警告 0") "results check accepts matching significance wording (1% is not an unlinked number)"
[IO.File]::WriteAllText($sgCsv, "row,m1,m2`ndid,-0.0234,0.05**`nN,28002,28002`n", $enc)
$o = PT @("results","refresh","--prefix","sg")
Ok ($o -match "符号反转】【显著性变化】；核对正文解释：.*sg\.md:1") "results refresh flags sign flips and significance changes with the draft lines to re-read"
Ok ((PT @("results","check",$sgD)) -match "与登记值不符[\s\S]*rc=1") "results check fails when the table changed and the prose still claims the old significance"
[IO.File]::WriteAllText($sgCsv, "row,m1,m2`ndid,-0.0234*,0.05**`nN,28002,28002`n", $enc)
Ok ((PT @("results","verify","--prefix","sg.did.m1")) -match "different 1") "results verify treats a change of stars as different"
Ok ((Hook "validate_paper.py" @{cwd=$v12; tool_input=@{file_path=$sgD}}) -eq 0) "validate_paper hook accepts :c0 / :sig placeholders"
$fmD = Join-Path $dr "fm.md"
[IO.File]::WriteAllText($fmD, "---`ntype: x`n---`n# 征管强化能否提高税负？`n## 一、引言`n正文。`n`n---`n`n## 二、制度背景`n## 三、文献评述与理论模型`n## 四、研究设计`n### （一）数据来源：上市公司与税收调查数据`n## 五、实证结果与分析`n### （一）基准回归结果`n表 2 第(1)列见 [@zh1]。`n`n| a | b |`n|---|---|`n| 1 | 2 |`n`n注：括号内为聚类稳健标准误。***、**、*分别表示1%、5%、10%的显著性水平。`n`n## 六、结论与政策`n", $enc)
Ok ((PT @("format","check",$fmD)) -match "错误 0，警告 0") "format check is silent on a well-formed six-part manuscript"
[IO.File]::WriteAllText($fmD, "## 一、引言`r`n## 基准结果表明征管强化提高了税负。`r`n这一段正文会变成标题`r`n---`r`n## 五、实证结果`r`n## 研究设计`r`n系数为 0.12***（这是一个没有必要的括号解释）。`r`n", $enc)
$o = PT @("format","check",$fmD)
Ok ($o -match "rc=1" -and $o -match "fm\.md:2 正文疑似误排为标题" -and $o -match "fm\.md:4 上一行正文会被当成标题") "format check: prose set as an ATX or setext heading is an error (CRLF)"
Ok ($o -notmatch "括号解释" -and $o -match "fm\.md:7 正文出现显著性星号" -and $o -notmatch "六部分") "format check: stars in prose are an error; brackets and section order are left to the writer"
$fmX = Join-Path $dr "fm.docx"
$mkX = "import sys, zipfile; z = zipfile.ZipFile(sys.argv[1], 'w'); z.writestr('word/document.xml', '<w:document><w:body><w:p><w:r><w:t>' + sys.argv[2] + '</w:t></w:r></w:p></w:body></w:document>'); z.close()"
& $py -X utf8 -c $mkX $fmX "注：表中为描述统计；、、分别表示1%、5%、10%的显著性水平（下同）。"
$o = PT @("format","check",$fmX)
& $py -X utf8 -c $mkX $fmX "注：表中为描述统计；***、**、*分别表示1%、5%、10%的显著性水平（下同）。"
$o2 = PT @("format","check",$fmX); [IO.File]::WriteAllText($fmX, "x", $enc); $o3 = PT @("format","check",$fmX)
Ok ($o -match "星号丢失" -and $o -match "rc=1" -and $o2 -match "错误 0，" -and $o3 -match "读不出 docx 正文[\s\S]*rc=0") "format check on an exported docx: a legend whose stars were swallowed is an error; an unreadable docx only warns"
# manuscript lint / diff / build
$lnB = Join-Path $dr "lint-bad.md"; $lnG = Join-Path $dr "lint-good.md"
[IO.File]::WriteAllText($lnB, "本文称为" + [char]34 + "保基本" + [char]34 + "，支出减少-100元。⟦问：出处⟧`n`n注：、、分别表示1%、5%、10%的显著性水平。`n", $enc)
[IO.File]::WriteAllText($lnG, "本文称为" + [char]0x201C + "保基本" + [char]0x201D + "，支出减少100元，标准误聚类到城市。`n`n注：***、**、*分别表示1%、5%、10%的显著性水平。`n", $enc)
$o = PT @("lint",$lnB); $o2 = PT @("lint",$lnG)
Ok ($o -match "星号丢失" -and $o -match "直引号" -and $o -match "双重负号" -and $o -match "残留 ⟦" -and $o -match "rc=1" -and $o2 -match "错误 0，" -and $o2 -notmatch "标准误") "lint: lost legend stars, straight quotes, double minus and ⟦ marks are errors; a clean draft and a method mention of 标准误 pass"
$dfA = Join-Path $dr "diff-a.md"; $dfB = Join-Path $dr "diff-b.md"
[IO.File]::WriteAllText($dfA, "系数为0.12。⟦问：核对⟧`n`n| 变量 | 系数 |`n|---|---|`n| X | 0.12 |`n`n## 参考文献`n`n张三：《甲》，2019。`n`n李四：《乙》，2020。`n", $enc)
[IO.File]::WriteAllText($dfB, "系数为-0.12。`n`n| 变量 | 系数 |`n|---|---|`n| X | 0.15 |`n`n## 参考文献`n`n张三：《甲》，2019。`n", $enc)
$o = PT @("diff",$dfA,$dfB); $o2 = PT @("diff",$dfA,$dfA)
Ok ($o -match "表格行变了" -and $o -match "参考文献少了" -and $o -match "换号或取绝对值" -and $o -match "标记删除不等于已核实" -and $o -match "rc=1" -and $o2 -match "比对：0 处[\s\S]*rc=0") "diff: changed table cell, dropped reference, sign flip and removed ⟦问 marks are reported; identical drafts pass"
if (Get-Command pandoc -ErrorAction SilentlyContinue) {
    $bdS = Join-Path $dr "build-src.md"; $bdX = Join-Path $dr "build-out.docx"
    [IO.File]::WriteAllText($bdS, "---`ntitle: t`n---`n`n正文。<!-- claim: C1 -->`n`n| 变量 | (1) |`n|---|---|`n| X | 0.5***<br>(0.1) |`n`n注：***、**、*分别表示1%、5%、10%的显著性水平。`n", $enc)
    $o = PT @("build",$bdS,"-o",$bdX)
    $chk = "import sys,zipfile,re; t=re.sub('<[^>]+>','',zipfile.ZipFile(sys.argv[1]).read('word/document.xml').decode('utf-8')); print('ok' if '***\u3001**\u3001*\u5206\u522b\u8868\u793a' in t and '0.5***' in t and 'claim' not in t and '<br>' not in t else 'bad')"
    $xml = if (Test-Path $bdX) { & $py -X utf8 -c $chk $bdX } else { "" }
    Ok ($o -match "rc=0" -and ($xml -join "") -eq "ok") "build: one command to docx keeps legend and cell stars, drops comments, splits <br> cells, then lints"
    $script:optional++
    $syA = Join-Path $dr "sync.md"; $syX = Join-Path $dr "sync.docx"; $syY = Join-Path $dr "sync-edit.docx"
    [IO.File]::WriteAllText($syA, "---`ntitle: t`n---`n`n# 一、引言`n`n**摘要：**旧句。<!-- claim: C1 -->`n`n| 变量 | (1) |`n|---|---|`n| X | 0.5 |`n`n第二段不变。`n", $enc)
    $null = PT @("build",$syA,"-o",$syX); $o0 = PT @("sync",$syX,$syA)
    $edit = "import sys,zipfile; zi=zipfile.ZipFile(sys.argv[1]); zo=zipfile.ZipFile(sys.argv[2],'w')`nfor i in zi.infolist(): zo.writestr(i, zi.read(i).decode('utf-8').replace('\u65e7\u53e5','\u65b0\u53e5').encode('utf-8') if i.filename=='word/document.xml' else zi.read(i))`nzo.close()"
    & $py -X utf8 -c $edit $syX $syY; $o = PT @("sync",$syY,$syA); $md = [IO.File]::ReadAllText($syA, $enc)
    Ok ($o0 -match "无需同步" -and $o -match "已同步 1 段" -and $md -match "\*\*摘要：\*\*新句。<!-- claim: C1 -->" -and $md -match "\| X \| 0\.5 \|" -and $md -match "# 一、引言" -and @(Get-ChildItem (Join-Path $dr "versions") -Filter "sync-*-before-sync.md").Count -ge 1) "sync: a prose edit made in Word flows back into the markdown source; labels, comments, headings and tables are kept, the old source is backed up"
    $script:optional++
    $syZ = Join-Path $dr "sync-track.docx"
    $trk = @'
import sys,zipfile
src='\u4e0d\u53d8'; new='\u5df2\u6539'
rep=('</w:t></w:r><w:del w:id=@91@ w:author=@r@><w:r><w:delText>'+src+'</w:delText></w:r></w:del><w:ins w:id=@92@ w:author=@r@><w:r><w:t>'+new+'</w:t></w:r></w:ins><w:r><w:t>').replace('@',chr(39))
zi=zipfile.ZipFile(sys.argv[1]); zo=zipfile.ZipFile(sys.argv[2],'w')
for i in zi.infolist(): zo.writestr(i, zi.read(i).decode('utf-8').replace(src,rep).encode('utf-8') if i.filename=='word/document.xml' else zi.read(i))
zo.close()
'@
    & $py -X utf8 -c $trk $syY $syZ; $o = PT @("sync",$syZ,$syA); $md = [IO.File]::ReadAllText($syA, $enc)
    Ok ($o -match "rc=0" -and $md -match "第二段已改。" -and $md -notmatch "第二段不变") "sync: tracked changes in Word are synced as if accepted (deleted text dropped, inserted text kept)"
    $script:optional++
}
$fmC = "import sys; sys.path.insert(0, sys.argv[1]); import paper_tools as p; print(len(p.stage_check(sys.argv[2], 'format_clean', [sys.argv[3]])))"
Ok (((& $py -X utf8 -c $fmC (Split-Path $pt) $v12 $fmD) -join "") -eq "3") "stage check format_clean blocks on errors, not on warnings"
[IO.File]::WriteAllText($fmD, "系数为 0.12（在1%水平上显著）。甲[^1]乙[^3]——丙→丁：戊。`n`n[^1]: 注一`n`n[^1]: 注二`n", $enc)
$o = PT @("format","check",$fmD)
Ok ($o -match "不用括号写显著性" -and $o -match "\[\^1\] 重复定义" -and $o -match "\[\^3\] 没有注文" -and $o -match "未按出现顺序" -and $o -match "fm\.md:1 正文不用.→" -and $o -notmatch "破折号") "format check: bracketed significance and broken footnotes are errors; → in prose is an error, the dash is left to the writer"
[IO.File]::WriteAllText($fmD, "# 题`n## 引言`n既有研究[6–8]与Browning等[8, 16]、[17, 6]。`n", $enc)
Ok ((PT @("format","check",$fmD)) -match "fm\.md:3 正文用编号引文 \[6–8\]（共 3 处）[\s\S]*rc=1") "format check: numbered citations in prose are an error"
[IO.File]::WriteAllText($fmD, "---`ncitation_style: numeric`n---`n既有研究[6–8]。`n", $enc)
Ok ((PT @("format","check",$fmD)) -match "错误 0，") "format check: citation_style: numeric allows numbered citations"
[IO.File]::WriteAllText($fmD, "# 题`n取值区间[1,5]、[0,1]、[-0.02, 0.05]，见[1](http://x)和[^1]，代码 ~a[3]~，Deaton和Paxson（1998）与（陈卫、杨晓燑和刘金菊等，2026，第3章）。`n`n[^1]: 注`n`n| 甲[4] |`n|---|`n`n## 参考文献`n[1] 陈卫.`n".Replace("~", [string][char]96), $enc)
$o = PT @("format","check",$fmD); Ok ($o -match "错误 0，" -and $o -notmatch "括号解释") "format check: intervals, links, notes, code, tables, reference lists and author-year brackets are not flagged"
[IO.File]::WriteAllText($fmD, "# 题`n## 三、理论模型（基准设定）`n## 四、研究设计——数据与变量`n[^1]句首脚注。本节讨论征管强化→税负上升，上一节与第五节同理。`n节约成本是企业的重要环节，季节因素与以下节选不受影响[^2]。`n`n| 征管→税负 | 本节 |`n|---|---|`n`n注：*** p<0.01，** p<0.05。`n`n注：括号内为聚类稳健标准误。***、**、*分别表示1%、5%、10%的显著性水平。`n`n[^1]: 注一`n`n[^2]: 注二`n`n## 参考文献`n陈卫. 人口研究[J]. 2020.`n杨晓. 经济研究[J]. 2021.`n`n[3] 甲[J]. 2020. [4] 乙[J]. 2021.`n`n[5] 丙[J]. 2022.`n", $enc)
$o = PT @("format","check",$fmD)
Ok ($o -match "fm\.md:2 小标题不用括号" -and $o -notmatch "fm\.md:3 ") "format check: brackets in headings are an error; a dash heading passes"
Ok ($o -match "fm\.md:4 脚注标记不放在句首" -and $o -notmatch "fm\.md:5 ") "format check: footnote mark at line start is an error; mid-sentence mark passes"
Ok ($o -match "fm\.md:4 正文不用.→" -and $o -notmatch "fm\.md:7 ") "format check: → in prose is an error, not in table rows"
Ok ($o -match "fm\.md:4 不用.本节、上一节、第五节.") "format check: 本节/上一节/第N节 are errors; 节约/环节/季节/以下节选 are not"
Ok ($o -match "fm\.md:10 表注的显著性说明统一" -and $o -notmatch "fm\.md:12 ") "format check: non-canonical table-note legend is an error; the canonical sentence passes"
Ok ($o -match "fm\.md:20 参考文献每条单独成段" -and $o -match "fm\.md:22 一行含 2 条参考文献" -and $o -notmatch "fm\.md:24 " -and $o -match "rc=1") "format check: merged or crammed reference entries are errors; separated entries pass"
$stdN = "***、**、*分别表示1%、5%、10%的显著性水平。"; $nxtN = "***、**、*分别表示1%、5%、10%的显著性水平（下同）。"; $tb = "| a | b |`n|---|---|`n| 1 | 2 |`n`n"
[IO.File]::WriteAllText($fmD, "# 题`n## 五、实证`n表 2 第(1)列见。`n`n${tb}注：${stdN}`n`n${tb}注：${stdN}`n", $enc)
$o = PT @("format","check",$fmD); Ok ($o -match "fm\.md:15 表注显著性说明只在首次出现时写一次" -and $o -notmatch "fm\.md:9 表注" -and $o -match "rc=1") "format check: a repeated significance legend is an error, the first one is not"
[IO.File]::WriteAllText($fmD, "# 题`n## 五、实证`n表 2 第(1)列见。`n`n${tb}注：${nxtN}`n`n${tb}注：括号内为聚类稳健标准误。`n", $enc)
Ok ((PT @("format","check",$fmD)) -match "错误 0，警告 0") "format check: a first legend with （下同） and later notes without it are clean"
[IO.File]::WriteAllText($fmD, "# 题`n## 五、实证`n表 2 第(1)列见。`n`n${tb}注：（1）资料来源：某数据库，2010—2020年。（2）括号内为聚类到企业层面的稳健标准误。（3）${nxtN}`n", $enc)
Ok ((PT @("format","check",$fmD)) -match "错误 0，警告 0") "format check: an itemized note （1）资料来源…（3）legend is clean"
[IO.File]::WriteAllText($fmD, "# 题`n## 五、实证`n表 2 第(1)列见。`n`n${tb}注：${stdN}`n`n${tb}注：括号内为聚类稳健标准误。`n", $enc)
$o = PT @("format","check",$fmD); Ok ($o -match "fm\.md:9 首个表注显著性说明没有" -and $o -match "错误 0，警告 1") "format check: a first legend without （下同） before another table note is a warning"
[IO.File]::WriteAllText($fmD, "# 题`n## 五、实证`n表 2 第(1)列见。`n`n${tb}注：括号内为聚类稳健标准误（下同）。${nxtN}`n`n${tb}注：括号内为聚类稳健标准误。`n`n${tb}注：括号内为95%置信区间。`n", $enc)
$o = PT @("format","check",$fmD); Ok ($o -match "fm\.md:15 括号说明与首个表注相同" -and $o -match "错误 0，警告 1") "format check: a repeated bracket explanation is a warning; a different one is not"
[IO.File]::WriteAllText($fmD, "# 题`n## 一、引言`n政策使税负提高，在1%水平上显著。`n`n## 五、实证`n表 2 第(1)列的系数在1%水平上显著。`n`n## 六、机制`n机制变量在5%水平上显著。`n", $enc)
$o = PT @("format","check",$fmD); Ok ($o -match "fm\.md:3 此段写了" -and $o -match "fm\.md:9 此段写了" -and $o -notmatch "fm\.md:6 " -and $o -match "错误 0") "format check: significance-level wording warns in the introduction or a paragraph citing no table, not where a table is explained"
Remove-Item -LiteralPath $sgD, $fmD, $sgOut -Force -ErrorAction SilentlyContinue
$tjP = ".claude\skills\paper-draft\references\top-journal-writing.md"
$ecT = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\econometric-analysis\SKILL.md"), $enc)
Ok ((Test-Path (Join-Path $v12 $tjP)) -and (Test-Path (Join-Path $v12 ($tjP -replace '^\.claude','.agents'))) -and $ecT -match "软件分工" -and $ecT -match "优先用 Python（pandas") "top-journal writing spec is installed on both platforms; software split and who runs what are declared"

# 12e. archived raw-data diagnostics: diagnose once, reuse until the file changes
$dgD = Join-Path $v12 "03-Data\raw\dg.csv"; $dgR = Join-Path $v12 "03-Data\metadata\dg.md"; New-Item -ItemType Directory -Force (Split-Path $dgD), (Split-Path $dgR) | Out-Null
[IO.File]::WriteAllText($dgD, "id,x`n1,2`n", $enc); $dgA = @("data","record","03-Data/raw/dg.csv","--report","03-Data/metadata/dg.md","--scope","主键、缺失")
Ok ((PT @("data","status","03-Data/raw/dg.csv")) -match "未诊断[\s\S]*rc=1" -and (PT $dgA) -match "rc=1") "data status: undiagnosed file reported; data record needs a written report"
[IO.File]::WriteAllText($dgR, "主键唯一。`n", $enc); $null = PT $dgA; (Get-Item $dgD).LastWriteTime = (Get-Date).AddHours(-1)
Ok ((PT @("data","status","03-Data/raw/dg.csv")) -match "已诊断.*主键、缺失.*dg\.md[\s\S]*rc=0") "data status: archived diagnosis is reused (a new mtime with the same SHA256 stays fresh)"
[IO.File]::WriteAllText($dgD, "id,x`n1,3`n", $enc)
Ok ((PT @("data","status")) -match "已变化[\s\S]*rc=1") "data status: changed content asks for a new diagnosis"
Remove-Item -LiteralPath $dgD, $dgR -Force

}
if (Begin-Sec "12p" "polish, translation and quote evidence") {
New-PaperVault
# scan lists tells; check proves protected content is unchanged
$pd = Join-Path $v12 "01-Research-Projects\demo\paper"
New-Item -ItemType Directory -Force $pd | Out-Null
$orig = Join-Path $pd "p0.md"; $good = Join-Path $pd "p1.md"; $bad = Join-Path $pd "p2.md"
[IO.File]::WriteAllText($orig, "近年来，数字征管受到了广泛关注。本文证明了遵从提高 {{res:t1.coef}}，样本 3,936 家 [@a2020]。`n", $enc)
[IO.File]::WriteAllText($good, "数字征管能否改变遵从？本文发现遵从提高 {{res:t1.coef}}，样本 3,936 家 [@a2020]。`n", $enc)
[IO.File]::WriteAllText($bad, "数字征管能否改变遵从？本文发现遵从提高 {{res:t1.coef}}，样本 3,900 家 [@a2020]。`n", $enc)
Ok ((PT @("polish","scan",$orig)) -match "套话开头" -and (PT @("polish","scan",$orig)) -match "措辞强于证据") "polish scan flags a formulaic opener and an over-claiming verb"
Ok ((PT @("polish","check","--before",$orig,"--after",$good)) -match "通过") "polish check passes when only wording changed"
Ok ((PT @("polish","check","--before",$orig,"--after",$bad)) -match "正文数字" -and (PT @("polish","check","--before",$orig,"--after",$bad)) -match "rc=1") "polish check fails when a number changed"
$sg0 = Join-Path $pd "s0.md"; $sg1 = Join-Path $pd "s1.md"; $sg2 = Join-Path $pd "s2.md"
[IO.File]::WriteAllText($sg0, "系数为-0.45，覆盖2010-2020年。`n", $enc); [IO.File]::WriteAllText($sg1, "系数为0.45，覆盖2010-2020年。`n", $enc); [IO.File]::WriteAllText($sg2, "系数为-0.46，覆盖2010-2020年。`n", $enc)
Ok ((PT @("polish","check","--before",$sg0,"--after",$sg1)) -match "rc=1" -and (PT @("polish","check","--before",$sg0,"--after",$sg2)) -match "rc=1" -and (PT @("polish","check","--before",$sg0,"--after",$sg0)) -match "rc=0") "polish check catches a flipped sign and a number glued to Chinese text; year ranges are not signs"
[IO.File]::WriteAllText($orig, "本文参考Deaton和Paxson（1998）的方法，家庭规模缩小（陈卫等，2026；Smith et al., 2020），占比下降约一半。`n", $enc)
[IO.File]::WriteAllText($good, "家庭规模缩小（Smith et al., 2020），陈卫等（2026）也有讨论，占比下降约一半。方法参考(Deaton和Paxson, 1998)。`n", $enc)
[IO.File]::WriteAllText($bad, "本文参考Deaton和Paxson的方法[6]，家庭规模缩小（陈卫等，2026；Smith et al., 2020），占比被腰斩。`n", $enc)
Ok ((PT @("polish","check","--before",$orig,"--after",$good)) -match "通过") "polish check lets author-year citations move or change bracket style"
$o = PT @("polish","check","--before",$orig,"--after",$bad)
Ok ($o -match "引文丢失.*Paxson（1998）" -and $o -notmatch "引文丢失.*陈卫" -and $o -match "新增口语.*腰斩" -and $o -match "rc=1") "polish check reports lost author-year citations and new colloquial wording"
Ok ((PT @("polish","check","--before",$orig,"--after",$bad,"--citations-approved")) -match "引文丢失.*Paxson（1998）") "polish check --citations-approved still lists the citation change"
[IO.File]::WriteAllText($bad, "本文参考已有方法，家庭规模缩小（陈卫等，2026；Smith et al., 2020），占比下降约一半。`n", $enc)
Ok ((PT @("polish","check","--before",$orig,"--after",$bad)) -match "rc=1" -and (PT @("polish","check","--before",$orig,"--after",$bad,"--citations-approved")) -match "rc=0") "polish check passes a citation removal only when the researcher approved it"
[IO.File]::WriteAllText($bad, "占比腰斩并飙升，缺口被抹平。变量 a1116 待后续复核 [@a2020]。完美信息与完美共线不同。`n[@a2020; @b2021; @c2022; @d2023; @e2024] 讨论了这一问题。`n", $enc)
$o = PT @("polish","scan",$bad)
Ok ($o -match "口语夸张" -and $o -match "工作记录混入正文" -and $o -notmatch "文献堆砌") "polish scan flags colloquial and work-log wording, never asks to thin out citations"
[IO.File]::WriteAllText($bad, "完美信息与完美共线是两个概念 [@a2020]。`n", $enc)
Ok ((PT @("polish","scan",$bad)) -match "命中 0 处") "polish scan leaves technical terms and citation keys alone"
[IO.File]::WriteAllText($bad, "税负上升不是来自税率，而是来自征管。有研究表明企业会避税。底层逻辑在于赋能。This is crucial.`n", $enc)
$o = PT @("polish","scan",$bad); Ok ($o -match "「不是来自税率，而是」" -and $o -match "「有研究表明」" -and $o -match "「底层逻辑」" -and $o -match "「crucial」") "polish scan flags not-X-but-Y, uncited 有研究表明 and hollow importance words"
Ok ((Hint "帮我润色这一节的表达") -match "paper-polish") "routing: polish request -> paper-polish"
$tz = Join-Path $pd "t.md"; $te = Join-Path $pd "t.en.md"
[IO.File]::WriteAllText($tz, "2015年3月起，样本为3.2万家企业，税负下降12.5%（见表2）[@a2020]。`n`n该效应可能不显著。`n", $enc)
[IO.File]::WriteAllText($te, "From March 2015, the sample covers 32,000 firms and the tax burden falls by 12.5 percent (Table 2) [@a2020].`n`nThe effect may be insignificant.`n", $enc)
$tOk = PT @("translate","check","--source",$tz,"--target",$te,"--strict")
[IO.File]::WriteAllText($te, "From March 2015, the sample covers 3,200 firms and the tax burden falls by 12.5 percent (Table 2).`n`nThe effect may be significant.`n", $enc)
$tBad = PT @("translate","check","--source",$tz,"--target",$te,"--strict")
Ok ($tOk -match "rc=0" -and $tBad -match "rc=1" -and $tBad -match "数字不一致.*32000.*3200" -and $tBad -match "引文键不一致" -and $tBad -match "一边有否定") "translate check folds scale words and reports a changed number, a lost negation and a lost citation"
$ed = Join-Path $pd "e.md"; $ej = Join-Path $pd "e.json"; $es = Join-Path $pd "e-source.md"
[IO.File]::WriteAllText($es, "We find that the re-`nform lowers the tax bur-`nden by 12 percent among small firms.`n", $enc)
[IO.File]::WriteAllText($ed, "已有研究发现改革使税负下降12% [@a2020]。另一研究发现投资增加8% [@b2021]。`n", $enc)
$eRec = '[{"claim":"已有研究发现改革使税负下降12%","key":"a2020","quote":"QQ","source":"e-source.md","locator":"p. 3","verdict":"supported"}]'
[IO.File]::WriteAllText($ej, $eRec.Replace("QQ", "the reform lowers the tax burden by 12 percent"), $enc)
$eOk = PT @("cite","evidence",$ed,"--file",$ej)
[IO.File]::WriteAllText($ej, $eRec.Replace("QQ", "the reform raises investment by 12 percent"), $enc)
$eBad = PT @("cite","evidence",$ed,"--file",$ej,"--strict")
Ok ($eOk -match "rc=0" -and $eOk -match "没有原文依据：另一研究" -and $eOk -notmatch "依据 1（" -and $eBad -match "没有找到这段摘录" -and $eBad -match "rc=1") "cite evidence finds a real quote across line breaks and reports a missing quote and an uncovered sentence"
[IO.File]::WriteAllText($ej, $eRec.Replace("QQ", "").Replace("supported", "no_fulltext"), $enc)
$eNo = PT @("cite","evidence",$ed,"--file",$ej,"--strict")
Ok ($eNo -match "依据 1（a2020）：没拿到全文" -and $eNo -notmatch "摘录太短|没有原文依据：已有研究" -and $eNo -match "rc=1") "cite evidence reports a sentence whose full text was never obtained as unchecked, not as a bad quote"
Ok ((Hint "用大模型给年报文本打标签，做成回归变量") -match "Skill .{0,2}/text-as-data" -and (Hint "把这篇论文的摘要翻译成英文") -match "Skill .{0,2}/paper-polish" -and (Hint "核对原文，看这条引文是否支持这句话") -match "citation-auditor") "routing: text labelling, translation and quote checking reach their skills without a slash command"
Ok ((Hint "帮我从这张论文图里提取图中数据") -match "thu-digitizer") "routing: digitize request -> thu-digitizer"
Ok ((Hint "帮我做一张期刊配图，多子图带误差棒") -match "scientific-visualization") "routing: figure request -> scientific-visualization"
Ok ((Hint "帮我检查DID识别是否成立") -notmatch "scientific-visualization") "routing: plot route does not shadow causal audit"
Ok ((Hint "基准回归结果不显著，和我的想法相反") -match "redesign-when-unsupported" -and (Hint "帮我润色摘要") -notmatch "redesign-when-unsupported") "routing: results against the idea -> redesign reference, silent otherwise"
Remove-Item Env:\ERC_CROSSREF_MOCK -ErrorAction SilentlyContinue

# --- 13. architecture, wiki isolation & argument spine upgrades ---------------
}
if (Begin-Sec "13" "architecture & spine upgrades") {
# 13a. checker verifies every shipped skill (count read from payload, not hardcoded)
$nSk13 = @(Get-ChildItem (Join-Path $payload ".claude\skills") -Directory | Where-Object { Test-Path (Join-Path $_.FullName "SKILL.md") }).Count
$chkText = ((& $shell -NoProfile -File $checker -VaultPath $v10 2>&1) -join "`n")
Ok ($LASTEXITCODE -eq 0 -and $chkText -match "\b$nSk13 skills") "checker reports and validates every shipped skill"
# 13b. pure agy & codex installs generate folder-map / link-map via .agents/scripts/wiki_lint.py
Ok ((Test-Path (Join-Path $v10b "Meta\folder-map.md")) -and (Test-Path (Join-Path $v10b "Meta\link-map.md"))) "agy-only install generates both maps"
Ok ((MapBlock (Join-Path $v10b "AGENTS.md")) -notmatch "尚未生成") "agy-only AGENTS.md map block refreshed"
Ok ((Test-Path (Join-Path $v10c "Meta\folder-map.md")) -and (MapBlock (Join-Path $v10c "AGENTS.md")) -notmatch "尚未生成") "codex-only install generates maps and refreshes AGENTS.md"
# 13c. de-duplicated AGENTS.md has comfortable headroom below 24,000 bytes
$freshAgyBytes = (Get-Item (Join-Path $v10c "AGENTS.md")).Length
Ok ($freshAgyBytes -le 17500) "de-duplicated AGENTS.md <= 17,500 bytes (got $freshAgyBytes)"
# 13d. multi-project wiki_lint isolation (PROJECT.md vs paper/ sub-artifacts & versions/)
$v13 = New-Vault
Ok ((Run-Install $v13 @("-Platform","claude")) -eq 0) "v13 fresh install exit 0"
$lint13 = Join-Path $v13 ".claude\scripts\wiki_lint.py"
$pt13 = Join-Path $v13 ".claude\scripts\paper_tools.py"
foreach ($pn in "projA","projB") {
    $pdir = Join-Path $v13 "01-Research-Projects\$pn"
    New-Item -ItemType Directory -Force (Join-Path $pdir "paper\versions") | Out-Null
    [IO.File]::WriteAllText((Join-Path $pdir "PROJECT.md"), "---`ntype: research-project`nupdated: 2026-11-19`n---`n# $pn`n", $enc)
    [IO.File]::WriteAllText((Join-Path $pdir "paper\draft.md"), "草稿正文（无 frontmatter，不应报孤立/重名/缺索引）`n", $enc)
    [IO.File]::WriteAllText((Join-Path $pdir "paper\versions\v0.md"), "旧版本快照 [[ghost_in_snapshot]]`n", $enc)
}
[IO.File]::WriteAllText((Join-Path $v13 "Meta\index.md"), "---`ntype: index`n---`n- [[projA/PROJECT]]`n- [[projB/PROJECT]]`n", $enc)
& $py -X utf8 $lint13 map --vault $v13 *> $null
$l13Out = (& $py -X utf8 $lint13 lint --vault $v13 --json) -join "`n"
$l13Rc = $LASTEXITCODE
$l13j = $l13Out | ConvertFrom-Json
Ok ($l13Rc -eq 0 -and $l13j.errors -eq 0 -and $l13j.warnings -eq 0) "multi-project lint: 0 errors, 0 warnings (PROJECT.md + paper/ + versions/)"
$lm13 = [IO.File]::ReadAllText((Join-Path $v13 "Meta\link-map.md"), $enc)
Ok ($lm13 -notmatch "draft\.md" -and $lm13 -notmatch "v0\.md" -and $lm13 -notmatch "ghost_in_snapshot") "link-map excludes paper drafts and version snapshots"
# broken wikilink inside paper/draft.md is still caught as an error
[IO.File]::WriteAllText((Join-Path $v13 "01-Research-Projects\projA\paper\draft.md"), "引用不存在页 [[broken_in_draft]]`n", $enc)
$l13b = (& $py -X utf8 $lint13 lint --vault $v13 --json) -join "`n"
Ok ($LASTEXITCODE -eq 1 -and $l13b -match "broken_in_draft") "broken wikilink in paper/draft.md still caught"
# 13e. paper_tools cite from-note bridges 02-Literature cards into citation-map.json
$noteEn = Join-Path $v13 "02-Literature\chetty2009.md"
$noteZh = Join-Path $v13 "02-Literature\tax_cn_2024.md"
[IO.File]::WriteAllText($noteEn, "---`ntype: literature`ncite_key: chetty2009salience`ntitle: Salience and Taxation`nauthors: [Raj Chetty, Adam Looney]`nyear: 2009`njournal: AER`ndoi: 10.1257/aer.99.4.1145`nlocator: p.1146, Table 2`nclaim_scope: US grocery stores`n---`n# 笔记`n", $enc)
[IO.File]::WriteAllText($noteZh, "---`ntype: literature`ncite_key: zhang2024tax`ntitle: 税收征管数字化与企业税收遵从`nauthors: [张三]`nyear: 2024`njournal: 经济研究`nlocator: 第45页, 表3`nclaim_scope: 中国上市公司`n---`n# 笔记`n", $enc)
function PT13([string[]]$A) { $ErrorActionPreference = "Continue"; $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { return ((& $py -X utf8 $pt13 --vault $v13 @A 2>&1) -join "`n") + "|rc=$LASTEXITCODE" } finally { [Console]::OutputEncoding = $prev } }
$fnOut = PT13 @("cite","from-note",$noteEn,$noteZh,"--offline")
Ok ($fnOut -match "chetty2009salience -> unverified" -and $fnOut -match "zhang2024tax -> manual" -and $fnOut -match "共桥接登记 2 条") "cite from-note bridges EN/ZH literature notes with locators"
$cm13 = [IO.File]::ReadAllText((Join-Path $v13 "Meta\citation-map.json"), $enc) | ConvertFrom-Json
Ok ($cm13.entries.chetty2009salience.locator -eq "p.1146, Table 2" -and $cm13.entries.zhang2024tax.type -eq "chinese") "bridged citations retain locator and detected type"
# 13f. claim check: coverage warning + expanded non-causal restriction ("与……一致") + report coverage
$p13 = Join-Path $v13 "01-Research-Projects\projA\paper"
[IO.File]::WriteAllText((Join-Path $p13 "outline.md"), "| C1 | 机制检验 | 机制 | ATT | res:m1 | 与威慑机制一致 | 局限 |`n| C2 | 异质性发现 | 描述 | — | res:h1 | 仅描述 | 局限 |`n", $enc)
$null = PT13 @("results","register","--id","m1","--value","0.08")
[IO.File]::WriteAllText((Join-Path $p13 "draft.md"), "<!-- claim: C1 -->`n征管数字化显著提高了企业遵从 {{res:m1}} [@chetty2009salience]。`n", $enc)
$cc13 = PT13 @("--project","projA","claim","check",(Join-Path $p13 "draft.md"),"--strict")
Ok ($cc13 -match "OVERSTATED" -and $cc13 -match "C2 尚未在正文") "claim check catches mechanism-consistent overstatement and uncovered outline claim C2"
$rep13 = PT13 @("--project","projA","report","--json")
Ok ($rep13 -match '"claims_defined": 2' -and $rep13 -match '"claims_covered": 1') "report --json outputs claims_defined and claims_covered"

# --- 14. ARS v3.24.4 patterns, upstream tracker & cross-platform installer ---
}
if (Begin-Sec "14" "ARS v3.24.4 patterns, upstream tracker & cross-platform CLI") {
# 14a. honest null for results register (--no-source-reason)
$hn1 = PT13 @("results","register","--id","conf1","--value","0.15","--no-source-reason","税务保密机房脱敏汇总")
Ok ($hn1 -match "诚实空值" -and $hn1 -match "rc=0") "results register accepts --no-source-reason honest null"
$sfile14 = Join-Path $v13 "03-Data\processed\s14.csv"
New-Item -ItemType Directory -Force (Split-Path $sfile14) | Out-Null
[IO.File]::WriteAllText($sfile14, "a,b`n1,2`n", $enc)
$hnBad = PT13 @("results","register","--id","conf2","--value","0.2","--source","03-Data\processed\s14.csv","--no-source-reason","conflict")
Ok ($hnBad -match "不能同时提供" -and $hnBad -match "rc=1") "results register rejects --source + --no-source-reason together"
# 14b. paper_tools review verify (NFC quote check + suggested-references Crossref check)
$rvDraft = Join-Path $p13 "rv_draft.md"
$rvRep = Join-Path $p13 "rv_report.md"
$rvMock = Join-Path $v13 "rv_mock.json"
[IO.File]::WriteAllText($rvMock, (@{ "title:example study of tax salience" = @(@{doi="10.9999/ex.1"; title="Example Study of Tax Salience"; year=2009; venue="AER"; authors=@("A. Author")}) } | ConvertTo-Json -Depth 6), $enc)
[IO.File]::WriteAllText($rvDraft, "本文发现征管数字化提高了小微企业增值税申报遵从率，并在样本期内保持稳健。`n", $enc)
[IO.File]::WriteAllText($rvRep, "意见 M1：稿件称「本文发现征管数字化提高了小微企业增值税申报遵从率」，但未检验预期效应。`n意见 M2：稿件称「作者在附表九中剔除了全部制造业样本」，这是误读。`n``````yaml suggested-references`n- title: Example Study of Tax Salience`n  year: 2009`n- title: Totally Hallucinated Tax Paper`n  year: 2025`n```````n", $enc)
$env:ERC_CROSSREF_MOCK = $rvMock
$rvOut = PT13 @("review","verify","--review",$rvRep,"--manuscript",$rvDraft,"--strict")
Remove-Item Env:\ERC_CROSSREF_MOCK -ErrorAction SilentlyContinue
Ok ($rvOut -match "UNVERIFIED_QUOTE" -and $rvOut -match "引述 1/2 匹配" -and $rvOut -match "verified.*Example Study" -and $rvOut -match "unverified.*Totally Hallucinated" -and $rvOut -match "rc=1") "review verify catches misquoted passage and hallucinated suggested reference"
$rvSoft = Join-Path $p13 "rv_soft.md"; $rvHard = Join-Path $p13 "rv_hard.md"
$rvScores = "``````yaml`nscores:`n  ident: 3`n  contrib: 6`n  inst: 7`n  consist: 6`n  write: 8`n```````n"
[IO.File]::WriteAllText($rvSoft, "总体判断与建议：小修。`n意见 F1：稿件称「本文发现征管数字化提高了小微企业增值税申报遵从率」，但处理组自选择，核心结论不可识别。`n" + $rvScores, $enc)
[IO.File]::WriteAllText($rvHard, "总体判断与建议：大修。`n意见 F1：稿件称「本文发现征管数字化提高了小微企业增值税申报遵从率」，但处理组自选择，核心结论不可识别。`n" + $rvScores, $enc)
$rvS = PT13 @("review","verify","--review",$rvSoft,"--manuscript",$rvDraft,"--strict")
$rvH = PT13 @("review","verify","--review",$rvHard,"--manuscript",$rvDraft,"--strict")
Ok ($rvS -match "INCONSISTENT.*F1" -and $rvS -match "rc=1" -and $rvH -notmatch "INCONSISTENT" -and $rvH -match "rc=0") "review verify --strict fails a Fatal issue paired with a 小修 verdict, passes the consistent report"
[IO.File]::WriteAllText($rvHard, "总体判断与建议：大修。`n意见 F1：稿件称「本文发现征管数字化提高了小微企业增值税申报遵从率」。`nscores: {ident: 3, contrib: 6, inst: 12, write: 8}`n", $enc)
$rvB = PT13 @("review","verify","--review",$rvHard,"--manuscript",$rvDraft,"--strict")
Ok ($rvB -match "INCONSISTENT.*consist" -and $rvB -match "inst" -and $rvB -match "rc=1") "review verify flags a missing score key and an out-of-range score"
# 14c. adaptive ARS upstream tracker (check_ars_updates.py)
$cau = Join-Path $pkg "tools\check_ars_updates.py"
$manCopy = Join-Path $v13 "upstream-ars.test.json"
Copy-Item (Join-Path $pkg "tools\upstreams\ars.json") $manCopy
$mockSame = Join-Path $v13 "ars_same.json"
$mockNew = Join-Path $v13 "ars_new.json"
$manObj = [IO.File]::ReadAllText($manCopy, $enc) | ConvertFrom-Json
[IO.File]::WriteAllText($mockSame, (@{releases=@(@{tag=$manObj.last_audited_tag; published_at="2026-11-19"; name="current"; body=""}); commits=@(@{sha=$manObj.last_audited_sha + "0000"; date="2026-11-20"; message="baseline"})} | ConvertTo-Json -Depth 6), $enc)
[IO.File]::WriteAllText($mockNew, (@{releases=@(@{tag="v3.25.0"; published_at="2026-12-01"; name="New reviewer panel & citation check"; body="Adds citation locator rule and stakeholder audit"}, @{tag=$manObj.last_audited_tag; published_at="2026-11-19"; name="old"; body=""}); commits=@(@{sha="deadbeef1234"; date="2026-12-01"; message="feat(reviewer): improve frame-lock check"}, @{sha="cafe00001234"; date="2026-12-01"; message="docs: add zotero adapter note"}, @{sha=$manObj.last_audited_sha + "0000"; date="2026-11-20"; message="baseline"})} | ConvertTo-Json -Depth 6), $enc)
$prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
$cSame = (& $py -X utf8 $cau check --manifest $manCopy --mock $mockSame 2>&1) -join "`n"; $rcSame = $LASTEXITCODE
$repOut = Join-Path $v13 "ars-brief.md"
$cNew = (& $py -X utf8 $cau check --manifest $manCopy --mock $mockNew --out $repOut 2>&1) -join "`n"; $rcNew = $LASTEXITCODE
$cMark = (& $py -X utf8 $cau mark-audited --manifest $manCopy --tag v3.25.0 --sha deadbeef 2>&1) -join "`n"; $rcMark = $LASTEXITCODE
# multi-upstream entry point: commit-only repo (paper-orchestra), mixed relevant/excluded commits (obsidian-second-brain), list
$upd = Join-Path $pkg "tools\check_upstreams.py"
$poBase = ([IO.File]::ReadAllText((Join-Path $pkg "tools\upstreams\paper-orchestra.json"), $enc) | ConvertFrom-Json).last_audited_sha
$obBase = ([IO.File]::ReadAllText((Join-Path $pkg "tools\upstreams\obsidian-second-brain.json"), $enc) | ConvertFrom-Json).last_audited_sha
$mockPo = Join-Path $v13 "po_new.json"; $mockOb = Join-Path $v13 "ob_new.json"
[IO.File]::WriteAllText($mockPo, (@{releases=@(); commits=@(@{sha="abc12345ff"; date="2026-12-01"; message="Add autorater citation F1 check"}, @{sha=$poBase + "0000"; date="2026-11-15"; message="baseline"})} | ConvertTo-Json -Depth 6), $enc)
[IO.File]::WriteAllText($mockOb, (@{releases=@(); commits=@(@{sha="def67890ff"; date="2026-12-01"; message="Fix heal links in vault health"}, @{sha="0123456789"; date="2026-12-01"; message="Add scheduled background agent morning brief"}, @{sha=$obBase + "0000"; date="2026-11-22"; message="baseline"})} | ConvertTo-Json -Depth 6), $enc)
$cPo = (& $py -X utf8 $upd check --repo paper-orchestra --mock $mockPo 2>&1) -join "`n"; $rcPo = $LASTEXITCODE
$cOb = (& $py -X utf8 $upd check --repo obsidian-second-brain --mock $mockOb --json 2>&1) -join "`n"; $rcOb = $LASTEXITCODE
$mockGap = Join-Path $v13 "po_gap.json"
[IO.File]::WriteAllText($mockGap, (@{releases=@(); commits=@(@{sha="aaaa1111ff"; date="2026-12-02"; message="Add autorater check"}, @{sha="bbbb2222ff"; date="2026-12-01"; message="Add section writing stage"})} | ConvertTo-Json -Depth 6), $enc)
$cGap = (& $py -X utf8 $upd check --repo paper-orchestra --mock $mockGap 2>&1) -join "`n"; $rcGap = $LASTEXITCODE
$cList = (& $py -X utf8 $upd list 2>&1) -join "`n"; $rcList = $LASTEXITCODE
[Console]::OutputEncoding = $prev
$upOk = ($rcPo -eq 2 -and $cPo -match "autorater_evaluation" -and $rcOb -eq 2 -and $cOb -match "vault_health_and_freshness" -and $cOb -match "autonomous_and_scheduled" -and $rcGap -eq 2 -and $cGap -match "基线提交不在" -and $rcList -eq 0 -and $cList -match "paper-orchestra" -and $cList -match "obsidian-second-brain" -and $cList -match "ars")
Ok ($rcSame -eq 0 -and $cSame -match "已是最新") "check_ars_updates: up-to-date returns exit 0"
Ok ($rcNew -eq 2 -and (Test-Path $repOut) -and $cNew -match "reviewer_audit" -and $cNew -match "zotero_jsonschema_adapters" -and $upOk) "check_ars_updates: new release returns exit 2, maps ERC modules and filters excluded items; check_upstreams handles commit-only and mixed upstreams"
Ok ($rcMark -eq 0 -and ([IO.File]::ReadAllText($manCopy, $enc)) -match '"v3\.25\.0"') "check_ars_updates: mark-audited updates manifest baseline"
# 14d. cross-platform Python CLI (tools/erc_cli.py): Win11 + simulated macOS (python3 hooks)
$cli = Join-Path $pkg "tools\erc_cli.py"
$v14 = New-Vault
$ErrorActionPreference = "Continue"
& $py -X utf8 $cli install --vault $v14 --platform all --with-hooks --target-os macos --python-cmd python3 *> $null
$rc14i = $LASTEXITCODE
& $py -X utf8 $cli test --vault $v14 *> $null
$rc14t = $LASTEXITCODE
& $py -X utf8 $cli sync --vault $v14 --check *> $null
$rc14s = $LASTEXITCODE
Ok ($rc14i -eq 0 -and $rc14t -eq 0 -and $rc14s -eq 0) "erc_cli.py install/test/sync pass for full platform + hooks"
$sj14 = [IO.File]::ReadAllText((Join-Path $v14 ".claude\settings.json"), $enc)
$hj14 = [IO.File]::ReadAllText((Join-Path $v14 ".agents\hooks.json"), $enc)
Ok ($sj14 -match 'python3 .*protect_raw\.py' -and $hj14 -match 'python3 hooks/protect_raw\.py') "macOS mode adapts Claude and agy hook commands to python3"
Ok (Test-Path (Join-Path $pkg "install.sh")) "macOS/Linux install.sh launcher present"
Ok ((Test-Path (Join-Path $v14 "GEMINI.md")) -and ([IO.File]::ReadAllText((Join-Path $v14 "GEMINI.md"), $enc) -match "ERC:BEGIN")) "erc_cli --platform all (macOS mode) creates GEMINI.md with ERC block"
$v14g = New-Vault
[IO.File]::WriteAllText((Join-Path $v14g "GEMINI.md"), "# User Gemini Rule`n", $enc)
Ok ((Run-Install $v14g @("-Platform","gemini")) -eq 0 -and (Run-Check $v14g) -eq 0 -and ([IO.File]::ReadAllText((Join-Path $v14g "GEMINI.md"), $enc) -match "User Gemini Rule" -and [IO.File]::ReadAllText((Join-Path $v14g "GEMINI.md"), $enc) -match "ERC:BEGIN")) "Windows PS -Platform gemini preserves user GEMINI.md and appends ERC block"
Remove-Item -LiteralPath $v14g -Recurse -Force -ErrorAction SilentlyContinue
& $py -X utf8 $cli sync --vault $v14 --check *> $null
Ok ($LASTEXITCODE -eq 0) "erc_cli sync --check confirms CLAUDE.local.md, AGENTS.md and GEMINI.md stay in sync"
[IO.File]::AppendAllText((Join-Path $v14 "CLAUDE.local.md"), "`n- 本地规则 P3`n", $enc)
& $py -X utf8 $cli install --vault $v14 --platform all --update --target-os macos --python-cmd python3 *> $null
& $py -X utf8 $cli sync --vault $v14 --check *> $null
Ok ($LASTEXITCODE -eq 0 -and @("AGENTS.md","GEMINI.md" | Where-Object { [IO.File]::ReadAllText((Join-Path $v14 $_), $enc) -match "本地规则 P3" }).Count -eq 2) "erc_cli install --update carries local rules into AGENTS.md and GEMINI.md (no extra sync needed)"

# --- 15. EndNote / Zotero exchange (cite import | ris | csl | zotero) --------------------
}
if (Begin-Sec "15" "reference-manager exchange") {
$v15 = New-Vault
Ok ((Run-Install $v15) -eq 0) "v15 fresh install exit 0"
Ok (Test-Path (Join-Path $v15 ".claude\scripts\refmgr.py")) "refmgr.py installed with the scripts"
$ErrorActionPreference = "Continue"
$selftest = Join-Path $pkg "tests\refmgr_selftest.py"
$stOut = & $py -X utf8 $selftest (Join-Path $v15 ".claude\scripts\paper_tools.py") $v15 2>&1
foreach ($ln in $stOut) {
    $m = [regex]::Match([string]$ln, '^\s+(PASS|FAIL) (.+)$')
    if ($m.Success) { Ok ($m.Groups[1].Value -eq "PASS") ("refmgr: " + $m.Groups[2].Value) }
}
Ok ($LASTEXITCODE -eq 0) "refmgr selftest exit 0"

# --- 16. logic hardening regressions -----------------------------------------
}
if (Begin-Sec "16" "logic hardening regressions") { $ErrorActionPreference = "Continue"
$v16 = New-Vault
Ok ((Run-Install $v16 @("-Platform","all","-WithHooks")) -eq 0) "v16 all-platform install exit 0"
$orc16 = Join-Path $v16 ".claude\scripts\orchestrator.py"
$pt16 = Join-Path $v16 ".claude\scripts\paper_tools.py"
$lint16 = Join-Path $v16 ".claude\scripts\wiki_lint.py"
function O16([string[]]$A) { $ErrorActionPreference = "Continue"; $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { return ((& $py -X utf8 $orc16 --vault $v16 @A 2>&1) -join "`n") + "|rc=$LASTEXITCODE" } finally { [Console]::OutputEncoding = $prev } }
function PT16([string[]]$A) { $ErrorActionPreference = "Continue"; $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try { return ((& $py -X utf8 $pt16 --vault $v16 @A 2>&1) -join "`n") + "|rc=$LASTEXITCODE" } finally { [Console]::OutputEncoding = $prev } }
function G16([string]$Tool, [hashtable]$In) { $ErrorActionPreference = "Continue"
    $json = @{tool_name=$Tool; tool_input=$In; cwd=$v16} | ConvertTo-Json -Depth 5 -Compress
    $out = $json | & $py (Join-Path $v16 ".claude\hooks\orchestrator_guard.py") 2>$null; return "$(($out -join ' '))|rc=$(HookRc $out $LASTEXITCODE)" }
# 16a. protect_raw chained & named -Destination bypasses
Ok ((Hook "protect_raw.py" @{tool_name="Bash"; cwd=$v16; tool_input=@{command="cp /tmp/x.csv 03-Data/raw/ && echo ok"}}) -eq "ask") "protect_raw blocks chained cp into raw"
Ok ((Hook "protect_raw.py" @{tool_name="PowerShell"; cwd=$v16; tool_input=@{command="Copy-Item -Destination 03-Data/raw/a.csv -Path x.csv"}}) -eq "ask") "protect_raw blocks Copy-Item -Destination raw"
Ok ((Hook "protect_raw.py" @{tool_name="PowerShell"; cwd=$v16; tool_input=@{command="Copy-Item -Path 03-Data/raw/a.csv -Destination 03-Data/processed/a.csv"}}) -eq 0) "protect_raw allows Copy-Item FROM raw to processed"
# 16b. orchestrator_guard spaced --vault paths
Ok ((G16 "Bash" @{command='python .claude/scripts/orchestrator.py --vault "D:\My Vault" gate --decision pass --note ok'}) -match "^\|rc=0") "gate with spaced --vault is not prompted"
Ok ((G16 "Bash" @{command='python .claude/scripts/paper_tools.py --vault "D:\My Vault" cite confirm --key k1 --note ok'}) -match "rc=ask") "guard blocks cite confirm with spaced --vault"
# 16b. require_outline: reminder only, never blocks
$olp = Join-Path $v16 "olcheck\paper"; New-Item -ItemType Directory -Force -Path $olp | Out-Null
$olTxt = "---" + [char]10 + "status: draft" + [char]10 + "---" + [char]10 + "| C1 | claim one | causal | ATT | res:r1 | none | limits |" + [char]10 + ("x" * 260)
$olIn = @{tool_name="Write"; cwd=$v16; tool_input=@{file_path=(Join-Path $olp "draft.md")}}
Ok (@(Hook "require_outline.py" $olIn)[-1] -eq 0) "require_outline only reminds when no outline exists"
$olMsg = ($olIn | ConvertTo-Json -Depth 5 -Compress) | & $py -X utf8 (Join-Path $v16 ".claude\hooks\require_outline.py")
Ok (($olMsg -join "") -notmatch "additionalContext" -and ($olMsg -join "") -notmatch "deny") "require_outline no longer reminds about a missing outline"
[IO.File]::WriteAllText((Join-Path $olp "outline.md"), $olTxt, (New-Object System.Text.UTF8Encoding($false)))
Ok (@(Hook "require_outline.py" $olIn)[-1] -eq 0) "require_outline only reminds while the outline is status: draft"
[IO.File]::WriteAllText((Join-Path $olp "outline.md"), $olTxt.Replace("status: draft","status: approved"), (New-Object System.Text.UTF8Encoding($false)))
Ok ((Hook "require_outline.py" $olIn) -eq 0) "require_outline allows the draft once the outline is approved"
Remove-Item -Force (Join-Path $olp "outline.md")
$env:ERC_ALLOW_NO_OUTLINE = "1"; $olRc = Hook "require_outline.py" $olIn; Remove-Item Env:ERC_ALLOW_NO_OUTLINE
Ok ($olRc -eq 0) "ERC_ALLOW_NO_OUTLINE=1 skips the outline check"
# 16b. route_code: new .do/.R/.py files are filed under 01-Research-Projects/<project>/code/<lang>/ (updatedInput), or blocked if no project is known
function RouteCode([string]$Rel) {
    $ErrorActionPreference = "Continue"; $env:CLAUDE_PROJECT_DIR = $v16
    $j = @{tool_name="Write"; cwd=$v16; tool_input=@{file_path=(Join-Path $v16 $Rel)}} | ConvertTo-Json -Depth 5 -Compress
    $o = $j | & $py -X utf8 (Join-Path $payload ".claude\hooks\route_code.py") 2>$null
    Remove-Item Env:CLAUDE_PROJECT_DIR; return "$(($o -join ' '))|rc=$(HookRc $o $LASTEXITCODE)" }
Ok ((RouteCode "01-Research-Projects\p1\reg.do") -match "p1[\\/]+code[\\/]+stata[\\/]+reg\.do.*rc=0") "route_code files a project .do under <project>/code/stata/"
Ok ((RouteCode "01-Research-Projects\p1\code\a.R") -match "p1[\\/]+code[\\/]+R[\\/]+a\.R") "route_code files a project .R under <project>/code/R/"
Ok ((RouteCode "09-Code\python\p1\a.do") -match "01-Research-Projects[\\/]+p1[\\/]+code[\\/]+stata[\\/]+a\.do") "route_code moves an old 09-Code project path into the project and corrects the language folder"
Ok ((RouteCode "01-Research-Projects\p1\code\python\a.py") -eq "|rc=0") "route_code leaves a correct project code path alone"
Ok ((RouteCode "09-Code\python\_shared\a.py") -eq "|rc=0") "route_code leaves cross-project code in 09-Code/<lang>/_shared/ alone"
Ok ((RouteCode "foo.py") -match "rc=ask") "route_code blocks a stray script when the project is ambiguous"
Ok ((RouteCode ".claude\scripts\x.py") -eq "|rc=0") "route_code skips .claude/"
Ok ((RouteCode "01-Research-Projects\p1\replication\m.do") -eq "|rc=0") "route_code skips <project>/replication/"
# 16c. validate_frontmatter & validate_paper boundaries
$agBad = Join-Path $v16 ".agents\bad.md"; [IO.File]::WriteAllText($agBad, "---`nx: 1`n# unclosed`n", $enc)
Ok ((Hook "validate_frontmatter.py" @{tool_name="Write"; cwd=$v16; tool_input=@{file_path=$agBad}}) -eq 0) "validate_frontmatter skips .agents/"
Remove-Item -LiteralPath $agBad -Force
$p16 = Join-Path $v16 "01-Research-Projects\p1\paper"
New-Item -ItemType Directory -Force (Join-Path $p16 "versions") | Out-Null
$vSnap = Join-Path $p16 "versions\v0.md"; [IO.File]::WriteAllText($vSnap, "引用 [@ghost] {{res:ghost}}`n", $enc)
$wLog = Join-Path $p16 "worklog-v1.md"; [IO.File]::WriteAllText($wLog, "引用 [@ghost] {{res:ghost}}`n", $enc)
$lcBad = Join-Path $p16 "bad.md"; [IO.File]::WriteAllText($lcBad, "引用 [@ghost]`n", $enc)
function VP16([string]$File) { $ErrorActionPreference = "Continue"; $json = @{tool_name="Write"; tool_input=@{file_path=$File}; cwd=$v16} | ConvertTo-Json -Depth 5 -Compress
    $null = $json | & $py (Join-Path $v16 ".claude\hooks\validate_paper.py") 2>$null; return $LASTEXITCODE }
Ok ((VP16 $vSnap) -eq 0 -and (VP16 $wLog) -eq 0) "validate_paper skips versions/ and worklog- files"
Ok ((VP16 ($lcBad.Replace("01-Research-Projects", "01-research-projects"))) -eq 2) "validate_paper matches project path case-insensitively"
# 16d. orchestrator unknown --stage, artifact --remove, and cross-project verify
$null = O16 @("init","01-Research-Projects\p1")
Ok ((O16 @("verify","--stage","S99")) -match "未知阶段|rc=1") "orchestrator verify rejects unknown stage"
$badArt = Join-Path $p16 "bad.md"; $goodArt = Join-Path $p16 "ok.md"; [IO.File]::WriteAllText($goodArt, "ok`n", $enc)
$null = O16 @("artifact",$badArt); $null = O16 @("artifact",$badArt,"--remove"); $null = O16 @("artifact",$goodArt)
Ok ((O16 @("verify")) -match "rc=0") "orchestrator artifact --remove clears mistakenly registered artifact"
# cross-project claims_aligned: p2 is newest active, p1 verified explicitly at S12 uses p1's outline
$null = O16 @("init","01-Research-Projects\p2")
$p2dir = Join-Path $v16 "01-Research-Projects\p2\paper"; New-Item -ItemType Directory -Force $p2dir | Out-Null
[IO.File]::WriteAllText((Join-Path $p16 "outline.md"), "| C1 | 关联 | 相关 | ATT | res:r1 | 仅相关性 | 局限 |`n", $enc)
[IO.File]::WriteAllText((Join-Path $p2dir "outline.md"), "| C9 | 其他 | 因果 | ATT | res:r9 | 因果 | 局限 |`n", $enc)
$null = PT16 @("cite","add","--key","k16","--title","Tax","--locator","p.1","--offline")
$null = PT16 @("cite","confirm","--key","k16","--note","ok")
$null = PT16 @("--project","p1","results","register","--id","r1","--value","0.5","--no-source-reason","test")
$null = PT16 @("--project","p1","results","confirm","--id","r1","--note","test")
$p1Final = Join-Path $p16 "final.md"
[IO.File]::WriteAllText($p1Final, "<!-- claim: C1 -->`n`n结果 {{res:r1}} 与征管相关 [@k16]。`n", $enc)
$null = O16 @("--project","p1","artifact",$p1Final,"--stage","S12")
$null = PT16 @("--project","p1","spec","log","--id","p1.s1","--purpose","baseline","--planned")
$rep16 = Join-Path $v16 "01-Research-Projects\p1\replication"; New-Item -ItemType Directory -Force $rep16 | Out-Null
[IO.File]::WriteAllText((Join-Path $rep16 "README.md"), "## Data availability`n## Computational requirements`n## Instructions`n## Tables and figures`n", $enc)
[IO.File]::WriteAllText((Join-Path $rep16 "main.do"), "* run all`n", $enc)
Ok ((O16 @("--project","p1","verify","--stage","S12")) -match "rc=0") "orchestrator cross-project verify S12 checks p1 outline (not active p2) and binds blank-line claim tag"
# multi-project isolation (Scheme A): per-project results/spec ledgers, S5 specs_logged isolation, validate_paper & guard
$null = PT16 @("--project","p1","results","register","--id","only_p1","--value","0.11","--no-source-reason","test")
$null = PT16 @("--project","p2","results","register","--id","r1","--value","0.9","--no-source-reason","test")
$p1Led = [IO.File]::ReadAllText((Join-Path $v16 "01-Research-Projects\p1\results-ledger.json"), $enc) | ConvertFrom-Json
$p2Led = [IO.File]::ReadAllText((Join-Path $v16 "01-Research-Projects\p2\results-ledger.json"), $enc) | ConvertFrom-Json
Ok ($p1Led.entries.r1.value -eq "0.5" -and $p2Led.entries.r1.value -eq "0.9") "per-project results-ledger isolates same-id numbers across p1 and p2"
$p2Art = Join-Path $v16 "01-Research-Projects\p2\analysis-log.md"; [IO.File]::WriteAllText($p2Art, "# log`n", $enc)
$null = O16 @("--project","p2","artifact",$p2Art,"--stage","S5")
Ok ((O16 @("--project","p2","verify","--stage","S5")) -match "规格账本为空.*rc=1") "S5 specs_logged is isolated per project (p1 specs do not satisfy p2)"
$p2Draft = Join-Path $p2dir "draft.md"; [IO.File]::WriteAllText($p2Draft, "跨项目误引 {{res:only_p1}}`n", $enc)
Ok ((VP16 $p2Draft) -eq 2) "validate_paper reads project-local results-ledger and blocks cross-project id"
Ok ((G16 "Edit" @{file_path=(Join-Path $v16 "01-Research-Projects\p1\spec-ledger.json")}) -match "rc=0" -and (G16 "Edit" @{file_path=(Join-Path $v16 "01-Research-Projects\p1\results-ledger.json")}) -match "rc=ask") "orchestrator_guard no longer asks for spec-ledger.json but still asks for results-ledger.json"
$shDir = Join-Path $v16 "03-Data\processed\_shared\tax_panel"; New-Item -ItemType Directory -Force $shDir | Out-Null
[IO.File]::WriteAllText((Join-Path $shDir "panel.dta"), "x", $enc)
Ok ((PT16 @("--project","p1","layout","check")) -match "错误 0.*rc=0") "layout check accepts shared cleaned dataset under 03-Data/processed/_shared/"
# require_outline auto-backup with timestamp & change-log when modifying existing outline/draft
$ro16 = Join-Path $v16 ".claude\hooks\require_outline.py"
$roIn = @{tool_name="Edit"; tool_input=@{file_path=(Join-Path $p16 "outline.md")}; cwd=$v16} | ConvertTo-Json -Depth 5 -Compress
$null = $roIn | & $py $ro16 2>$null; $roRc = $LASTEXITCODE
$roBaks = @(Get-ChildItem (Join-Path $p16 "versions") -Filter "outline-*.md" -ErrorAction SilentlyContinue)
$roLog = Join-Path $p16 "versions\change-log.md"
Ok ($roRc -eq 0 -and $roBaks.Count -ge 1 -and (Test-Path $roLog) -and ([IO.File]::ReadAllText($roLog, $enc) -match "outline\.md")) "require_outline auto-backups existing outline with timestamp and logs edit time"
# 16e. paper_tools edge cases: forthcoming year, short zh title, bibtex --, Chinese CSV, non-.md render, bare_stats heading, case-insensitive OVERSTATED, report latest manuscript, polish frontmatter
$m16 = Join-Path $v16 "mock16.json"
[IO.File]::WriteAllText($m16, (@{"title:forthcoming tax study"=@(@{doi="10.1/f";title="Forthcoming Tax Study";year=2026;venue="AER";authors=@("A")})} | ConvertTo-Json -Depth 5), $enc)
$env:ERC_CROSSREF_MOCK = $m16
Ok ((PT16 @("cite","add","--key","forth26","--title","Forthcoming Tax Study","--year","forthcoming")) -match "verified") "cite add handles non-integer year (forthcoming) without crashing"
Remove-Item Env:\ERC_CROSSREF_MOCK -ErrorAction SilentlyContinue
$zhShort = Join-Path $v16 "02-Literature\shui.md"
[IO.File]::WriteAllText($zhShort, "---`ntype: literature`ncite_key: shui2024`ntitle: 税法学`nyear: 2024`n---`n", $enc)
Ok ((PT16 @("cite","from-note",$zhShort,"--offline")) -match "shui2024 -> manual") "cite from-note classifies short 3-char Chinese title as manual"
$zhCsv = Join-Path $v16 "03-Data\processed\zh.csv"
New-Item -ItemType Directory -Force (Split-Path $zhCsv) | Out-Null
[IO.File]::WriteAllText($zhCsv, "模型,系数,标准误`n基准回归,-0.12,0.03`n稳健性,-0.11,0.04`n", $enc)
Ok ((PT16 @("results","import",$zhCsv,"--prefix","cn")) -match "已登记 4.*rc=0") "results import handles Chinese CSV row/column headers"
$txtIn = Join-Path $p16 "raw.txt"; [IO.File]::WriteAllText($txtIn, "值 {{res:r1}}`n", $enc)
Ok ((PT16 @("results","render",$txtIn)) -match "raw\.txt\.rendered.*rc=0" -and ([IO.File]::ReadAllText($txtIn, $enc) -match "\{\{res:r1\}\}")) "results render on non-.md writes .rendered without overwriting input"
Ok ((Test-Path (Join-Path $v16 "_erc-tmp\raw.txt.rendered")) -and -not (Test-Path "$txtIn.rendered")) "results render writes its intermediate to _erc-tmp/, not beside the draft"
$hdFile = Join-Path $p16 "hd.md"; [IO.File]::WriteAllText($hdFile, "---`nversion: 1.2`n---`n## 3.1 识别策略`n正文无裸统计 {{res:r1}}。`n", $enc)
Ok ((PT16 @("results","check",$hdFile)) -match "警告 0") "bare_stats ignores YAML frontmatter and markdown heading numbers"
$enOver = Join-Path $p16 "en_over.md"; [IO.File]::WriteAllText($enOver, "<!-- claim: C1 -->`n`nEnforcement Causes higher compliance {{res:r1}} [@k16].`n", $enc)
Ok ((PT16 @("--project","p1","claim","check",$enOver,"--strict")) -match "(?s)OVERSTATED.*rc=1") "claim check binds blank-line claim tag and catches capitalized Causes"
[IO.File]::WriteAllText((Join-Path $p16 "draft.md"), "旧草稿 {{res:r1}} ⟦问：旧问题⟧`n", $enc)
$rep16 = (PT16 @("--project","p1","report","--json")) -replace '\|rc=\d+$',''
$rj16 = $rep16 | ConvertFrom-Json
Ok ($rj16.open_questions -eq 0 -and $rj16.numbers_linked -eq 1 -and $rj16.manuscript -match "final\.md") "report measures only latest manuscript (final.md), no double-counting or stale draft questions"
$pf0 = Join-Path $p16 "pf0.md"; $pf1 = Join-Path $p16 "pf1.md"
[IO.File]::WriteAllText($pf0, "---`nupdated: 2026-11-20`n---`n结果 {{res:r1}} [@k16]。`n", $enc)
[IO.File]::WriteAllText($pf1, "---`nupdated: 2026-11-21`n---`n估计结果 {{res:r1}} [@k16]。`n", $enc)
Ok ((PT16 @("polish","check","--before",$pf0,"--after",$pf1)) -match "通过.*rc=0") "polish check ignores YAML frontmatter date changes"
# 16f. wiki_lint code-block wikilink skip, multi-project index & link-map isolation
foreach ($pn in "p1","p2") {
    [IO.File]::WriteAllText((Join-Path $v16 "01-Research-Projects\$pn\PROJECT.md"), "---`ntype: research-project`n---`n# $pn`n示例 ``[[not_a_real_link]]```n", $enc)
}
[IO.File]::WriteAllText((Join-Path $v16 "Meta\index.md"), "---`ntype: index`n---`n- [[p1/PROJECT]]`n- [[shui]]`n", $enc)
& $py -X utf8 $lint16 map --vault $v16 *> $null
$l16Out = (& $py -X utf8 $lint16 lint --vault $v16 --json) -join "`n"
$l16j = $l16Out | ConvertFrom-Json
Ok (@($l16j.findings | Where-Object { $_.msg -match "not_a_real_link" }).Count -eq 0) "wiki_lint ignores wikilinks inside inline code"
Ok (@($l16j.findings | Where-Object { $_.file -match "p2/PROJECT" -and $_.check -eq "index" }).Count -eq 1) "wiki_lint flags unindexed p2/PROJECT even when p1/PROJECT is indexed"
$lm16 = [IO.File]::ReadAllText((Join-Path $v16 "Meta\link-map.md"), $enc)
Ok ($lm16 -match "01-Research-Projects/p2/PROJECT\.md") "link-map correctly marks unlinked p2/PROJECT as orphan (no bleed from p1/PROJECT)"
# 16g. check_ars_updates mixed release, merge_hooks python prefix upgrade, sync-vault total size cap, erc_cli missing agy hook
$mockMix = Join-Path $v16 "ars_mix.json"
$manObj16 = [IO.File]::ReadAllText((Join-Path $pkg "tools\upstreams\ars.json"), $enc) | ConvertFrom-Json
[IO.File]::WriteAllText($mockMix, (@{releases=@(@{tag="v3.99.0"; published_at="2026-12-09"; name="Reviewer & Zotero"; body="Improves reviewer panel and zotero adapter"}); commits=@()} | ConvertTo-Json -Depth 6), $enc)
$mixOut = (& $py -X utf8 (Join-Path $pkg "tools\check_ars_updates.py") check --mock $mockMix --json 2>&1) -join "`n"
Ok ($LASTEXITCODE -eq 2 -and ($mixOut | ConvertFrom-Json).relevant_count -eq 1) "check_ars_updates keeps mixed release with relevant keywords instead of excluding it"
$mhPy = Join-Path $pkg "tools\merge_hooks.py"
$sj16 = Join-Path $v16 ".claude\settings.json"
& $py -X utf8 $mhPy $sj16 (Join-Path $payload ".claude\settings.hooks.json") --python-cmd python3 *> $null
Ok (([IO.File]::ReadAllText($sj16, $enc)) -match 'python3 .*protect_raw\.py') "merge_hooks upgrades existing hook python prefix to python3"
& $py -X utf8 $mhPy $sj16 (Join-Path $payload ".claude\settings.hooks.json") --python-cmd "py -3" *> $null
$sj16Txt = [IO.File]::ReadAllText($sj16, $enc)
Ok ($sj16Txt -match 'py -3 .*protect_raw\.py' -and ([regex]::Matches($sj16Txt, 'protect_raw\.py')).Count -eq 1) "merge_hooks upgrades python3 prefix to 'py -3' without duplicating the hook"
$shaPy3 = Get-Sha $sj16
& $py -X utf8 $mhPy $sj16 (Join-Path $payload ".claude\settings.hooks.json") --python-cmd "py -3" *> $null
Ok ((Get-Sha $sj16) -eq $shaPy3) "merge_hooks 'py -3' prefix is idempotent"
$tail16 = '(?s)session_context\.py\\" \|\| echo .{0,3}\[ERC 警告\]'
$old16 = [regex]::Replace($sj16Txt, ' \|\| echo [^"]*', '')
[IO.File]::WriteAllText($sj16, $old16, $enc)
& $py -X utf8 $mhPy $sj16 (Join-Path $payload ".claude\settings.hooks.json") --python-cmd "py -3" *> $null
Ok ($sj16Txt -match $tail16 -and $old16 -notmatch $tail16 -and ([IO.File]::ReadAllText($sj16, $enc)) -ceq $sj16Txt) "merge_hooks adds the 'Python did not start' warning to an older SessionStart hook, once"
$origAg = [IO.File]::ReadAllText((Join-Path $v16 "AGENTS.md"), $enc)
[IO.File]::WriteAllText((Join-Path $v16 "AGENTS.md"), ("x" * 20000) + "`n" + $origAg, $enc)
[IO.File]::AppendAllText((Join-Path $v16 "CLAUDE.local.md"), "`n- trigger sync`n", $enc)
& $py -X utf8 (Join-Path $pkg "tools\build_platform.py") sync-vault $v16 *> $null
Ok ($LASTEXITCODE -ne 0) "sync-vault refuses when total AGENTS.md (custom + block) exceeds 24,000 bytes"
Remove-Item -LiteralPath (Join-Path $v16 ".agents\hooks\protect_raw.py") -Force
& $py -X utf8 (Join-Path $pkg "tools\erc_cli.py") test --vault $v16 *> $null
Ok ($LASTEXITCODE -ne 0) "erc_cli test catches missing hook referenced in .agents/hooks.json"

# --- 17. Claude Code CLI 2.1.x adaptation ------------------------------------
}
if (Begin-Sec "17" "Claude Code CLI 2.1.x adaptation") {
$v17 = New-Vault
Ok ((Run-Install $v17 @("-Platform","claude","-WithHooks")) -eq 0) "v17 claude+hooks install exit 0"
$sj17 = [IO.File]::ReadAllText((Join-Path $v17 ".claude\settings.json"), $enc) | ConvertFrom-Json
Ok ($null -ne $sj17.hooks.SessionStart -and $sj17.hooks.SessionStart[0].hooks[0].timeout -eq 10 -and $sj17.hooks.PreToolUse[0].hooks[0].timeout -eq 10) "settings.json has SessionStart hook and timeout=10"
# upgrade path backfills missing timeout on existing hook
$oldNoTimeout = '{"hooks":{"PreToolUse":[{"matcher":"Write|Edit|MultiEdit|NotebookEdit|Bash|PowerShell","hooks":[{"type":"command","command":"python \"$CLAUDE_PROJECT_DIR/.claude/hooks/protect_raw.py\""}]}]}}'
[IO.File]::WriteAllText((Join-Path $v17 ".claude\settings.json"), $oldNoTimeout, $enc)
& $py -X utf8 (Join-Path $pkg "tools\merge_hooks.py") (Join-Path $v17 ".claude\settings.json") (Join-Path $payload ".claude\settings.hooks.json") *> $null
$sj17b = [IO.File]::ReadAllText((Join-Path $v17 ".claude\settings.json"), $enc) | ConvertFrom-Json
Ok ($sj17b.hooks.PreToolUse[0].hooks[0].timeout -eq 10 -and $null -ne $sj17b.hooks.SessionStart) "merge_hooks backfills timeout=10 and adds SessionStart"
# session_context.py: unfilled purpose.md -> warns; filled purpose + no active project -> silent; active project + compact -> restores stage
function SC17([hashtable]$In) {
    $ErrorActionPreference = "Continue"
    $prev = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
    try {
        $json = $In | ConvertTo-Json -Depth 5 -Compress
        return (($json | & $py (Join-Path $v17 ".claude\hooks\session_context.py") 2>$null) -join "`n")
    } finally { [Console]::OutputEncoding = $prev }
}
$scInit = SC17 @{cwd=$v17; source="startup"}
Ok ($scInit -match '"hookEventName":\s*"SessionStart"' -and $scInit -match 'purpose\.md') "session_context reports unfilled Meta/purpose.md on startup"
[IO.File]::WriteAllText((Join-Path $v17 "Meta\purpose.md"), "---`ntype: purpose`n---`n# 研究方向`n税收征管数字化与企业遵从`n", $enc)
Ok ((SC17 @{cwd=$v17; source="startup"}).Trim() -eq "") "session_context stays silent when purpose filled and no active project"
[IO.File]::WriteAllText((Join-Path $v17 "Meta\spec-ledger.json"), '{"entries":{"a.s1":{}}}', $enc)
$scAsk = SC17 @{cwd=$v17; source="startup"}
Ok ($scAsk -match "反向采访建档" -and (SC17 @{cwd=$v17; source="startup"}).Trim() -eq "") "session_context offers intake once when specs exist without an active project"
Ok (([IO.File]::ReadAllText((Join-Path $payload ".claude\ECONOMICS-RESEARCH.md"), $enc)) -match "研究选择归研究者，唯一硬线是不造假" -and (([IO.File]::ReadAllText((Join-Path $payload ".claude\ECONOMICS-RESEARCH.md"), $enc)) -match "用英语思考，用简体中文回复或作答[\s\S]*识别有效性优先[\s\S]*结果优先用图") -and -not (Test-Path (Join-Path $payload ".claude\skills\econometric-analysis\references\code-review-before-run.md"))) "core protocol leaves research choices to the researcher and ships no pre-run review gate"
Remove-Item (Join-Path $v17 "Meta\spec-ledger.json")
& $py -X utf8 (Join-Path $v17 ".claude\scripts\orchestrator.py") --vault $v17 init 01-Research-Projects\demo17 *> $null
$scComp = SC17 @{cwd=$v17; source="compact"}
Ok ($scComp -match 'ERC 压缩后状态恢复' -and $scComp -match 'demo17' -and $scComp -match 'S1') "session_context restores active project stage after compaction"
# Meta/memory: blank templates ship, rules.md + MEMORY.md entries are injected, user.md never, output is capped
Ok ((Test-Path (Join-Path $v17 "Meta\memory\user.md")) -and (Test-Path (Join-Path $v17 "Meta\memory\submissions.md"))) "installer ships Meta/memory templates (user, rules, environment, lessons, submissions, MEMORY)"
[IO.File]::WriteAllText((Join-Path $v17 "Meta\memory\rules.md"), "---`ntype: memory-rules`ninject: true`n---`n# Rules`n- 回归默认用Stata规则17`n", $enc)
[IO.File]::WriteAllText((Join-Path $v17 "Meta\memory\user.md"), "---`ntype: memory-user`n---`n- 用户画像机密标记17`n", $enc)
$scMem = SC17 @{cwd=$v17; source="startup"}
Ok ($scMem -match '回归默认用Stata规则17' -and $scMem -notmatch '用户画像机密标记17') "session_context injects inject:true rules.md but never user.md (inject: false)"
[IO.File]::WriteAllText((Join-Path $v17 "Meta\memory\rules.md"), ("---`ninject: true`n---`n# Rules`n" + (("- " + ("长" * 200) + "`n") * 40)), $enc)
$scBig = SC17 @{cwd=$v17; source="startup"}
Ok ($scBig.Length -lt 4500 -and $scBig -match '已截断') "session_context caps Meta/memory injection at about 3 KB"
$bigCtx = ($scBig | ConvertFrom-Json).hookSpecificOutput.additionalContext -split "`n"
$ruleLines = @($bigCtx | Where-Object { $_ -like "- *" })
Ok ($ruleLines.Count -ge 1 -and @($ruleLines | Where-Object { $_.Length -ne 202 }).Count -eq 0 -and $bigCtx[-1] -match "未注入 \d+ 行" -and $bigCtx[-1] -match "Meta/memory/rules\.md") "session_context truncation cuts on a line boundary and names the omitted memory file"
[IO.File]::WriteAllText((Join-Path $v17 "Meta\memory\lessons.md"), "---`ntype: memory-lessons`ninject: true`n---`n- 声明注入的经验标记17`n", $enc)
Ok ((SC17 @{cwd=$v17; source="startup"}) -match '声明注入的经验标记17') "session_context injection follows frontmatter inject: true, not file names"
[IO.File]::WriteAllText((Join-Path $v17 "Meta\memory\environment.md"), "# Env`npassword: hunter2abc`n", $enc)
$lintMem = (& $py -X utf8 (Join-Path $v17 ".claude\scripts\wiki_lint.py") lint --vault $v17 2>&1) -join "`n"
Ok ($lintMem -match 'memory-secret') "wiki_lint flags credentials written into Meta/memory"
$lesHead = "---`ntype: memory-lessons`ninject: false`n---`n# Lessons`n`n| 日期 | 领域 | 教训 | 来源 |`n|---|---|---|---|`n"
$lesPath = Join-Path $v17 "Meta\memory\lessons.md"
[IO.File]::WriteAllText($lesPath, $lesHead, $enc)
$lintL0 = (& $py -X utf8 (Join-Path $v17 ".claude\scripts\wiki_lint.py") lint --vault $v17 2>&1) -join "`n"
[IO.File]::WriteAllText($lesPath, $lesHead + "| 2026-12-01 | 数据 | lessonOK [verified: 2026-12] | [[demo]] |`n| 2026-12-01 | 数据 | lessonNoVerify | [[demo]] |`n| 2026-12-01 | 数据 | lessonNoLink [verified: 2026-12] | none |`n", $enc)
$lintL1 = (& $py -X utf8 (Join-Path $v17 ".claude\scripts\wiki_lint.py") lint --vault $v17 2>&1) -join "`n"
[IO.File]::WriteAllText($lesPath, $lesHead + ("| 2026-12-01 | 写作 | 合规 [verified: 2026-12] | [[demo]] |`n" * 13), $enc)
$lintL2 = (& $py -X utf8 (Join-Path $v17 ".claude\scripts\wiki_lint.py") lint --vault $v17 2>&1) -join "`n"
Ok ($lintL0 -notmatch 'memory-unverified|memory-cap' -and ([regex]::Matches($lintL1, 'memory-unverified')).Count -eq 2 -and $lintL1 -match 'lessonNoVerify' -and $lintL1 -match 'lessonNoLink' -and $lintL1 -notmatch 'lessonOK' -and $lintL2 -match 'memory-cap' -and $lintL2 -notmatch 'memory-unverified') "wiki_lint enforces lessons.md [verified: YYYY-MM] + source link and the 12-per-domain cap; blank template stays quiet"
$dom = Join-Path $v17 "Meta\domains\microdata.md"
[IO.File]::WriteAllText((Join-Path $v17 "domain-data.csv"), "a", $enc)
[IO.File]::WriteAllText($dom, "---`ntype: domain-guide`nchecked: 2000-01-01`ncovers: [domain-data.csv]`n---`n# d`n", $enc)
$lintDom = (& $py -X utf8 (Join-Path $v17 ".claude\scripts\wiki_lint.py") lint --vault $v17 2>&1) -join "`n"
Ok ($lintDom -match 'domain-drift' -and $lintDom -match 'changed after checked') "wiki_lint flags a domain file older than the data it covers"
[IO.File]::WriteAllText($dom, "---`ntype: domain-guide`nchecked: 2999-01-01`ncovers: [domain-data.csv]`n---`n# d`n", $enc)
$lintDom2 = (& $py -X utf8 (Join-Path $v17 ".claude\scripts\wiki_lint.py") lint --vault $v17 2>&1) -join "`n"
Ok ($lintDom2 -notmatch 'domain-drift') "wiki_lint is quiet once the domain file is re-checked"
$near = Join-Path $v17 "03-Data\processed\demo"; New-Item -ItemType Directory -Force $near | Out-Null
[IO.File]::WriteAllText((Join-Path $near "data.csv"), "a", $enc)
[IO.File]::WriteAllText((Join-Path $near "DOMAIN.md"), "---`ntype: domain-guide`nchecked: 2000-01-01`n---`n# d`n", $enc)
$lintDom3 = (& $py -X utf8 (Join-Path $v17 ".claude\scripts\wiki_lint.py") lint --vault $v17 2>&1) -join "`n"
Remove-Item -Recurse -Force $near
Ok ($lintDom3 -match 'demo/DOMAIN\.md[\s\S]*domain-drift') "wiki_lint checks a DOMAIN.md kept beside the data it describes (covers its own folder by default)"
$nearP = Join-Path $v17 "01-Research-Projects\pd"; New-Item -ItemType Directory -Force (Join-Path $nearP "paper") | Out-Null
[IO.File]::WriteAllText((Join-Path $nearP "paper\draft.md"), "a", $enc)
[IO.File]::WriteAllText((Join-Path $nearP "DOMAIN.md"), "---`ntype: domain-guide`nchecked: 2000-01-01`n---`n# d`n", $enc)
$lintDom4 = (& $py -X utf8 (Join-Path $v17 ".claude\scripts\wiki_lint.py") lint --vault $v17 2>&1) -join "`n"
Remove-Item -Recurse -Force $nearP
$cpTxt = [IO.File]::ReadAllText((Join-Path $payload "Meta\collaboration-protocol.md"), $enc)
Ok ($cpTxt -match "先写完成条件" -and $cpTxt -match "按证据循环" -and $cpTxt -notmatch "三种退出|同一问题最多 3 轮|同一结果出现两次即停" -and ([IO.File]::ReadAllText((Join-Path $payload "Templates\analysis-log.md"), $enc)) -match "走不通的路") "protocol: done_when first and evidence over self-report kept as advice; round limits and stall exits removed; dead ends logged"
Ok ($cpTxt -match "合并规则" -and $cpTxt -match "提前开工" -and ([IO.File]::ReadAllText((Join-Path $payload "Templates\handoff.md"), $enc)) -match "done_when") "protocol: split only where failures differ, early-start test, join rule, frozen outputs, side effects after confirmation; handoff carries done_when"
Ok ($lintDom4 -notmatch 'pd/DOMAIN\.md[^\n]*domain-drift') "a project DOMAIN.md does not flag drift when only paper drafts changed"
# subagent metadata: agents inherit all tools, effort medium
$ecAg = [IO.File]::ReadAllText((Join-Path $v17 ".claude\agents\econometrics-agent.md"), $enc)
$rvAg = [IO.File]::ReadAllText((Join-Path $v17 ".claude\agents\academic-reviewer.md"), $enc)
$agFree = @(Get-ChildItem (Join-Path $v17 ".claude\agents") -Filter *.md | Where-Object { $t = [IO.File]::ReadAllText($_.FullName, $enc); $t -notmatch '(?m)^(tools|disallowedTools|data_access_level):' -and $t -match '(?m)^effort:\s*medium' })
Ok ($man0.agents.Count -gt 0 -and $agFree.Count -eq $man0.agents.Count -and $ecAg -notmatch '唯一可用 Shell' -and $rvAg -notmatch '(?m)^effort:\s*high') "all manifest agents inherit every tool (no tools/disallowedTools/data_access_level) and run at effort medium"
# native Claude Code CLI validator (strict mode) when claude is installed
$claudeBin = Get-Command claude -ErrorAction SilentlyContinue
if ($claudeBin) {
    $script:optional++
    $ErrorActionPreference = "Continue"
    & $claudeBin.Source plugin validate --strict (Join-Path $v17 ".claude") *> $null
    Ok ($LASTEXITCODE -eq 0) "claude plugin validate --strict passes on installed .claude"
}

}
# --- 18. optimization, SSOT manifest & performance invariants -----------------
if (Begin-Sec "18" "optimization & SSOT invariants") {
$manPath = Join-Path $pkg "tools\manifest.json"
Ok (Test-Path $manPath) "tools/manifest.json exists"
$man = [IO.File]::ReadAllText($manPath, $enc) | ConvertFrom-Json
$diskAgents = @(Get-ChildItem (Join-Path $payload ".claude\agents") -Filter *.md | ForEach-Object { $_.BaseName } | Sort-Object)
$diskSkills = @(Get-ChildItem (Join-Path $payload ".claude\skills") -Directory | ForEach-Object { $_.Name } | Sort-Object)
$diskHooks  = @(Get-ChildItem (Join-Path $payload ".claude\hooks") -Filter *.py | ForEach-Object { $_.Name } | Sort-Object)
Ok ((($man.agents | Sort-Object) -join ",") -eq ($diskAgents -join ",")) "manifest.agents matches payload/.claude/agents"
Ok ((($man.skills | Sort-Object) -join ",") -eq ($diskSkills -join ",")) "manifest.skills matches payload/.claude/skills"
Ok ((($man.hooks_claude | Sort-Object) -join ",") -eq ($diskHooks -join ",")) "manifest.hooks_claude matches payload/.claude/hooks"
$missingMeta = @($man.meta_required | Where-Object { -not (Test-Path (Join-Path $payload ($_ -replace '/', '\'))) })
Ok ($missingMeta.Count -eq 0) "all manifest.meta_required files exist in payload"
$ppRef = Join-Path $payload ".claude\skills\paper-polish\references\chinese-editing.md"
Ok ((Test-Path $ppRef) -and ([IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-polish\SKILL.md"), $enc)) -match "references/chinese-editing\.md" -and ([IO.File]::ReadAllText($ppRef, $enc)) -match "忠实原意") "paper-polish links the researcher's Chinese editing spec (references/chinese-editing.md)"
$docBad = @()
foreach ($df in @("README.md","docs\USAGE.md","CLAUDE.md")) {
    $dt = [IO.File]::ReadAllText((Join-Path $pkg $df), $enc)
    foreach ($pair in @(@('(\d+) 个\s*(?:必装\s*)?Skill\b', $man.skills.Count), @('(\d+) 个\s*Agent', $man.agents.Count), @('(?i)(\d+) 个\s*(?:可选\s*)?hooks?\b', $man.hooks_claude.Count))) {
        foreach ($mm in [regex]::Matches($dt, $pair[0])) { if ([int]$mm.Groups[1].Value -ne $pair[1]) { $docBad += "$df '$($mm.Value)' (manifest $($pair[1]))" } }
    }
}
Ok ($docBad.Count -eq 0) "README/USAGE/CLAUDE.md skill, agent and hook counts match manifest ($($docBad -join '; '))"
# context slimming: AGENTS.erc.md block stays within 14,000 bytes (leaving >=10 KB headroom below the 24 KB limit)
$blkBytes = [int](& $py -X utf8 -c "import sys; sys.path.insert(0, sys.argv[1]); import build_platform as bp; print(len(bp.build_rules_block(sys.argv[2]).encode('utf-8')))" (Join-Path $pkg "tools") $payload)
Ok ($blkBytes -le 14000) "slimmed AGENTS.erc.md block <= 14,000 bytes (got $blkBytes)"
# new-political-economy writing requirement: compact pointer in the template, full eight items in the style guide
$tplTxt18 = [IO.File]::ReadAllText((Join-Path $payload "CLAUDE.template.md"), $enc)
$sgTxt18 = [IO.File]::ReadAllText((Join-Path $payload "Meta\style-guide.md"), $enc)
Ok ($tplTxt18 -match "新政治经济学视角" -and $tplTxt18 -match 'Meta/style-guide\.md') "CLAUDE template routes paper writing to the new-political-economy requirement in style-guide"
$npeMissing18 = @(@("行为者与激励","政策内生性","规则与执行","竞争性解释","机制落到渠道","实证与规范分开","制度背景与外部效度","来源纪律") | Where-Object { $sgTxt18 -notmatch $_ })
Ok ($npeMissing18.Count -eq 0) "style-guide lists all eight new-political-economy requirements"
$sgQje18 = ($sgTxt18 -match "## 10\. QJE Paradigm") -and ($sgTxt18 -match "### A\. 理论模型") -and ($sgTxt18 -match "### B\. 计量模型") -and ($sgTxt18 -match "### C\. 回归结果的解释")
Ok $sgQje18 "style-guide carries the QJE paradigm section for theory model, econometric model and result interpretation"
$qjeRef18 = @("theory-modeling","paper-draft","academic-review","econometric-analysis") | Where-Object { -not ([IO.File]::ReadAllText((Join-Path $payload (".claude\skills\" + $_ + "\SKILL.md")), $enc) -match 'style-guide\.md`\s*§IV\.10') }
Ok (@($qjeRef18).Count -eq 0) "theory/draft/review/econometric skills point to the QJE paradigm section"
$sgScope18 = ($sgTxt18 -match "## 读取范围") -and ($sgTxt18 -match "/paper-polish.*II、III、VIII")
Ok $sgScope18 "style-guide declares a per-stage reading scope so skills do not load it whole"
$erTxt18 = [IO.File]::ReadAllText((Join-Path $payload ".claude\ECONOMICS-RESEARCH.md"), $enc)
$dcTxt18 = [IO.File]::ReadAllText((Join-Path $payload "Meta\decisions.md"), $enc)
Ok (($erTxt18 -match "上下文(?:与台账)?纪律") -and ($dcTxt18 -match "走不通的路径")) "context discipline rule and dead-ends log are shipped"
$ciTxt18 = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\causal-inference-audit\SKILL.md"), $enc)
Ok (($ciTxt18 -match "DML") -and ($ciTxt18 -match "test_calibration") -and ($ciTxt18 -match "不提供识别")) "causal audit covers DML and causal forest without treating them as identification"
# lightweight validate_paper catches both unknown [@key] and unknown {{res:id}}
$v18 = New-Vault
Ok ((Run-Install $v18 @("-Platform","claude")) -eq 0) "v18 install exit 0"
$p18 = Join-Path $v18 "01-Research-Projects\demo18\paper"
New-Item -ItemType Directory -Force $p18 | Out-Null
$d18 = Join-Path $p18 "draft.md"
[IO.File]::WriteAllText($d18, "测试引用 [@missing_k] 与缺失结果 {{res:missing_r}}。`n", $enc)
$prevEap18 = $ErrorActionPreference; $ErrorActionPreference = "Continue"
$vp18Out = ((@{tool_name="Write"; tool_input=@{file_path=$d18}; cwd=$v18} | ConvertTo-Json -Depth 5 -Compress) | & $py (Join-Path $v18 ".claude\hooks\validate_paper.py") 2>&1) -join "`n"
$vp18Rc = $LASTEXITCODE
$ErrorActionPreference = $prevEap18
Ok ($vp18Rc -eq 2 -and $vp18Out -match "missing_k" -and $vp18Out -match "missing_r") "lightweight validate_paper catches unknown citation and unknown result"
# refmgr O(N) dup index & single-walk pdf index match unindexed semantics
$rmCheck = & $py -X utf8 -c @"
import os, sys, tempfile
sys.path.insert(0, sys.argv[1])
import refmgr
entries = {
    'a2020': {'title': 'Tax Compliance in China', 'year': '2020', 'doi': '10.1000/abc'},
    'b2021': {'title': 'Platform Economy', 'year': '2021', 'doi': None},
}
idx = refmgr.build_dup_index(entries)
r1 = {'title': 'Other', 'year': '2020', 'doi': 'https://doi.org/10.1000/ABC'}
r2 = {'title': 'Platform Economy!', 'year': '2021', 'doi': None}
r3 = {'title': 'Platform Economy!', 'year': '2022', 'doi': None}
assert refmgr.find_duplicate(r1, entries, idx) == 'a2020'
assert refmgr.find_duplicate(r2, entries, idx) == 'b2021'
assert refmgr.find_duplicate(r3, entries, idx) is None
with tempfile.TemporaryDirectory() as td:
    sub = os.path.join(td, 'sub', 'deep')
    os.makedirs(sub)
    fp = os.path.join(sub, 'paper.pdf')
    open(fp, 'wb').write(b'%PDF')
    pidx = refmgr.build_pdf_index(td)
    assert refmgr.resolve_pdf(['internal-pdf://x/paper.pdf'], td, td, pidx) == os.path.abspath(fp)
print('OK')
"@ (Join-Path $payload ".claude\scripts")
Ok ($rmCheck -eq "OK") "refmgr indexed duplicate detection and PDF lookup match semantics"
# protect_raw UTF-8 stderr on Windows
$prChk = & $py -c @"
import json, subprocess, sys
inp = json.dumps({'tool_name': 'Edit', 'tool_input': {'file_path': '03-Data/raw/a.csv'}, 'cwd': sys.argv[2]}).encode('utf-8')
p = subprocess.run([sys.executable, sys.argv[1]], input=inp, capture_output=True)
o = json.loads(p.stdout)['hookSpecificOutput']
print('OK' if o['permissionDecision'] == 'ask' and '原始资料' in o['permissionDecisionReason'] else 'BAD')
"@ (Join-Path $payload ".claude\hooks\protect_raw.py") $v18
Ok ($prChk -eq "OK") "protect_raw asks with a readable reason"
# SOFT-GATE override audit: a forced gate pass records which conditions were waived; wiki_lint flags frequent overrides
$orc18 = Join-Path $v18 ".claude\scripts\orchestrator.py"
$lint18 = Join-Path $v18 ".claude\scripts\wiki_lint.py"
$ErrorActionPreference = "Continue"
& $py -X utf8 $orc18 --vault $v18 init 01-Research-Projects\demo-ov *> $null
& $py -X utf8 $orc18 --vault $v18 gate --decision pass --force --note "研究者坚持放行" *> $null
$ovLines = @([IO.File]::ReadAllLines((Join-Path $v18 "Meta\run-ledger.jsonl"), $enc) | Where-Object { $_ -match '"event": "gate"' })
$ovRec = if ($ovLines.Count -gt 0) { $ovLines[-1] | ConvertFrom-Json } else { $null }
Ok ($null -ne $ovRec -and $ovRec.forced -eq $true -and @($ovRec.unmet).Count -ge 1) "forced gate pass records the waived conditions (unmet) in the ledger"
function Lint-Override([int]$Total, [int]$Forced, [string]$Extra = '') {
    $ledgerLines = 1..$Total | ForEach-Object { $f = if ($_ -le $Forced) { ', "forced": true' + $Extra } else { '' }; '{"ts": "2026-11-23T00:00:00", "event": "gate", "decision": "pass"' + $f + '}' }
    [IO.File]::WriteAllLines((Join-Path $v18 "Meta\run-ledger.jsonl"), [string[]]$ledgerLines, $enc)
    $lo = (& $py -X utf8 $lint18 lint --vault $v18 --json) -join "`n"
    return @(($lo | ConvertFrom-Json).findings | Where-Object { $_.check -eq "override" }).Count
}
Ok ((Lint-Override 10 4) -eq 1) "wiki_lint warns when more than 30% of the last 10 gate passes were forced"
Ok ((Lint-Override 10 1) -eq 0) "wiki_lint is silent when overrides are rare"
Ok ((Lint-Override 10 4 ', "unmet": ["artifact missing"]') -eq 1) "wiki_lint counts forced passes that waived a condition (unmet)"
Ok ((Lint-Override 10 10 ', "unmet": []') -eq 0) "wiki_lint ignores --force when nothing was actually unmet"
Ok ((Lint-Override 2 2) -eq 0) "wiki_lint needs at least 3 gate passes before judging overrides"
# focus-driven ingest: the skill documents per-focus re-ingestion and the literature note template carries a focus field
$ingTxt = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\ingest-source\SKILL.md"), $enc)
$litTpl = [IO.File]::ReadAllText((Join-Path $payload "Templates\literature-note.md"), $enc)
Ok ($ingTxt -match "本次 focus" -and $ingTxt -match "换 focus 重新摄入" -and $litTpl -match "(?m)^focus:" -and $litTpl -match "Focus 视角") "ingest-source supports per-focus (re-)ingestion; literature note template has focus field and section"
$studyTpl = [IO.File]::ReadAllText((Join-Path $payload "Templates\paper-study.md"), $enc)
Ok ($ingTxt -match "学习模式" -and $ingTxt -match "paper-study\.md" -and $studyTpl -match "(?m)^card: study" -and $studyTpl -match "## 一、数据" -and $studyTpl -match "## 二、识别与方法" -and $studyTpl -match "## 三、结论") "ingest-source study mode writes the data / identification-method / conclusion study card"
$areaTpl = [IO.File]::ReadAllText((Join-Path $payload "Templates\area-page.md"), $enc)
$qwTxt = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\query-wiki\SKILL.md"), $enc)
Ok ($areaTpl -match "(?m)^type: area" -and $areaTpl -match "## 一、常用数据" -and $areaTpl -match "## 二、识别与方法" -and $areaTpl -match "## 三、主要结论" -and $ingTxt -match "05-Areas/<领域>\.md" -and $qwTxt -match "05-Areas/<领域>\.md") "study mode feeds 05-Areas area pages; query-wiki reads them first"
$draftTxt = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-draft\SKILL.md"), $enc)
$polTxt = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-polish\SKILL.md"), $enc)
$refTxt = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-refine\SKILL.md"), $enc)
Ok ($draftTxt -match "表图与正文数字同源" -and $polTxt -match "表图与正文一一对应" -and $refTxt -match "表图与正文数字同源") "draft/polish/refine bind table cells, figure data and prose to the same results id"
Ok ($ingTxt -match "pandoc <文件> -t gfm" -and $ingTxt -match "officecli view" -and $refTxt -match "paper_tools\.py build" -and $refTxt -match "officecli validate") "Office files default to pandoc + officecli (ingest); Word export goes through paper_tools build"
$tplTxt = [IO.File]::ReadAllText((Join-Path $payload "CLAUDE.template.md"), $enc)
$cpTxt = [IO.File]::ReadAllText((Join-Path $payload "Meta\collaboration-protocol.md"), $enc)
$vmTxt = [IO.File]::ReadAllText((Join-Path $payload "Meta\vault-map.md"), $enc)
Ok ($cpTxt -match "_erc-tmp/" -and $cpTxt -match "paper/versions/" -and $cpTxt -match "## 5\. 文件更新与中间文件" -and $vmTxt -match "_erc-tmp") "file-update hygiene rule: update in place, old drafts to paper/versions, intermediates in _erc-tmp"
# production hardening: stage dispatch circuit-breaker, core-dir delete guard, duration_ms trace, summary compression & Pre-RAG
$v18b = New-Vault
Ok ((Run-Install $v18b @("-Platform","claude","-WithHooks")) -eq 0) "v18b install exit 0"
$orc18b = Join-Path $v18b ".claude\scripts\orchestrator.py"
$grd18b = Join-Path $v18b ".claude\hooks\orchestrator_guard.py"
$rec18b = Join-Path $v18b ".claude\hooks\orchestrator_record.py"
$pr18b  = Join-Path $v18b ".claude\hooks\protect_raw.py"
$ErrorActionPreference = "Continue"
& $py -X utf8 $orc18b --vault $v18b init 01-Research-Projects\demo-cb *> $null
$s1Art = Join-Path $v18b "01-Research-Projects\demo-cb\PROJECT.md"
[IO.File]::WriteAllText($s1Art, "# demo-cb`n", $enc)
& $py -X utf8 $orc18b --vault $v18b artifact $s1Art *> $null
& $py -X utf8 $orc18b --vault $v18b gate --decision pass --note "ok" *> $null
# simulate 8 dispatches in S2: the 9th is no longer blocked or questioned
$cbLines = 1..8 | ForEach-Object { '{"ts":"2026-11-24T06:00:00+08:00","event":"dispatch_request","req_id":"r' + $_ + '","agent":"literature-agent","project":"demo-cb","stage":"S2"}' }
[IO.File]::AppendAllLines((Join-Path $v18b "Meta\run-ledger.jsonl"), [string[]]$cbLines, $enc)
& $py -X utf8 $orc18b --vault $v18b recover *> $null
$g9Out = ((@{tool_name="Agent"; tool_input=@{subagent_type="literature-agent"}; cwd=$v18b} | ConvertTo-Json -Depth 5 -Compress) | & $py $grd18b 2>&1) -join "`n"
$g9Rc = $LASTEXITCODE
& $py -X utf8 $orc18b --vault $v18b gate --decision revise --note "reset circuit breaker" *> $null
$g10Out = ((@{tool_name="Agent"; tool_input=@{subagent_type="literature-agent"}; cwd=$v18b} | ConvertTo-Json -Depth 5 -Compress) | & $py $grd18b 2>&1) -join "`n"
$g10Rc = $LASTEXITCODE
# match the ASCII part only: the hook prints UTF-8 but PowerShell decodes native stderr with the console code page (GBK on zh-CN)
Ok ($g9Rc -eq 0 -and $g9Out -notmatch '"ask"' -and $g10Rc -eq 0 -and $g10Out -notmatch '"ask"') "orchestrator_guard no longer stops a 9th dispatch in one stage (dispatch is only recorded)"
# protect_raw blocks shell delete on core dirs (Meta / 01-Research-Projects) while allowing normal Write and unrelated metadata delete
$delMeta = & $py -c "import json,subprocess,sys; p=subprocess.run([sys.executable,sys.argv[1]],input=json.dumps({'tool_name':'Bash','tool_input':{'command':'rm -rf Meta/index.md'},'cwd':sys.argv[2]}).encode(),capture_output=True); print(json.loads(p.stdout)['hookSpecificOutput']['permissionDecision'])" $pr18b $v18b
$delMetaData = & $py -c "import json,subprocess,sys; p=subprocess.run([sys.executable,sys.argv[1]],input=json.dumps({'tool_name':'Bash','tool_input':{'command':'rm 03-Data/metadata/tmp.txt'},'cwd':sys.argv[2]}).encode(),capture_output=True); print(p.returncode if not p.stdout else 'ask')" $pr18b $v18b
$wrProj = & $py -c "import json,subprocess,sys; p=subprocess.run([sys.executable,sys.argv[1]],input=json.dumps({'tool_name':'Write','tool_input':{'file_path':'01-Research-Projects/demo-cb/note.md'},'cwd':sys.argv[2]}).encode(),capture_output=True); print(p.returncode)" $pr18b $v18b
Ok ($delMeta -eq "ask" -and $delMetaData -eq "0" -and $wrProj -eq "0") "protect_raw blocks shell delete on core dirs without false-positive on metadata or Write"
# orchestrator_record computes duration_ms on SubagentStop and orchestrator.py trace summarizes per-stage stats
$null = (@{hook_event_name="SubagentStart"; agent_type="literature-agent"; agent_id="ag-trace-1"; cwd=$v18b} | ConvertTo-Json -Compress) | & $py $rec18b
$null = (@{hook_event_name="SubagentStop"; agent_type="literature-agent"; agent_id="ag-trace-1"; last_assistant_message="summary text"; cwd=$v18b} | ConvertTo-Json -Compress) | & $py $rec18b
$trJson = ((& $py -X utf8 $orc18b --vault $v18b trace --json) -join "`n") | ConvertFrom-Json
$stopRec = ([IO.File]::ReadAllLines((Join-Path $v18b "Meta\run-ledger.jsonl"), $enc) | Where-Object { $_ -match '"agent_id": "ag-trace-1"' -and $_ -match '"event": "stop"' } | Select-Object -Last 1) | ConvertFrom-Json
Ok ($null -ne $stopRec.duration_ms -and $stopRec.duration_ms -ge 0 -and $trJson.total_stops -ge 1 -and $trJson.total_dispatches -ge 9) "orchestrator_record writes duration_ms and orchestrator.py trace summarizes dispatches/stops"
# handoff summary compression, ingest-source anti-injection, Pre-RAG in planning skills
$hoTxt = [IO.File]::ReadAllText((Join-Path $payload "Templates\handoff.md"), $enc)
$rqTxt = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\research-question\SKILL.md"), $enc)
$tmTxt = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\theory-modeling\SKILL.md"), $enc)
Ok ($hoTxt -match "摘要压缩与落盘" -and $ingTxt -match "Prompt 注入" -and $rqTxt -match "link-map\.md" -and $tmTxt -match "link-map\.md") "handoff enforces summary compression, ingest-source isolates untrusted text, planning skills enforce Pre-RAG"
Remove-Item -LiteralPath $v18b -Recurse -Force -ErrorAction SilentlyContinue
}

# --- 19. kb_search (local full-text retrieval, no models) -----------------------
if (Begin-Sec "19" "kb_search local retrieval") {
$v19 = New-Vault
Ok ((Run-Install $v19 @("-Platform","all")) -eq 0) "v19 all-platform install exit 0"
$kbC = Join-Path $v19 ".claude\scripts\kb_search.py"
$kbA = Join-Path $v19 ".agents\scripts\kb_search.py"
Ok ((Test-Path $kbC) -and (Test-Path $kbA)) "kb_search.py installed for Claude and agy/Codex"
Ok ((Run-Check $v19) -eq 0) "checker passes with kb_search.py required"
$ErrorActionPreference = "Continue"
$kbTest = Join-Path $pkg "tests\kb_search_selftest.py"
$stOut = & $py -X utf8 $kbTest $kbC 2>&1
foreach ($ln in $stOut) {
    $m = [regex]::Match([string]$ln, '^\s+(PASS|FAIL) (.+)$')
    if ($m.Success) { Ok ($m.Groups[1].Value -eq "PASS") ("kb_search: " + $m.Groups[2].Value) }
}
Ok ($LASTEXITCODE -eq 0) "kb_search selftest exit 0 (installed Claude copy)"
& $py -X utf8 $kbA index --vault $v19 *> $null
Ok (($LASTEXITCODE -eq 0) -and (Test-Path (Join-Path $v19 ".erc-index\kb.sqlite")) -and (Test-Path (Join-Path $v19 ".erc-index\.gitignore"))) "agy/Codex copy indexes a fresh vault into .erc-index (self-ignored)"
$stJson = ((& $py -X utf8 $kbA stats --vault $v19) -join "
") | ConvertFrom-Json
Ok ($stJson.docs -gt 0 -and $null -eq $stJson.by_tier.legacy) "fresh-vault index has docs and skips .claude/.agents/Templates (no legacy tier)"
$nm = (& $py -X utf8 $kbA search "zzzz-no-such-term" --vault $v19) -join "
"
Ok (($LASTEXITCODE -eq 0) -and ($nm -match '"note": "no match"')) "no-hit search exits 0 with an explicit no-match note"
$skTxt = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\query-wiki\SKILL.md"), $enc)
$agSk = [IO.File]::ReadAllText((Join-Path $v19 ".agents\skills\query-wiki\SKILL.md"), $enc)
Ok ($skTxt -match "kb_search\.py" -and $agSk -match "\.agents/scripts/kb_search\.py" -and $agSk -notmatch "\.claude/scripts") "query-wiki calls kb_search.py; agy skill path rewritten to .agents/scripts"
# agy-wiki design fusion: fact-line lifecycle tags, --against survival check, current-picture, inspect, cross-platform skills & upstream manifest
$wl19 = Join-Path $v19 ".agents\scripts\wiki_lint.py"
$agIng = [IO.File]::ReadAllText((Join-Path $v19 ".agents\skills\ingest-source\SKILL.md"), $enc)
$agWl  = [IO.File]::ReadAllText((Join-Path $v19 ".agents\skills\wiki-lint\SKILL.md"), $enc)
Ok ($agIng -match "\.agents/scripts/wiki_lint\.py inspect" -and $agSk -match "\.agents/scripts/kb_search\.py orient" -and $agSk -match "check-cites" -and $agWl -match "--against" -and $agIng -notmatch "\.claude/scripts" -and $agWl -notmatch "\.claude/scripts") "agy/Codex skills auto-adapted with inspect, orient, check-cites and --against"
$vGit = New-Vault
New-Item -ItemType Directory -Force (Join-Path $vGit "02-Literature"),(Join-Path $vGit "06-Theories"),(Join-Path $vGit "Meta") | Out-Null
[IO.File]::WriteAllText((Join-Path $vGit "Meta\index.md"), "# Index`n- [[tax2024]]`n- [[vat-mech]]`n", $enc)
[IO.File]::WriteAllText((Join-Path $vGit "02-Literature\tax2024.md"), "---`ntype: literature`ncite_key: tax2024`nsources: []`nverification: verified`nupdated: 2026-11-27`n---`n- 标准税率为 13% [source: tax2024 | as-of: 2026-01-01]`n", $enc)
[IO.File]::WriteAllText((Join-Path $vGit "06-Theories\vat-mech.md"), "---`ntype: theory`nsources: []`nverification: verified`nupdated: 2026-11-27`n---`n<!-- current-picture:start -->`n- 现行税率 13% [source: tax2024 | as-of: 2026-01-01]`n<!-- current-picture:end -->`n", $enc)
$wlGood = ((& $py -X utf8 $wl19 lint --vault $vGit --json) -join "`n") | ConvertFrom-Json
Ok ($wlGood.errors -eq 0) "wiki_lint passes valid [source: ...] fact tags and current-picture block"
git -C $vGit init -q 2>$null; git -C $vGit config user.email "t@e.com"; git -C $vGit config user.name "t"
git -C $vGit add -A 2>$null; git -C $vGit commit -q -m "base" 2>$null
# lifecycle-only edit (adding valid_to) passes --against HEAD
[IO.File]::WriteAllText((Join-Path $vGit "02-Literature\tax2024.md"), "---`ntype: literature`ncite_key: tax2024`nsources: []`nverification: verified`nupdated: 2026-11-27`n---`n- 标准税率为 13% [source: tax2024 | as-of: 2026-01-01 | valid_to: 2026-10-01]`n", $enc)
$agOk = ((& $py -X utf8 $wl19 lint --vault $vGit --against HEAD --json) -join "`n") | ConvertFrom-Json
Ok ($agOk.errors -eq 0) "wiki_lint --against HEAD allows appending valid_to lifecycle field"
# deleting/altering fact line fails --against HEAD; malformed tag & unclosed current-picture also fail
[IO.File]::WriteAllText((Join-Path $vGit "02-Literature\tax2024.md"), "---`ntype: literature`ncite_key: tax2024`nsources: []`nverification: verified`nupdated: 2026-11-27`n---`n- 改写后的事实 [source: bad_tag_no_date]`n", $enc)
[IO.File]::WriteAllText((Join-Path $vGit "06-Theories\vat-mech.md"), "---`ntype: theory`nsources: []`nverification: verified`nupdated: 2026-11-27`n---`n<!-- current-picture:start -->`n普通段落非列表`n", $enc)
$agBad = ((& $py -X utf8 $wl19 lint --vault $vGit --against HEAD --json) -join "`n") | ConvertFrom-Json
$chkNames = @($agBad.findings | ForEach-Object { $_.check })
Ok ($agBad.errors -ge 3 -and ($chkNames -contains "against") -and ($chkNames -contains "source-tag") -and ($chkNames -contains "current-picture")) "wiki_lint catches --against fact deletion, malformed source-tag and unclosed current-picture"
# stdlib inspect: UTF-16 CSV, HTML table, and minimal DOCX
$utf16Csv = Join-Path $vGit "u16.csv"
[IO.File]::WriteAllText($utf16Csv, "id,val`n1,100`n", [System.Text.Encoding]::Unicode)
$htmlF = Join-Path $vGit "tbl.html"
[IO.File]::WriteAllText($htmlF, "<html><head><style>x{}</style></head><body><table><tr><td>税种</td><td>13%</td></tr></table></body></html>", $enc)
$docxF = Join-Path $vGit "sample.docx"
$mkDocx = Join-Path $vGit "mk_docx.py"
[IO.File]::WriteAllText($mkDocx, "import zipfile, sys`nwith zipfile.ZipFile(sys.argv[1], 'w') as z:`n    z.writestr('word/document.xml', '<w:document xmlns:w=""http://schemas.openxmlformats.org/wordprocessingml/2006/main""><w:body><w:p><w:r><w:t>Tax Policy Note</w:t></w:r></w:p></w:body></w:document>')`n", $enc)
& $py $mkDocx $docxF
$prevOE19 = [Console]::OutputEncoding; [Console]::OutputEncoding = [System.Text.Encoding]::UTF8  # python -X utf8 emits UTF-8; do not depend on the console code page (936 on Chinese Windows)
$iCsv = ((& $py -X utf8 $wl19 inspect $utf16Csv --extract --json) -join "`n") | ConvertFrom-Json
$iHtml = ((& $py -X utf8 $wl19 inspect $htmlF --extract --json) -join "`n") | ConvertFrom-Json
$iDocx = ((& $py -X utf8 $wl19 inspect $docxF --extract --json) -join "`n") | ConvertFrom-Json
[Console]::OutputEncoding = $prevOE19
Ok ($iCsv.encoding -eq "utf-16" -and $iCsv.text -match "1,100" -and $iHtml.text -match "税种 \| 13%" -and $iDocx.encoding -eq "ooxml" -and $iDocx.text -match "Tax Policy Note") "wiki_lint inspect extracts UTF-16 CSV, HTML tables and DOCX with pure stdlib"
$upList = ((& $py -X utf8 (Join-Path $pkg "tools\check_upstreams.py") list 2>&1) -join "`n")
Ok ($LASTEXITCODE -eq 0 -and $upList -match "agy-wiki") "check_upstreams list includes agy-wiki"
# upstream evolution layer: every adopted pattern has live test anchors; a baseline moves only with a written review
$upVer = ((& $py -X utf8 (Join-Path $pkg "tools\check_upstreams.py") verify --json 2>&1) -join "`n"); $rcVer = $LASTEXITCODE
Ok ($rcVer -eq 0 -and $upList -match "ars ") "check_upstreams verify: every adopted pattern's test anchors exist (ars manifest now in tools/upstreams)"
$evo = Join-Path ([IO.Path]::GetTempPath()) ("erc-evo-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Force -Path $evo | Out-Null
Copy-Item -Recurse (Join-Path $pkg "tools") (Join-Path $evo "tools"); Copy-Item -Recurse (Join-Path $pkg "tests") (Join-Path $evo "tests")
$aersP = Join-Path $evo "tools\upstreams\aers.json"
$aersJ = [IO.File]::ReadAllText($aersP, $enc) | ConvertFrom-Json; $deadAnchor = "dead anchor " + [guid]::NewGuid().ToString("N"); $aersJ.adopted_patterns[0].tests = @($deadAnchor)
[IO.File]::WriteAllText($aersP, ($aersJ | ConvertTo-Json -Depth 8), $enc)
$evoUp = Join-Path $evo "tools\check_upstreams.py"
$prevEnc = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc  # read the checker's UTF-8 output as UTF-8
$bad = ((& $py -X utf8 $evoUp verify 2>&1) -join "`n"); $rcBad = $LASTEXITCODE
$poJ = Join-Path $evo "tools\upstreams\paper-orchestra.json"; $poSha0 = Get-Sha $poJ
$noRev = ((& $py -X utf8 $evoUp mark-audited --repo paper-orchestra --sha deadbeef12 2>&1) -join "`n"); $rcNoRev = $LASTEXITCODE
[Console]::OutputEncoding = $prevEnc
Ok ($rcBad -eq 1 -and $bad -match $deadAnchor -and $rcNoRev -ne 0 -and $noRev -match "reviews/paper-orchestra" -and (Get-Sha $poJ) -eq $poSha0) "verify fails on a dead test anchor; mark-audited refuses without a review naming the new SHA"
$ErrorActionPreference = "Continue"
& git -C $evo init -q 2>$null; & git -C $evo add tools 2>$null
& git -C $evo -c user.name=t -c user.email=t@example.invalid -c core.autocrlf=false commit -qm base 2>$null
$agP = Join-Path $evo "tools\upstreams\agentero.json"
$agJ = [IO.File]::ReadAllText($agP, $enc) | ConvertFrom-Json; $agJ.adopted_patterns = @()
[IO.File]::WriteAllText($agP, ($agJ | ConvertTo-Json -Depth 8), $enc)
$prevEnc = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
$gone = ((& $py -X utf8 $evoUp verify 2>&1) -join "`n"); $rcGone = $LASTEXITCODE
[Console]::OutputEncoding = $prevEnc
$ErrorActionPreference = "Stop"
Ok ($rcGone -eq 1 -and $gone -match "rate-limit-backoff") "verify fails when an upstream record loses a pattern that HEAD had"
Remove-Item -Recurse -Force $evo -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $vGit -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $v19 -Recurse -Force -ErrorAction SilentlyContinue
}

if (Begin-Sec "20" "Empirical line + chain integrity (AERS fusion)") {
$v20 = New-Vault
Ok ((Run-Install $v20 @("-Platform","all")) -eq 0) "v20 all-platform install exit 0"
Ok ((Test-Path (Join-Path $v20 ".claude\skills\replication-package\SKILL.md")) -and (Test-Path (Join-Path $v20 ".agents\skills\replication-package\SKILL.md")) -and (Test-Path (Join-Path $v20 "Templates\replication-readme.md"))) "replication-package skill and README template installed for Claude and agy/Codex"
$ErrorActionPreference = "Continue"
foreach ($t in @(@("tests\empirical_selftest.py", (Join-Path $v20 ".claude\scripts\paper_tools.py")), @("tests\evals\run_evals.py", "--chain", "--selftest"))) {
    $stOut = & $py -X utf8 (Join-Path $pkg $t[0]) $t[1..($t.Count - 1)] 2>&1
    foreach ($ln in $stOut) {
        $m = [regex]::Match([string]$ln, '^\s+(PASS|FAIL) (.+)$')
        if ($m.Success) { Ok ($m.Groups[1].Value -eq "PASS") ((Split-Path $t[0] -Leaf) + ": " + $m.Groups[2].Value) }
    }
    Ok ($LASTEXITCODE -eq 0) ((Split-Path $t[0] -Leaf) + " exit 0")
}
$gEmpty = Join-Path $v20 "grade-empty"; $gFull = Join-Path $v20 "grade-full"; New-Item -ItemType Directory -Force $gEmpty, $gFull | Out-Null
Get-ChildItem (Join-Path $pkg "tests\evals\fixtures") -Directory | ForEach-Object { Copy-Item (Join-Path $_.FullName "pass.md") (Join-Path $gFull ($_.Name + ".md")) }
& $py -X utf8 (Join-Path $pkg "tests\evals\run_evals.py") --grade $gEmpty *> $null; $gRc0 = $LASTEXITCODE
& $py -X utf8 (Join-Path $pkg "tests\evals\run_evals.py") --grade $gFull *> $null; $gRc1 = $LASTEXITCODE
Ok ($gRc0 -ne 0 -and $gRc1 -eq 0) "run_evals --grade fails loudly on missing answer files, passes a complete set of good answers"
$agPt = (& $py -X utf8 (Join-Path $v20 ".agents\scripts\paper_tools.py") --vault $v20 spec summary --json) -join "`n"
Ok (($LASTEXITCODE -eq 0) -and ($agPt -match '"logged": 0')) "agy/Codex paper_tools copy runs spec summary on a fresh vault"
Remove-Item -LiteralPath $v20 -Recurse -Force -ErrorAction SilentlyContinue
}

if (Begin-Sec "21" "SOP.md procedural memory (trails, intake, mounts)") {
$v21 = New-Vault
$v21Sib = New-Vault
Ok ((Run-Install $v21 @("-Platform","all")) -eq 0) "v21 all-platform install exit 0"
$orc21 = Join-Path $v21 ".claude\scripts\orchestrator.py"
$wl21 = Join-Path $v21 ".claude\scripts\wiki_lint.py"
$ErrorActionPreference = "Continue"
# 1. trails: +, -, x (hard inhibit + 150d review), ~ (cooldown -> precondition_gate), ! (neutral)
& $py -X utf8 $orc21 --vault $v21 trail "+" "target-pos" "ok" --date 2026-01-01 *> $null
& $py -X utf8 $orc21 --vault $v21 trail "x" "target-ban" "do not move" --date 2026-01-02 *> $null
& $py -X utf8 $orc21 --vault $v21 trail "~" "target-cool" "wait cite confirm" --until 2026-02-01 --req "cite_confirm" --date 2026-01-05 *> $null
& $py -X utf8 $orc21 --vault $v21 trail "!" "target-blip" "transient timeout" --date 2026-01-06 *> $null
$smEarly = ((& $py -X utf8 $orc21 --vault $v21 smell --date 2026-01-20 --json) -join "`n") | ConvertFrom-Json
$smLate  = ((& $py -X utf8 $orc21 --vault $v21 smell --date 2026-07-10 --json) -join "`n") | ConvertFrom-Json
Ok ($smEarly.targets.'target-ban'.state -eq "hard_inhibit" -and $smEarly.targets.'target-cool'.state -eq "cooldown" -and $smEarly.targets.'target-blip'.state -eq "neutral" -and $smEarly.targets.'target-blip'.weight -eq 0) "trails smell evaluates x=hard_inhibit, ~=cooldown, !=neutral(0.0)"
Ok ($smLate.targets.'target-ban'.state -eq "hard_inhibit_review" -and $smLate.targets.'target-cool'.state -eq "precondition_gate" -and $smLate.targets.'target-pos'.state -eq "regrown_grass") "trails smell decays across 180d: x->review, ~->precondition_gate, idle +->regrown_grass"
# 2. intake: auto-files staged card + PDF from 00-Inbox/ and registers SHA256 + index + log
$stDir = Join-Path $v21 "00-Inbox\batch1"
New-Item -ItemType Directory -Force $stDir | Out-Null
[IO.File]::WriteAllText((Join-Path $stDir "sample_paper.pdf"), "%PDF-1.4 dummy", $enc)
[IO.File]::WriteAllText((Join-Path $stDir "card21.md"), "---`ntype: literature`ntitle: `"Sample21`"`ncite_key: sample21`nverification: verified`nsources:`n  - `"02-Literature/_sources/sample_paper.pdf`"`n---`n# Sample21`n", $enc)
$inOut = ((& $py -X utf8 $orc21 --vault $v21 intake --json) -join "`n") | ConvertFrom-Json
Ok ($inOut.moved.Count -eq 2 -and $inOut.registered -eq 1 -and $inOut.indexed -eq 1 -and $inOut.logged -eq $true -and (Test-Path (Join-Path $v21 "02-Literature\card21.md")) -and (Test-Path (Join-Path $v21 "02-Literature\_sources\sample_paper.pdf"))) "orchestrator intake moves inbox batch, computes SHA256, updates index and log"
# 3. Meta/workspace.yaml logical mounts resolve sibling vault wikilinks without copying
New-Item -ItemType Directory -Force (Join-Path $v21Sib "04-MOC") | Out-Null
[IO.File]::WriteAllText((Join-Path $v21Sib "04-MOC\SharedHub21.md"), "---`ntype: moc`n---`n# SharedHub21`n", $enc)
[IO.File]::WriteAllText((Join-Path $v21 "02-Literature\card21.md"), "---`ntype: literature`ntitle: `"Sample21`"`ncite_key: sample21`nverification: verified`nsources:`n  - `"02-Literature/_sources/sample_paper.pdf`"`n---`nSee [[04-MOC/SharedHub21]].`n", $enc)
$lNoMnt = ((& $py -X utf8 $wl21 lint --vault $v21 --json) -join "`n") | ConvertFrom-Json
$noMntErr = @($lNoMnt.findings | Where-Object { $_.check -eq "link" -and $_.msg -match "SharedHub21" }).Count
Ok ($noMntErr -eq 1) "wiki_lint flags broken sibling wikilink before Meta/workspace.yaml mount"
$sibYamlPath = ($v21Sib -replace '\\', '/')
[IO.File]::WriteAllText((Join-Path $v21 "Meta\workspace.yaml"), "mounts:`n  sib: `"$sibYamlPath`"`n", $enc)
$lWithMnt = ((& $py -X utf8 $wl21 lint --vault $v21 --json) -join "`n") | ConvertFrom-Json
$withMntErr = @($lWithMnt.findings | Where-Object { $_.check -eq "link" -and $_.msg -match "SharedHub21" }).Count
Ok ($withMntErr -eq 0) "wiki_lint resolves sibling wikilink once mounted in Meta/workspace.yaml"
# 4. STATE.json includes gate_state and blockers summary
& $py -X utf8 $orc21 --vault $v21 init 01-Research-Projects\demo21 *> $null
$st21 = [IO.File]::ReadAllText((Join-Path $v21 "01-Research-Projects\demo21\STATE.json"), $enc) | ConvertFrom-Json
Ok ($st21.gate_state -eq "auto" -and $null -ne $st21.blockers) "STATE.json initializes with SOP.md gate_state and blockers fields"
# 5. cleanup: read-only audit flags temp + old _v2 draft without deleting, skips ledger-protected paths
New-Item -ItemType Directory -Force (Join-Path $v21 "_erc-tmp") | Out-Null
[IO.File]::WriteAllText((Join-Path $v21 "_erc-tmp\scratch.tmp"), "tmp", $enc)
New-Item -ItemType Directory -Force (Join-Path $v21 "01-Research-Projects\demo21\paper") | Out-Null
[IO.File]::WriteAllText((Join-Path $v21 "01-Research-Projects\demo21\paper\draft_v2.docx"), "old", $enc)
[IO.File]::WriteAllText((Join-Path $v21 "01-Research-Projects\demo21\paper\protected_v2.md"), "keep", $enc)
[IO.File]::WriteAllText((Join-Path $v21 "01-Research-Projects\demo21\results-ledger.json"), '{"entries":{"r1":{"source":"01-Research-Projects/demo21/paper/protected_v2.md"}}}', $enc)
$clOut = ((& $py -X utf8 $orc21 --vault $v21 cleanup --json) -join "`n") | ConvertFrom-Json
$clPaths = @($clOut.items | ForEach-Object { $_.path })
Ok (($clPaths -contains "_erc-tmp/") -and ($clPaths -contains "01-Research-Projects/demo21/paper/draft_v2.docx") -and ($clPaths -notcontains "01-Research-Projects/demo21/paper/protected_v2.md") -and (Test-Path (Join-Path $v21 "_erc-tmp\scratch.tmp"))) "orchestrator cleanup audits redundant files read-only and skips ledger-protected paths"
$vd21 = Join-Path $v21 "01-Research-Projects\demo21\paper\versions"; New-Item -ItemType Directory -Force $vd21 | Out-Null
1..5 | ForEach-Object { $f21 = Join-Path $vd21 ("draft-2026010{0}-120000.md" -f $_); [IO.File]::WriteAllText($f21, "v$_", $enc); (Get-Item $f21).LastWriteTime = [datetime]"2026-01-0$_" }
$sub21 = Join-Path $vd21 "draft-投稿-20260101-110000.md"; [IO.File]::WriteAllText($sub21, "s", $enc); (Get-Item $sub21).LastWriteTime = [datetime]"2026-01-01"
& $py -X utf8 $orc21 --vault $v21 cleanup --archive 01-Research-Projects/demo21/paper/versions *> $null; $arRc21 = $LASTEXITCODE
$man21 = @(Get-ChildItem (Join-Path $v21 "11-Archive\demo21") -Recurse -Filter manifest.csv)[0]
Ok ($arRc21 -eq 0 -and @(Get-ChildItem $vd21 -Filter "draft-2026*.md").Count -eq 3 -and (Test-Path $sub21) -and @(Import-Csv $man21.FullName -Encoding UTF8).Count -eq 2) "cleanup --archive keeps the newest 3 snapshots and milestones and writes a manifest"
& $py -X utf8 $orc21 --vault $v21 cleanup --restore ($man21.FullName.Substring($v21.Length + 1)) *> $null
$eap21 = $ErrorActionPreference; $ErrorActionPreference = "Continue"; & $py -X utf8 $orc21 --vault $v21 cleanup --archive 01-Research-Projects/demo21/paper/protected_v2.md *> $null; $prRc21 = $LASTEXITCODE; $ErrorActionPreference = $eap21
Ok (@(Get-ChildItem $vd21 -Filter "draft-2026*.md").Count -eq 5 -and $prRc21 -ne 0 -and (Test-Path (Join-Path $v21 "01-Research-Projects\demo21\paper\protected_v2.md"))) "cleanup --restore moves files back; a ledger-protected file is refused"
# 5b. context rot: CURRENT.md, out-of-use scripts, .ignore, archived files leave the index
$pd21 = Join-Path $v21 "01-Research-Projects\demo21"; $cd21 = Join-Path $pd21 "code\python"; $bd21 = Join-Path $pd21 "tmp\bak_0101\py"
New-Item -ItemType Directory -Force $cd21, $bd21 | Out-Null
foreach ($n21 in "main21", "clean21", "clean21_v2", "orphan21", "dropped21") { $f21 = Join-Path $cd21 "$n21.py"; [IO.File]::WriteAllText($f21, "x = 1`n", $enc); (Get-Item $f21).LastWriteTime = [datetime]"2026-01-01" }
[IO.File]::WriteAllText((Join-Path $cd21 "main21.py"), "import clean21, clean21_v2`n", $enc); (Get-Item (Join-Path $cd21 "main21.py")).LastWriteTime = [datetime]"2026-01-01"
[IO.File]::WriteAllText((Join-Path $bd21 "main21.py"), "x = 1`n", $enc)
& $py -X utf8 $orc21 --vault $v21 --project demo21 current --init *> $null
$cu21 = Join-Path $pd21 "CURRENT.md"
$blank21 = (@{hook_event_name="SessionStart"; source="startup"; cwd=$v21} | ConvertTo-Json -Compress | & $py -X utf8 (Join-Path $v21 ".claude\hooks\session_context.py") 2>$null) -join "`n"
Ok ((Test-Path $cu21) -and $blank21 -notmatch "ERC 现行清单") "current --init copies the template and a blank CURRENT.md is not injected"
[IO.File]::WriteAllText($cu21, "---`ntype: current-state`n---`n# 现行清单`n## 主程序`n1. ``code/python/main21.py```n2. ``code/python/gone21.py```n## 已放弃`n- 旧口径：``code/python/dropped21.py```n## 下一步`n- 重跑标记21`n", $enc)
$inj21 = (@{hook_event_name="SessionStart"; source="startup"; cwd=$v21} | ConvertTo-Json -Compress | & $py -X utf8 (Join-Path $v21 ".claude\hooks\session_context.py") 2>$null) -join "`n"
Ok ($inj21 -match "重跑标记21" -and $inj21 -match "以此为准" -and $inj21 -match "列出的文件不存在：code/python/gone21\.py" -and $inj21 -notmatch "不存在：[^\\]*dropped21") "SessionStart injects CURRENT.md and warns about listed files that are gone"
$cc21 = @((((& $py -X utf8 $orc21 --vault $v21 cleanup --json) -join "`n") | ConvertFrom-Json).items | Where-Object { $_.category -like "*code*" } | ForEach-Object { $_.category + "=" + (Split-Path $_.path -Leaf) })
Ok (($cc21 | Sort-Object) -join "," -eq "abandoned-code=dropped21.py,old-code-dir=bak_0101,unreferenced-code=orphan21.py,versioned-code=clean21_v2.py") "cleanup lists abandoned, duplicated, versioned and unreferenced scripts but not the live ones (got $($cc21 -join ','))"
$ig21 = Join-Path $v21 ".ignore"; [IO.File]::WriteAllText($ig21, "mine21/`n", $enc)
1..2 | ForEach-Object { & $py -X utf8 (Join-Path $pkg "tools\erc_cli.py") ignore --vault $v21 *> $null }
$it21 = [IO.File]::ReadAllText($ig21, $enc)
Ok ($it21 -match "mine21/" -and ([regex]::Matches($it21, "ERC:BEGIN")).Count -eq 1 -and $it21 -match "/11-Archive/") "installer adds one ERC block to .ignore and keeps the researcher's lines"
[IO.File]::WriteAllText((Join-Path $pd21 "oldnote21.md"), "---`ntype: note`n---`n# 旧口径`n`n旧结论 zqarchive21 的说明。`n", $enc)
$kb21 = Join-Path $v21 ".claude\scripts\kb_search.py"
$b421 = (& $py -X utf8 $kb21 search zqarchive21 --scope all --vault $v21 2>&1) -join "`n"
& $py -X utf8 $orc21 --vault $v21 cleanup --archive 01-Research-Projects/demo21/oldnote21.md *> $null
$af21 = (& $py -X utf8 $kb21 search zqarchive21 --scope all --vault $v21 2>&1) -join "`n"
Ok ($b421 -match "oldnote21" -and $af21 -notmatch "oldnote21") "a file moved by cleanup --archive leaves the search index"
# 5c. data description: missing processing details are reported once, never block, and a full section stays silent
$dh21 = Join-Path $v21 ".claude\hooks\data_description.py"; $dd21 = Join-Path $pd21 "paper\datadraft21.md"
function DH21([hashtable]$In) { (($In | ConvertTo-Json -Depth 5 -Compress) | & $py -X utf8 $dh21 2>$null) -join "`n" }
$body21 = "# 一、引言`n" + ("本文用双重差分和固定效应做回归，标准误聚类到户。" * 70) + "`n# 三、数据与变量`n"
[IO.File]::WriteAllText($dd21, $body21 + "本文使用某调查数据，因变量为家庭消费支出的对数。`n# 四、结果`n缩尾后结果不变。`n", $enc)
$dIn21 = @{hook_event_name="PostToolUse"; tool_name="Write"; cwd=$v21; tool_input=@{file_path=$dd21}}
$d1 = DH21 $dIn21; $dRc21 = $LASTEXITCODE; $d2 = DH21 $dIn21
Ok ($dRc21 -eq 0 -and $d1 -match '"systemMessage"' -and $d1 -match "异常值处理" -and $d1 -match "样本筛选的每一步" -and $d1 -match "依据哪篇文献" -and $d1 -match "平减" -and $d1 -match "data-description\.md" -and $d1 -notmatch '"decision"' -and $d2.Trim() -eq "") "data_description reminds researcher and Claude once about missing processing details and never blocks"
[IO.File]::WriteAllText($dd21, $body21 + "本文使用某机构发布的调查数据，2014—2020年四轮，观测单位为户×年。剔除年龄缺失的408户次，余8214户次。参照张三（2018），家庭消费以八类支出之和衡量，单位为元，取值大于零；拒答记为缺失。以2014年为基期按价格指数平减，上下1%缩尾，取对数时零值加1。各轮问法一致。未使用抽样权重。描述性统计见表1。`n# 四、结果`n略。`n", $enc)
Ok ((DH21 $dIn21).Trim() -eq "" -and (& $py -X utf8 (Join-Path $v21 ".claude\scripts\data_section.py") $dd21 --json | ConvertFrom-Json).missing.Count -eq 0) "data_description stays silent once the details are written"
[IO.File]::WriteAllText($dd21, $body21 + "本文使用某调查数据。`n", $enc)
$ds21 = DH21 @{hook_event_name="Stop"; cwd=$v21}
Ok ($ds21 -match "datadraft21" -and $ds21 -notmatch '"decision"' -and (DH21 @{hook_event_name="Stop"; cwd=$v21}).Trim() -eq "") "data_description on Stop reports the newest manuscript once without holding the session"
$long21c = "参保家庭的非医疗消费上升约百分之八，主要来自原先储蓄率高的家庭，这说明预防性储蓄确实下降。" * 6
[IO.File]::WriteAllText($dd21, $body21 + "略。`n# 四、基准结果`n表3第（1）列显示系数显著。$long21c`n第（2）列显示系数仍显著。$long21c`n回归结果表明结论成立。$long21c`n# 五、机制分析`n甲（2015）认为家庭不必再为看病存钱。$long21c`n", $enc)
$dr21 = DH21 $dIn21
Ok ($dr21 -match "结果写作提醒" -and $dr21 -match "没有与文献对话：四、基准结果[^、]" -and $dr21 -match "有 3 段以念表" -and $dr21 -match "results-dialogue\.md" -and $dr21 -notmatch '"decision"') "results sections without literature dialogue or read out column by column are reminded, never blocked"
[IO.File]::WriteAllText($dd21, $body21 + "略。`n# 四、基准结果`n两种解释在非医疗消费上分叉（乙，2019）。$long21c`n", $enc)
Ok ((& $py -X utf8 (Join-Path $v21 ".claude\scripts\data_section.py") $dd21 --results --json | ConvertFrom-Json).missing.Count -eq 0 -and (DH21 $dIn21) -notmatch "结果写作提醒") "results that engage the literature stay silent"
Remove-Item $dd21
# design equations are numbered and the note of every estimated exhibit names its equation
$eqP21 = Join-Path $pd21 "paper\eq21.md"; $ds21p = Join-Path $v21 ".claude\scripts\data_section.py"
$fill21 = "本文用双重差分和固定效应做回归，标准误聚类到户。" * 70
[IO.File]::WriteAllText($eqP21, "# 一、引言`n$fill21`n# 四、研究设计`n`$`$y=ax`$`$ （1）`n`n`$`$y=bz`$`$`n`n`$`$y=cw \tag{3}`$`$`n# 五、结果`n表1 基准结果`n注：（3）按公式（1）估计，控制固定效应。`n表2 机制`n注：括号内为标准误。`n图1 趋势`n注：资料来源为某调查。`n图2 动态效应`n注：按公式（7）估计，95%置信区间。`n图3 事件研究`n注：按公式（1）估计，竖线为置信区间。`n", $enc)
$eq1 = DH21 @{hook_event_name="PostToolUse"; tool_name="Write"; cwd=$v21; tool_input=@{file_path=$eqP21}}
Ok ($eq1 -match "公式编号提醒" -and $eq1 -match "有 1 个独立公式没有编号" -and $eq1 -match "导出 Word 时会丢失" -and $eq1 -match "引用了不存在的公式：（7）" -and $eq1 -match "哪个公式：表2[^、]" -and $eq1 -match "置信区间水平（95% 或 90%）：图3[^、]" -and $eq1 -notmatch '"decision"') "unnumbered equations, dead equation references and notes without an equation are reminded; descriptive figures are not"
[IO.File]::WriteAllText($eqP21, "# 一、引言`n$fill21`n# 四、研究设计`n`$`$y=ax`$`$ （1）`n`n`$`$`ny=bz`n`$`$ （2）`n# 五、结果`n表1 基准结果`n注：（3）第（1）—（3）列按公式（1）估计，第（4）列按公式（2）估计，括号内为标准误。`n", $enc)
Ok ((& $py -X utf8 $ds21p $eqP21 --equations --json | ConvertFrom-Json).missing.Count -eq 0) "numbered equations named in every note stay silent"
Remove-Item $eqP21
# IV results carry the first-stage F and the instrument tests
$ivP21 = Join-Path $pd21 "paper\iv21.md"; $ivIn21 = @{hook_event_name="PostToolUse"; tool_name="Write"; cwd=$v21; tool_input=@{file_path=$ivP21}}
$ivH21 = "# 一、引言`n$fill21`n# 五、结果`n本文以距离为工具变量，用2SLS估计。工具变量的第一阶段系数为正，工具变量满足排他性（甲，2015）。"
[IO.File]::WriteAllText($ivP21, $ivH21, $enc); $iv1 = DH21 $ivIn21
Ok ($iv1 -match "工具变量提醒.*第一阶段 F 统计量.*弱工具检验.*识别不足检验.*过度识别检验" -and $iv1 -notmatch "排他性的论证" -and $iv1 -match "iv-design\.md" -and $iv1 -notmatch '"decision"') "IV results without F statistic and instrument tests are reminded"
[IO.File]::WriteAllText($ivP21, $ivH21 + "第一阶段KP rk Wald F为35.2，有效F为34.8，高于临界值23.1；识别不足检验的p值为0.000；恰好识别，无法做过度识别检验。", $enc)
$ivA21 = [IO.File]::ReadAllText((Join-Path $payload "Templates\causal\iv.do"), $enc)
$ivQ21 = ((@{prompt="用工具变量做回归"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 (Join-Path $v21 ".claude\hooks\routing_hint.py")) -join " "
Ok ((& $py -X utf8 $ds21p $ivP21 --iv --json | ConvertFrom-Json).missing.Count -eq 0 -and $ivQ21 -match "Templates/causal/iv\.R" -and $ivQ21 -match "识别不足、过度识别" -and $ivA21 -match "weakivtest" -and $ivA21 -match "e\(idp\)" -and $ivA21 -match "e\(jp\)") "complete IV reporting stays silent; IV prompts point to the IV template and its tests"
Remove-Item $ivP21
$ivT21 = Join-Path $pd21 "output\tables\iv_tests.csv"; New-Item -ItemType Directory -Force (Split-Path $ivT21) | Out-Null
$ivS21 = @{hook_event_name="Stop"; cwd=$v21}; $q21 = [string][char]34
[IO.File]::WriteAllText($ivT21, ("~row_id~,~检验~,~数值~,~标准~,~判断~`n~t1~,~第一阶段 F（KP rk Wald F）~,~6.10~,~经验值 > 10~,~弱工具~`n~t3~,~识别不足（KP rk LM）p 值~,~0.020~,~< 0.10~,~通过~`n~t6~,~AR 检验 p 值~,~0.300~,~弱工具下仍有效~,~不显著~`n").Replace("~", $q21), $enc)
$ivf1 = DH21 $ivS21; $ivf2 = DH21 $ivS21
[IO.File]::WriteAllText($ivT21, ("~t1~,~第一阶段 F（KP rk Wald F）~,~35~,~经验值 > 10~,~通过~`n~t6~,~AR 检验 p 值~,~0.001~,~弱工具下仍有效~,~显著~`n").Replace("~", $q21), $enc)
$ivf3 = DH21 $ivS21
Ok ($ivf1 -match "工具变量未通过提醒.*第一阶段 F（KP rk Wald F） 不合格" -and $ivf1 -notmatch "识别不足（KP" -and $ivf2 -notmatch "未通过提醒" -and $ivf3 -notmatch "未通过提醒") "a failed instrument test in the output table is reported once; passing tables stay silent"
Remove-Item $ivT21
$ivR21 = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\causal-inference-audit\references\iv-remedies.md"), $enc); $rh21v = Join-Path $v21 ".claude\hooks\routing_hint.py"
$ivh1 = ((@{prompt="工具变量检验没有通过怎么办"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $rh21v) -join " "; $ivh2 = ((@{prompt="用工具变量做回归"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $rh21v) -join " "
Ok ($ivh1 -match "\[iv\].*iv-remedies\.md" -and $ivh2 -notmatch "\[iv\]" -and $ivR21 -match "不改检验值" -and $ivR21 -match "换设计" -and $ivR21 -match "不把不合格的 IV 写成合格") "failed instrument tests trigger the full remedy list, without faking a pass"
$slh = ((@{prompt="跑一个内生转换模型的回归"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $rh21v) -join " "
Ok ($slh -match "Templates/causal/selection\." -and $ivh1 -match "Heckman" -and $ivR21 -match "不能用来洗白失败的工具变量" -and $ivR21 -match "仍然需要排除变量" -and (Test-Path (Join-Path $v21 "Templates\causal\selection.do"))) "selection and switching models are offered as remedies, with an exclusion variable required"
# in-text citation form
$ciP21 = Join-Path $pd21 "paper\cite21.md"; $ciIn21 = @{hook_event_name="PostToolUse"; tool_name="Write"; cwd=$v21; tool_input=@{file_path=$ciP21}}
[IO.File]::WriteAllText($ciP21, "# 一、引言`n（陈卫等，2026）发现支出下降。人均支出下降，Deaton和Paxson（1998）。已有解释（甲乙（2015））不足（Chen 2020）。`n# 参考文献`n陈卫，2026。`n", $enc)
$ci1 = DH21 $ciIn21; $ci2 = (& $py -X utf8 (Join-Path $v21 ".claude\scripts\paper_tools.py") --vault $v21 format check $ciP21 2>&1) -join "`n"
Ok ($ci1 -match "引文格式提醒.*括号只放年份.*陈卫等，2026.*作者和年份都放进括号.*Deaton和Paxson（1998）.*括号套括号.*要有逗号.*Chen 2020" -and $ci1 -notmatch '"decision"' -and $ci2 -match "cite21\.md:2 文内引文格式") "non-standard in-text citations are reminded and listed by format check"
[IO.File]::WriteAllText($ciP21, "# 一、引言`nDeaton和Paxson（1998）发现支出下降，与陈卫等（2026）一致。做法参照甲乙（2015）。规模越大支出越低（Deaton和Paxson，1998；陈卫等，2026）。改革始于某年（见第三部分，2018年起）。Chen et al. (2020) find a decline (Chen and Li, 2019).`n", $enc)
Ok ((& $py -X utf8 $ds21p $ciP21 --cites) -match "没有发现问题") "standard narrative and sentence-end citations pass in Chinese and English"
Remove-Item $ciP21
$mg21 = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-draft\references\results-tables-figures.md"), $enc); $mgv21 = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\scientific-visualization\SKILL.md"), $enc)
Ok ($mg21 -match "优先横向合并或纵向合并" -and $mg21 -match "合并只改排版，不改数字" -and $mgv21 -match "sharey=True" -and $mgv21 -match "sharex=True") "related tables and figures are merged side by side or stacked, by shared axis or columns"
# rule memory: standing rules are kept and come back where they apply
$rmF21 = Join-Path $v21 "Meta\memory\writing-rules.md"; $rmO21 = [IO.File]::ReadAllText($rmF21, $enc); $rmS21 = Join-Path $v21 ".claude\scripts\rule_memory.py"
function RH21([string]$P, [string]$S) { ((@{hook_event_name="UserPromptSubmit"; prompt=$P; cwd=$v21; session_id=$S} | ConvertTo-Json -Compress) | & $py -X utf8 $rh21v) -join "`n" }
$rm1 = RH21 "补充：合并图表可以优先选择纵向合并" "rs1"; $rm2 = RH21 "补充：合并图表可以优先选择纵向合并" "rs1"; $rmT21 = [IO.File]::ReadAllText($rmF21, $enc)
Ok ($rm1 -match '"systemMessage".*规则已记入记忆.*R1' -and $rm2 -notmatch "规则已记入" -and $rmT21 -match "\| R1 \| [\d-]+ \| 图表 \| 合并图表可以优先选择纵向合并 \| 全库 \|") "a standing rule in the prompt is kept once, tagged with its scene, and the researcher is told"
$null = RH21 "第三段以后都不要改" "rs1"; $null = RH21 "为什么默认用聚类标准误？" "rs1"; $null = RH21 "记住我的邮箱密码是 abc12345" "rs1"
Ok ([IO.File]::ReadAllText($rmF21, $enc) -eq $rmT21) "one-off edits, questions and secrets never enter the rule memory"
$rm3 = RH21 "把图表画出来" "rs2"; $rm4 = RH21 "把图表画出来" "rs2"; $rm5 = RH21 "写引言部分" "rs2"
$null = (@{hook_event_name="SessionStart"; source="compact"; session_id="rs2"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 (Join-Path $v21 ".claude\hooks\session_context.py"); $rm6 = RH21 "把图表画出来" "rs2"
Ok ($rm3 -match "\[rules\].*：R1 合并图表.*B\d+ " -and $rm3 -notmatch "第一阶段 F、有效 F" -and $rm4 -notmatch "R1 合并" -and $rm5 -match "引言从疑问" -and $rm5 -notmatch "R1 合并" -and $rm6 -match "R1 合并") "rules come back by scene, the researcher's first, once per session and again after a compaction"
$rmp21 = Join-Path $pd21 "paper\rule21.md"; [IO.File]::WriteAllText($rmp21, "# 五、工具变量估计`n略。`n", $enc)
$rm7 = DH21 @{hook_event_name="PostToolUse"; tool_name="Write"; cwd=$v21; session_id="rs3"; tool_input=@{file_path=$rmp21; content="# 五、工具变量估计`n略。`n"}}
$rm8 = (& $py -X utf8 $rmS21 --vault $v21 edit R1 "合并图表优先横向") -join ""; $rm9 = (& $py -X utf8 $rmS21 --vault $v21 list) -join ""; $rm10 = (& $py -X utf8 $rmS21 --vault $v21 remove R1) -join ""
Ok ($rm7 -match "additionalContext.*\[rules\].*第一阶段 F、有效 F" -and $rm7 -notmatch "systemMessage" -and $rm8 -match "已改写 R1" -and $rm9 -match "R1 .*合并图表优先横向" -and $rm10 -match "已删除 R1" -and [IO.File]::ReadAllText($rmF21, $enc) -notmatch "\| R1 ") "writing a section brings its rules to Claude; rules can be listed, edited and removed"
[IO.File]::WriteAllText($rmF21, $rmO21, $enc); Remove-Item $rmp21
# regression necessity, table/text sync and polish delivery reminders reach the researcher
$cd21 = Join-Path $pd21 "code\stata"; New-Item -ItemType Directory -Force $cd21, (Join-Path $pd21 "output\tables") | Out-Null
$f1 = Join-Path $cd21 "90_first21.do"; $f2 = Join-Path $cd21 "91_more21.do"
$had21 = @(Get-ChildItem (Join-Path $pd21 "code") -Recurse -File | Where-Object { (Get-Content $_.FullName -Raw) -match "reghdfe|feols|regress" }).Count
[IO.File]::WriteAllText($f1, "reghdfe y x, absorb(id year) cluster(id)`n", $enc)
$n1 = DH21 @{hook_event_name="PostToolUse"; tool_name="Write"; cwd=$v21; tool_input=@{file_path=$f1}}
[IO.File]::WriteAllText($f2, "use a`nqui reghdfe y x z, absorb(id)`neststo m2: reghdfe y x w, absorb(id)`n", $enc)
$in21n = @{hook_event_name="PostToolUse"; tool_name="Write"; cwd=$v21; tool_input=@{file_path=$f2}}
$n2 = DH21 $in21n; $n3 = DH21 $in21n
Ok (($had21 -gt 0 -or $n1.Trim() -eq "") -and $n2 -match '"systemMessage".*新增回归提醒.*新增 2 处估计' -and $n2 -match "evidence-necessity" -and $n2 -notmatch '"decision"' -and $n3.Trim() -eq "") "added regressions remind the researcher to argue necessity once a day; a project's first regressions do not"
$tb21 = Join-Path $pd21 "output\tables\t21new.csv"; [IO.File]::WriteAllText($tb21, "a", $enc); $dm21 = Join-Path $pd21 "paper\draft21sync.md"; [IO.File]::WriteAllText($dm21, "x", $enc)
Get-ChildItem (Join-Path $pd21 "paper") -File | ForEach-Object { $_.LastWriteTime = (Get-Date).AddHours(-2) }
$sy1 = DH21 @{hook_event_name="Stop"; cwd=$v21}; $sy2 = DH21 @{hook_event_name="Stop"; cwd=$v21}
Ok ($sy1 -match "图表同步提醒.*t21new\.csv" -and $sy2 -notmatch "图表同步提醒") "tables newer than the manuscript remind the researcher to sync the text, once"
$pb21 = Join-Path $pd21 "paper\pol21.md"; $pa21 = Join-Path $pd21 "paper\pol21_润色.md"
[IO.File]::WriteAllText($pb21, "# 一`n首先，消费上升8.2%（张三，2018）。`n不变的一段。`n", $enc); [IO.File]::WriteAllText($pa21, "# 一`n消费上升8.2%（张三，2018）。`n不变的一段。`n", $enc)
$pt21p = Join-Path $v21 ".claude\scripts\paper_tools.py"; $lk21 = DH21 @{hook_event_name="Stop"; cwd=$v21}; $h21p = [IO.File]::ReadAllText($pb21, $enc)
& $py -X utf8 $pt21p polish report --before $pb21 --after $pa21 *> $null; $rcP1 = $LASTEXITCODE
$cmpT21 = [IO.File]::ReadAllText((Join-Path $pd21 "paper\pol21_润色_修改对照表.md"), $enc)
[IO.File]::WriteAllText($pa21, "# 一`n消费上升9.2%（张三，2018）。`n不变的一段。`n", $enc); & $py -X utf8 $pt21p polish report --before $pb21 --after $pa21 *> $null; $rcP2 = $LASTEXITCODE
$aud21 = [IO.File]::ReadAllText((Join-Path $pd21 "paper\pol21_润色_一致性审计.md"), $enc)
Ok ($lk21 -match "润色交付提醒.*修改对照表、一致性审计" -and $rcP1 -eq 0 -and $cmpT21 -match "改动 1 处" -and $rcP2 -eq 1 -and $aud21 -match "正文数字 .*不一致 \| 8\.2%? \| 9\.2" -and $h21p.Length -gt 10 -and [IO.File]::ReadAllText($pb21, $enc) -ceq $h21p) "polish report writes the comparison table and audit, catches a changed number, leaves the original alone; missing reports are reminded"
$mkD21 = "import sys,zipfile`ndef mk(p,n,f,t):`n    P=lambda s:'<w:p><w:r><w:t>%s</w:t></w:r></w:p>'%s`n    x='<w:document>'+P('up %s percent'%n)+'<w:p><m:oMath><m:r><m:t>%s</m:t></m:r></m:oMath></w:p>'%f+('<w:tbl>'+P('0.031***')+'</w:tbl>' if t else '')+'</w:document>'`n    z=zipfile.ZipFile(p,'w'); z.writestr('word/document.xml',x); z.close()`nd=sys.argv[1]`nmk(d+'/pol21a.docx','8.2','y=x',1); mk(d+'/pol21b.docx','8.2','y=x',1); mk(d+'/pol21c.docx','8.2','y=z',0)"
$dp21 = Join-Path $pd21 "paper"; $mkF21 = Join-Path $dp21 "pol21mk.py"; [IO.File]::WriteAllText($mkF21, $mkD21, $enc); & $py $mkF21 $dp21
& $py -X utf8 $pt21p polish report --before "$dp21\pol21a.docx" --after "$dp21\pol21b.docx" *> $null; $rcD1 = $LASTEXITCODE
& $py -X utf8 $pt21p polish report --before "$dp21\pol21a.docx" --after "$dp21\pol21c.docx" *> $null; $rcD2 = $LASTEXITCODE
$audD21 = [IO.File]::ReadAllText("$dp21\pol21c_一致性审计.md", $enc)
Ok ($rcD1 -eq 0 -and $rcD2 -eq 1 -and $audD21 -match "表格 .*不一致" -and $audD21 -match "公式 .*不一致 \| y=x \| y=z" -and $audD21 -match "显著性星号 .*不一致" -and $audD21 -match "正文数字 \| 2 \| 1") "polish report on Word files catches a lost table, stars and a changed formula"
Remove-Item $f1, $f2, $tb21, $dm21, (Join-Path $pd21 "paper\pol21*")
$rhN21 = Join-Path $v21 ".claude\hooks\routing_hint.py"
$nd21 = ((@{prompt="再补几个稳健性检验"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $rhN21) -join " "; $nd21b = ((@{prompt="解释一下这个回归"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $rhN21) -join " "
Ok ($nd21 -match "\[need\].*evidence-necessity\.md" -and $nd21b -notmatch "\[need\]" -and [IO.File]::ReadAllText((Join-Path $payload ".claude\ECONOMICS-RESEARCH.md"), $enc) -match "论断优先于回归") "asking for more tests brings the necessity questions; claims before regressions is a top rule"
$ap21c = [IO.File]::ReadAllText((Join-Path $payload "Templates\analysis-plan.md"), $enc); $dt21c = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\paper-draft\references\data-description.md"), $enc); $cr21c = [IO.File]::ReadAllText((Join-Path $payload ".claude\rules\code-and-data.md"), $enc)
Ok ($ap21c -match "文献依据（作者年份，页码或表号）" -and $dt21c -match "analysis-plan\.md" -and $dt21c -match "自创指标" -and $cr21c -match "变量处理当场记") "variable definitions carry their literature basis from the analysis plan through code to the data section"
# 6. Anthropic harness: PreCompact -> CHECKPOINT.md -> SessionStart(compact) & doctor [--fix]
$sc21 = Join-Path $v21 ".claude\hooks\session_context.py"
$null = ((@{hook_event_name="PreCompact"; trigger="auto"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $sc21 2>$null)
$cpFile21 = Join-Path $v21 "01-Research-Projects\demo21\CHECKPOINT.md"
$cpTxt21 = if (Test-Path $cpFile21) { [IO.File]::ReadAllText($cpFile21, $enc) } else { "" }
$scComp21 = ((@{hook_event_name="SessionStart"; source="compact"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $sc21 2>$null) -join "`n"
Ok ((Test-Path $cpFile21) -and $cpTxt21 -match "Session Checkpoint — demo21 \(S1" -and $scComp21 -match "CHECKPOINT\.md" -and $scComp21 -match "未满足退出条件") "PreCompact writes CHECKPOINT.md and SessionStart(compact) surfaces checkpoint + top exit gaps"
# doctor detects stale dispatch + context bloat (>6000 chars) + exit gap, and --fix recovers stale dispatch
$led21 = Join-Path $v21 "Meta\run-ledger.jsonl"
$nowIso21 = [DateTimeOffset]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss+00:00")
$staleLine = ('{"ts":"' + $nowIso21 + '","event":"start","agent":"literature-agent","agent_id":"a-stale","project":"demo21","stage":"S1"}') + "`n" + ('{"ts":"' + $nowIso21 + '","event":"stop","agent":"literature-agent","agent_id":"a-bloat","project":"demo21","stage":"S1","final_chars":9500}') + "`n"
[IO.File]::AppendAllText($led21, $staleLine, $enc)
$doc1 = ((& $py -X utf8 $orc21 --vault $v21 doctor --json) -join "`n") | ConvertFrom-Json
$doc1Rc = $LASTEXITCODE
$docKinds1 = @($doc1.issues | ForEach-Object { $_.kind })
Ok ($doc1Rc -eq 1 -and ($docKinds1 -contains "stale_dispatch") -and ($docKinds1 -contains "context_bloat") -and ($docKinds1 -contains "stage_exit_gap")) "orchestrator doctor diagnoses stale dispatch, subagent context bloat and stage exit gaps"
$doc2 = ((& $py -X utf8 $orc21 --vault $v21 doctor --fix --json) -join "`n") | ConvertFrom-Json
$docKinds2 = @($doc2.issues | ForEach-Object { $_.kind })
Ok (($doc2.fixed.Count -ge 1) -and ($docKinds2 -notcontains "stale_dispatch")) "orchestrator doctor --fix safely recovers stale dispatches without touching data or gates"
# 7. Plan-and-Execute replan + Layer-6 trace success_rate + Reflection hook on analysis-plan/outline
$rp21 = ((& $py -X utf8 $orc21 --vault $v21 replan --failed "数据源A缺失" --reason "仅覆盖2015年前" --pivot "改用数据源B" --json) -join "`n") | ConvertFrom-Json
$dec21 = [IO.File]::ReadAllText((Join-Path $v21 "Meta\decisions.md"), $enc)
$nxt21 = ((& $py -X utf8 $orc21 --vault $v21 next) -join "`n")
$cp21After = ((& $py -X utf8 $orc21 --vault $v21 checkpoint --json) -join "`n") | ConvertFrom-Json
Ok ($rp21.decisions_updated -eq $true -and $dec21 -match "数据源A缺失" -and $nxt21 -match "改用数据源B" -and ($cp21After.recent_replans -join "") -match "数据源A缺失") "orchestrator replan logs dead-end to Meta/decisions.md and surfaces in next and checkpoint"
& $py -X utf8 $orc21 --vault $v21 fail --agent literature-agent --reason "timeout" *> $null
$tr21 = ((& $py -X utf8 $orc21 --vault $v21 trace --json) -join "`n") | ConvertFrom-Json
Ok ($tr21.total_replans -ge 1 -and $null -ne $tr21.success_rate -and $tr21.success_rate -eq 0.5) "orchestrator trace reports replans and observability success_rate"
$vp21 = Join-Path $v21 ".claude\hooks\validate_paper.py"
$apBad21 = Join-Path $v21 "01-Research-Projects\demo21\analysis-plan.md"
[IO.File]::WriteAllText($apBad21, "# Analysis Plan`n仅写了一句描述。`n", $enc)
$apOut1 = ((@{tool_name="Write"; tool_input=@{file_path=$apBad21}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $vp21 2>&1) -join "`n"; $apRc1 = $LASTEXITCODE
[IO.File]::WriteAllText($apBad21, "# Analysis Plan`n规格 demo21.s1；证伪标准：事前趋势显著即证伪。`n", $enc)
$null = ((@{tool_name="Write"; tool_input=@{file_path=$apBad21}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $vp21 2>&1); $apRc2 = $LASTEXITCODE
$olBad21 = Join-Path $v21 "01-Research-Projects\demo21\paper\outline.md"
[IO.File]::WriteAllText($olBad21, "# Outline`n待确认 ⟦问：样本截止年份？⟧`n", $enc)
$olOut1 = ((@{tool_name="Write"; tool_input=@{file_path=$olBad21}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $vp21 2>&1) -join "`n"; $olRc1 = $LASTEXITCODE
Ok ($apRc1 -eq 2 -and $apOut1 -match "规格编号" -and $apOut1 -match "证伪标准" -and $apRc2 -eq 0 -and $olRc1 -eq 2 -and $olOut1 -match "未决问题") "validate_paper Reflection hook catches missing spec/falsification in analysis-plan and open questions in outline"
# 8. academic-writing-skills (WenyuChiou) native patterns: envelope, triad check, polish polarity, paper_tools doctor & deviation-boundary
$pt21 = Join-Path $v21 ".claude\scripts\paper_tools.py"
$ms21 = Join-Path $v21 "01-Research-Projects\demo21\paper\draft.md"
[IO.File]::WriteAllText($ms21, "# 引言`n开篇背景。`n`n## 基准结果`n<!-- claim: C1 -->`n政策使企业税负下降 5% [@smith2020]，主系数为 {{res:t2.b}}。`n`n## 结论`n收尾总结。`n", $enc)
$env21 = ((& $py -X utf8 $pt21 --vault $v21 envelope $ms21 --section "基准结果" --json) -join "`n") | ConvertFrom-Json
Ok ($LASTEXITCODE -eq 0 -and $env21.headings.Count -eq 3 -and $env21.scoped.title -eq "基准结果" -and $env21.scoped.prev_tail -match "开篇背景" -and ($env21.citations -contains "smith2020") -and ($env21.results -contains "t2.b")) "paper_tools envelope builds a compact manuscript spine with section neighbors and anchors"
$clean21 = Join-Path $v21 "01-Research-Projects\demo21\paper\clean.md"
$trDocx21 = Join-Path $v21 "01-Research-Projects\demo21\paper\tracked.docx"
$resp21 = Join-Path $v21 "01-Research-Projects\demo21\paper\response.md"
[IO.File]::WriteAllText($clean21, "Policy reduced tax burden by 5 percent.", $enc)
[IO.File]::WriteAllText($resp21, "## R1-C1`nWe added the requested robustness table in Section 4.2 and updated Table 3.`n", $enc)
$mkTr21 = Join-Path $v21 "mk_triad.py"
[IO.File]::WriteAllText($mkTr21, "import zipfile, sys`nxml = '<w:document xmlns:w=""http://schemas.openxmlformats.org/wordprocessingml/2006/main""><w:body><w:p><w:r><w:t>Policy </w:t></w:r><w:del><w:r><w:delText>increased</w:delText></w:r></w:del><w:ins><w:r><w:t>reduced</w:t></w:r></w:ins><w:r><w:t> tax burden by 5 percent.</w:t></w:r></w:p></w:body></w:document>'`nwith zipfile.ZipFile(sys.argv[1], 'w') as z: z.writestr('word/document.xml', xml)`n", $enc)
& $py $mkTr21 $trDocx21
$triOk21 = ((& $py -X utf8 $pt21 --vault $v21 triad check --clean $clean21 --tracked $trDocx21 --response $resp21 --json) -join "`n") | ConvertFrom-Json
$triRc21 = $LASTEXITCODE
Ok ($triRc21 -eq 0 -and $triOk21.ok -eq $true -and $triOk21.clean_vs_tracked_ratio -eq 1 -and ($triOk21.labels -contains "R1-C1")) "paper_tools triad check verifies Clean vs Tracked .docx accepted text and Response R#C# coverage"
$polA21 = Join-Path $v21 "pol_a.md"; $polB21 = Join-Path $v21 "pol_b.md"
[IO.File]::WriteAllText($polA21, "改革后企业有效税率下降5%。`n", $enc)
[IO.File]::WriteAllText($polB21, "改革后企业有效税率上升5%。`n", $enc)
$polOut21 = ((& $py -X utf8 $pt21 --vault $v21 polish check --before $polA21 --after $polB21 2>&1) -join "`n"); $polRc21 = $LASTEXITCODE
Ok ($polRc21 -eq 1 -and $polOut21 -match "方向极性翻转") "paper_tools polish check flags flipped polarity verb on the same number"
$pdoc21 = ((& $py -X utf8 $pt21 --vault $v21 doctor $ms21 --json) -join "`n") | ConvertFrom-Json
$pdocNames21 = @($pdoc21.checks | ForEach-Object { $_.check })
Ok ($pdoc21.checks.Count -eq 6 -and ($pdocNames21 -contains "cite_check") -and ($pdocNames21 -contains "results_check") -and ($pdocNames21 -contains "questions")) "paper_tools doctor aggregates manuscript checks in a single command"
$ecoTxt21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\econometric-analysis\SKILL.md"), $enc)
$refTxt21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\paper-refine\SKILL.md"), $enc)
Ok ($ecoTxt21 -match "供研究者核查与调整" -and $refTxt21 -match "供研究者内部调整" -and $ecoTxt21 -notmatch "严禁在论文正文" -and $refTxt21 -notmatch "禁止在论文正文") "plan deviation stays in analysis-log.md for the researcher; no ban on manuscript wording remains"
# 9. Second-Brain patterns: orchestrator wrapup + SessionStart pending carry-over + secret guard + procedure template
$wu21 = ((& $py -X utf8 $orc21 --vault $v21 wrapup --did "完成基准回归" --decided "固定县级聚类" --pending "补做异质性分组检验" --json) -join "`n") | ConvertFrom-Json
$logTxt21 = [IO.File]::ReadAllText((Join-Path $v21 "Meta\log.md"), $enc)
$scNext21 = ((@{cwd=$v21; source="startup"} | ConvertTo-Json -Compress) | & $py -X utf8 $sc21 2>$null) -join "`n"
Ok ($wu21.pending -eq "补做异质性分组检验" -and $logTxt21 -match "## \[\d{4}-\d{2}-\d{2}\] session \|" -and $scNext21 -match "上次会话待办" -and $scNext21 -match "补做异质性分组检验") "orchestrator wrapup appends session entry to Meta/log.md and SessionStart surfaces pending item"
$vf21 = Join-Path $v21 ".claude\hooks\validate_frontmatter.py"
New-Item -ItemType Directory -Force (Join-Path $v21 "08-Research-Notes") | Out-Null
$secNote21 = Join-Path $v21 "08-Research-Notes\leak_test.md"
[IO.File]::WriteAllText($secNote21, "---`ntype: query`n---`nAPI key: sk-1234567890abcdefghijklmnop`n", $enc)
$secOut21 = ((@{tool_name="Write"; tool_input=@{file_path=$secNote21}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $vf21 2>&1) -join "`n"; $secRc21 = $LASTEXITCODE
Ok ($secRc21 -eq 2 -and $secOut21 -match "Never store secrets") "validate_frontmatter warns when a markdown note contains a plaintext API key"
$procTpl21 = Join-Path $v21 "Templates\procedure.md"
Ok ((Test-Path $procTpl21) -and ([IO.File]::ReadAllText($procTpl21, $enc)) -match "开工必读" -and ([IO.File]::ReadAllText($procTpl21, $enc)) -match "动手前可问研究者") "installer ships Templates/procedure.md with pre-read links and ask-first checklist"
$defFile21 = Join-Path $v21 "01-Research-Projects\demo21\paper\defensive.md"
[IO.File]::WriteAllText($defFile21, "本文的局限在于样本仅覆盖制造业。诚然，本文未能检验长期效应。`n", $enc)
$defScan21 = ((& $py -X utf8 $pt21 --vault $v21 polish scan $defFile21 2>&1) -join "`n")
$pwAg21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\paper-writer-agent.md"), $enc)
$er21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\ECONOMICS-RESEARCH.md"), $enc)
Ok ($defScan21 -notmatch "防御性辩护写作" -and $pwAg21 -match "正面辩护主线" -and $pwAg21 -notmatch "禁止" -and $er21 -notmatch "禁止防御与辩护逻辑") "defensive-wording ban removed: polish scan no longer flags it, agent and core protocol argue the main line"
$phFile21 = Join-Path $v21 "01-Research-Projects\demo21\paper\posthoc.md"
[IO.File]::WriteAllText($phFile21, "脚注：本检验系看过主要结果之后补充的分析，属事后设定，未预先登记。`n", $enc)
$phHookOut = ((@{tool_name="Write"; tool_input=@{file_path=$phFile21}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $vp21 2>&1) -join "`n"; $phHookRc = $LASTEXITCODE
$phScan21 = ((& $py -X utf8 $pt21 --vault $v21 polish scan $phFile21 2>&1) -join "`n")
$rvAg21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\academic-reviewer.md"), $enc)
Ok ($phHookRc -eq 0 -and $phHookOut -notmatch "禁止在稿件" -and $phScan21 -notmatch "事后与预先登记披露" -and $rvAg21 -notmatch "不自行增设") "validate_paper hook, polish scan and academic-reviewer no longer flag post-hoc or pre-registration wording"
# 10. Harness hardening: same-error loop breaker, failure taxonomy -> evolve routing, gate RECEIPTS.md, path-scoped .claude/rules/
$grd21 = Join-Path $v21 ".claude\hooks\orchestrator_guard.py"
$evo21 = Join-Path $v21 ".claude\scripts\evolve.py"
$null = & $py -X utf8 $orc21 --vault $v21 fail --agent theory-agent --reason "missing C:/tmp/a1.csv row 12" --category tool 2>&1
$sfOut21 = ((& $py -X utf8 $orc21 --vault $v21 fail --agent theory-agent --reason "missing C:/tmp/b9.csv row 45" --category tool 2>&1) -join "`n")
$lbAskRaw21 = ((@{tool_name="Agent"; tool_input=@{subagent_type="theory-agent"; prompt="derive model; done_when: verified"}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $grd21 2>$null) -join "`n"
$lbAskObj21 = if ($lbAskRaw21) { $lbAskRaw21 | ConvertFrom-Json } else { $null }
& $py -X utf8 $orc21 --vault $v21 gate --decision revise --note "修正数据路径" *> $null
$lbClr21 = ((@{tool_name="Agent"; tool_input=@{subagent_type="theory-agent"; prompt="derive model; done_when: verified"}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $grd21 2>$null) -join "`n"
Ok ($sfOut21 -notmatch "熔断" -and [string]::IsNullOrWhiteSpace($lbAskRaw21) -and [string]::IsNullOrWhiteSpace($lbClr21)) "repeated identical failures are recorded but no longer trip a breaker or prompt"
1..3 | ForEach-Object { & $py -X utf8 $orc21 --vault $v21 fail --agent policy-analysis-agent --reason "hook denied write $_" --category permission *> $null }
$evoRep21 = ((& $py -X utf8 $evo21 --vault $v21 report --json) -join "`n") | ConvertFrom-Json
$evoPol21 = @($evoRep21.findings | Where-Object { $_.target -match "policy-analysis-agent" })
Ok ($evoPol21.Count -ge 1 -and $evoPol21[0].suggestion -match "permission" -and $evoPol21[0].suggestion -match "protect_raw") "evolve.py routes categorized agent failures to concrete substrate upgrade hints"
& $py -X utf8 $orc21 --vault $v21 gate --decision pass --note "问题与边界明确" --force *> $null
$rcpt21 = Join-Path $v21 "01-Research-Projects\demo21\RECEIPTS.md"
$rcptTxt21 = if (Test-Path $rcpt21) { [IO.File]::ReadAllText($rcpt21, $enc) } else { "" }
Ok ((Test-Path $rcpt21) -and $rcptTxt21 -match "PASS" -and $rcptTxt21 -match "问题与边界明确" -and $rcptTxt21 -match "机检结果") "orchestrator gate pass appends a readable 15-second receipt to project RECEIPTS.md"
$rPaper21 = Join-Path $v21 ".claude\rules\paper-writing.md"
$rCode21 = Join-Path $v21 ".claude\rules\code-and-data.md"
Ok ((Test-Path $rPaper21) -and (Test-Path $rCode21) -and ([IO.File]::ReadAllText($rPaper21, $enc)) -match "(?m)^paths:" -and ([IO.File]::ReadAllText($rCode21, $enc)) -match "(?m)^paths:") "installer deploys path-scoped .claude/rules/ with paths frontmatter"
# 11. RAG-Anything complementarity: multimodal sidecar inspect + modality-aware kb_search
$wl21 = Join-Path $v21 ".claude\scripts\wiki_lint.py"
$kb21 = Join-Path $v21 ".claude\scripts\kb_search.py"
$pdf21 = Join-Path $v21 "02-Literature\_sources\chetty2009.pdf"
$scDir21 = Join-Path $v21 "02-Literature\_sources\_parsed\chetty2009"
New-Item -ItemType Directory -Path $scDir21 -Force | Out-Null
[IO.File]::WriteAllText($pdf21, "%PDF-1.4 stub`n", $enc)
$scJson21 = '[{"type":"text","page_idx":0,"text":"Tax salience lowers demand response."},{"type":"table","page_idx":1,"table_caption":["Table 2 Baseline"],"table_body":"<table><tr><th>Var</th><th>Coef</th></tr><tr><td>Salience</td><td>-0.08</td></tr></table>"},{"type":"equation","page_idx":1,"text":"Y_{it} = \\beta D_{it} + \\epsilon_{it}"},{"type":"image","page_idx":1,"img_caption":["Figure 1 Event Study"],"img_path":"images/fig1.png"}]'
[IO.File]::WriteAllText((Join-Path $scDir21 "chetty2009_content_list.json"), $scJson21, $enc)
$ins21 = ((& $py -X utf8 $wl21 inspect $pdf21 --extract --json) -join "`n") | ConvertFrom-Json
Ok ($LASTEXITCODE -eq 0 -and $ins21.status -eq "ok" -and $ins21.encoding -eq "multimodal-json" -and $ins21.modalities.table -eq 1 -and $ins21.modalities.equation -eq 1 -and $ins21.modalities.image -eq 1 -and $ins21.text -match "\| Salience \| -0.08 \|" -and $ins21.text -match "path: images/fig1.png") "wiki_lint inspect parses MinerU/RAG-Anything multimodal content_list.json sidecar with stdlib only"
$litTbl21 = Join-Path $v21 "02-Literature\chetty_tbl.md"
$litTxt21 = Join-Path $v21 "02-Literature\chetty_txt.md"
[IO.File]::WriteAllText($litTbl21, "---`ntype: literature`ncite_key: chetty2009tbl`ntitle: Salience Table`n---`n## Main Results`nSalience effect:`n| Spec | Coef |`n| --- | --- |`n| DID | -0.08 |`n`n`$`$Y_{it} = \beta D_{it}`$`$`n", $enc)
[IO.File]::WriteAllText($litTxt21, "---`ntype: literature`ncite_key: chetty2009txt`ntitle: Salience Prose`n---`n## Discussion`nSalience prose discussion without tables or equations.`n", $enc)
$kbTbl21 = ((& $py -X utf8 $kb21 search "salience" --vault $v21 --modality table) -join "`n") | ConvertFrom-Json
$kbEq21 = ((& $py -X utf8 $kb21 search "salience" --vault $v21 --modality equation) -join "`n") | ConvertFrom-Json
Ok ($kbTbl21.total -eq 1 -and $kbTbl21.hits[0].cite_key -eq "chetty2009tbl" -and ($kbTbl21.hits[0].modalities -contains "table") -and ($kbTbl21.hits[0].modalities -contains "equation") -and $kbEq21.total -eq 1 -and $kbEq21.hits[0].cite_key -eq "chetty2009tbl") "kb_search indexes chunk modalities and filters accurately by --modality table/equation"
# 12. Upstream sync 2026-12-17: envelope whole-line budget & supp_refs, DOI agency check, index-size warning
$envFile21 = Join-Path $v21 "01-Research-Projects\demo21\paper\env_supp.md"
[IO.File]::WriteAllText($envFile21, "# Intro`nSee Appendix Table A1-A3 and Table S2.`n`n## Results`nLine one is complete.`nLine two has {{res:t1.b}} and is longer.`nLine three overflows budget.`n", $enc)
$env21b = ((& $py -X utf8 $pt21 --vault $v21 envelope $envFile21 --section "Results" --max-chars 42 --json) -join "`n") | ConvertFrom-Json
Ok ($env21b.scoped.truncated -eq $true -and $env21b.scoped.body -match "Line one is complete" -and $env21b.scoped.body -notmatch "t1\.b" -and ($env21b.supp_refs -contains "Appendix Table A1-A3") -and ($env21b.supp_refs -contains "Table S2") -and -not ($env21b.supp_refs -contains "Appendix Table A1")) "paper_tools envelope fits whole lines to budget and extracts supp ranges without duplicating single tokens"
$agMock21 = Join-Path $v21 "mock_agency.json"
[IO.File]::WriteAllText($agMock21, '{"doi:10.5281/zenodo.999999":[],"agency:10.5281/zenodo.999999":"datacite"}', $enc)
$oldMock21 = $env:ERC_CROSSREF_MOCK
$env:ERC_CROSSREF_MOCK = $agMock21
& $py -X utf8 $pt21 --vault $v21 cite add --key zenodo2025 --title "Tax Panel Dataset" --authors "Zhang" --year 2025 --doi "10.5281/zenodo.999999" *> $null
$env:ERC_CROSSREF_MOCK = $oldMock21
$cm21 = Get-Content (Join-Path $v21 "Meta\citation-map.json") -Raw -Encoding UTF8 | ConvertFrom-Json
Ok ($cm21.entries.zenodo2025.doi_agency -eq "datacite" -and $cm21.entries.zenodo2025.note_verify -match "datacite" -and $cm21.entries.zenodo2025.status -eq "unverified") "cite verify queries DOI agency on Crossref 404 and distinguishes DataCite from missing DOIs"
$idx21 = Join-Path $v21 "Meta\index.md"
$bigIdx21 = "---`ntype: index`n---`n" + ((1..210 | ForEach-Object { "- [[note$_]]" }) -join "`n") + "`n"
[IO.File]::WriteAllText($idx21, $bigIdx21, $enc)
$wlIdx21 = ((& $py -X utf8 $wl21 lint --vault $v21 --json) -join "`n") | ConvertFrom-Json
$idxChecks21 = @($wlIdx21.findings | ForEach-Object { $_.check })
Ok ($idxChecks21 -contains "index-size") "wiki_lint flags Meta/index.md over 200 lines with index-size warning"
# 13. Section-aware Agentic RAG for social science paper writing (Claude Code + agy CLI)
New-Item -ItemType Directory -Force (Join-Path $v21 "06-Theories") | Out-Null
$thMech21 = Join-Path $v21 "06-Theories\salience_mech.md"
[IO.File]::WriteAllText($thMech21, "---`ntype: theory`ntitle: Salience Attention Mechanism`nyear: 2015`n---`n## Model`nSalience shifts perceived tax price:`n`$`$p^e = p + \theta t`$`$`n", $enc)
$litOld21 = Join-Path $v21 "02-Literature\salience_2009.md"
$litNew21 = Join-Path $v21 "02-Literature\salience_2022.md"
[IO.File]::WriteAllText($litOld21, "---`ntype: literature`ncite_key: s2009`ntitle: Early Salience Policy`nyear: 2009`n---`nSalience policy reform started in 2009.`n", $enc)
[IO.File]::WriteAllText($litNew21, "---`ntype: literature`ncite_key: s2022`ntitle: Late Salience Policy`nyear: 2022`n---`nSalience policy amendment in 2022.`n", $enc)
[IO.File]::WriteAllText((Join-Path $v21 "Meta\spec-ledger.json"), '{"entries":{"s1":{"id":"s1","spec":"salience robustness baseline","reported":false}}}', $enc)
$ctxTh21 = ((& $py -X utf8 $kb21 context "salience" --section theory --vault $v21) -join "`n") | ConvertFrom-Json
$ctxRes21 = ((& $py -X utf8 $kb21 context "salience" --section results --vault $v21) -join "`n") | ConvertFrom-Json
$ctxBg21 = ((& $py -X utf8 $kb21 context "salience" --section background --vault $v21) -join "`n") | ConvertFrom-Json
$bgYrs21 = @($ctxBg21.items | Where-Object { $null -ne $_.year } | ForEach-Object { [int]$_.year })
Ok ($ctxTh21.evidence_status -eq "sufficient" -and $ctxTh21.items[0].path -eq "06-Theories/salience_mech.md" -and ($ctxRes21.items.tier -contains "meta") -and ($ctxRes21.items.tier -contains "wiki") -and $bgYrs21.Count -ge 2 -and $bgYrs21[0] -le $bgYrs21[$bgYrs21.Count - 1]) "kb_search context --section routes theory (06-Theories+equation), results (meta+wiki) and background (chronological)"
$ctxMiss21 = ((& $py -X utf8 $kb21 context "xyzzy_nonexistent_term" --section literature --vault $v21) -join "`n") | ConvertFrom-Json
Ok ($ctxMiss21.evidence_status -eq "missing" -and $ctxMiss21.note -match "⟦问：") "kb_search context --section flags missing evidence with stop-loss prompt"
$agyKb21 = Join-Path $v21 ".agents\scripts\kb_search.py"
$agyDraft21 = [IO.File]::ReadAllText((Join-Path $v21 ".agents\skills\paper-draft\SKILL.md"), $enc)
$agyCtx21 = ((& $py -X utf8 $agyKb21 context "salience" --section rebuttal --vault $v21) -join "`n") | ConvertFrom-Json
Ok ($LASTEXITCODE -eq 0 -and $agyDraft21 -match "\.agents/scripts/kb_search\.py context" -and $agyDraft21 -notmatch "\.claude/" -and $agyCtx21.section -eq "rebuttal" -and $agyCtx21.evidence_status -eq "sufficient" -and ($agyCtx21.items.tier -contains "meta")) "agy CLI .agents copy rewrites kb_search context paths cleanly and runs --section rebuttal"
# 14. claude-code-best-practice patterns: minimal redlines + <important if>, smart advisory hooks, upstream verify
$erTxt21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\ECONOMICS-RESEARCH.md"), $enc)
Ok ($erTxt21 -match "保留的 3 条保护" -and $erTxt21 -match '<important if=' -and $erTxt21 -notmatch "不可妥协|禁止防御") "ECONOMICS-RESEARCH.md keeps 3 data/authenticity protections as the only fixed rules and wraps domain tips in <important if>"
& $py -X utf8 $orc21 --vault $v21 recover *> $null
& $py -X utf8 $orc21 --vault $v21 fail --agent causal-inference-agent --reason "first hiccup" *> $null
$warnRaw21 = ((@{tool_name="Agent"; tool_input=@{subagent_type="causal-inference-agent"; prompt="audit DID"}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $grd21 2>$null) -join "`n"
Ok ([string]::IsNullOrWhiteSpace($warnRaw21)) "orchestrator_guard emits nothing for a dispatch after a failure (no early warning, no circuit breaker)"
$upVer21 = ((& $py -X utf8 (Join-Path (Split-Path $PSScriptRoot -Parent) "tools\check_upstreams.py") verify 2>&1) -join "`n")
Ok ($LASTEXITCODE -eq 0 -and $upVer21 -match "claude-code-best-practice" -and $upVer21 -match "scientific-agent-skills") "claude-code-best-practice upstream manifest is tracked and verified"
# Best-Paper-Writing-Skill: argument-structure guidance rewritten for economics and social science
$pd21 = Join-Path $v21 ".claude\skills\paper-draft\references"
$in21 = [IO.File]::ReadAllText((Join-Path $pd21 "intro.md"), $enc); $ab21 = [IO.File]::ReadAllText((Join-Path $pd21 "abstract.md"), $enc)
$po21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\paper-polish\SKILL.md"), $enc)
Ok ($in21 -match "先定一种主张力" -and $in21 -match "主张索引" -and $in21 -match "最先想到的简单做法" -and $in21 -match "识别困难与本文的解决" -and [IO.File]::ReadAllText((Join-Path $v21 "Templates\intro-model-blueprint.md"), $enc) -match "\| 4 \| 本文如何解决" -and [IO.File]::ReadAllText((Join-Path $v21 "Templates\paper-outline.md"), $enc) -match "缺口与识别困难" -and $ab21 -match "先拆后写" -and $ab21 -match "不写与证据相反的结论" -and $po21 -match "别造出相反的毛病") "paper-draft and paper-polish carry the intro tension, claim index, abstract intake table and two-sided polish guidance"
# research-paper-skills: per-exhibit audit, evidence visibility, staged pre-submission check; worked examples
$rvEx21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\academic-reviewer.md"), $enc); $prf21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\paper-refine\SKILL.md"), $enc); $ceEx21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\paper-polish\references\chinese-editing.md"), $enc)
Ok ($rvEx21 -match "逐张核对表图" -and $rvEx21 -match "没有表图承载" -and $rvEx21 -match "问题写法正反例" -and $prf21 -match "投稿前分三步" -and $prf21 -match "已写对的出处不换" -and $ceEx21 -match "正反例（虚构）") "academic-reviewer, paper-refine and paper-polish carry the exhibit audit, staged pre-submission check and worked examples"
# zlab writing-guide / figure-guide: pre-submission consistency and figure guidance
$tj21 = [IO.File]::ReadAllText((Join-Path $pd21 "top-journal-writing.md"), $enc); $rt21 = [IO.File]::ReadAllText((Join-Path $pd21 "results-tables-figures.md"), $enc)
Ok ($tj21 -match "自造的新概念最多一两个" -and $tj21 -match "投稿系统里填的题目、摘要与终稿一致" -and $rt21 -match "坐标刻度用整齐数值" -and $rt21 -match "一行图只讲一件事") "paper-draft references carry the pre-submission consistency check and figure readability and placement guidance"
# anti-defensive-writing: sort defensive sentences by function; advisory scan leaves specific limitations alone
$rb21 = [IO.File]::ReadAllText((Join-Path $v21 "Templates\rebuttal-matrix.md"), $enc)
Ok ($tj21 -match "先判类，再动手" -and $tj21 -match "删保留词不等于升级结论" -and $po21 -match "防御性表达" -and $rb21 -match "不回避已经证实的问题") "paper-draft and paper-polish sort defensive sentences by function before cutting; rebuttal template answers first"
[IO.File]::WriteAllText($defFile21, "本文仅做了初步尝试。本文并不声称结论适用于所有企业。政策或许可能影响就业。These results may potentially matter.`n", $enc)
$dfA21 = ((& $py -X utf8 $pt21 --vault $v21 polish scan $defFile21 2>&1) -join "`n")
[IO.File]::WriteAllText($defFile21, "数据不含非正规就业，样本仅覆盖制造业。这一效应可能只见于小企业。`n", $enc)
$dfB21 = ((& $py -X utf8 $pt21 --vault $v21 polish scan $defFile21 2>&1) -join "`n")
Ok ($dfA21 -match "自贬套话" -and $dfA21 -match "免责声明" -and ([regex]::Matches($dfA21, "\[层叠限定\]").Count -eq 2) -and $dfB21 -notmatch "自贬套话|免责声明|层叠限定") "polish scan flags self-deprecation, disclaimers and stacked hedges but not a specific limitation"
# 15. K-Dense scientific-agent-skills publication plot-style hierarchy across matplotlib, ggplot2 and Stata
$mpl21 = [IO.File]::ReadAllText((Join-Path $v21 "Templates\plot-style\erc.mplstyle"), $enc)
$rth21 = [IO.File]::ReadAllText((Join-Path $v21 "Templates\plot-style\erc_theme.R"), $enc)
$sgr21 = [IO.File]::ReadAllText((Join-Path $v21 "Templates\plot-style\erc_graph.do"), $enc)
Ok ($mpl21 -match "lines\.linewidth:\s*1\.4" -and $mpl21 -match "lines\.markersize:\s*4\.5" -and $mpl21 -match "image\.cmap:\s*viridis" -and $mpl21 -match "svg\.fonttype:\s*none" -and $rth21 -match "linewidth = 0\.66" -and $rth21 -match "linewidth = 0\.35" -and $rth21 -match "c\(16, 15, 17, 18, 6, 1\)" -and $rth21 -match "theme_set\(theme_erc\(\)\)" -and $rth21 -match "legend_best_erc" -and $sgr21 -match 'global erc_shapes\s+"O S T D Oh Sh"' -and $sgr21 -match "msize\(medsmall\)" -and $sgr21 -match "lwidth\(medthick\)") "plot styles enforce K-Dense publication visual hierarchy across matplotlib, ggplot2 and Stata"
# 16. Guiding philosophy (Kant's Three Critiques + Kahneman Dual-System & Prospect Theory)
$phil21 = Join-Path $v21 "Meta\philosophy.md"
$philTxt21 = if (Test-Path $phil21) { [IO.File]::ReadAllText($phil21, $enc) } else { "" }
Ok ((Test-Path $phil21) -and $philTxt21 -match "纯粹理性批判" -and $philTxt21 -match "实践理性批判" -and $philTxt21 -match "判断力批判" -and $philTxt21 -match "反思判断力" -and $philTxt21 -match "前景理论") "installer ships Meta/philosophy.md grounding ERC in Kant's Three Critiques and Kahneman's behavioral framework"
# 17. Long-manuscript context hygiene: paper_tools handoff capsule + focused /compact command
$ho21 = ((& $py -X utf8 $pt21 --vault $v21 handoff $envFile21 --section "Results" --next "Robustness" --write --json) -join "`n") | ConvertFrom-Json
$hoPath21 = Join-Path $v21 "01-Research-Projects\demo21\paper\HANDOFF.md"
$hoTxt21 = if (Test-Path $hoPath21) { [IO.File]::ReadAllText($hoPath21, $enc) } else { "" }
Ok ($LASTEXITCODE -eq 0 -and (Test-Path $hoPath21) -and $ho21.bytes -lt 2500 -and $ho21.compact_cmd -match "/compact.*Robustness" -and $hoTxt21 -match "envelope" -and $hoTxt21 -match "kb_search\.py context") "paper_tools handoff writes compact HANDOFF.md capsule with focused /compact and next-section commands"
# 18. Claude Code <-> agy CLI parity: rules, scripts and dynamic script paths stay in sync automatically
$agyRuleP21 = Join-Path $v21 ".agents\rules\paper-writing.md"
$agyRuleC21 = Join-Path $v21 ".agents\rules\code-and-data.md"
$cSc21 = (Get-ChildItem (Join-Path $v21 ".claude\scripts") -Filter "*.py" | Select-Object -ExpandProperty Name | Sort-Object) -join ","
$aSc21 = (Get-ChildItem (Join-Path $v21 ".agents\scripts") -Filter "*.py" | Select-Object -ExpandProperty Name | Sort-Object) -join ","
$agyHoOut21 = ((& $py -X utf8 (Join-Path $v21 ".agents\scripts\paper_tools.py") --vault $v21 handoff $envFile21 --section "Results" --next "Conclusion") -join "`n")
Ok ((Test-Path $agyRuleP21) -and (Test-Path $agyRuleC21) -and ([IO.File]::ReadAllText($agyRuleP21, $enc)) -notmatch "\.claude/" -and $cSc21 -eq $aSc21 -and $agyHoOut21 -match "\.agents/scripts/paper_tools\.py" -and $agyHoOut21 -notmatch "\.claude/scripts/") "Claude Code (.claude) and agy CLI (.agents) stay automatically synced across rules, scripts and handoff paths"
# 19. Pre-initiation Research Gap (5y+1y) & Theory/Method Increment + Feasibility smart hook (Claude Code + agy CLI)
$ro21 = Join-Path $v21 ".claude\hooks\require_outline.py"
$roAgy21 = Join-Path $v21 ".agents\hooks\require_outline.py"
$projNew21 = Join-Path $v21 "01-Research-Projects\newproj\PROJECT.md"
$gapWarnC = ((@{tool_name="Write"; tool_input=@{file_path=$projNew21; content="# New Project`nJust a rough idea."}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $ro21 2>$null) -join "`n"
$gapWarnObj = if ($gapWarnC) { $gapWarnC | ConvertFrom-Json } else { $null }
$gapWarnA = ((@{toolCall=@{name="write_file"; args=@{Path=$projNew21; Content="# New Project`nJust a rough idea."}}; cwd=$v21} | ConvertTo-Json -Depth 5 -Compress) | & $py -X utf8 $roAgy21 2>$null) -join "`n"
$gapWarnAObj = if ($gapWarnA) { $gapWarnA | ConvertFrom-Json } else { $null }
Ok ([string]::IsNullOrWhiteSpace($gapWarnC) -and $null -ne $gapWarnAObj -and -not $gapWarnAObj.reason) "require_outline no longer emits the pre-initiation gap audit reminder on Claude Code or agy (agy keeps its neutral ask)"
$gapFull21 = "# New Project`n近5年与近1年文献缺口：已有结论存在争议与冲突。`n理论增量：构建新理论框架。`n方法增量：采用交错DID识别增量。`n可行性检查：数据可得且外生变异充分。`n"
$gapOkC = ((@{tool_name="Write"; tool_input=@{file_path=$projNew21; content=$gapFull21}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $ro21 2>$null) -join "`n"
Ok ([string]::IsNullOrWhiteSpace($gapOkC)) "require_outline stays silent when PROJECT.md already covers 5y+1y gap, theory/method increment and feasibility"
$scClr21 = ((@{cwd=$v21; source="clear"} | ConvertTo-Json -Compress) | & $py -X utf8 $sc21 2>$null) -join "`n"
Ok ($scClr21 -match "ERC 热激活" -and $scClr21 -match "路径规则" -and $scClr21 -match "无需重启终端") "SessionStart(clear) confirms hot-reload of latest rules/hooks/scripts without terminal restart"
# 20. Rethinking Claude Code audit: Stop hook (3-try breaker), checker self-protection & irreversible deny, lean baseline + wiki-maintenance rule
$badStop21 = Join-Path $v21 "01-Research-Projects\demo21\paper\bad_stop.md"
[IO.File]::WriteAllText($badStop21, "Uncited [@ghost_stop_2026] claim.`n", $enc)
$st1 = ((@{hook_event_name="Stop"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $vp21 2>$null) -join "`n"
$st2 = ((@{hook_event_name="Stop"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $vp21 2>$null) -join "`n"
$st3 = ((@{hook_event_name="Stop"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $vp21 2>$null) -join "`n"
Ok ($st1 -match '"decision":\s*"block"' -and $st2 -match '"decision":\s*"block"' -and [string]::IsNullOrWhiteSpace($st3)) "validate_paper Stop hook blocks twice on broken draft then releases on 3rd try to prevent runaway loops"
$pr21 = Join-Path $v21 ".claude\hooks\protect_raw.py"
$prSc21 = ((@{tool_name="Edit"; tool_input=@{file_path=(Join-Path $v21 ".claude\scripts\paper_tools.py")}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $pr21 2>$null) -join "`n"
$prRm21 = ((@{tool_name="Bash"; tool_input=@{command="rm -rf 03-Data/raw"}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $pr21 2>$null) -join "`n"
$prFp21 = ((@{tool_name="Bash"; tool_input=@{command="git push --force origin main"}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $pr21 2>$null) -join "`n"
Ok ($prSc21 -match '"permissionDecision":\s*"ask"' -and $prRm21 -match '"permissionDecision":\s*"deny"' -and $prFp21 -match '"permissionDecision":\s*"ask"') "protect_raw asks for checker scripts and git push --force, and hard-denies rm -rf raw"
$wmC21 = Join-Path $v21 ".claude\rules\wiki-maintenance.md"
$wmA21 = Join-Path $v21 ".agents\rules\wiki-maintenance.md"
Ok ((Test-Path $wmC21) -and (Test-Path $wmA21) -and ([IO.File]::ReadAllText($wmA21, $enc)) -notmatch "\.claude/") "wiki-maintenance path-scoped rule synced to both .claude/rules and .agents/rules"
$etC21 = Join-Path $v21 ".claude\rules\economic-thinking.md"
$etA21 = Join-Path $v21 ".agents\rules\economic-thinking.md"
Ok ((Test-Path $etC21) -and (Test-Path $etA21) -and ([IO.File]::ReadAllText($etC21, $enc)) -match "(?m)^paths:" -and ([IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\research-question\SKILL.md"), $enc)) -match "rules/economic-thinking\.md" -and ([IO.File]::ReadAllText((Join-Path $v21 ".agents\skills\theory-modeling\SKILL.md"), $enc)) -match "\.agents/rules/economic-thinking\.md") "economic-thinking rule is path-scoped, installed for both platforms and linked from the topic and theory skills"
$etIds21 = @([regex]::Matches([IO.File]::ReadAllText($etC21, $enc), "(?<=[：；])([A-Z]\d+) ") | ForEach-Object { $_.Groups[1].Value })
$tpIds21 = @([regex]::Matches([IO.File]::ReadAllText((Join-Path $v21 "Meta\thinking-paradigms.md"), $enc), "(?m)^\| ([A-Z]\d+) \|(?: [^|]+ \|){3}.*https://doi\.org/") | ForEach-Object { $_.Groups[1].Value })
Ok ($etIds21.Count -gt 0 -and ($etIds21 -join ",") -eq ($tpIds21 -join ",")) "every thinking paradigm in the rule index has a question, trigger words and a DOI source in Meta/thinking-paradigms.md"
$purAsk21 = ((@{tool_name="Edit"; tool_input=@{file_path=(Join-Path $v21 "Meta\purpose.md")}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $grd21 2>$null) -join "`n"
$aliAsk21 = ((@{tool_name="Write"; tool_input=@{file_path=(Join-Path $v21 "Meta\aliases.csv")}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $grd21 2>$null) -join "`n"
Ok ([string]::IsNullOrWhiteSpace($purAsk21) -and [string]::IsNullOrWhiteSpace($aliAsk21)) "orchestrator_guard no longer asks before editing Meta/purpose.md or Meta/aliases.csv"
# 21. Long-session hardening (Lydia Hallie 20 steps): block secret file reads into transcript + cap Minor review bloat
$envReadC = ((@{tool_name="Read"; tool_input=@{file_path=(Join-Path $v21 ".env.production")}; cwd=$v21} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $pr21 2>$null) -join "`n"
$sshReadA = ((@{toolCall=@{name="read_file"; args=@{Path="C:/Users/me/.ssh/id_rsa"}}; cwd=$v21} | ConvertTo-Json -Depth 5 -Compress) | & $py -X utf8 (Join-Path $v21 ".agents\hooks\protect_raw.py") 2>$null) -join "`n"
$normReadA = ((@{toolCall=@{name="read_file"; args=@{Path=(Join-Path $v21 "Meta\index.md")}}; cwd=$v21} | ConvertTo-Json -Depth 5 -Compress) | & $py -X utf8 (Join-Path $v21 ".agents\hooks\protect_raw.py") 2>$null) -join "`n"
Ok ($envReadC -match '"permissionDecision":\s*"deny"' -and $sshReadA -match '"decision":\s*"deny"' -and $normReadA -match '"decision":\s*"ask"') "protect_raw hard-denies reading .env/.ssh secret files into long transcripts while allowing normal reads"
Ok (([IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\academic-reviewer.md"), $enc)) -notmatch "每轮上限 5 条") "academic-reviewer no longer caps Minor feedback per round"
# 22. Adaptive full-lifecycle architecture: multi-track profiles, permissions.deny merge, evaluator calibration, state-aware routing
$profList21 = ((& $py -X utf8 $orc21 --vault $v21 profile --list 2>&1) -join "`n")
Ok ($LASTEXITCODE -eq 0 -and $profList21 -match "empirical-causal" -and $profList21 -match "data-first" -and $profList21 -match "theory" -and $profList21 -match "policy-review" -and $profList21 -match "revise-rr") "orchestrator profile --list exposes all 5 adaptive research tracks"
& $py -X utf8 $orc21 --vault $v21 init 01-Research-Projects\demo-th --profile theory *> $null
$thSt21 = Get-Content (Join-Path $v21 "01-Research-Projects\demo-th\STATE.json") -Raw -Encoding UTF8 | ConvertFrom-Json
& $py -X utf8 $orc21 --vault $v21 --project demo-th gate --decision pass --force --note "s1 ok" *> $null
& $py -X utf8 $orc21 --vault $v21 --project demo-th gate --decision pass --force --note "s2 ok" *> $null
& $py -X utf8 $orc21 --vault $v21 --project demo-th gate --decision pass --force --note "s3 ok" *> $null
$thStAfter = Get-Content (Join-Path $v21 "01-Research-Projects\demo-th\STATE.json") -Raw -Encoding UTF8 | ConvertFrom-Json
Ok ($thSt21.profile -eq "theory" -and $thSt21.stages.S4.status -eq "skipped" -and $thSt21.stages.S5.status -eq "skipped" -and $thStAfter.stage -eq "S6") "theory profile skips S4/S5 and advances directly from S3 to S6"
& $py -X utf8 $orc21 --vault $v21 init 01-Research-Projects\demo-df --profile data-first *> $null
& $py -X utf8 $orc21 --vault $v21 --project demo-df gate --decision pass --force --note "s1 ok" *> $null
$dfSt21 = Get-Content (Join-Path $v21 "01-Research-Projects\demo-df\STATE.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$dfOut21 = Join-Path $v21 "01-Research-Projects\demo-df\paper\outline.md"
New-Item -ItemType Directory -Force (Split-Path $dfOut21 -Parent) | Out-Null
[IO.File]::WriteAllText($dfOut21, "# Outline`n⟦问：待数据确认⟧`n", $enc)
& $py -X utf8 $orc21 --vault $v21 --project demo-df artifact $dfOut21 *> $null
& $py -X utf8 $orc21 --vault $v21 --project demo-df verify *> $null
$dfVerRc = $LASTEXITCODE
Ok ($dfSt21.stage -eq "S8" -and $dfVerRc -eq 0) "data-first profile routes S1 -> S8 living outline and exempts S8 no_open_questions during exploration"
& $py -X utf8 $orc21 --vault $v21 --project demo-df profile empirical-causal *> $null
$dfSwitched = Get-Content (Join-Path $v21 "01-Research-Projects\demo-df\STATE.json") -Raw -Encoding UTF8 | ConvertFrom-Json
Ok ($LASTEXITCODE -eq 0 -and $dfSwitched.profile -eq "empirical-causal") "orchestrator profile dynamically switches an active project track"
& $py -X utf8 $orc21 --vault $v21 --project demo-th gate --decision stop --note "close demo-th" *> $null
& $py -X utf8 $orc21 --vault $v21 --project demo-df gate --decision stop --note "close demo-df" *> $null
& $py -X utf8 $orc21 --vault $v21 init 01-Research-Projects\demo-rr --profile revise-rr --start-stage S11 *> $null
$rrSt21 = Get-Content (Join-Path $v21 "01-Research-Projects\demo-rr\STATE.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$rhC21 = Join-Path $v21 ".claude\hooks\routing_hint.py"
$rhA21 = Join-Path $v21 ".agents\hooks\routing_hint.py"
$rtS11C = ((@{prompt="帮我改写引言"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $rhC21 2>$null) -join "`n"
$rtS11A = ((@{hookEventName="PreInvocation"; invocationNum=0; lastUserInput="帮我改写引言"; cwd=$v21} | ConvertTo-Json -Compress) | & $py -X utf8 $rhA21 2>$null) -join "`n"
Ok ($rrSt21.stage -eq "S11" -and $rrSt21.stages.S1.status -eq "skipped" -and $rtS11C -match "/paper-refine" -and $rtS11C -match "revise-rr" -and $rtS11A -match "/paper-refine") "revise-rr profile starts at S11 and state-aware routing adapts intro rewrite to /paper-refine on both Claude Code and agy"
$mh21 = Join-Path $pkg "tools\merge_hooks.py"
$sn21 = Join-Path $payload ".claude\settings.hooks.json"
$stTmp21 = Join-Path $v21 ".claude\settings.deny-test.json"
[IO.File]::WriteAllText($stTmp21, '{"permissions":{"allow":["Bash(pytest)"],"deny":["Bash(git restore *)","Bash(my-own *)"]}}', $enc)
& $py -X utf8 $mh21 $stTmp21 $sn21 *> $null
& $py -X utf8 $mh21 $stTmp21 $sn21 *> $null
$set21 = Get-Content $stTmp21 -Raw -Encoding UTF8 | ConvertFrom-Json
$deny21 = @($set21.permissions.deny); $ask21 = @($set21.permissions.ask)
Ok (($deny21 -contains "Read(.env)") -and ($deny21 -contains "Bash(git clean *)") -and ($deny21 -contains "Bash(my-own *)") -and ($deny21 -contains "Bash(rm -rf 03-Data/raw*)") -and (@($set21.permissions.allow) -contains "Bash(pytest)") -and (($deny21 | Select-Object -Unique).Count -eq $deny21.Count)) "merge_hooks idempotently installs deterministic permissions.deny rules while preserving user allow rules"
$agRev21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\academic-reviewer.md"), $enc)
$agCau21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\causal-inference-agent.md"), $enc)
$agThy21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\theory-agent.md"), $enc)
$agEco21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\econometrics-agent.md"), $enc)
Ok ($agRev21 -match "(?m)^model:\s*opus" -and $agRev21 -match "(?m)^effort:\s*medium" -and $agCau21 -match "(?m)^model:\s*opus" -and $agThy21 -match "(?m)^model:\s*opus" -and $agEco21 -match "(?m)^model:\s*sonnet") "reasoning and evaluator agents are calibrated to opus/medium while execution agent stays sonnet"
$scP21 = ((@{cwd=$v21; source="compact"} | ConvertTo-Json -Compress) | & $py -X utf8 $sc21 2>$null) -join "`n"
Ok ($scP21 -match "轨道：revise-rr" -and $scP21 -match "写作防膨胀") "SessionStart(compact) injects active profile and writing context-hygiene hint in S8-S12"
$litSk21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\literature-review\SKILL.md"), $enc)
$polSk21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\policy-analysis\SKILL.md"), $enc)
$litAg21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\literature-agent.md"), $enc)
$polAg21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\agents\policy-analysis-agent.md"), $enc)
Ok ($litSk21 -match "playwright-cli open --headed --browser=msedge" -and $litSk21 -match "--browser=chrome" -and $polSk21 -match "playwright-cli open --headed --browser=msedge" -and $polSk21 -match "--browser=chrome" -and $litAg21 -match "--headed --browser=msedge" -and $polAg21 -match "--headed --browser=msedge") "literature and policy skills/agents specify headed Edge/Chrome playwright-cli fallback on retrieval failure"
# 23. Full-stack Claude Code CLI surface: /verify skill, Templates/REVIEW.md, worktree + gh pr-brief, gh merge deny
$verSkC21 = Join-Path $v21 ".claude\skills\verify\SKILL.md"
$verSkA21 = Join-Path $v21 ".agents\skills\verify\SKILL.md"
$revTpl21 = Join-Path $v21 "Templates\REVIEW.md"
Ok ((Test-Path $verSkC21) -and (Test-Path $verSkA21) -and ([IO.File]::ReadAllText($verSkA21, $enc)) -notmatch "\.claude/" -and (Test-Path $revTpl21) -and ([IO.File]::ReadAllText($revTpl21, $enc)) -match "Minor / Nit 点到为止") "/verify skill (Claude + agy) and Templates/REVIEW.md are installed and synced"
$prBr21 = ((& $py -X utf8 $orc21 --vault $v21 pr-brief --json 2>&1) -join "`n") | ConvertFrom-Json
Ok ($LASTEXITCODE -eq 0 -and $prBr21.body -match "revise-rr" -and $prBr21.body -match "gh pr create --draft" -and $prBr21.body -match "禁止自动") "orchestrator pr-brief generates draft PR summary bound to active profile without auto-merge"
Ok (($ask21 -contains "Bash(gh pr merge *)") -and ($ask21 -contains "Bash(gh api *merge*)") -and ($ask21 -contains "Bash(git restore *)") -and ($ask21 -contains "Bash(git checkout -- *)") -and @($ask21 | Where-Object { $deny21 -contains $_ }).Count -eq 0) "gh merge and git checkout/restore ask the researcher; an upgrade moves them out of the old deny list"
$pm21 = @($deny21) + @($ask21); $shG21 = @($pm21 | Where-Object { $_ -match '^Bash\((git|gh) ' })
Ok ($shG21.Count -gt 0 -and @($shG21 | Where-Object { $pm21 -notcontains ($_ -replace '^Bash', 'PowerShell') }).Count -eq 0 -and $ask21 -contains "Bash(git push --force*)" -and $ask21 -contains "Bash(git push -f*)") "git and gh deny/ask rules cover both the Bash and the PowerShell tool, force flag first or last"
$wtDir21 = Join-Path $v21 ".git"
[IO.File]::WriteAllText($wtDir21, "gitdir: /tmp/fake-worktree`n", $enc)
$scWt21 = ((@{cwd=$v21; source="startup"} | ConvertTo-Json -Compress) | & $py -X utf8 $sc21 2>$null) -join "`n"
Remove-Item -LiteralPath $wtDir21 -Force -ErrorAction SilentlyContinue
Ok ($scWt21 -match "ERC Worktree 隔离环境" -and $scWt21 -match "gh pr create --draft") "SessionStart detects git worktree isolation and surfaces /verify + gh draft PR workflow"
$tplW21 = [IO.File]::ReadAllText((Join-Path $v21 "CLAUDE.local.md"), $enc)
$pwRuleC21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\rules\paper-writing.md"), $enc)
$pwRuleA21 = [IO.File]::ReadAllText((Join-Path $v21 ".agents\rules\paper-writing.md"), $enc)
$inRef21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\paper-draft\references\intro.md"), $enc)
$rtRef21 = [IO.File]::ReadAllText((Join-Path $v21 ".claude\skills\paper-draft\references\results-tables-figures.md"), $enc)
Ok ($tplW21 -match "QJE 八段落" -and $tplW21 -match "纵向因变量" -and $pwRuleC21 -match "QJE 八段落" -and $pwRuleA21 -match "纵向因变量" -and $inRef21 -match "QJE 八段落设计" -and $inRef21 -notmatch "全局默认" -and $rtRef21 -match "先说结论，再分开详细阐述" -and $rtRef21 -match "纵向因变量") "writing conventions (QJE 8-paragraph intro, conclusion-first, vertical DV tables) remain as suggestions, not global rules"
Remove-Item -LiteralPath $v21 -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $v21Sib -Recurse -Force -ErrorAction SilentlyContinue
}

# --- 22. RPLS-inspired lifecycle patterns (native stdlib rewrite) -------------
if (Begin-Sec "22" "RPLS lifecycle patterns") {
$v22 = New-Vault
Run-Install $v22 @("-Platform","all") | Out-Null
$pt22 = Join-Path $v22 ".claude\scripts\paper_tools.py"
$ev22 = Join-Path $v22 ".claude\scripts\evolve.py"
$orc22 = Join-Path $v22 ".claude\scripts\orchestrator.py"
& $py -X utf8 $orc22 --vault $v22 init 01-Research-Projects\rpls-demo *> $null
$pdir22 = Join-Path $v22 "01-Research-Projects\rpls-demo\paper"
New-Item -ItemType Directory -Force $pdir22 | Out-Null

# 1) refine record --metrics regression guard (KEEP / REVERT / TIE)
$dr22 = Join-Path $pdir22 "draft.md"
[IO.File]::WriteAllText($dr22, "# Draft`n正文内容。`n", $enc)
& $py -X utf8 $pt22 --vault $v22 --project rpls-demo refine start $dr22 *> $null
& $py -X utf8 $pt22 --vault $v22 --project rpls-demo refine record --version v0 --fatal 0 --major 2 --scores ident=6,write=6 --metrics hedge=10,errors=0 *> $null
Copy-Item (Join-Path $pdir22 "versions\v0.md") (Join-Path $pdir22 "versions\v1.md")
$rfRev = ((& $py -X utf8 $pt22 --vault $v22 --project rpls-demo refine record --version v1 --carried-fatal 0 --carried-major 1 --scores ident=6,write=7 --metrics hedge=14,errors=0 2>&1) -join "`n")
Copy-Item (Join-Path $pdir22 "versions\v0.md") (Join-Path $pdir22 "versions\v2.md")
$rfKeep = ((& $py -X utf8 $pt22 --vault $v22 --project rpls-demo refine record --version v2 --carried-fatal 0 --carried-major 2 --scores ident=6,write=6 --metrics hedge=6,errors=0 2>&1) -join "`n")
Ok ($rfRev -match "revert \[REVERT\]" -and $rfRev -match "客观指标退步" -and $rfKeep -match "accept \[KEEP\]" -and $rfKeep -match "客观指标改善") "refine record --metrics forces revert on measurable metric regression and reports KEEP/REVERT/TIE"

# 2) evolve lesson append/prune with scope and dedup
& $py -X utf8 $ev22 --vault $v22 lesson append --skill paper-refine --scope recurring --issue "over-hedging" --rec "state claim once" --date 2024-01-01 *> $null
& $py -X utf8 $ev22 --vault $v22 lesson append --skill paper-refine --scope recurring --issue "over-hedging" --rec "state claim once then qualify" --date 2024-01-02 *> $null
& $py -X utf8 $ev22 --vault $v22 lesson append --skill paper-draft --scope this-paper --issue "stale temp note" --rec "drop after submit" --date 2024-01-01 *> $null
& $py -X utf8 $ev22 --vault $v22 lesson prune --stale-days 365 --today 2026-12-19 *> $null
$lsTxt22 = [IO.File]::ReadAllText((Join-Path $v22 "Meta\memory\lessons.md"), $enc)
Ok (([regex]::Matches($lsTxt22, "over-hedging")).Count -eq 1 -and $lsTxt22 -match "state claim once then qualify" -and $lsTxt22 -notmatch "stale temp note") "evolve lesson append deduplicates by (skill, issue) and prune removes stale this-paper while keeping recurring"

# 3) venue check freshness
$vnUnv = ((& $py -X utf8 $pt22 --vault $v22 venue check (Join-Path $v22 "Templates\venues\venue-economic-research.md") --json 2>&1) -join "`n") | ConvertFrom-Json
$vnFreshP = Join-Path $pdir22 "venue-ok.md"
[IO.File]::WriteAllText($vnFreshP, "---`ntype: venue-template`nvenue: AER`nverified_against_official: true`nsource_url: https://www.aeaweb.org/journals/aer`nverified_at: $((Get-Date).ToString('yyyy-MM-dd'))`nmax_age_days: 180`n---`n", $enc)
$vnOk = ((& $py -X utf8 $pt22 --vault $v22 venue check $vnFreshP --json 2>&1) -join "`n") | ConvertFrom-Json
Ok ((-not $vnUnv.ok) -and $vnOk.ok) "venue check flags unverified or stale venue templates and passes fresh verified profiles"

# 4) orchestrator dashboard local HTML
$dashOut = Join-Path $pdir22 "dashboard.html"
& $py -X utf8 $orc22 --vault $v22 --project rpls-demo dashboard --out $dashOut *> $null
$dashHtml = [IO.File]::ReadAllText($dashOut, $enc)
Ok ($LASTEXITCODE -eq 0 -and (Test-Path $dashOut) -and $dashHtml -match "ERC Dashboard" -and $dashHtml -match "S1" -and $dashHtml -notmatch "https?://cdn") "orchestrator dashboard renders self-contained local HTML with stage and ledger counts"

# 5) & 6) anonymize scan + manifest + restore-check
$anonSrc = Join-Path $pdir22 "anon-test.md"
[IO.File]::WriteAllText($anonSrc, "# 论文`n作者：张三，alice@example.edu`n我们在前文中证明了该结论。`n本项目受国家自然科学基金72000001资助。`n代码见 https://github.com/alice/repo `n", $enc)
$manP = Join-Path $pdir22 "anonymization-manifest.md"
$anScan = ((& $py -X utf8 $pt22 --vault $v22 anonymize scan $anonSrc --names "张三" --manifest $manP --json 2>&1) -join "`n") | ConvertFrom-Json
Ok ((-not $anScan.ok) -and $anScan.errors -ge 4 -and (Test-Path $manP) -and ([IO.File]::ReadAllText($manP, $enc) -match "grant-funding")) "anonymize scan catches identity leaks and writes reversal manifest"
$restBad = Join-Path $pdir22 "rest-bad.md"
$restOk = Join-Path $pdir22 "rest-ok.md"
[IO.File]::WriteAllText($restBad, "作者：[Anonymous]`n正文。`n", $enc)
[IO.File]::WriteAllText($restOk, "作者：张三`n正文。`n", $enc)
& $py -X utf8 $pt22 --vault $v22 anonymize restore-check $restBad *> $null; $rcBad = $LASTEXITCODE
& $py -X utf8 $pt22 --vault $v22 anonymize restore-check $restOk *> $null; $rcOk = $LASTEXITCODE
Ok ($rcBad -eq 1 -and $rcOk -eq 0) "anonymize restore-check flags leftover anonymous placeholders and passes restored draft"

# 7) cite relevance advisory gate
& $py -X utf8 $pt22 --vault $v22 cite add --key tax2024 --title "Corporate Tax Enforcement and Compliance" --year 2024 --offline *> $null
& $py -X utf8 $pt22 --vault $v22 cite add --key astro2024 --title "Exoplanet Atmospheric Spectroscopy" --year 2024 --offline *> $null
$relDoc = Join-Path $pdir22 "rel-draft.md"
[IO.File]::WriteAllText($relDoc, "Tax enforcement affects compliance [@tax2024; @astro2024].`n", $enc)
$relRes = ((& $py -X utf8 $pt22 --vault $v22 cite relevance $relDoc --thesis "Corporate tax enforcement and firm tax compliance behavior" --offline --json 2>&1) -join "`n") | ConvertFrom-Json
$relRc = $LASTEXITCODE
$astroSt = ($relRes.entries | Where-Object { $_.key -eq "astro2024" }).status
$taxSt = ($relRes.entries | Where-Object { $_.key -eq "tax2024" }).status
Ok ($relRc -eq 0 -and $taxSt -eq "RELEVANCE_OK" -and $astroSt -eq "LOW_RELEVANCE") "cite relevance flags off-topic citations as advisory LOW_RELEVANCE without failing"
# 7b) cite stance: align many papers claim by claim
$stCsv = Join-Path $pdir22 "stance.csv"; $stOut = Join-Path $pdir22 "stance.md"
[IO.File]::WriteAllText($stCsv, "topic,claim,key,stance,finding,design,condition,locator,source`n执法,执法提高遵从,tax2024,支持,上升,DID,大企业,表2,fulltext`n执法,执法提高遵从,astro2024,反对,下降,RDD,,,abstract`n", $enc)
$stTxt = (& $py -X utf8 $pt22 --vault $v22 cite stance $stCsv -o $stOut 2>&1) -join "`n"; $stRc = $LASTEXITCODE
$stMd = [IO.File]::ReadAllText($stOut, $enc)
[IO.File]::WriteAllText($stCsv, "topic,claim,key,stance`n执法,执法提高遵从,tax2024,赞成`n", $enc)
& $py -X utf8 $pt22 --vault $v22 cite stance $stCsv *> $null; $stBad = $LASTEXITCODE
Ok ($stRc -eq 0 -and $stMd -match "C1 执法提高遵从 \| \*\*1\*\* @tax2024 \| \*\*1\*\* @astro2024† \| 0 \| 0 \|" -and $stMd -match "分歧来自" -and $stBad -eq 1) "cite stance shows supporters and opponents of each claim and rejects unknown stances"

# 8) review triage parse + anchor validation + multi-reviewer escalation
$revRaw = Join-Path $pdir22 "raw-reviews.txt"
[IO.File]::WriteAllText($revRaw, "Reviewer #1`n1. Parallel trends test is missing.`n2. Clarify sample period.`nReviewer #2`n1. Parallel trends assumption needs event study.`n", $enc)
$triJ = Join-Path $pdir22 "triage.json"
& $py -X utf8 $pt22 --vault $v22 review triage $revRaw --out $triJ *> $null
$tObj = [IO.File]::ReadAllText($triJ, $enc) | ConvertFrom-Json
$tObj.concerns[0].classification = "misunderstanding"; $tObj.concerns[0].severity = "medium"; $tObj.concerns[0].effort = "low"; $tObj.concerns[0].topic = "pretrend"
$tObj.concerns[1].classification = "clarification"; $tObj.concerns[1].severity = "low"; $tObj.concerns[1].effort = "low"; $tObj.concerns[1].topic = "sample"
$tObj.concerns[2].classification = "requested_experiment"; $tObj.concerns[2].severity = "medium"; $tObj.concerns[2].effort = "medium"; $tObj.concerns[2].topic = "pretrend"
[IO.File]::WriteAllText($triJ, ($tObj | ConvertTo-Json -Depth 6), $enc)
& $py -X utf8 $pt22 --vault $v22 review triage --validate $triJ *> $null; $triFailRc = $LASTEXITCODE
$tObj.concerns[0].evidence_anchor = "Section 4.2, Figure 2"
[IO.File]::WriteAllText($triJ, ($tObj | ConvertTo-Json -Depth 6), $enc)
$triMat = Join-Path $pdir22 "triage-matrix.md"
$triOk = ((& $py -X utf8 $pt22 --vault $v22 review triage --validate $triJ --matrix $triMat --budget 1000 --json 2>&1) -join "`n") | ConvertFrom-Json
$triOkRc = $LASTEXITCODE
Ok ($triFailRc -eq 1 -and $triOkRc -eq 0 -and ($triOk.ranked | Where-Object { $_.id -eq "R1.1" }).effective_severity -eq "high" -and (Test-Path $triMat)) "review triage parses reviews, enforces evidence_anchor for misunderstanding, and builds prioritized matrix"

# 9) originality check (overlap + internal duplication + caveat)
$priorP = Join-Path $pdir22 "prior.md"
$origP = Join-Path $pdir22 "orig-draft.md"
$dupSent = "本文利用全国税收调查数据与金税三期准自然实验检验了税收征管数字化对企业纳税遵从度的因果效应与作用机制并进行了多重稳健性检验。"
[IO.File]::WriteAllText($priorP, "$dupSent`n其他背景文字。`n", $enc)
[IO.File]::WriteAllText($origP, "$dupSent`n`n$dupSent`n", $enc)
$ogRes = ((& $py -X utf8 $pt22 --vault $v22 originality check $origP --against $priorP --json 2>&1) -join "`n") | ConvertFrom-Json
Ok ($ogRes.flagged -and $ogRes.source_matches.Count -ge 1 -and $ogRes.internal_duplicates.Count -ge 1 -and $ogRes.caveat -match "不能替代") "originality check detects overlap against prior work, internal duplication, and prints scope caveat"

# 10) claim check overclaiming audit
$ocDoc = Join-Path $pdir22 "overclaim.md"
[IO.File]::WriteAllText($ocDoc, "本文首次提出了财政透明度影响地方债务的新框架。`n`n改革实施后企业创新产出显著提高。`n", $enc)
$ocOut = ((& $py -X utf8 $pt22 --vault $v22 claim check $ocDoc 2>&1) -join "`n")
Ok ($ocOut -match "OVERCLAIM" -and $ocOut -match "UNBACKED_SIG") "claim check flags unbacked priority and unsupported significance overclaiming"

# 11) qa grade deterministic transcript grader
$qaBad = Join-Path $pdir22 "qa-bad.md"
$qaGood = Join-Path $pdir22 "qa-good.md"
[IO.File]::WriteAllText($qaBad, "Q1: 平行趋势假设是否成立吗？`nA1: 嗯，好问题我觉得可能要看情况，那个就是说然后呢我们后面再看看。`n", $enc)
[IO.File]::WriteAllText($qaGood, "Q1: 平行趋势假设是否成立吗？`nA1: 是的，事件研究法显示政策前四期系数均不显著异于零（图2），且Rambachan-Roth敏感性检验支持核心结论。`n", $enc)
$qgBad = ((& $py -X utf8 $pt22 --vault $v22 qa grade $qaBad --json 2>&1) -join "`n") | ConvertFrom-Json
$qgGood = ((& $py -X utf8 $pt22 --vault $v22 qa grade $qaGood --json 2>&1) -join "`n") | ConvertFrom-Json
Ok ((-not $qgBad.ready) -and ($qgBad.items[0].flags -contains "hedge_opener") -and ($qgBad.items[0].flags -contains "buried_yesno_answer") -and $qgGood.ready) "qa grade evaluates transcript timing, hedge openers, and buried answers"

# 12) venue init (econ/mgmt/soc/interdisciplinary CFP/guidelines parser)
$cfpP = Join-Path $pdir22 "cfp.txt"
[IO.File]::WriteAllText($cfpP, "征文启事：字数15000字以内，双盲评审，需提供JEL分类号、数据与代码复现包、伦理审查IRB说明与生成式AI披露，截止日期2027-03-15。`n", $enc)
$vnInitOut = Join-Path $pdir22 "venue-demo-soc.md"
$viRes = ((& $py -X utf8 $pt22 --vault $v22 venue init demo-soc --name "中国管理与社会科学年会" --discipline interdisciplinary --cfp $cfpP --source-url "https://example.edu/cfp" --out $vnInitOut --json 2>&1) -join "`n") | ConvertFrom-Json
$viTxt = [IO.File]::ReadAllText($vnInitOut, $enc)
Ok ($viRes.verified -and $viRes.parsed.max_chars -eq 15000 -and $viRes.parsed.blind -eq "double-blind" -and $viTxt -match "交叉学科" -and $viTxt -match "IRB") "venue init parses social-science CFP/guidelines for econ/mgmt/soc/interdisciplinary and writes venue profile"

# 13) length budget (social-science char/word budget + Online Appendix advice)
$lenDoc = Join-Path $pdir22 "len-draft.md"
$longBody = ("实证稳健性检验与异质性分析结果。" * 25)
[IO.File]::WriteAllText($lenDoc, "# 引言`n核心研究问题与边际贡献。`n# 实证结果`n$longBody`n", $enc)
$lbRes = ((& $py -X utf8 $pt22 --vault $v22 length budget $lenDoc --max-chars 200 --discipline econ --json 2>&1) -join "`n") | ConvertFrom-Json
Ok ($lbRes.over -gt 0 -and $lbRes.sections.Count -ge 2 -and ($lbRes.advice -join " ") -match "Online Appendix") "length budget computes section char/word shares and flags over-limit draft with appendix advice"

# 14) camera-ready check (econ JEL vs mgmt/soc IRB + de-anonymization)
$crBad = Join-Path $pdir22 "cr-bad.md"
$crSoc = Join-Path $pdir22 "cr-soc.md"
[IO.File]::WriteAllText($crBad, "# 论文`n作者：[Anonymous]`n摘要：本文研究财政透明度。`n", $enc)
[IO.File]::WriteAllText($crSoc, "# 论文`n作者：李四`n摘要：本文研究组织信任。`n关键词：信任`n致谢：国家社科基金资助。`n数据可得性：匿名问卷数据可申请获取。`n", $enc)
& $py -X utf8 $pt22 --vault $v22 camera-ready check $crBad --discipline econ *> $null; $crBadRc = $LASTEXITCODE
$crSocRes = ((& $py -X utf8 $pt22 --vault $v22 camera-ready check $crSoc --discipline soc --json 2>&1) -join "`n") | ConvertFrom-Json
Ok ($crBadRc -eq 1 -and $crSocRes.ok -and ($crSocRes.warnings -join " ") -match "IRB") "camera-ready check enforces de-anonymization and discipline-specific JEL/IRB disclosures"

# 15) overleaf status (LaTeX + Word dual-ecosystem check)
$ovDir = Join-Path $pdir22 "ov-proj"
New-Item -ItemType Directory -Force $ovDir | Out-Null
[IO.File]::WriteAllText((Join-Path $ovDir "main.tex"), "\documentclass{article}`n\input{missing_sec}`n\includegraphics{fig1}`n<<<<<<< HEAD`n", $enc)
[IO.File]::WriteAllText((Join-Path $ovDir "draft.docx"), "placeholder", $enc)
$ovRes = ((& $py -X utf8 $pt22 --vault $v22 overleaf status $ovDir --json 2>&1) -join "`n") | ConvertFrom-Json
Ok ((-not $ovRes.ok) -and $ovRes.errors.Count -ge 3 -and ($ovRes.warnings -join " ") -match "双轨协作") "overleaf status flags missing tex inputs/figures, conflict markers, and Word/LaTeX coexistence warning"

# 16) poster check (conference poster / 1-page research brief)
$psDoc = Join-Path $pdir22 "poster.md"
[IO.File]::WriteAllText($psDoc, "# 税收征管数字化与企业纳税遵从`n## 研究问题`n数字化征管如何影响纳税遵从？`n## 识别策略与数据`n利用金税三期准自然实验与全国税收调查数据。`n## 核心发现`n有效税率提升 1.8 个百分点，见图1。`n## 政策启示`n完善智慧税务与分类分级风险管理。`n## 30秒电梯陈述`n本文利用金税三期准自然实验检验数字化征管对企业纳税遵从的因果效应。`n", $enc)
$psRes = ((& $py -X utf8 $pt22 --vault $v22 poster check $psDoc --json 2>&1) -join "`n") | ConvertFrom-Json
Ok ($psRes.ok -and $psRes.missing_pillars.Count -eq 0 -and $psRes.has_figure -and $psRes.pitch_sec -gt 0 -and $psRes.pitch_sec -le 40) "poster check validates density, 4 social-science pillars, figure presence, and 30s pitch timing"

# 17) cross-platform sync: Claude canonical -> agy/Codex (.agents + AGENTS.md)
$qaAg22 = Join-Path $v22 ".agents\skills\rehearse-qa\SKILL.md"
$verAg22 = Join-Path $v22 ".agents\skills\verify\SKILL.md"
$agMd22 = Join-Path $v22 "AGENTS.md"
Ok ((Test-Path $qaAg22) -and ([IO.File]::ReadAllText($qaAg22, $enc) -match "\.agents/scripts/paper_tools\.py") -and ([IO.File]::ReadAllText($qaAg22, $enc) -notmatch "\.claude/") -and ([IO.File]::ReadAllText($verAg22, $enc) -match "camera-ready check") -and ([IO.File]::ReadAllText($verAg22, $enc) -notmatch "\.claude/") -and ([IO.File]::ReadAllText($agMd22, $enc) -match "/rehearse-qa") -and ((Get-Item $agMd22).Length -le 24000)) "Claude canonical skills and RPLS commands auto-adapt cleanly to agy and Codex (.agents + AGENTS.md)"

# 18) polish scan scholarly flat-prose checks (translationese, register clash, list-cite, abstract overload)
$flP22 = Join-Path $pdir22 "flat-prose.md"
$flTxt22 = "摘要：系数为0.119、0.102、0.089、0.088、0.097、0.069、1.292，在5%水平显著。没有可辨认的差异。`n`n本文采用交错双重差分，考察由谁来帮和吃药问题。`n`n张三（2020）考察了制度效应；李四（2021）研究了企业行为。`n"
[IO.File]::WriteAllText($flP22, $flTxt22, $enc)
$flOut22 = ((& $py -X utf8 $pt22 --vault $v22 polish scan $flP22 2>&1) -join "`n")
Ok ($flOut22 -match "直译腔" -and $flOut22 -match "语域撕裂" -and $flOut22 -match "报菜名句式" -and $flOut22 -match "摘要数字过载" -and $flOut22 -match "摘要显著性播报" -and (Test-Path (Join-Path $v22 "Templates\exemplars.md"))) "polish scan catches translationese, register clash, list-cite pattern and abstract overload; exemplars template ships"

Remove-Item -LiteralPath $v22 -Recurse -Force -ErrorAction SilentlyContinue
}

# --- 23. OpenDocKit optional engine (fake engine; no real install needed) ------
if (Begin-Sec "23" "OpenDocKit optional conversion engine") {
$d23 = Join-Path ([IO.Path]::GetTempPath()) ("erc-odk-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Force -Path $d23 | Out-Null
$wl23 = Join-Path $payload ".claude\scripts\wiki_lint.py"
$fakePy23 = Join-Path $d23 "fake_odk.py"
$fakeCmd23 = Join-Path $d23 "fake_odk.cmd"
$log23 = Join-Path $d23 "calls.log"
[IO.File]::WriteAllText($fakePy23, @'
import sys, json, os
p = sys.argv[1]; n = os.path.basename(p).lower()
open(os.environ["FAKE_ODK_LOG"], "a", encoding="utf-8").write(" ".join(sys.argv[1:]) + "\n")
if "fail" in n:
    sys.stderr.write("[boom] fake failure\n"); sys.exit(1)
if "blank" in n:
    secs = [{"kind": "page", "index": i, "text": "", "title": None} for i in (1, 2, 3)]
    out = {"text": "<!-- Page 1 -->\n\n<!-- Page 2 -->\n\n<!-- Page 3 -->", "sections": secs, "metadata": {"page_count": "3"}, "warnings": []}
elif n.endswith(".pdf"):
    secs = [{"kind": "page", "index": i, "text": "Page %d body text " % i + "x" * 80, "title": None} for i in (1, 2)]
    out = {"text": "\n\n".join("<!-- Page %d -->\n%s" % (s["index"], s["text"]) for s in secs), "sections": secs, "metadata": {"page_count": "2"}, "warnings": ["page 2 read as plain text"]}
else:
    t = "FAKE ENGINE TEXT " + n
    out = {"text": t, "sections": [{"kind": "document", "index": 1, "text": t, "title": None}], "metadata": {}, "warnings": []}
sys.stdout.buffer.write(json.dumps(out, ensure_ascii=False).encode("utf-8"))
'@, $enc)
[IO.File]::WriteAllText($fakeCmd23, "@`"$py`" `"$fakePy23`" %*`r`n", $enc)
$mk23 = Join-Path $d23 "mk23.py"
[IO.File]::WriteAllText($mk23, @'
import zipfile, sys, os
d = sys.argv[1]
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
for n in ("good.docx", "fail.docx"):
    with zipfile.ZipFile(os.path.join(d, n), "w") as z:
        z.writestr("word/document.xml", "<w:document %s><w:body><w:p><w:r><w:t>BUILTIN DOCX TEXT</w:t></w:r></w:p></w:body></w:document>" % W)
with zipfile.ZipFile(os.path.join(d, "sales.xlsx"), "w") as z:
    z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row><c><v>0.123456789</v></c></row></sheetData></worksheet>')
for n in ("good.pdf", "blank.pdf", "fail.hwp", "legacy.xls"):
    open(os.path.join(d, n), "wb").write(b"x")
'@, $enc)
& $py $mk23 $d23
$env:FAKE_ODK_LOG = $log23
$env:ERC_OPENDOCKIT = $fakeCmd23
$prevOE23 = [Console]::OutputEncoding; [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
function Inspect23([string]$Name, [string[]]$More = @()) {
    $j = ((& $py -X utf8 $wl23 inspect (Join-Path $d23 $Name) --extract --json @More 2>$null) -join "`n")
    $rc = $LASTEXITCODE
    return @{ rc = $rc; j = ($j | ConvertFrom-Json) }
}
$r23d = Inspect23 "good.docx"; $r23p = Inspect23 "good.pdf"; $r23x = Inspect23 "sales.xlsx"; $r23s = Inspect23 "legacy.xls"
$calls23 = [IO.File]::ReadAllText($log23, $enc)
Ok ($r23d.rc -eq 0 -and $r23d.j.encoding -eq "opendockit" -and $r23d.j.text -match "FAKE ENGINE TEXT good.docx" -and $r23p.j.pages -eq 2 -and (@($r23p.j.warnings) -contains "page 2 read as plain text") -and $r23s.j.note -match "display values" -and $r23x.j.encoding -eq "ooxml" -and $r23x.j.text -match "0\.123456789" -and $calls23 -match "good\.docx" -and $calls23 -match "--json --max-chars none" -and $calls23 -notmatch "sales\.xlsx" -and $calls23 -notmatch "--describe|--transcribe|--refine") "wiki_lint inspect auto-calls the OpenDocKit engine for documents, passes warnings through and keeps .xlsx on the stdlib parser"
$r23b = Inspect23 "blank.pdf"
Ok ($r23b.rc -eq 2 -and $r23b.j.status -eq "scanned_pdf" -and $r23b.j.pages -eq 3) "wiki_lint inspect judges an engine PDF with blank pages as scanned_pdf (exit 2)"
$r23f = Inspect23 "fail.docx"; $r23h = Inspect23 "fail.hwp"
Ok ($r23f.rc -eq 0 -and $r23f.j.fallback -match "boom" -and $r23f.j.encoding -eq "ooxml" -and $r23f.j.text -match "BUILTIN DOCX TEXT" -and $r23h.rc -eq 1 -and $r23h.j.status -eq "error" -and $r23h.j.error -match "boom") "wiki_lint inspect reports a failed OpenDocKit engine visibly and falls back to the built-in parser"
$eap23 = $ErrorActionPreference; $ErrorActionPreference = "Continue"  # refusals print to stderr
$out23 = Join-Path $d23 "tmp-out\sub\good.md"
$txt23 = ((& $py -X utf8 $wl23 inspect (Join-Path $d23 "good.docx") --out $out23 2>$null) -join "`n"); $rcOut23 = $LASTEXITCODE
$srcBefore23 = (Get-Sha (Join-Path $d23 "good.docx"))
& $py -X utf8 $wl23 inspect (Join-Path $d23 "good.docx") --out (Join-Path $d23 "good.docx") 2>$null | Out-Null; $rcSelf23 = $LASTEXITCODE
$srcDir23 = Join-Path $d23 "02-Literature\_sources"; $rawDir23 = Join-Path $d23 "03-Data\raw"
& $py -X utf8 $wl23 inspect (Join-Path $d23 "good.docx") --out (Join-Path $srcDir23 "g.md") 2>$null | Out-Null; $rcSrc23 = $LASTEXITCODE
& $py -X utf8 $wl23 inspect (Join-Path $d23 "good.docx") --out (Join-Path $rawDir23 "g.md") 2>$null | Out-Null; $rcRaw23 = $LASTEXITCODE
$blankOut23 = Join-Path $d23 "tmp-out\blank.md"
& $py -X utf8 $wl23 inspect (Join-Path $d23 "blank.pdf") --out $blankOut23 2>$null | Out-Null
$ErrorActionPreference = $eap23
Ok ($rcOut23 -eq 0 -and (Test-Path $out23) -and ([IO.File]::ReadAllText($out23, $enc) -match "FAKE ENGINE TEXT good.docx") -and $txt23 -match [regex]::Escape($out23) -and $txt23 -notmatch "EXTRACTED TEXT" -and $rcSelf23 -eq 1 -and (Get-Sha (Join-Path $d23 "good.docx")) -eq $srcBefore23 -and $rcSrc23 -eq 1 -and -not (Test-Path (Join-Path $srcDir23 "g.md")) -and $rcRaw23 -eq 1 -and -not (Test-Path (Join-Path $rawDir23 "g.md")) -and -not (Test-Path $blankOut23)) "wiki_lint inspect --out writes the full text to a file and refuses the source file and _sources"
$rh23 = Join-Path $payload ".claude\hooks\routing_hint.py"
$rhPos23 = ((@{prompt="请读一下 报告.docx 的内容，还有 x.hwp"; cwd=$d23} | ConvertTo-Json -Compress) | & $py -X utf8 $rh23 2>$null) -join "`n"
$rhCmd23 = ((@{prompt="/paper-draft 参考 a.pdf"; cwd=$d23} | ConvertTo-Json -Compress) | & $py -X utf8 $rh23 2>$null) -join "`n"
$rhNeg23 = ((@{prompt="把 PDF 转成 Word，另有 data.xlsx"; cwd=$d23} | ConvertTo-Json -Compress) | & $py -X utf8 $rh23 2>$null) -join "`n"
Ok ($rhPos23 -match "\[document\]" -and $rhPos23 -match "\.claude/scripts/wiki_lint\.py inspect" -and $rhPos23 -match "--out" -and $rhPos23 -match "x\.hwp" -and $rhCmd23 -match "\[document\].*a\.pdf" -and $rhNeg23 -notmatch "\[document\]") "routing_hint adds a [document] line for document file names and stays silent for a bare PDF word"
$env:ERC_OPENDOCKIT = "off"
$r23n = Inspect23 "fail.hwp"
Ok ($r23n.rc -eq 1 -and $r23n.j.status -eq "unsupported" -and $r23n.j.note -match "opendockit==0\.4\.4") "wiki_lint inspect without the engine returns unsupported with the install command for new formats"
[Console]::OutputEncoding = $prevOE23
Remove-Item Env:FAKE_ODK_LOG -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $d23 -Recurse -Force -ErrorAction SilentlyContinue
}

# --- 24. folder rename: legacy vault protection, installer note, migrate_layout --rename-dirs -------------
if (Begin-Sec "24" "Folder rename: legacy protection + migrate_layout --rename-dirs") {
$v24 = New-Vault
$mig24 = Join-Path $pkg "tools\migrate_layout.py"
function W24([string]$Rel, [string]$Text) { $p = Join-Path $v24 $Rel; New-Item -ItemType Directory -Force -Path (Split-Path $p) | Out-Null; [IO.File]::WriteAllText($p, $Text, $enc) }
W24 "03-Literature\_sources\a.md" "raw clip mentions 06-Data/raw`n"
W24 "03-Literature\smith2020.md" "---`nsources: 03-Literature/_sources/a.md`n---`nsee [[MOC/tax]] and [[03-Literature/_sources/a]] and 07-Code/python/s.py then 09-Writing/d.md`n"
W24 "06-Data\raw\a.csv" "x`n1`n"
W24 "06-Data\processed\x.csv" "x`n1`n"
W24 "MOC\tax.md" "[[04-Theories/t]]`n"
W24 "04-Theories\t.md" "t`n"
W24 "07-Code\python\s.py" "df = read('06-Data\\processed\\x.csv')`n"
W24 "09-Writing\d.md" "d`n"
W24 "07-Code\python\p1\a.py" "print(1)`n"
W24 "10-Archive\o.md" "o`n"
W24 "Meta\results-ledger.json" '{"entries": {"r1": {"script": "07-Code/python/s.py", "data": "06-Data/processed/x.csv"}}}'
W24 "Meta\log.md" "# log`n- 06-Data/raw kept as is`n"
W24 "Meta\vault-map.md" "---`nliterature: 03-Literature`nmoc: MOC`n---`n"
$ins24 = (& $shell -NoProfile -File $installer -VaultPath $v24 -Platform claude *>&1 | Out-String)
Ok ($ins24 -match "migrate_layout\.py <库路径> --rename-dirs" -and $ins24 -match "03-Literature" -and $ins24 -match "06-Data") "installer on an old-layout vault prints the migration note"
Ok (-not (Test-Path (Join-Path $v24 "02-Literature")) -and -not (Test-Path (Join-Path $v24 "03-Data")) -and -not (Test-Path (Join-Path $v24 "04-MOC"))) "installer on an old-layout vault creates no duplicate new core dirs"
Ok ((Test-Path (Join-Path $v24 "00-Inbox")) -and (Test-Path (Join-Path $v24 "03-Literature\smith2020.md"))) "installer keeps old-layout content and still creates 00-Inbox"
$cli24 = New-Vault; New-Item -ItemType Directory -Force -Path (Join-Path $cli24 "06-Data\raw"), (Join-Path $cli24 "MOC") | Out-Null
$clo24 = (& $py -X utf8 (Join-Path $pkg "tools\erc_cli.py") install --vault $cli24 --platform claude 2>&1 | Out-String)
Ok ($clo24 -match "rename-dirs" -and -not (Test-Path (Join-Path $cli24 "03-Data")) -and -not (Test-Path (Join-Path $cli24 "04-MOC")) -and (Test-Path (Join-Path $cli24 "02-Literature\_sources"))) "erc_cli install on an old-layout vault: note printed, old-covered dirs not duplicated, others created"
Remove-Item -LiteralPath $cli24 -Recurse -Force -ErrorAction SilentlyContinue
$ck24 = (& $shell -NoProfile -File $checker -VaultPath $v24 *>&1 | Out-String)
Ok ($ck24 -notmatch "缺少目录") "checker does not demand new core dirs on an unmigrated vault"
# protection layer: old and new names both guarded
$pr24 = Join-Path $payload ".claude\hooks\protect_raw.py"
New-Item -ItemType Directory -Force -Path (Join-Path $v24 "03-Data\raw") | Out-Null
[IO.File]::WriteAllText((Join-Path $v24 "03-Data\raw\n.csv"), "x`n", $enc)
Ok ((Hook "protect_raw.py" @{tool_name="Edit"; cwd=$v24; tool_input=@{file_path=(Join-Path $v24 "06-Data\raw\a.csv"); old_string="x"; new_string="y"}}) -eq "ask") "protect_raw asks before editing OLD 06-Data/raw (unmigrated vault)"
Ok ((Hook "protect_raw.py" @{tool_name="Edit"; cwd=$v24; tool_input=@{file_path=(Join-Path $v24 "03-Data\raw\n.csv"); old_string="x"; new_string="y"}}) -eq "ask") "protect_raw asks before editing NEW 03-Data/raw"
Ok ((Hook "protect_raw.py" @{tool_name="Edit"; cwd=$v24; tool_input=@{file_path=(Join-Path $v24 "03-Literature\_sources\a.md"); old_string="x"; new_string="y"}}) -eq "ask") "protect_raw asks before editing OLD 03-Literature/_sources"
$rm24 = ((@{tool_name="Bash"; tool_input=@{command="rm -rf 06-Data/raw"}; cwd=$v24} | ConvertTo-Json -Depth 4 -Compress) | & $py -X utf8 $pr24 2>$null) -join "`n"
Ok ($rm24 -match '"permissionDecision":\s*"deny"') "protect_raw hard-denies rm -rf on OLD 06-Data/raw"
Remove-Item -LiteralPath (Join-Path $v24 "03-Data") -Recurse -Force
Ok ((Get-Content (Join-Path $payload ".claude\settings.hooks.json") -Raw | ConvertFrom-Json).permissions.deny -contains "Bash(rm -rf 06-Data/raw*)") "deny rules keep the old raw/_sources paths next to the new ones"
function MG24([string[]]$A) { $ErrorActionPreference = "Continue"; $o = ((& $py -X utf8 $mig24 $v24 @A 2>&1) -join "`n"); return "$o|rc=$LASTEXITCODE" }
$oe24 = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
$lay24 = ((& $py -X utf8 (Join-Path $payload ".claude\scripts\paper_tools.py") --vault $v24 layout check 2>&1) -join "`n")
[Console]::OutputEncoding = $oe24
Ok ($lay24 -match "旧布局" -and $lay24 -match "09-Code/python/") "layout check recognises the old 07-Code/<lang>/<project> layout and names 09-Code"
$dry24 = MG24 @("--rename-dirs")
Ok ($dry24 -match "03-Literature" -and $dry24 -match "02-Literature" -and $dry24 -match "smith2020\.md" -and $dry24 -match "rc=0$" -and (Test-Path (Join-Path $v24 "03-Literature")) -and -not (Test-Path (Join-Path $v24 "02-Literature"))) "--rename-dirs dry run lists moves and changes nothing"
$bad24 = MG24 @("--check")
Ok ($bad24 -match "missing 0" -and $bad24 -match "rc=0$") "--check passes on the old layout before migration"
New-Item -ItemType Directory -Force -Path (Join-Path $v24 "03-Data") | Out-Null; [IO.File]::WriteAllText((Join-Path $v24 "03-Data\keep.txt"), "k", $enc)
$cf24 = MG24 @("--rename-dirs", "--apply")
Ok ($cf24 -match "rc=3" -and (Test-Path (Join-Path $v24 "06-Data\raw\a.csv")) -and (Test-Path (Join-Path $v24 "03-Literature"))) "--rename-dirs --apply stops on a non-empty target and moves nothing"
Remove-Item -LiteralPath (Join-Path $v24 "03-Data") -Recurse -Force
$ap24 = MG24 @("--rename-dirs", "--apply")
Ok ($ap24 -match "APPLIED 7 folders renamed" -and $ap24 -match "rc=0$") "--rename-dirs --apply renames every old folder present"
Ok ((@("02-Literature\_sources\a.md","03-Data\raw\a.csv","03-Data\processed\x.csv","04-MOC\tax.md","06-Theories\t.md","09-Code\python\s.py","10-Writing\d.md","11-Archive\o.md") | Where-Object { -not (Test-Path (Join-Path $v24 $_)) }).Count -eq 0 -and -not (Test-Path (Join-Path $v24 "06-Data")) -and -not (Test-Path (Join-Path $v24 "MOC"))) "renamed folders hold the original files"
$card24 = [IO.File]::ReadAllText((Join-Path $v24 "02-Literature\smith2020.md"))
Ok ($card24 -match "sources: 02-Literature/_sources/a\.md" -and $card24 -match "\[\[04-MOC/tax\]\]" -and $card24 -match "\[\[02-Literature/_sources/a\]\]" -and $card24 -match "09-Code/python/s\.py then 10-Writing/d\.md") "references rewritten in one simultaneous pass (frontmatter, wikilinks, no swap chain 09-Code vs 10-Writing)"
Ok (([IO.File]::ReadAllText((Join-Path $v24 "04-MOC\tax.md"))) -match "\[\[06-Theories/t\]\]" -and ([IO.File]::ReadAllText((Join-Path $v24 "09-Code\python\s.py"))) -match "03-Data\\\\processed\\\\x\.csv") "wikilinks and backslash script paths rewritten"
Ok (([IO.File]::ReadAllText((Join-Path $v24 "Meta\results-ledger.json"))) -match '09-Code/python/s\.py' -and ([IO.File]::ReadAllText((Join-Path $v24 "Meta\vault-map.md"))) -match "moc: 04-MOC") "ledger paths and vault-map moc key rewritten"
Ok (([IO.File]::ReadAllText((Join-Path $v24 "02-Literature\_sources\a.md"))) -match "06-Data/raw" -and ([IO.File]::ReadAllText((Join-Path $v24 "Meta\log.md"))) -match "06-Data/raw kept as is" -and ([IO.File]::ReadAllText((Join-Path $v24 "Meta\log.md"))) -match "目录改名") "_sources contents and old log lines untouched; one log line appended"
Ok ((Test-Path (Join-Path $v24 "_erc-backups")) -and @(Get-ChildItem (Join-Path $v24 "_erc-backups") -Recurse -Filter "smith2020.md").Count -eq 1) "edited files backed up to _erc-backups"
$ck24b = MG24 @("--check")
Ok ($ck24b -match "ledger paths 2, missing 0" -and $ck24b -match "rc=0$") "--check verifies ledger paths exist after migration"
Ok ((Hook "protect_raw.py" @{tool_name="Edit"; cwd=$v24; tool_input=@{file_path=(Join-Path $v24 "03-Data\raw\a.csv"); old_string="x"; new_string="y"}}) -eq "ask") "protect_raw guards the renamed 03-Data/raw"
$ins24b = (& $shell -NoProfile -File $installer -VaultPath $v24 -Platform claude -Update *>&1 | Out-String)
Ok ($ins24b -notmatch "rename-dirs" -and (Test-Path (Join-Path $v24 "04-MOC\tax.md"))) "installer upgrade on the migrated vault prints no migration note"
Remove-Item -LiteralPath $v24 -Recurse -Force -ErrorAction SilentlyContinue
}

# --- 25. EconAgentSkills native integration (3-tier econ refs, 4-level policy, adaptive routing) -------
if (Begin-Sec "25" "EconAgentSkills integration: 3-tier refs + 4-level policy + adaptive [econ] routing") {
$v25 = New-Vault
& $py -X utf8 (Join-Path $pkg "tools\erc_cli.py") install --vault $v25 --platform all --with-hooks 2>$null | Out-Null
$econRefs25 = @("data-discipline.md", "stata-recipes.md", "r-recipes.md", "python-recipes.md", "tables-export.md")
$allRefC25 = (@($econRefs25 | Where-Object { -not (Test-Path (Join-Path $v25 ".claude\skills\econometric-analysis\references\$_")) }).Count -eq 0)
$allRefA25 = (@($econRefs25 | Where-Object { -not (Test-Path (Join-Path $v25 ".agents\skills\econometric-analysis\references\$_")) }).Count -eq 0)
Ok ($allRefC25 -and $allRefA25) "econometric-analysis ships all 5 Level-3 references in both .claude and .agents platforms"
$sk25 = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\econometric-analysis\SKILL.md"), $enc)
$ag25 = [IO.File]::ReadAllText((Join-Path $payload ".claude\agents\econometrics-agent.md"), $enc)
$rl25 = [IO.File]::ReadAllText((Join-Path $payload ".claude\rules\code-and-data.md"), $enc)
$ci25 = [IO.File]::ReadAllText((Join-Path $payload ".claude\skills\causal-inference-audit\SKILL.md"), $enc)
Ok ($sk25 -match "DECISIONS LOG" -and $sk25 -match "\[HUMAN: please confirm\]" -and $sk25 -match "DEFAULT \+ flag" -and $ag25 -match "DECISIONS LOG" -and $rl25 -match "DECISIONS LOG" -and $ci25 -match "F >= 100" -and $ci25 -match "G < 30") "econometric-analysis, agent, rules and causal-inference-audit enforce 4-level decision policy, DECISIONS LOG and F/G thresholds"
$prevOE25 = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
$rhC25 = Join-Path $v25 ".claude\hooks\routing_hint.py"
$rhA25 = Join-Path $v25 ".agents\hooks\routing_hint.py"
$pPy25 = ((@{prompt="用 pyfixest 跑面板固定效应回归并检查主键"; cwd=$v25} | ConvertTo-Json -Compress) | & $py -X utf8 $rhC25 2>$null) -join "`n"
$pSt25 = ((@{prompt="用 Stata csdid 跑交错 DID 并用 esttab 导出三线表"; cwd=$v25} | ConvertTo-Json -Compress) | & $py -X utf8 $rhC25 2>$null) -join "`n"
$pR25  = ((@{prompt="/econometric-analysis 用 R fixest 和 rdrobust 做回归"; cwd=$v25} | ConvertTo-Json -Compress) | & $py -X utf8 $rhC25 2>$null) -join "`n"
$pNeg25 = ((@{prompt="固定效应和随机效应的核心区别是什么？"; cwd=$v25} | ConvertTo-Json -Compress) | & $py -X utf8 $rhC25 2>$null) -join "`n"
Ok ($pPy25 -match "\[econ\]" -and $pPy25 -match "python-recipes\.md" -and $pPy25 -match "data-discipline\.md" -and $pSt25 -match "stata-recipes\.md" -and $pSt25 -match "tables-export\.md" -and $pR25 -match "\[econ\].*r-recipes\.md" -and $pNeg25 -notmatch "\[econ\]") "routing_hint adaptively injects language/task-specific [econ] reference paths and stays silent on conceptual questions"
$agyEv25 = (@{hookEventName="PreInvocation"; invocationNum=0; lastUserInput="帮我合并面板数据并做主键去重"; cwd=$v25} | ConvertTo-Json -Compress) | & $py -X utf8 $rhA25 2>$null
[Console]::OutputEncoding = $prevOE25
Ok (($agyEv25 -join "`n") -match "\.agents/skills/econometric-analysis/references/data-discipline\.md" -and ($agyEv25 -join "`n") -match "DECISIONS LOG") "agy PreInvocation routing_hint injects .agents-prefixed [econ] reference path"
# Claude Code native PreToolUse(Write) econometrics guardrail via route_code.py
$rc25 = Join-Path $payload ".claude\hooks\route_code.py"
$prevCpd25 = $env:CLAUDE_PROJECT_DIR; $env:CLAUDE_PROJECT_DIR = $v25
$rcWarn25 = ((@{tool_name="Write"; cwd=$v25; tool_input=@{file_path=(Join-Path $v25 "01-Research-Projects\p25\code\stata\01_clean.do"); content="cd C:\tmp`nmerge m:m id using b.dta`n"}} | ConvertTo-Json -Depth 5 -Compress) | & $py -X utf8 $rc25 2>$null) -join "`n"
$rcClean25 = ((@{tool_name="Write"; cwd=$v25; tool_input=@{file_path=(Join-Path $v25 "01-Research-Projects\p25\code\stata\02_clean.do"); content="* DECISIONS LOG`nisid id year`n"}} | ConvertTo-Json -Depth 5 -Compress) | & $py -X utf8 $rc25 2>$null) -join "`n"
New-Item -ItemType Directory -Force (Join-Path $v25 "01-Research-Projects\p26") | Out-Null
$rcPlanIn = @{tool_name="Write"; cwd=$v25; tool_input=@{file_path=(Join-Path $v25 "01-Research-Projects\p26\code\stata\03_reg.do"); content="* DECISIONS LOG`nisid id year`nreghdfe y x, absorb(id year)`n"}} | ConvertTo-Json -Depth 5 -Compress
$rcPlan1 = ($rcPlanIn | & $py -X utf8 $rc25 2>$null) -join "`n"; $rcPlan2 = ($rcPlanIn | & $py -X utf8 $rc25 2>$null) -join "`n"
Ok ($rcPlan1 -match "设计卡" -and $rcPlan1 -match '"permissionDecision":\s*"allow"' -and $rcPlan2 -eq "") "route_code offers a design card once per project and never blocks the write"
if ($null -eq $prevCpd25) { Remove-Item Env:CLAUDE_PROJECT_DIR -ErrorAction SilentlyContinue } else { $env:CLAUDE_PROJECT_DIR = $prevCpd25 }
Ok ($rcWarn25 -match "DECISIONS LOG" -and $rcWarn25 -match "stata-recipes\.md" -and $rcClean25 -eq "") "Claude PreToolUse route_code injects language-specific econometrics guardrails on non-compliant writes and stays silent when compliant"
Remove-Item -LiteralPath $v25 -Recurse -Force -ErrorAction SilentlyContinue
}

# --- 26. agy SessionStart parity, installed-capability hints, update-all -------
if (Begin-Sec "26" "agy SessionStart + capability hints + erc_cli update-all") {
$ErrorActionPreference = "Continue"
$prevOE26 = [Console]::OutputEncoding; [Console]::OutputEncoding = $enc
$prevHome26 = $env:USERPROFILE; $prevHomeU26 = $env:HOME; $prevPath26 = $env:PATH; $prevCfg26 = $env:CLAUDE_CONFIG_DIR
Remove-Item Env:CLAUDE_CONFIG_DIR -ErrorAction SilentlyContinue
$cli26 = Join-Path $pkg "tools\erc_cli.py"
$v26 = New-Vault; $h26 = New-Vault; $r26 = New-Vault
& $py -X utf8 $cli26 install --vault $v26 --platform all --with-hooks *> $null
function H26([string]$Rel, $Data) { $j = if ($Data -is [string]) { $Data } else { $Data | ConvertTo-Json -Depth 5 -Compress }; return (($j | & $py -X utf8 (Join-Path $v26 $Rel) 2>$null) -join "`n") }
$hj26 = ([IO.File]::ReadAllText((Join-Path $v26 ".agents\hooks.json"), $enc) | ConvertFrom-Json)."economics-research-crew"
Ok ($hj26.SessionStart[0].command -match "hooks/session_context\.py$" -and (Test-Path (Join-Path $v26 ".agents\hooks\session_context.py")) -and @($man0.hooks_agy) -contains "session_context.py") "agy hooks.json registers SessionStart (flat handler) and ships session_context.py"
& $py -X utf8 (Join-Path $v26 ".agents\scripts\orchestrator.py") --vault $v26 init 01-Research-Projects\demo26 *> $null
[IO.File]::WriteAllText((Join-Path $v26 "Meta\memory\rules.md"), "---`ninject: true`n---`n- 记忆标记26 见 .claude/settings.json`n", $enc)
$ss26 = H26 ".agents\hooks\session_context.py" @{hookEventName="SessionStart"; cwd=$h26; workspacePaths=@($v26)}
$so26 = $ss26 | ConvertFrom-Json; $sm26 = $so26.injectSteps[0].systemMessage.systemMessage
Ok (@($so26.PSObject.Properties).Count -eq 1 -and $sm26 -match "demo26" -and $sm26 -match "\.agents/scripts/orchestrator\.py" -and $sm26 -notmatch "\.claude/scripts" -and $sm26 -match "记忆标记26 见 \.claude/settings\.json") "agy SessionStart injects project state with .agents paths and Meta/memory verbatim, in the strict injectSteps shape"
$cs26 = (H26 ".claude\hooks\session_context.py" @{hook_event_name="SessionStart"; source="startup"; cwd=$v26}) | ConvertFrom-Json
Ok ((H26 ".agents\hooks\session_context.py" '{"hookEventName": broken').Trim() -eq "{}" -and (H26 ".agents\hooks\session_context.py" @{hookEventName="SessionStart"; cwd=5}).Trim() -eq "{}" -and (H26 ".claude\hooks\session_context.py" "broken").Trim() -eq "" -and $cs26.hookSpecificOutput.additionalContext -match "\.claude/scripts/orchestrator\.py") "session_context: agy always gets JSON on bad input; Claude output unchanged"
$env:USERPROFILE = $h26; $env:HOME = $h26
$q26 = "用双重差分估计政策的处理效应，结果写进表格"
$no26 = H26 ".claude\hooks\routing_hint.py" @{prompt=$q26; cwd=$v26}
[IO.File]::WriteAllText((Join-Path $h26 ".claude.json"), '{"mcpServers":{"statspai":{"command":"x","env":{"KEY":"SECRET26"}}}}', $enc)
$yes26 = H26 ".claude\hooks\routing_hint.py" @{prompt=$q26; cwd=$v26}
$agyNo26 = H26 ".agents\hooks\routing_hint.py" @{hookEventName="PreInvocation"; invocationNum=0; lastUserInput=$q26; cwd=$v26}
[IO.File]::WriteAllText((Join-Path $v26 ".agents\mcp_config.json"), '{"mcpServers":{"statspai":{}}}', $enc)
$agyYes26 = H26 ".agents\hooks\routing_hint.py" @{hookEventName="PreInvocation"; invocationNum=0; lastUserInput=$q26; cwd=$v26}
Ok ($no26 -match "\[routing\]" -and $no26 -notmatch "\[capability\]" -and $yes26 -match "\[capability\].*statspai" -and $yes26 -notmatch "SECRET26" -and $agyNo26 -notmatch "capability" -and $agyYes26 -match "\[capability\].*statspai") "routing_hint suggests an MCP server only when the current host has it, and prints no config values"
New-Item -ItemType Directory -Force -Path (Join-Path $h26 ".claude\plugins"), (Join-Path $h26 "bin") | Out-Null
[IO.File]::WriteAllText((Join-Path $h26 ".claude\plugins\installed_plugins.json"), '{"plugins":{"context7@market":[]}}', $enc)
[IO.File]::WriteAllText((Join-Path $h26 "bin\playwright-cli.cmd"), "@echo off`r`n", $enc)
$pq26 = "先看官方文档，再抓取这个动态网页"
$env:PATH = "$env:SystemRoot\System32"
$cliNo26 = H26 ".claude\hooks\routing_hint.py" @{prompt=$pq26; cwd=$v26}
$env:PATH = (Join-Path $h26 "bin") + ";" + $env:PATH
$cliYes26 = H26 ".claude\hooks\routing_hint.py" @{prompt=$pq26; cwd=$v26}
$quiet26 = H26 ".claude\hooks\routing_hint.py" @{prompt="what did you change?"; cwd=$v26}
$env:PATH = $prevPath26
[IO.File]::WriteAllText((Join-Path $h26 ".claude.json"), '{broken', $enc)
$bad26 = H26 ".claude\hooks\routing_hint.py" @{prompt=$q26; cwd=$v26}
$c26 = Join-Path $h26 "cfg"; New-Item -ItemType Directory -Force -Path (Join-Path $c26 "plugins") | Out-Null
[IO.File]::WriteAllText((Join-Path $c26 ".claude.json"), '{"mcpServers":{"statspai":{}}}', $enc)
[IO.File]::WriteAllText((Join-Path $c26 "plugins\installed_plugins.json"), '{"plugins":{}}', $enc)
$env:CLAUDE_CONFIG_DIR = $c26
$cfg26 = H26 ".claude\hooks\routing_hint.py" @{prompt="$q26，先看官方文档"; cwd=$v26}
if ($null -eq $prevCfg26) { Remove-Item Env:CLAUDE_CONFIG_DIR } else { $env:CLAUDE_CONFIG_DIR = $prevCfg26 }
Ok ($cfg26 -match "\[capability\].*statspai" -and $cfg26 -notmatch "context7") "routing_hint reads MCP and plugin names from CLAUDE_CONFIG_DIR when it is set"
$env:USERPROFILE = $prevHome26; if ($null -eq $prevHomeU26) { Remove-Item Env:HOME -ErrorAction SilentlyContinue } else { $env:HOME = $prevHomeU26 }
Ok ($cliNo26 -match "context7" -and $cliNo26 -notmatch "playwright-cli" -and $cliYes26 -match "playwright-cli" -and $quiet26 -notmatch "\[capability\]" -and $bad26 -match "\[routing\]" -and $bad26 -notmatch "\[capability\]") "routing_hint detects plugins and CLIs, stays silent without a match, and fails open on a broken config"
# update-all: a-broken fails (invalid settings.json), b-ok still updates, plain is not a vault
foreach ($n in "a-broken","b-ok","plain") { New-Item -ItemType Directory (Join-Path $r26 $n) | Out-Null }
foreach ($n in "a-broken","b-ok") { & $py -X utf8 $cli26 install --vault (Join-Path $r26 $n) --platform claude --with-hooks *> $null }
$b26 = Join-Path $r26 "b-ok"
[IO.File]::WriteAllText((Join-Path $r26 "a-broken\.claude\settings.json"), "{broken", $enc)
$old26 = Join-Path $b26 ".claude\rules\code-and-data.md"; $mine26 = Join-Path $b26 ".claude\rules\paper-writing.md"
[IO.File]::WriteAllText($old26, "old release`n", $enc); [IO.File]::AppendAllText($mine26, "`nMINE26`n", $enc)
$st26 = Join-Path $b26 ".erc-installed.json"   # record the old release's fingerprint: unedited since install
$sj26 = [IO.File]::ReadAllText($st26, $enc)
[IO.File]::WriteAllText($st26, [regex]::Replace($sj26, '("\.claude/rules/code-and-data\.md": ")[0-9a-f]+', ('${1}' + (Get-Sha $old26).ToLower())), $enc)
$snap26 = (Snapshot $r26) -join "`n"
$dry26 = (& $py -X utf8 $cli26 update-all --root $r26 --dry-run 2>&1) -join "`n"
Ok ($dry26 -match "共 2 个库" -and $dry26 -match "\.claude/rules/paper-writing\.md" -and $dry26 -notmatch "plain" -and ((Snapshot $r26) -join "`n") -eq $snap26) "update-all --dry-run finds only ERC vaults, lists the edited file and writes nothing"
$run26 = (& $py -X utf8 $cli26 update-all --root $r26 2>&1) -join "`n"; $rc26 = $LASTEXITCODE
Ok ($rc26 -eq 1 -and $run26 -match "失败 1 个：.*a-broken" -and (Get-Sha $old26) -eq (Get-Sha (Join-Path $payload ".claude\rules\code-and-data.md"))) "update-all continues past a failing vault and updates unedited program files"
Ok ($run26 -match "\.claude/rules/paper-writing\.md" -and [IO.File]::ReadAllText($mine26, $enc) -match "MINE26") "update-all keeps and lists program files the researcher edited"
$s26 = Join-Path $r26 "shared"; New-Item -ItemType Directory $s26 | Out-Null
$t26 = Join-Path $r26 "t.py"
[IO.File]::WriteAllText($t26, @'
import io, os, sys, contextlib, shutil
sys.path.insert(0, sys.argv[1])
import erc_cli as c
root = sys.argv[2]
c.shutil.which = lambda n: n if n in ("claude", "agy", "py") else None
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    for n in ("one", "two"):
        os.makedirs(os.path.join(root, n))
        c.main(["install", "--vault", os.path.join(root, n), "--platform", "auto", "--with-hooks"])
    solo = buf.getvalue().count("built agy")
    p = os.path.join(root, "two", ".agents", "scripts", "wiki_lint.py")
    os.remove(p)
    rc = c.main(["update-all", "--root", root])
print(rc, solo, buf.getvalue().count("built agy") - solo, os.path.isfile(p), c.STAGES)
'@, $enc)
$o26 = (& $py -X utf8 $t26 (Join-Path $pkg "tools") $s26 2>&1) -join "`n"
Ok ($o26 -match "(?m)^0 2 1 True None\s*$") "update-all generates the agy tree once for all vaults and still restores a missing file (got $o26)"
[Console]::OutputEncoding = $prevOE26
foreach ($d in $v26, $h26, $r26) { Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue }
}

# --- 28. repository tools: usage report, blind comparison, module split -------
if (Begin-Sec "28" "usage report, blind comparison, paper_tools module split") {
$ErrorActionPreference = "Continue"
$o28 = (& $py -X utf8 -c "import sys; sys.path.insert(0, sys.argv[1]); import paper_tools, paper_tools_core; print(paper_tools is paper_tools_core, callable(paper_tools.main), 'urllib.request' in sys.modules)" (Join-Path $payload ".claude\scripts") 2>&1) -join ""
Ok ($o28 -match "^True True False") "import paper_tools returns the cached core module and loads no network code (got $o28)"
$u28 = (& $py -X utf8 (Join-Path $pkg "tools\usage_report.py") --selftest 2>&1) -join ""
Ok ($LASTEXITCODE -eq 0 -and $u28 -match "selftest ok") "usage_report counts each call once and separates idle, model-switch and compaction rebuilds (got $u28)"
$b28 = (& $py -X utf8 (Join-Path $pkg "tools\blind_eval.py") --selftest 2>&1) -join ""
Ok ($LASTEXITCODE -eq 0 -and $b28 -match "selftest ok") "blind_eval hides which file is which until scores exist and applies the sign test (got $b28)"
}

# --- 27. an empty results ledger is not a pass -------
if (Begin-Sec "27" "results_linked on an empty ledger") {
$ErrorActionPreference = "Continue"
$v27 = New-Vault
$t27 = Join-Path $v27 "t.py"
[IO.File]::WriteAllText($t27, @'
import json, os, sys
v, scripts = sys.argv[1:3]
sys.path.insert(0, scripts)
import paper_tools as pt
os.makedirs(os.path.join(v, "Meta"))
out = []
def case(name, specs, results, text):
    d = os.path.join(v, "01-Research-Projects", name)
    os.makedirs(os.path.join(d, "paper"))
    for fn, ents in (("spec-ledger.json", specs), ("results-ledger.json", results)):
        with open(os.path.join(d, fn), "w", encoding="utf-8") as fh:
            json.dump({"version": 1, "entries": ents}, fh)
    f = os.path.join(d, "paper", "draft.md")
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(text)
    out.append(len(pt.stage_check(v, "results_linked", [f], project=name)))
S = {"s1": {"id": "s1", "purpose": "main"}}
R = {"r1": {"id": "r1", "value": "0.31"}}
bare = "# R\n\nThe estimate is 0.31 and the standard error is 0.05.\n"
case("estimated", S, {}, bare)
case("theory", {}, {}, bare)
case("nonumbers", S, {}, "# R\n\nNo figures here.\n")
case("registered", S, R, bare)
print(out)
'@, $enc)
$o27 = (& $py -X utf8 $t27 $v27 (Join-Path $payload ".claude\scripts") 2>&1) -join "`n"
Ok ($o27.Trim() -eq "[1, 0, 0, 0]") "results_linked fails when estimates were run, the draft has numbers and the results ledger is empty; projects without estimates still pass (got $o27)"
Remove-Item -LiteralPath $v27 -Recurse -Force -ErrorAction SilentlyContinue
}

if ($script:CurSec -and $script:SecSw) {
    $script:SecSw.Stop()
    Write-Host ("  [{0}] done in {1:N2}s" -f $script:CurSec, $script:SecSw.Elapsed.TotalSeconds) -ForegroundColor DarkGray
}
$script:TotalSw.Stop()
if ($secFilter.Count -eq 0) {
    $expTotal = $man0.expected_tests + $script:optional
    Ok (($script:pass + $script:fail + 1) -eq $expTotal) "full run count $($script:pass + $script:fail + 1) equals manifest.expected_tests $($man0.expected_tests) + optional $($script:optional)"
}

if ($null -eq $script:prevOdk) { Remove-Item Env:ERC_OPENDOCKIT -ErrorAction SilentlyContinue } else { $env:ERC_OPENDOCKIT = $script:prevOdk }
# --- cleanup + summary ----------------------------------------------------------
foreach ($d in $v,$vx,$v3,$v4,$v5,$v6,$v6b,$v6c,$v10,$v10b,$v10c,$v11,$v11b,$v11c,$v12,$v13,$v14,$v15,$v16,$v17,$v18,$v19,$v20) { if ($d -and (Test-Path $d) -and $d.StartsWith([IO.Path]::GetTempPath())) { Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction SilentlyContinue } }
Write-Host ""
Write-Host ("passed: {0}  failed: {1}  optional: {2}  elapsed: {3:N2}s" -f $script:pass, $script:fail, $script:optional, $script:TotalSw.Elapsed.TotalSeconds) -ForegroundColor $(if ($script:fail) { "Red" } else { "Green" })
[Console]::OutputEncoding = $prevConsoleEnc
if ($script:fail) { exit 1 }
