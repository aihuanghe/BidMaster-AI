@echo off
chcp 65001 >nul 2>&1
title BidMaster AI

cd /d "%~dp0apps\api"

echo Starting BidMaster API...
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
