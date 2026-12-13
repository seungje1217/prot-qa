# Windows 에서 앱을 띄운다. 설정은 레포 폴더의 prot-qa.env 에서 읽는다 (KEY=값, 한 줄에 하나)
# 실행: powershell -ExecutionPolicy Bypass -File scripts\run-windows.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot)
Get-Content prot-qa.env | Where-Object { $_ -match '^\s*[^#\s][^=]*=' } | ForEach-Object {
    $k, $v = $_ -split '=', 2
    Set-Item -Path "Env:$($k.Trim())" -Value $v.Trim()
}
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py collectstatic --noinput
# 터널 프로그램(cloudflared)이 같은 PC 에서 들어오므로 127.0.0.1 을 믿는다 (HTTPS 여부를 알려 주는 헤더를 받기 위해)
.\.venv\Scripts\waitress-serve --listen=127.0.0.1:8000 --trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto config.wsgi:application
