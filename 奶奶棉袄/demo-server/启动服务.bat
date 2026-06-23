@echo off
chcp 65001 >nul
title 奶奶棉袄 Demo 服务
cd /d "%~dp0"

echo ========================================
echo   奶奶棉袄 Demo 服务 - 启动中...
echo ========================================
echo.

:: 设置 API Key（从 .env 文件读取）
if exist .env (
    echo [OK] 找到 .env 配置文件
) else (
    echo [INFO] 未找到 .env 文件，使用关键词回复模式
)

:: 设置 UTF-8 编码（防止中文乱码）
set PYTHONIOENCODING=utf-8

:: 安装依赖（如果还没装）
pip install -r requirements.txt -q

:: 启动服务器
python -c "
import uvicorn
from main import app
print()
print('=' * 50)
print('  [爱心] 奶奶棉袄 Demo 服务已启动！')
print('=' * 50)
print(f'  本机:    http://localhost:8000')
print('  手机:    同一WiFi下访问上面的地址')
print('=' * 50)
print('  按 Ctrl+C 停止服务')
print('=' * 50)
print()
uvicorn.run(app, host='0.0.0.0', port=8000, log_level='info')
"

pause
