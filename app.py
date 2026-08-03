import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import yfinance as yf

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
@st.cache_data(ttl=3600) # 快取 1 小時，避免頻繁發送請求被鎖 IP
def fetch_moneydj_limit_up():
    url = "https://www.moneydj.com/Z/ZG/ZG.djhtm?a=AB"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    
    try:
        res = requests.get(url, headers=headers)
        res.encoding = 'big5' # MoneyDJ 網頁多半使用 big5 編碼
        
        # 使用 pandas 直接解析網頁表格
        dfs = pd.read_html(res.text)
        
        # 通常 MoneyDJ 的主要數據表會在第 3 或 4 個 table，我們尋找有「股票代號」的表
        target_df = None
        for df in dfs:
            if len(df.columns) > 2 and ('公司' in str(df.columns) or '個股' in str(df.iloc[0].values)):
                target_df = df
                break
                
        if target_df is not None:
            # 清理表格 (假設第一欄是代號名稱，例如 "2330台積電")
            # 這裡做簡化處理，實際解析視當日 MoneyDJ 網頁結構微調
            raw_list = target_df.iloc[:, 0].dropna().astype(str).tolist()
            
            # 萃取出股票代號 (前4個字元通常是代號)
            stock_ids = []
            stock_names = []
            for item in raw_list:
                # 排除標題或非股票代碼的字串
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
@st.cache_data(ttl=600) # 快取 10 分鐘，報價更新較快
def fetch_today_open_gap(stock_ids, stock_names):
    results = []
    
    # 建立 Yahoo Finance 格式的代號 (台股上市為 .TW，上櫃為 .TWO)
    # 這裡為求穩定與速度，統一先用 .TW 嘗試，實務上可做上市櫃判斷字典
    yf_symbols = [f"{sid}.TW" for sid in stock_ids]
    
    if not yf_symbols:
        return pd.DataFrame()
        
    try:
        # 批次下載歷史報價 (取最近2天)
        data = yf.download(yf_symbols, period="5d", progress=False)
        
        for i, sid in enumerate(stock_ids):
            yf_sym = f"{sid}.TW"
            try:
                # 取得該股票最近兩筆有效的日線資料
                stock_data = data['Close'][yf_sym].dropna()
                stock_open = data['Open'][yf_sym].dropna()
                
                if len(stock_data) >= 2:
                    # 昨收與今開
                    last_close = stock_data.iloc[-2] 
                    today_open = stock_open.iloc[-1]
                    
                    # 計算開高 %
                    gap_pct = ((today_open - last_close) / last_close) * 100
                    
                    results.append({
                        "商品名稱": stock_names[i],
                        "昨收價": round(last_close, 2),
                        "今日開盤": round(today_open, 2),
                        "今日開高(%)": round(gap_pct, 2)
                    })
            except Exception:
                continue # 若該代號抓不到報價(可能是上櫃股.TWO)，則跳過
                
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
            # 依照開高%數由高到低排序
            df = df.sort_values(by="今日開高(%)", ascending=False)
            
            # 顯示表格 (格式化小數點)
            st.dataframe(
                df.style.format({'今日開高(%)': '{:.2f}', '昨收價': '{:.2f}', '今日開盤': '{:.2f}'}),
                hide_index=True,
                use_container_width=True
            )
            
            # 總結統計
            st.markdown("---")
            st.subheader("📝 總結統計")
            st.metric(label="今日所有漲停股票平均開高", value=f"{df['今日開高(%)'].mean():.2f} %")
            
        else:
            st.warning("今日尚無報價資料，或逢假日無開盤。")
    else:
        st.warning("目前無法從 MoneyDJ 抓取到漲停名單。")
