$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (Test-Path -LiteralPath 'target/tools/cargo/bin/cargo.exe') {
        $env:CARGO_HOME = "$PWD\target\tools\cargo"
        $env:RUSTUP_HOME = "$PWD\target\tools\rustup"
        $env:Path = "$env:CARGO_HOME\bin;$env:Path"
    }
    # Keep absolute checkout and Cargo cache paths out of distributed binaries.
    $oldFlags = $env:CARGO_ENCODED_RUSTFLAGS
    $flags = @()
    if ($oldFlags) { $flags += $oldFlags }
    elseif ($env:RUSTFLAGS) { $flags += $env:RUSTFLAGS -split ' ' }
    $cache = if ($env:CARGO_HOME) { $env:CARGO_HOME } else { Join-Path $HOME '.cargo' }
    $flags += "--remap-path-prefix=$PWD=/digkiwi"
    $flags += "--remap-path-prefix=$cache=/cargo"
    $env:CARGO_ENCODED_RUSTFLAGS = $flags -join [char]31
    cargo build --locked --release -p blockfish --features convert-study,block-stacker --bins
    if ($LASTEXITCODE -ne 0) { throw 'Native release build failed' }
    rustc --edition 2021 -O deploy/sampler.rs -o target/release/digkiwi-sample.exe
    if ($LASTEXITCODE -ne 0) { throw 'Windows canvas sampler build failed' }
    cargo test --locked --release -p blockfish --features convert-study,block-stacker --lib --test pivotal --test convert
    if ($LASTEXITCODE -ne 0) { throw 'Rust tests failed' }
    npm --prefix deploy ci --ignore-scripts --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'npm ci failed' }
    node --test 'deploy/*.test.mjs'
    if ($LASTEXITCODE -ne 0) { throw 'Adapter tests failed' }
    node deploy/audit.mjs
    if ($LASTEXITCODE -ne 0) { throw 'Evidence checks failed' }
} finally {
    $env:CARGO_ENCODED_RUSTFLAGS = $oldFlags
    Pop-Location
}
