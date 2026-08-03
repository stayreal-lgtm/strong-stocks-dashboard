import streamlit as st
import pandas as pd
import requests
import yfinance as yf
import urllib3
import re
from datetime import datetime

# 關閉 SSL 憑證警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

st.set_page_config(layout="wide", page_title="漲停隔日開高監控")

SECRET_PASSWORD = "888" 
user_password = st.text_input("請輸入系統密碼以解鎖數據：", type="password")

if user_password != SECRET_PASSWORD:
    if user_password != "":
        st.error("密碼錯誤，請重新輸入。")
    st.stop()

# ==========================================
# 1. 爬取 MoneyDJ 漲停股票名單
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
        
        pattern = r"GenLink2stk\('([^']+)','([^']+)'\)"
        matches = re.findall(pattern, res.text)
        
        stock_ids = []
        stock_names = []
        
        for raw_id, name in matches:
            clean_id = raw_id.replace('AS', '').replace('AP', '')
            if clean_id.isdigit() and len(clean_id) == 4:
                stock_ids.append(clean_id)
                stock_names.append(name)
                
        return stock_ids, stock_names
    except Exception as e:
        st.error(f"解析 MoneyDJ 失敗: {e}")
        return [], []

# ==========================================
# 2. 使用 Yahoo Finance 取得今日開盤價與昨收價
# ==========================================
@st.cache_data(ttl=600) 
def fetch_today_open_gap(stock_ids, stock_names):
    results = []
    yf_symbols = [f"{sid}.TW" for sid in stock_ids]
    
    if not yf_symbols:
        return pd.DataFrame()
        
    try:
        data = yf.download(yf_symbols, period="5d", progress=False)
        
        for i, sid in enumerate(stock_ids):
            yf_sym = f"{sid}.TW"
            try:
                stock_data = data['Close'][yf_sym].dropna()
                stock_open = data['Open'][yf_sym].dropna()
                
                if len(stock_data) >= 2:
                    last_close = stock_data.iloc[-2] 
                    today_open = stock_open.iloc[-1]
                    
                    gap_pct = ((today_open - last_close) / last_close) * 100
                    
                    results.append({
                        "代號": sid,                 # 【修改1】新增股票代號欄位
                        "名稱": stock_names[i],      # 將欄位名稱精簡
                        "昨收": round(last_close, 2),
                        "今開": round(today_open, 2),
                        "開高(%)": round(gap_pct, 2)
                    })
            except Exception:
                continue 
                
    except Exception as e:
        st.write(f"報價抓取發生錯誤: {e}")
        
    return pd.DataFrame(results)

# ==========================================
# 3. 畫面渲染
# ==========================================
today_date = datetime.now().strftime("%Y / %m / %d")
st.title(f"🚀 {today_date} 漲停開高監控")
st.markdown("---")

with st.spinner('正在自動連線 MoneyDJ 與抓取最新報價...'):
    ids, names = fetch_moneydj_limit_up()
    
    if ids:
        df = fetch_today_open_gap(ids, names)
        
        if not df.empty:
            df = df.sort_values(by="開高(%)", ascending=False)
            
            # 【修改2】優化排版：拿掉過大的間距，維持粗體，設定置中
            styled_df = df.style.format({
                '昨收': '{:.2f}', 
                '今開': '{:.2f}',
                '開高(%)': '{:.2f}'
            }).set_properties(**{
                'font-size': '16px',
                'font-weight': 'bold',
                'text-align': 'center'
            })
            
            # 【修改3】加上 height=600，讓表格變成固定高度的捲動視窗
            st.dataframe(
                styled_df,
                hide_index=True,
                use_container_width=True,
                height=500
            )
            
            st.markdown("---")
            st.subheader("📝 總結統計")
            st.metric(label="今日所有漲停股票平均開高", value=f"{df['開高(%)'].mean():.2f} %")
            
        else:
            st.warning("今日尚無報價資料，或逢假日無開盤。")
    else:
        st.warning("目前無法從 MoneyDJ 抓取到漲停名單。")
