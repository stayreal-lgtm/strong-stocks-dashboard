import streamlit as st
import pandas as pd
import requests
import yfinance as yf
import urllib3
import re
from datetime import datetime  # <--- 新增：引入時間模組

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
                        "商品名稱": stock_names[i],
                        "昨收價": round(last_close, 2),
                        "今日開盤": round(today_open, 2),
                        "今日開高(%)": round(gap_pct, 2)
                    })
            except Exception:
                continue 
                
    except Exception as e:
        st.write(f"報價抓取發生錯誤: {e}")
        
    return pd.DataFrame(results)

# ==========================================
# 3. 畫面渲染
# ==========================================
# 【修改1】取得今天的日期，並加到大標題中
today_date = datetime.now().strftime("%Y / %m / %d")
st.title(f"🚀 {today_date} 漲停強勢股 - 開高監控")
st.markdown("資料來源: 尋找昨日 MoneyDJ 漲停清單，自動計算今日開盤跳空幅度。")
st.markdown("---")

with st.spinner('正在自動連線 MoneyDJ 與抓取最新報價...'):
    ids, names = fetch_moneydj_limit_up()
    
    if ids:
        df = fetch_today_open_gap(ids, names)
        
        if not df.empty:
            df = df.sort_values(by="今日開高(%)", ascending=False)
            
            # 【修改2】針對資料表加上 set_properties 放大字體與增加儲存格間距
            styled_df = df.style.format({
                '今日開高(%)': '{:.2f}', 
                '昨收價': '{:.2f}', 
                '今日開盤': '{:.2f}'
            }).set_properties(**{
                'font-size': '18px',     # 將字體放大到 18px (可依喜好改為 20px 等)
                'font-weight': 'bold',   # 字體加粗
                'padding': '12px'        # 讓格子變寬一點，數字不會擠在一起
            })
            
            st.dataframe(
                styled_df,
                hide_index=True,
                use_container_width=True
            )
            
            st.markdown("---")
            st.subheader("📝 總結統計")
            st.metric(label="今日所有漲停股票平均開高", value=f"{df['今日開高(%)'].mean():.2f} %")
            
        else:
            st.warning("今日尚無報價資料，或逢假日無開盤。")
    else:
        st.warning("目前無法從 MoneyDJ 抓取到漲停名單。")
