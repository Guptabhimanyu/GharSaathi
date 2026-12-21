@echo off
REM Refresh the documents from your own computer (an Indian connection reaches the government sites) and push real changes.
REM Schedule this file with Windows Task Scheduler (see README). Edit the folder below if your project lives elsewhere.
cd /d D:\Gharsaathi
python refresh.py
git add -A data
git diff --cached --quiet -- data/raw data/index/emb.npy data/index/docs
if %errorlevel%==0 (
  echo No document changes today.
  git reset -q
) else (
  git commit -m "Auto-refresh documents"
  git push
)
