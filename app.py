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
# 1. 同時爬取「上市」與「上櫃」漲停股票名單
# ==========================================
@st.cache_data(ttl=3600) 
def fetch_moneydj_limit_up():
    urls = [
        "https://www.moneydj.com/Z/ZG/ZG.djhtm?a=AB",      # 上市漲停
        "https://www.moneydj.com/z/zg/zg_AB_1_0.djhtm"    # 上櫃漲停
    ]
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    all_stock_ids = []
    all_stock_names = []
    seen_ids = set() # 用來過濾重複
    
    for url in urls:
        try:
            res = requests.get(url, headers=headers, verify=False)
            res.encoding = 'big5' 
            
            pattern = r"GenLink2stk\('([^']+)','([^']+)'\)"
            matches = re.findall(pattern, res.text)
            
            for raw_id, name in matches:
                clean_id = raw_id.replace('AS', '').replace('AP', '')
                if clean_id.isdigit() and len(clean_id) == 4:
                    if clean_id not in seen_ids:
                        seen_ids.add(clean_id)
                        all_stock_ids.append(clean_id)
                        all_stock_names.append(name)
        except Exception as e:
            continue
            
    return all_stock_ids, all_stock_names

# ==========================================
# 2. 使用 Yahoo Finance 取得今日開盤價與昨收價
# ==========================================
@st.cache_data(ttl=600) 
def fetch_today_open_gap(stock_ids, stock_names):
    results = []
    
    # 支援上市 (.TW) 與自動雙重嘗試上櫃 (.TWO) 的防呆機制
    for i, sid in enumerate(stock_ids):
        # 先嘗試 .TW (上市)，若抓不到再嘗試 .TWO (上櫃)
        for suffix in [".TW", ".TWO"]:
            yf_sym = f"{sid}{suffix}"
            try:
                data = yf.download(yf_sym, period="5d", progress=False)
                if not data.empty and 'Close' in data.columns and 'Open' in data.columns:
                    stock_data = data['Close'].dropna()
                    stock_open = data['Open'].dropna()
                    
                    if len(stock_data) >= 2:
                        last_close = stock_data.iloc[-2] 
                        today_open = stock_open.iloc[-1]
                        
                        gap_pct = ((today_open - last_close) / last_close) * 100
                        
                        results.append({
                            "代號": sid,
                            "名稱": stock_names[i],
                            "昨收": round(float(last_close), 2),
                            "今開": round(float(today_open), 2),
                            "開高(%)": round(float(gap_pct), 2)
                        })
                        break # 成功抓到就跳出迴圈
            except Exception:
                continue
                
    return pd.DataFrame(results)

# ==========================================
# 3. 畫面渲染
# ==========================================
today_date = datetime.now().strftime("%Y / %m / %d")
st.title(f"🚀 {today_date} 上市櫃漲停開高監控")
st.markdown("---")

with st.spinner('正在同步連線 MoneyDJ (上市+上櫃) 與抓取最新報價...'):
    ids, names = fetch_moneydj_limit_up()
    
    if ids:
        df = fetch_today_open_gap(ids, names)
        
        if not df.empty:
            df = df.sort_values(by="開高(%)", ascending=False)
            
            styled_df = df.style.format({
                '昨收': '{:.2f}', 
                '今開': '{:.2f}',
                '開高(%)': '{:.2f}'
            }).set_properties(**{
                'font-size': '16px',
                'font-weight': 'bold',
                'text-align': 'center'
            })
            
            st.dataframe(
                styled_df,
                hide_index=True,
                use_container_width=True,
                height=500
            )
            
            st.markdown("---")
            st.subheader("📝 總結統計")
            st.metric(label="今日所有上市櫃漲停股票平均開高", value=f"{df['開高(%)'].mean():.2f} %")
            
        else:
            st.warning("今日尚無報價資料，或逢假日無開盤。")
    else:
        st.warning("目前無法從 MoneyDJ 抓取到漲停名單。")
