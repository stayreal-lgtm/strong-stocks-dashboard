import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import yfinance as yf
import urllib3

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
# 1. 爬取 MoneyDJ 漲停股票名單
# ==========================================
@st.cache_data(ttl=3600) 
def fetch_moneydj_limit_up():
    url = "https://www.moneydj.com/Z/ZG/ZG.djhtm?a=AB"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    
    try:
        # 【關鍵修改】：加上 verify=False，強迫 Python 放行不標準的憑證
        res = requests.get(url, headers=headers, verify=False)
        res.encoding = 'big5' 
        
        dfs = pd.read_html(res.text)
        
        target_df = None
        for df in dfs:
            if len(df.columns) > 2 and ('公司' in str(df.columns) or '個股' in str(df.iloc[0].values)):
                target_df = df
                break
                
        if target_df is not None:
            raw_list = target_df.iloc[:, 0].dropna().astype(str).tolist()
            
            stock_ids = []
            stock_names = []
            for item in raw_list:
                if item[:4].isdigit(): 
                    stock_ids.append(item[:4])
                    stock_names.append(item)
                    
            return stock_ids, stock_names
        else:
            return [], []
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
st.title("🚀 漲停強勢股 - 自動化開高監控")
st.markdown("資料來源: 尋找昨日 MoneyDJ 漲停清單，自動計算今日開盤跳空幅度。")
st.markdown("---")

with st.spinner('正在自動連線 MoneyDJ 與抓取最新報價...'):
    ids, names = fetch_moneydj_limit_up()
    
    if ids:
        df = fetch_today_open_gap(ids, names)
        
        if not df.empty:
            df = df.sort_values(by="今日開高(%)", ascending=False)
            
            st.dataframe(
                df.style.format({'今日開高(%)': '{:.2f}', '昨收價': '{:.2f}', '今日開盤': '{:.2f}'}),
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
