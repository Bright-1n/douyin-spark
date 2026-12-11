<#
  一键打包：把 src\app.py 打成一个单文件 exe，产物在 dist\抖音续火花.exe
  用法：  .\build.ps1
  如果 PowerShell 拒绝执行脚本：  powershell -ExecutionPolicy Bypass -File .\build.ps1
#>
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

function Get-Python {
    foreach ($c in @("python", "py")) {
        try {
            $v = & $c -c "import sys;print(sys.version_info[0])" 2>$null
            if ($v -eq "3") { return $c }
        } catch { }
    }
    throw "找不到 Python 3，请先安装并加入 PATH"
}

$py = Get-Python
Write-Host "[1/4] 检查依赖 ..."
& $py -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "      安装 pyinstaller"
    & $py -m pip install --quiet --upgrade pyinstaller
}

$tcl = (& $py -c "import sysconfig,os;print(os.path.join(sysconfig.get_config_var('prefix'),'tcl'))").Trim()
$tclzip = Get-ChildItem -LiteralPath $tcl -Filter "libtcl*.zip" -ErrorAction SilentlyContinue | Select-Object -First 1
$tkzip = Get-ChildItem -LiteralPath $tcl -Filter "libtk*.zip" -ErrorAction SilentlyContinue | Select-Object -First 1

$add = @(
    "--add-data", "$PSScriptRoot\src\app.ico;.",
    "--icon", "$PSScriptRoot\src\app.ico",
    "--version-file", "$PSScriptRoot\src\version_info.txt"
)
if ($tclzip) { $add += @("--add-data", "$($tclzip.FullName);tcl") }
if ($tkzip) { $add += @("--add-data", "$($tkzip.FullName);tcl") }

Write-Host "[2/4] 清理旧产物 ..."
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue "$PSScriptRoot\build", "$PSScriptRoot\dist", "$PSScriptRoot\抖音续火花.spec"

Write-Host "[3/4] 开始打包（约 2~4 分钟）..."
$pyArgs = @(
    "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
    "--name", "抖音续火花",
    "--collect-all", "playwright",
    "--distpath", "$PSScriptRoot\dist",
    "--workpath", "$PSScriptRoot\build",
    "--specpath", $PSScriptRoot
) + $add + @("$PSScriptRoot\src\app.py")
& $py @pyArgs
if ($LASTEXITCODE -ne 0) { throw "打包失败，看上面的输出" }

Write-Host "[4/4] 完成："
Get-ChildItem -LiteralPath "$PSScriptRoot\dist" | ForEach-Object {
    "{0}  {1:N1} MB" -f $_.Name, ($_.Length / 1MB)
}