import threading
import time
import socket
import webview
import uvicorn
import os
import sys
import asyncio

# 🌟 優化：相容 PyInstaller 打包後的單一檔案路徑 (_MEIPASS)
def get_resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

# 設定靜態檔案與動態庫的環境變數路徑（如需要）
os.environ["STATIC_FILES_PATH"] = get_resource_path("static")
os.environ["APP_MODE"] = "ADMIN" 

def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

def start_server(port):
    from main import app  # 延遲載入，防止多進程報錯
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    
    # 建立一個新的事件循環專門給這個子線程使用
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(server.serve())

if __name__ == '__main__':
    # 🌟 優化：改用 Thread 而不是 Process，減少一倍記憶體佔用
    port = 8080
    while is_port_in_use(port) and port < 8099:
        port += 1

    # 在背景線程啟動 FastAPI
    server_thread = threading.Thread(target=start_server, args=(port,), daemon=True)
    server_thread.start()
    time.sleep(1.5)

    # 開啟桌面視窗 (GUI)
    window = webview.create_window(
        title='BEA DataHub Enterprise', 
        url=f'http://127.0.0.1:{port}', 
        width=1366, 
        height=768,
        min_size=(1024, 600),
        background_color='#f8fafc'
    )
    
    # 啟動應用 (這會阻塞主線程，直到視窗關閉)
    webview.start()
    
    # 🌟 線程會自動終止，無需手動清理
    print("後端服務已隨視窗關閉而終止。")