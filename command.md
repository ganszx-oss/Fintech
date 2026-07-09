[Error] error while attempting to bind on address ('127.0.0.1', 8080): only one usage of each socket address (protocol/network address/port) is normally permitted
Step1:
D:\01_Projects\02 - BEA Easy Data>netstat -ano | findstr 8080 -ano | findstr 8080
D:\01_Projects\02 - BEA Easy Data>netstat -ano | findstr 8080
  TCP    127.0.0.1:8080         0.0.0.0:0              LISTENING       16712

D:\01_Projects\02 - BEA Easy Data>taskkill /F /PID 16712
SUCCESS: The process with PID 16712 has been terminated.

Step2:
D:\01_Projects\02 - BEA Easy Data>



Step1: 創建虛擬環境 
  python -m venv build_env
Step2：進入激活虛擬環境
  build_env\Scripts\activate.bat

Step2.1: 進入虛擬環境后，安裝對應的Package  
pip install webview duckdb --trusted-host pypi.org --trusted-host pypi.python.org --trusted-host files.pythonhosted.org

Step2.2: 進入虛擬環境后，重新打包
.\build_env\Scripts\python.exe -m PyInstaller --clean --name "BEA_DataDict" --onefile --icon="icons8-dictionary-100.ico" --version-file="version.txt" --add-data "static;static" run_app.py

Step3：退出虛擬環境
  deactivate

Step4:
方式 A：以網頁開發模式啟動 (推薦，純淨模式)
您的 main.py 本身不包含啟動代碼，必須依賴 uvicorn 工具來啟動它：
uvicorn main:app --host 127.0.0.1 --port 8080
(執行後，終端機會顯示 Application startup complete.，此時打開瀏覽器輸入 http://127.0.0.1:8080 即可看到網頁。)

方式 B：以桌面應用模式啟動 (測試您剛寫的 run_app.py)
python run_app.py
(執行後，會自動彈出一個獨立的軟體視窗，顯示 BEA DataHub。)
注意： 啟動伺服器後，這個終端機就被「卡住」了（正在運行伺服器）。請不要關閉它，也不要按 Ctrl+C。


Step5:
確認最前方出現 (build_env) 後，執行您的上傳腳本：
(註：您問題中提到 user_upload.py，但截圖中您的檔案叫做 upload_excels.py，請根據實際檔名輸入)
python upload_excels.py
