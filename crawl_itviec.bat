@echo off
rem Crawl ITviec từ máy nhà rồi đưa lên GitHub.
rem ITviec trả 403 cho máy chủ GitHub nên không crawl trên Actions được (thử 20/12).
rem Bấm đúp để chạy, hoặc đặt lịch bằng Task Scheduler mỗi sáng. Cần có uv và git đã đăng nhập.
chcp 65001 > nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8

for /f %%b in ('git branch --show-current') do set BRANCH=%%b
if not "%BRANCH%"=="main" (
    echo Đang ở nhánh %BRANCH%. Chuyển về main trước: git switch main
    goto end
)

for /f %%d in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set TODAY=%%d

git pull --rebase --autostash || goto end
uv run --no-project --python 3.12 --with requests --with beautifulsoup4 python crawl.py itviec --max-pages 45 || goto end

git add data/crawled/itviec data/crawled/runs.csv
git commit -m "chore(data): crawl itviec %TODAY%" -- data/crawled/itviec data/crawled/runs.csv || goto end
git pull --rebase --autostash && git push

:end
if "%1"=="" pause
