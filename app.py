import streamlit as st
import pandas as pd

st.set_page_config(layout="wide", page_title="強勢股跳空監控台")

SECRET_PASSWORD = "888" 
user_password = st.text_input("請輸入系統密碼以解鎖數據：", type="password")

if user_password != SECRET_PASSWORD:
    if user_password != "":
        st.error("密碼錯誤，請重新輸入。")
    st.stop()

# ==========================================
# 讀取真實的 XQ 匯出資料
# ==========================================
@st.cache_data 
def load_data():
    try:
        # 讀取名為 data.csv 的檔案 (支援中文編碼)
        df = pd.read_csv("data.csv", encoding='utf-8-sig')
        
        # 為了避免欄位名稱不同導致當機，做個簡單的名稱轉換防呆
        if '股票名稱' in df.columns:
            df = df.rename(columns={'股票名稱': '商品名稱'})
            
        # 確保有狀態與時間欄位
        if '狀態' not in df.columns:
            df['狀態'] = '一般'
        if '實際觸及時間' not in df.columns:
            df['實際觸及時間'] = 0
            
        # 條件4：開高%數取到小數點第二位
        df['今日開高(%)'] = df['今日開高(%)'].round(2)
        
        return df
        
    except FileNotFoundError:
        # 如果還沒上傳檔案，給予提示
        st.warning("⚠️ 尚未讀取到真實資料，請將 XQ 匯出的 data.csv 上傳至 GitHub")
        return pd.DataFrame(columns=['商品名稱', '昨漲停區間', '今日開高(%)', '狀態', '實際觸及時間'])

df = load_data()

def highlight_status(row):
    color = ''
    if row['狀態'] == '連漲停':
        color = 'color: #800080; font-weight: bold;'
    elif row['狀態'] == '鎖死':
        color = 'color: #8B4513; font-weight: bold;'
    return [color] * len(row)

# ==========================================
# 網頁畫面渲染與排版
# ==========================================
st.title("📊 漲停股隔日開高%數監控")
st.markdown("---")

col1, col2, col3, col4 = st.columns(4)
time_buckets = [
    ("09:00-09:15", col1),
    ("09:15-10:30", col2),
    ("10:30-12:30", col3),
    ("12:30-13:30", col4)
]

for bucket_name, col in time_buckets:
    with col:
        st.markdown(
            f"<div style='text-align: center; color: white; background-color: #f08080; padding: 5px; border-radius: 5px; font-weight: bold;'>{bucket_name}</div>", 
            unsafe_allow_html=True
        )
        st.write("") 
        
        # 條件2：篩選區段後，依照「實際觸及時間」進行排序 (確保先漲停的排在上面)
        filtered_df = df[df['昨漲停區間'] == bucket_name].sort_values(by='實際觸及時間', ascending=True)
        
        if not filtered_df.empty:
            display_df = filtered_df[['商品名稱', '今日開高(%)', '狀態']]
            
            # 套用顏色並強制顯示小數點第二位
            styled_df = display_df.style.apply(highlight_status, axis=1).format({'今日開高(%)': '{:.2f}'})
            
            st.dataframe(
                styled_df, 
                hide_index=True, 
                use_container_width=True,
                column_config={
                    "狀態": None # 隱藏用來判斷顏色的欄位
                }
            )
        else:
            st.info("此區段無資料")

st.markdown("---")
st.subheader("📝 總結統計")

if not df.empty:
    avg_gap = df['今日開高(%)'].mean()
    st.metric(label="今日所有漲停股票平均開高", value=f"{avg_gap:.2f} %")
else:
    st.metric(label="今日所有漲停股票平均開高", value="0.00 %")
