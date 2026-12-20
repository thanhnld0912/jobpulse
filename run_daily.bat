@echo off
rem Crawl mỗi ngày rồi tạo lại database. Đặt lịch bằng Task Scheduler, chạy 1 lần mỗi sáng.
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo ===== %date% %time% >> data\crawled\daily.log
.venv\Scripts\python.exe crawl.py --max-pages 45 >> data\crawled\daily.log 2>&1
.venv\Scripts\python.exe build_db.py >> data\crawled\daily.log 2>&1
