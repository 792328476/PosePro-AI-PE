# 压缩项目脚本（排除临时文件）

# 创建临时目录
New-Item -ItemType Directory -Force -Path C:\Temp

# 压缩项目（排除 build 和 .gradle）
$source = "C:\Users\zhangqf\AndroidStudioProjects\PoseOnnxDemo"
$destination = "C:\Temp\PoseOnnxDemo-src.zip"

# 排除的文件夹
$exclude = @("*\build\*", "*\.gradle\*", "*\.idea\*", "*\local.properties")

# 使用 7-Zip 或 PowerShell 压缩
Compress-Archive -Path $source\* -DestinationPath $destination -CompressionLevel Optimal

Write-Host "压缩完成: $destination"
Write-Host "文件大小: $((Get-Item $destination).Length / 1MB) MB"
