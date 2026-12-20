# Run from a clean release checkout after build.ps1. Only tracked source and
# explicit executable/dependency paths are copied. No profiles or local logs.
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $version = (Get-Content -Raw deploy/package.json | ConvertFrom-Json).version
    if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Bad version' }
    $name = "DigKiwi-v$version-windows-x64"
    $out = Join-Path $PWD 'target/distribution'
    $stage = Join-Path $out ([guid]::NewGuid().ToString('N'))
    $root = Join-Path $stage $name
    $node = 'node-v24.15.0-win-x64'
    $nodeHash = 'cc5149eabd53779ce1e7bdc5401643622d0c7e6800ade18928a767e940bb0e62'
    $source = Join-Path $PWD "target/node-dist/$node.zip"
    New-Item -ItemType Directory -Force $root,(Split-Path $source) | Out-Null
    if (!(Test-Path -LiteralPath $source)) {
        Invoke-WebRequest -Uri "https://nodejs.org/dist/v24.15.0/$node.zip" -OutFile $source
    }
    if ((Get-FileHash $source).Hash -ne $nodeHash) { throw 'Node.js distribution checksum failed' }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $paths = git ls-files -- deploy LICENSE.txt support/guideline.json docs/opening.jsonl research/neon_baseline/results/15818451016100473251.jsonl.gz
    if ($LASTEXITCODE -ne 0 -or !($paths -contains 'deploy/launcher.mjs')) { throw 'Missing tracked launcher' }
    foreach ($path in $paths) {
        if ($path -match '^deploy/(local|node_modules|runtime)/' -or $path -match '\.zip$') { throw "Unexpected path $path" }
        $dest = Join-Path $root $path
        New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
        Copy-Item -LiteralPath (Join-Path $PWD $path) -Destination $dest
    }
    New-Item -ItemType Directory -Force "$root/deploy/runtime","$root/target/release","$root/deploy/node_modules" | Out-Null
    $archive = [IO.Compression.ZipFile]::OpenRead($source)
    try {
        foreach ($file in @('node.exe','LICENSE')) {
            [IO.Compression.ZipFileExtensions]::ExtractToFile($archive.GetEntry("$node/$file"),"$root/deploy/runtime/$file")
        }
    } finally { $archive.Dispose() }
    foreach ($exe in @('digkiwi-play.exe','digkiwi-decide.exe','digkiwi-sample.exe')) {
        $bytes = [IO.File]::ReadAllBytes("$PWD/target/release/$exe")
        if ([Text.Encoding]::ASCII.GetString($bytes).Contains($HOME) -or
            [Text.Encoding]::Unicode.GetString($bytes).Contains($HOME)) {
            throw "Local profile path in $exe. Rebuild using deploy/build.ps1."
        }
        Copy-Item -LiteralPath "target/release/$exe" -Destination "$root/target/release/$exe"
    }
    foreach ($module in @('playwright-core','pngjs')) {
        Copy-Item -LiteralPath "deploy/node_modules/$module" -Destination "$root/deploy/node_modules/$module" -Recurse
        if (!(Test-Path -LiteralPath "$root/deploy/node_modules/$module/LICENSE")) { throw "Missing $module license" }
    }
    Copy-Item -LiteralPath 'DigKiwi.cmd' -Destination "$root/DigKiwi.cmd"
    Copy-Item -LiteralPath 'deploy/QUICKSTART.txt' -Destination "$root/START-HERE.txt"
    $zip = Join-Path $out "$name.zip"
    if (Test-Path -LiteralPath $zip) { throw 'Distribution file already exists. Move it before packaging again.' }
    [IO.Compression.ZipFile]::CreateFromDirectory($stage,$zip,[IO.Compression.CompressionLevel]::Optimal,$false)
    $hash = (Get-FileHash $zip).Hash.ToLowerInvariant()
    "$hash  $name.zip" | Set-Content "$zip.sha256" -Encoding ascii
    Write-Output "$hash  $zip"
} finally { Pop-Location }
