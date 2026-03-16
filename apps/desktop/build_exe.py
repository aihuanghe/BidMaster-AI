# BidMaster AI 打包脚本
# 使用方法:
#   python build_exe.py          # 开发模式（不打包）
#   python build_exe.py --build   # 打包为exe
#   python build_exe.py --install # 打包并安装

import os
import sys
import subprocess
import shutil
import argparse
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.absolute()
APPS_DIR = PROJECT_ROOT / "apps"
DESKTOP_DIR = APPS_DIR / "desktop"
API_DIR = APPS_DIR / "api"
WEB_DIR = APPS_DIR / "web"


def run_command(cmd, cwd=None, check=True):
    """运行命令"""
    print(f"\n>>> {' '.join(cmd)}")
    result = subprocess.run(
        cmd,
        cwd=cwd or PROJECT_ROOT,
        shell=True,
        check=check
    )
    return result.returncode


def check_requirements():
    """检查依赖"""
    print("检查系统依赖...")
    
    # 检查Node.js
    try:
        result = subprocess.run(
            ["node", "--version"],
            capture_output=True,
            text=True
        )
        print(f"Node.js: {result.stdout.strip()}")
    except FileNotFoundError:
        print("错误: 未找到Node.js，请先安装Node.js 18+")
        return False
    
    # 检查Python
    try:
        result = subprocess.run(
            [sys.executable, "--version"],
            capture_output=True,
            text=True
        )
        print(f"Python: {result.stdout.strip()}")
    except FileNotFoundError:
        print("错误: 未找到Python")
        return False
    
    return True


def install_frontend_deps():
    """安装前端依赖"""
    print("\n安装前端依赖...")
    
    # 安装根目录依赖
    run_command(["npm", "install"], cwd=PROJECT_ROOT)
    
    # 安装web依赖
    run_command(["npm", "install"], cwd=WEB_DIR)


def build_frontend():
    """构建前端为静态文件"""
    print("\n构建前端...")
    
    # 构建Next.js
    run_command(
        ["npm", "run", "build"],
        cwd=WEB_DIR
    )
    
    # 复制静态文件到desktop目录
    out_dir = WEB_DIR / "out"
    static_dir = DESKTOP_DIR / "static"
    
    if static_dir.exists():
        shutil.rmtree(static_dir)
    
    if out_dir.exists():
        shutil.copytree(out_dir, static_dir)
        print(f"静态文件已复制到: {static_dir}")


def install_backend_deps():
    """安装后端依赖"""
    print("\n安装后端依赖...")
    
    # 创建虚拟环境（如果不存在）
    venv_dir = PROJECT_ROOT / ".venv"
    
    if not venv_dir.exists():
        print("创建虚拟环境...")
        run_command([sys.executable, "-m", "venv", str(venv_dir)])
    
    # 确定pip路径
    if sys.platform == "win32":
        pip_path = venv_dir / "Scripts" / "pip"
    else:
        pip_path = venv_dir / "bin" / "pip"
    
    # 安装依赖
    requirements_file = API_DIR / "requirements.txt"
    
    if requirements_file.exists():
        run_command(
            [str(pip_path), "install", "-r", str(requirements_file)],
            check=False
        )


def build_exe():
    """打包为exe"""
    print("\n开始打包exe...")
    
    # 检查PyInstaller
    try:
        import PyInstaller
    except ImportError:
        print("安装PyInstaller...")
        run_command([sys.executable, "-m", "pip", "install", "pyinstaller"])
    
    # 创建打包配置
    pyinstaller_config = """
# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['launcher.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('static', 'static'),
        ('../api/app', 'app'),
    ],
    hiddenimports=[
        'fastapi',
        'uvicorn',
        'sqlalchemy',
        'pydantic',
        'chromadb',
        'openai',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='BidMaster-AI',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico',
)
"""
    
    # 写入配置文件
    spec_file = DESKTOP_DIR / "bidmaster.spec"
    spec_file.write_text(pyinstaller_config, encoding='utf-8')
    
    # 运行PyInstaller
    print("运行PyInstaller打包...")
    run_command(
        [sys.executable, "-m", "PyInstaller", "bidmaster.spec", "--noconfirm"],
        cwd=DESKTOP_DIR
    )
    
    # 复制必要文件
    dist_dir = DESKTOP_DIR / "dist" / "BidMaster-AI"
    
    # 复制数据库文件
    data_dir = dist_dir / "data"
    data_dir.mkdir(exist_ok=True)
    
    print(f"\n打包完成！")
    print(f"exe文件位置: {dist_dir / 'BidMaster-AI.exe'}")
    
    return dist_dir


def dev_mode():
    """开发模式"""
    print("\n启动开发模式...")
    
    # 启动后端
    print("\n启动后端服务...")
    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"],
        cwd=API_DIR,
        shell=True
    )
    
    # 启动前端
    print("\n启动前端服务...")
    frontend_proc = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=WEB_DIR,
        shell=True
    )
    
    try:
        print("\n开发服务已启动:")
        print("  后端: http://localhost:8000")
        print("  前端: http://localhost:3000")
        print("\n按 Ctrl+C 停止服务...")
        
        backend_proc.wait()
    except KeyboardInterrupt:
        print("\n停止服务...")
        backend_proc.terminate()
        frontend_proc.terminate()


def main():
    parser = argparse.ArgumentParser(description='BidMaster AI 打包脚本')
    parser.add_argument('--build', action='store_true', help='打包为exe')
    parser.add_argument('--dev', action='store_true', help='开发模式')
    parser.add_argument('--install-deps', action='store_true', help='仅安装依赖')
    
    args = parser.parse_args()
    
    if not check_requirements():
        sys.exit(1)
    
    if args.install_deps:
        install_frontend_deps()
        install_backend_deps()
        print("\n依赖安装完成！")
        return
    
    if args.dev:
        dev_mode()
        return
    
    if args.build:
        # 构建流程
        install_frontend_deps()
        build_frontend()
        install_backend_deps()
        build_exe()
    else:
        print("使用方法:")
        print("  python build_exe.py --dev        # 开发模式")
        print("  python build_exe.py --build      # 打包为exe")
        print("  python build_exe.py --install-deps # 安装依赖")


if __name__ == '__main__':
    main()
