import streamlit as st
import pandas as pd

# ==========================================
# 1. 頁面基本設定與密碼鎖
# ==========================================
st.set_page_config(layout="wide", page_title="強勢股跳空監控台")

# 設定你的專屬密碼
SECRET_PASSWORD = "888" 

# 密碼輸入介面
user_password = st.text_input("請輸入系統密碼以解鎖數據：", type="password")

if user_password != SECRET_PASSWORD:
    if user_password != "":
        st.error("密碼錯誤，請重新輸入。")
    st.stop() # 密碼錯誤時，程式會停在這裡，不顯示下方數據

# ==========================================
# 2. 準備數據 (此處使用模擬數據，實務上可串接 XQ 匯出的 CSV 或 券商 API)
# ==========================================
# 為了貼近實務，這裡準備了一些半導體與載板族群作為範例
@st.cache_data # 快取數據，避免每次網頁刷新都重新讀取
def load_data():
    data = {
        '股票名稱': ['3037 欣興', '8046 南電', '3189 景碩', '2368 金像電', '3443 創意', '3711 日月光投控', '2330 台積電', '2303 聯電'],
        '時間區間': ['09:00-09:15', '09:00-09:15', '09:15-10:30', '09:15-10:30', '10:30-12:30', '12:30-13:30', '12:30-13:30', '12:30-13:30'],
        '開高(%)': [4.5, 3.2, 5.8, 2.1, 1.5, 0.8, -0.5, 1.2],
        '狀態': ['連漲停', '鎖死', '鎖死', '一般', '連漲停', '一般', '鎖死', '一般'] # 用來判定顏色
    }
    return pd.DataFrame(data)

df = load_data()

# 定義文字顏色樣式 (復刻你的 Excel 設定)
def highlight_status(row):
    color = ''
    if row['狀態'] == '連漲停':
        color = 'color: #800080; font-weight: bold;' # 紫色
    elif row['狀態'] == '鎖死':
        color = 'color: #8B4513; font-weight: bold;' # 咖啡色
    return [color] * len(row)

# ==========================================
# 3. 網頁畫面渲染與排版
# ==========================================
st.title("📊 漲停股隔日開高%數監控")
st.markdown("---")

# 建立四個直列欄位
col1, col2, col3, col4 = st.columns(4)
time_buckets = [
    ("09:00-09:15", col1),
    ("09:15-10:30", col2),
    ("10:30-12:30", col3),
    ("12:30-13:30", col4)
]

# 逐一將資料填入四個欄位
for bucket_name, col in time_buckets:
    with col:
        # 標題設計 (淺紅色背景，白色粗體字)
        st.markdown(
            f"<div style='text-align: center; color: white; background-color: #f08080; padding: 5px; border-radius: 5px; font-weight: bold;'>{bucket_name}</div>", 
            unsafe_allow_html=True
        )
        st.write("") # 增加一點留白
        
        # 篩選該區段的股票，並依照開高%由高到低排序
        filtered_df = df[df['時間區間'] == bucket_name].sort_values(by='開高(%)', ascending=False)
        
        if not filtered_df.empty:
            # 只顯示股票與開高欄位，並套用顏色樣式
            display_df = filtered_df[['股票名稱', '開高(%)', '狀態']]
            styled_df = display_df.style.apply(highlight_status, axis=1)
            
            # 在網頁上畫出表格
            st.dataframe(
                styled_df, 
                hide_index=True, 
                use_container_width=True,
                column_config={
                    "狀態": None # 將狀態欄位隱藏，只套用顏色，不顯示該欄位
                }
            )
        else:
            st.info("此區段無資料")

# ==========================================
# 4. 整體統計資訊 (網頁最下方)
# ==========================================
st.markdown("---")
st.subheader("📝 總結統計")

# 計算平均開高 %
avg_gap = df['開高(%)'].mean()

# 顯示漂亮的數據卡片
st.metric(
    label="今日所有漲停股票平均開高", 
    value=f"{avg_gap:.2f} %"
)