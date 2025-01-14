from datetime import datetime

def cat_log(message: str):
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[catbot] [{now}] {message}")
