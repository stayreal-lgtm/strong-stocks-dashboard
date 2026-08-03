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
# 1. 爬取 MoneyDJ (自動合併上市與上櫃名單)
# ==========================================
@st.cache_data(ttl=3600) 
def fetch_moneydj_limit_up():
    # 兩個網址分別為上市與上櫃的漲停列表
    urls = [
        "https://www.moneydj.com/z/zg/zg_AB_0_0.djhtm", 
        "https://www.moneydj.com/z/zg/zg_AB_1_0.djhtm"
    ]
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    stock_ids = []
    stock_names = []
    seen_ids = set()
    
    for url in urls:
        try:
            res = requests.get(url, headers=headers, verify=False)
            res.encoding = 'big5' 
            
            pattern = r"GenLink2stk\('([^']+)','([^']+)'\)"
            matches = re.findall(pattern, res.text)
            
            for raw_id, name in matches:
                clean_id = raw_id.replace('AS', '').replace('AP', '')
                if clean_id.isdigit() and len(clean_id) == 4:
                    # 確保股票不重複加入
                    if clean_id not in seen_ids:
                        seen_ids.add(clean_id)
                        stock_ids.append(clean_id)
                        stock_names.append(name)
        except Exception:
            continue
            
    return stock_ids, stock_names

# ==========================================
# 2. 智慧辨識上市櫃並抓取報價 (雙重測試法)
# ==========================================
@st.cache_data(ttl=600) 
def fetch_today_open_gap(stock_ids, stock_names):
    results = []
    
    # 將每一檔股票同時產生 .TW 與 .TWO 兩種代號，讓 Yahoo 自己判斷
    all_symbols = []
    for sid in stock_ids:
        all_symbols.append(f"{sid}.TW")
        all_symbols.append(f"{sid}.TWO")
        
    if not all_symbols:
        return pd.DataFrame()
        
    try:
        # 批次下載。注意：終端機出現紅色 Failed 警告是正常的，因為 .TW 存在的股票 .TWO 一定不存在
        data = yf.download(all_symbols, period="5d", progress=False)
        
        # 防呆確認
        if data.empty or 'Close' not in data:
            return pd.DataFrame()
            
        close_df = data['Close']
        open_df = data['Open']
        
        for i, sid in enumerate(stock_ids):
            sym_tw = f"{sid}.TW"
            sym_two = f"{sid}.TWO"
            
            valid_sym = None
            
            # 檢查哪一個後綴才有真實的報價資料
            if sym_tw in close_df.columns and not close_df[sym_tw].dropna().empty:
                valid_sym = sym_tw
            elif sym_two in close_df.columns and not close_df[sym_two].dropna().empty:
                valid_sym = sym_two
                
            if valid_sym:
                stock_data = close_df[valid_sym].dropna()
                stock_open = open_df[valid_sym].dropna()
                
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
    except Exception as e:
        st.write(f"抓取報價發生例外狀況: {e}")
        
    return pd.DataFrame(results)

# ==========================================
# 3. 畫面渲染
# ==========================================
today_date = datetime.now().strftime("%Y / %m / %d")
st.title(f"🚀 {today_date} 上市櫃漲停開高監控")
st.markdown("---")

# 這裡我修改了提示文字，讓你知道後台噴紅字是正常的
with st.spinner('自動辨識上市櫃中... (終端機出現紅色 Failed 為正常驗證過程，請稍候)'):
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
                height=600
            )
            
            st.markdown("---")
            st.subheader("📝 總結統計")
            st.metric(label="今日所有上市櫃漲停股票平均開高", value=f"{df['開高(%)'].mean():.2f} %")
            
        else:
            st.warning("今日尚無報價資料，或逢假日無開盤。")
    else:
        st.warning("目前無法從 MoneyDJ 抓取到漲停名單。")
