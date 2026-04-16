#!/usr/bin/env python3
"""
build.py — Gera o executável do sistema financeiro usando PyInstaller
Execute: python build.py
"""

import subprocess
import sys
import os

def install_pyinstaller():
    print("📦 Instalando PyInstaller...")
    subprocess.check_call([sys.executable, "-m", "pip", "install",
                           "pyinstaller", "--break-system-packages", "-q"])

def build():
    print("🔨 Gerando executável...")
    cmd = [
        "pyinstaller",
        "--onefile",           # tudo em um único .exe
        "--windowed",          # sem terminal (GUI only)
        "--name", "FinanceiroGestao",
        "--clean",
        "main.py"
    ]
    subprocess.check_call(cmd, cwd=os.path.dirname(os.path.abspath(__file__)))
    print("\n✅ Executável gerado em: dist/FinanceiroGestao")
    print("   Linux/Mac: ./dist/FinanceiroGestao")
    print("   Windows:   dist\\FinanceiroGestao.exe")

if __name__ == "__main__":
    install_pyinstaller()
    build()