$ErrorActionPreference = 'Stop'
$profileDir = Join-Path $env:LOCALAPPDATA 'DigKiwi\Chrome'
$chrome = Join-Path $env:ProgramFiles 'Google\Chrome\Application\chrome.exe'
if (!(Test-Path -LiteralPath $chrome)) { throw 'Google Chrome not found' }
# Plain interactive Chrome. No automation or debugging during sign-in.
Start-Process -FilePath $chrome -ArgumentList @("--user-data-dir=`"$profileDir`"", '--no-first-run', '--no-default-browser-check', '--mute-audio', 'https://jstris.jezevec10.com/login')
