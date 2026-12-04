$ErrorActionPreference = "Stop"
$Host.UI.RawUI.WindowTitle = "智在记录后端"
Set-Location -LiteralPath $PSScriptRoot

function Read-ApiKey([string]$Prompt) {
    $secure = Read-Host $Prompt -AsSecureString
    if ($null -eq $secure) { return "" }
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    }
}

Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  智在记录 · 外语课堂学习助手" -ForegroundColor Cyan
Write-Host "  Key 只在终端输入，保存在后端进程环境变量，不写入网页。" -ForegroundColor Gray
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

$deepseek = Read-ApiKey "1/2 请输入 DeepSeek API Key（留空 = 关闭 AI，使用规则模板）"
$aliyun = Read-ApiKey "2/2 请输入阿里云百炼 API Key（留空 = 关闭云端文件转写）"

if ($deepseek) { $env:LLM_API_KEY = $deepseek.Trim() }
if ($aliyun) { $env:DASHSCOPE_API_KEY = $aliyun.Trim() }
$env:LLM_BASE = "https://api.deepseek.com/v1"
$env:LLM_MODEL = "deepseek-chat"
$env:DASHSCOPE_BASE = "https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:ASR_MODEL = "qwen3-asr-flash"

$pyExe = $null
$pyArgs = @()
$pyLauncher = Get-Command py -ErrorAction SilentlyContinue
$python = Get-Command python -ErrorAction SilentlyContinue
if ($pyLauncher) {
    $pyExe = $pyLauncher.Source
    $pyArgs = @("-3")
} elseif ($python) {
    $pyExe = $python.Source
} elseif (Test-Path "C:\Python311-32\python.exe") {
    $pyExe = "C:\Python311-32\python.exe"
} elseif (Test-Path "D:\anaconda\python.exe") {
    $pyExe = "D:\anaconda\python.exe"
}

if (-not $pyExe) {
    Write-Host ""
    Write-Host "未找到 Python。请先安装 Python 3，再重新运行。" -ForegroundColor Red
    Read-Host "按回车退出"
    exit 1
}

Write-Host ""
Write-Host "正在启动后端：http://127.0.0.1:8765/" -ForegroundColor Green
Write-Host "AI：$(if ($deepseek) { '已配置' } else { '未配置（规则模板）' })" -ForegroundColor Gray
Write-Host "云端转写：$(if ($aliyun) { '已配置' } else { '未配置' })" -ForegroundColor Gray
Write-Host "按 Ctrl+C 停止" -ForegroundColor Gray
Write-Host ""

& $pyExe @pyArgs "server.py" "--port" "8765" "--open"
$code = $LASTEXITCODE
Write-Host ""
Read-Host "后端已退出，按回车关闭窗口"
exit $code
