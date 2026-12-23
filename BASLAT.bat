@echo off
cd /d "%~dp0"
echo MHRS Akilli Randevu ve Otomasyon Sistemi baslatiliyor...
python -m pip install -q -r requirements.txt
streamlit run app.py
pause
