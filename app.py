import streamlit as st
import pandas as pd
import requests
import yfinance as yf
import urllib3
import re  # <--- 新增這個內建工具：正則表達式

# 關閉 SSL 憑證警告，保持畫面乾淨
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(layout="wide", page_title="漲停隔日開高監控")

# 密碼鎖
SECRET_PASSWORD = "888" 
user_password = st.text_input("請輸入系統密碼以解鎖數據：", type="password")

if user_password != SECRET_PASSWORD:
    if user_password != "":
        st.error("密碼錯誤，請重新輸入。")
    st.stop()

# ==========================================
# 1. 爬取 MoneyDJ 漲停股票名單 (使用正則表達式改良版)
# ==========================================
@st.cache_data(ttl=3600) 
def fetch_moneydj_limit_up():
    url = "https://www.moneydj.com/Z/ZG/ZG.djhtm?a=AB"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    try:
        res = requests.get(url, headers=headers, verify=False)
        res.encoding = 'big5' 
        
        # 使用 Regex 直接從原始碼中切出代號與名稱
        # 尋找原始碼中類似 GenLink2stk('AS3545','敦泰') 的特徵
        pattern = r"GenLink2stk\('([^']+)','([^']+)'\)"
        matches = re.findall(pattern, res.text)
        
        stock_ids = []
        stock_names = []
        
        # 逐一處理抓下來的資料
        for raw_id, name in matches:
            # 把 MoneyDJ 專用的 AS(上市) 或 AP(上櫃) 前綴拿掉
            clean_id = raw_id.replace('AS', '').replace('AP', '')
            
            # 過濾條件：只保留 4 碼數字的純股票 (排除 ETF，例如 0050 或 00935)
            # 因為 ETF 通常漲停是例外或雜訊，實務上以個股為主
            if clean_id.isdigit() and len(clean_id) == 4:
                stock_ids.append(clean_id)
                stock_names.append(name)
                
        return stock_ids, stock_names
    except Exception as e:
        st.error(f"解析 MoneyDJ 失敗: {e}")
        return [], []

# ==========================================
# (下方的 fetch_today_open_gap 與 畫面渲染 程式碼完全保持原樣，不需要修改)
# ==========================================
