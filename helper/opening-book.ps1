# Opening Book helper. Serves the site on this PC and lets its "Open in CS2" button drive the game.
# It listens on localhost only, takes requests only from its own page, and builds every game command itself from checked numbers.
param([int]$Port = 8377, [int]$GamePort = 27590, [switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path.TrimEnd('\')
$site = "http://localhost:$Port"
$inv = [Globalization.CultureInfo]::InvariantCulture
$maps = 'ancient','anubis','cache','dust2','inferno','mirage','nuke','overpass','train','vertigo'
$slot = @{ smoke = 'slot8'; molotov = 'slot10'; flash = 'slot7'; he = 'slot6' }
$mime = @{ '.html' = 'text/html; charset=utf-8'; '.js' = 'text/javascript; charset=utf-8'; '.css' = 'text/css; charset=utf-8'; '.svg' = 'image/svg+xml'; '.png' = 'image/png'; '.webp' = 'image/webp'; '.mp4' = 'video/mp4'; '.cfg' = 'text/plain; charset=utf-8' }

Add-Type -Namespace OpeningBook -Name Win -MemberDefinition @'
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);
[DllImport("user32.dll")] public static extern bool ShowWindowAsync(System.IntPtr h, int n);
[DllImport("user32.dll")] public static extern bool IsIconic(System.IntPtr h);
'@

# ---- what the page sees ----
$script:job = $null; $script:step = 'idle'; $script:msg = ''; $script:state = 'idle'; $script:at = Get-Date; $script:until = Get-Date; $script:tries = 0
$script:tcp = $null; $script:out = ''; $script:readyMap = ''; $script:readySide = ''; $script:gamePid = 0
function Say($m) { if ($script:msg -ne $m) { $script:msg = $m; Write-Host ("{0:HH:mm:ss}  {1}" -f (Get-Date), $m) } }
function Go($s, $wait = 0) { $script:step = $s; $script:at = (Get-Date).AddSeconds($wait); $script:tries = 0 }
function Finish($ok, $m) { $script:state = $(if ($ok) { 'done' } else { 'error' }); $script:step = 'idle'; Say $m }

# ---- talking to the game ----
function Get-Game { Get-CimInstance Win32_Process -Filter "Name='cs2.exe'" | Where-Object { $_.CommandLine -notmatch '-dedicated' } | Select-Object -First 1 }
function Close-Link { if ($script:tcp) { $script:tcp.Close(); $script:tcp = $null } }
function Open-Link($p, $pw) {
  $c = New-Object Net.Sockets.TcpClient
  try { $w = $c.ConnectAsync('127.0.0.1', $p); if (-not $w.Wait(400)) { $c.Close(); return $false } } catch { $c.Close(); return $false }
  $script:tcp = $c; $script:out = ''; Send "PASS $pw"; return $true
}
function Send($cmd) { $b = [Text.Encoding]::ASCII.GetBytes("$cmd`r`n"); try { $script:tcp.GetStream().Write($b, 0, $b.Length) } catch { Close-Link } }
function Read-Link {
  if (-not $script:tcp) { return }
  try {
    $s = $script:tcp.GetStream(); $buf = New-Object byte[] 65536
    while ($s.DataAvailable) { $n = $s.Read($buf, 0, $buf.Length); if ($n -le 0) { break }; $script:out += [Text.Encoding]::UTF8.GetString($buf, 0, $n) }
  } catch { Close-Link }
  if ($script:out.Length -gt 60000) { $script:out = $script:out.Substring($script:out.Length - 30000) }
}
function Ask($cmd) { $script:out = ''; Send $cmd }
function Start-Game {
  $steam = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamExe
  if (-not $steam -or -not (Test-Path $steam)) { Finish $false 'Steam was not found on this PC.'; return $false }
  $b = New-Object byte[] 12; $r = [Security.Cryptography.RandomNumberGenerator]::Create(); $r.GetBytes($b); $pw = -join ($b | ForEach-Object { $_.ToString('x2') })
  # -insecure keeps this copy of the game to local play; CS2 only opens its command port in that mode
  Start-Process $steam -ArgumentList '-applaunch', '730', '-insecure', '-console', '-netconport', $GamePort, '-netconpassword', $pw
  return $true
}
function Install-Config($exe) {
  $cfg = Join-Path (Split-Path $exe) '..\..\csgo\cfg'
  if ((Test-Path $cfg) -and -not (Test-Path (Join-Path $cfg 'practice.cfg'))) { Copy-Item (Join-Path $root 'practice.cfg') $cfg }
}
function Show-Game {
  $p = Get-Process -Id $script:gamePid -ErrorAction SilentlyContinue
  if ($p -and $p.MainWindowHandle -ne 0) { if ([OpeningBook.Win]::IsIconic($p.MainWindowHandle)) { [void][OpeningBook.Win]::ShowWindowAsync($p.MainWindowHandle, 9) }; return [OpeningBook.Win]::SetForegroundWindow($p.MainWindowHandle) }
  return $false
}

# ---- one small step at a time, so the page always gets an answer ----
function Step {
  Read-Link
  if ($script:step -eq 'idle' -or (Get-Date) -lt $script:at) { return }
  $j = $script:job
  if ((Get-Date) -gt $script:until) { Finish $false 'CS2 took too long to answer. Click again to retry.'; return }
  switch ($script:step) {
    'find' {
      $g = Get-Game
      if ($g -and $script:tcp -and $g.ProcessId -eq $script:gamePid) { Go 'ask'; return }
      Close-Link; $script:readyMap = ''; $script:readySide = ''
      if ($g -and $g.CommandLine -match '-netconport\s+(\d+)' ) {
        $gp = [int]$Matches[1]; $pw = if ($g.CommandLine -match '-netconpassword\s+"?(\w+)') { $Matches[1] } else { '' }
        $script:gamePid = $g.ProcessId
        if ($pw -and (Open-Link $gp $pw)) { if ($g.ExecutablePath) { Install-Config $g.ExecutablePath }; Go 'ask' 0.5; return }
        Say 'Waiting for CS2 to start'; $script:at = (Get-Date).AddSeconds(1.5); return
      }
      if ($g) { Finish $false 'CS2 is open in its normal mode, which this button cannot use. Close CS2, then click again.'; return }
      if ($script:gamePid -ne -1) { Say 'Starting CS2'; if (Start-Game) { $script:gamePid = -1 } }
      $script:at = (Get-Date).AddSeconds(2)
    }
    'ask' { if (-not $script:tcp) { Go 'find' 1; return }; Ask 'status'; $script:step = 'answer'; $script:at = (Get-Date).AddSeconds(1) }
    'answer' {
      if ($script:out -notmatch '#end') { $script:tries++; if ($script:tries -gt 2 -and -not $j.loading) { Say 'Waiting for CS2 to start' }; Go2 'ask' 1; return }
      $now = if ($script:out -match 'SV:\s+\[1: (\S+) \|') { $Matches[1] } else { '' }
      $on = $script:out -match 'Client:\s+Connected' -and $script:out -match 'Server:\s+Running'
      if ($now -eq "de_$($j.map)" -and $on) { if ($script:readyMap -eq $j.map) { Go 'side' } else { Go 'prepare' $(if ($j.loading) { 3 } else { 0 }) }; return }
      if (-not $j.loading) { $j.loading = $true; $script:readyMap = ''; Say "Loading $($j.map)"; Send "game_type 0; game_mode 1; map de_$($j.map)"; Go2 'ask' 5; return }
      Go2 'ask' 1
    }
    'prepare' { Say 'Setting up practice mode'; Send 'exec practice'; $script:readyMap = $j.map; $script:readySide = ''; Go 'side' 0.5 }
    'side' {
      if ($script:readySide -ne $j.side) { Say 'Joining the right side'; Send "jointeam $(if ($j.side -eq 't') { 2 } else { 3 }) 1"; $script:readySide = $j.side; Go 'place' 3.5 } else { Go 'place' }
    }
    'place' { Say 'Moving you to the spot'; Send 'nades'; Ask "$($j.pos); $($j.ang)"; $script:step = 'look'; $script:at = (Get-Date).AddSeconds(0.9) }
    # pick the grenade only now: the game needs a moment to hand them out
    'look' { Send $slot[$j.type]; Ask 'getpos_exact'; $script:step = 'check'; $script:at = (Get-Date).AddSeconds(0.6) }
    'unfly' { if ($script:out -match 'noclip ON') { Send 'noclip' }; Go 'place' 0.3 }
    'check' {
      if ($script:out -match 'setpos_exact (\S+) (\S+) (\S+);') {
        $dx = [double]::Parse($Matches[1], $inv) - $j.x; $dy = [double]::Parse($Matches[2], $inv) - $j.y; $dz = [double]::Parse($Matches[3], $inv) - $j.z
        if ([Math]::Sqrt($dx * $dx + $dy * $dy) -lt 8 -and $dz -lt 20 -and $dz -gt -300) {
          # you should have dropped a little onto the floor; staying exactly in the air means fly mode was left on
          if ([Math]::Abs($dz) -lt 0.02 -and -not $j.unfly) { $j.unfly = $true; Ask 'noclip'; $script:step = 'unfly'; $script:at = (Get-Date).AddSeconds(0.5); return }
          $say = if ($dz + $j.z - $j.floor -lt -6) { 'You are at the spot, grenade in hand. This throw starts higher up, from a ladder, ledge or jump, so climb back up first.' } else { 'You are on the spot, grenade in hand.' }
          if (-not (Show-Game)) { $say += ' Switch to CS2.' }
          Finish $true $say; return
        }
      }
      $script:placing++; if ($script:placing -gt 5) { $script:readyMap = ''; Finish $false 'CS2 did not move you to the spot. Click again to retry.'; return }
      Go 'place' 1.5
    }
  }
}
function Go2($s, $wait) { $script:step = $s; $script:at = (Get-Date).AddSeconds($wait) }   # like Go, but keeps the retry count

# ---- the local site ----
function Reply($c, $code, $type, [byte[]]$bytes) {
  try { $c.Response.StatusCode = $code; $c.Response.ContentType = $type; $c.Response.Headers['X-Content-Type-Options'] = 'nosniff'; $c.Response.Headers['Cache-Control'] = 'no-cache'; $c.Response.ContentLength64 = $bytes.Length; $c.Response.OutputStream.Write($bytes, 0, $bytes.Length); $c.Response.Close() } catch { }
}
function Reply-Json($c, $code, $o) { Reply $c $code 'application/json' ([Text.Encoding]::UTF8.GetBytes((ConvertTo-Json $o -Compress))) }
function Num($v, $lo, $hi) { $d = 0.0; if (-not [double]::TryParse([string]$v, [Globalization.NumberStyles]'AllowLeadingSign,AllowDecimalPoint', $inv, [ref]$d) -or $d -lt $lo -or $d -gt $hi) { throw 'bad number' }; $d }
function Handle($c) {
  $q = $c.Request; $path = $q.Url.AbsolutePath
  if (-not $q.IsLocal -or $q.UserHostName -ne "localhost:$Port") { Reply-Json $c 403 @{ error = 'wrong host' }; return }
  if ($path -eq '/api/status') { Reply-Json $c 200 @{ state = $script:state; msg = $script:msg; id = $(if ($script:job) { $script:job.id } else { '' }) }; return }
  if ($path -eq '/api/play') {
    if ($q.HttpMethod -ne 'POST' -or $q.Headers['Origin'] -ne $site -or $q.ContentType -notlike 'application/json*' -or $q.ContentLength64 -gt 2000 -or $q.ContentLength64 -lt 2) { Reply-Json $c 403 @{ error = 'refused' }; return }
    try {
      $r = New-Object IO.StreamReader($q.InputStream, [Text.Encoding]::UTF8); $d = ConvertFrom-Json $r.ReadToEnd()
      $map = [string]$d.map; $side = [string]$d.side; $type = [string]$d.type; $id = [string]$d.id
      if ($maps -cnotcontains $map -or $side -cnotmatch '\A(t|ct)\z' -or -not $slot.ContainsKey($type) -or $id -cnotmatch '\A[a-z0-9-]{1,40}\z') { throw 'bad value' }
      $x = Num $d.x -20000 20000; $y = Num $d.y -20000 20000; $z = Num $d.z -20000 20000; $fl = Num $d.floor -20000 20000; $p = Num $d.pitch -90 90; $w = Num $d.yaw -360 360
    } catch { Reply-Json $c 400 @{ error = 'bad request' }; return }
    if ($script:gamePid -eq -1 -and $script:state -ne 'busy') { $script:gamePid = 0 }
    $script:job = @{ id = $id; map = $map; side = $side; type = $type; x = $x; y = $y; z = $z; floor = $fl; loading = $false; unfly = $false
      pos = [string]::Format($inv, 'setpos {0:0.0##} {1:0.0##} {2:0.0##}', $x, $y, $z); ang = [string]::Format($inv, 'setang {0:0.0##} {1:0.0##} 0', $p, $w) }
    $script:state = 'busy'; $script:until = (Get-Date).AddMinutes(5); $script:placing = 0; Say 'Checking CS2'; Go 'find'
    Reply-Json $c 200 @{ state = 'busy'; msg = $script:msg; id = $id }; return
  }
  if ($q.HttpMethod -ne 'GET') { Reply-Json $c 405 @{ error = 'method' }; return }
  $rel = [Uri]::UnescapeDataString($path).TrimStart('/'); if ($rel -eq '') { $rel = 'index.html' }
  if ($rel -cnotmatch '\A(index\.html|app\.js|data\.js|spots\.js|style\.css|practice\.cfg|(assets|img)/[A-Za-z0-9_/-]+\.(svg|png|webp)|clips/[A-Za-z0-9_/-]+\.mp4)\z') { Reply $c 404 'text/plain' ([byte[]](78, 111)); return }
  $f = Join-Path $root ($rel -replace '/', '\')
  if (-not (Test-Path -LiteralPath $f -PathType Leaf)) { Reply $c 404 'text/plain' ([byte[]](78, 111)); return }
  Reply $c 200 $mime[[IO.Path]::GetExtension($f)] ([IO.File]::ReadAllBytes($f))
}

$l = New-Object Net.HttpListener; $l.Prefixes.Add("$site/")
try { $l.Start() } catch {
  # already running: just show the site
  if (-not $NoBrowser) { Start-Process "$site/" }; return
}
$Host.UI.RawUI.WindowTitle = 'Opening Book helper'
Write-Host "Opening Book is running at $site"; Write-Host 'Leave this window open while you practise. Close it to stop.'; Write-Host ''
if (-not $NoBrowser) { Start-Process "$site/" }
$next = $l.GetContextAsync()
try {
  while ($l.IsListening) {
    if ($next.Wait(60)) { $c = $next.Result; $next = $l.GetContextAsync(); try { Handle $c } catch { try { $c.Response.Abort() } catch { } } }
    try { Step } catch { Finish $false "Something went wrong: $($_.Exception.Message)" }
  }
} finally { Close-Link; $l.Close() }
