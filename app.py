import streamlit as st
import pandas as pd
import time
import numpy as np
from streamlit_gsheets import GSheetsConnection

def safe_update_sheet(conn, spreadsheet_url, worksheet, data, max_retries=5):
    """
    安全寫入 Google Sheets 的函數。如果遇到 429 塞車錯誤，會自動等待並重試。
    """
    for attempt in range(max_retries):
        try:
            conn.update(spreadsheet=spreadsheet_url, worksheet=worksheet, data=data)
            return True
        except Exception as e:
            if '429' in str(e) or 'RATE_LIMIT_EXCEEDED' in str(e) or 'Quota exceeded' in str(e):
                # 如果被 Google 擋下，就等 (2 的 attempt 次方) 秒後再試
                wait_time = 2 ** attempt
                time.sleep(wait_time)
            else:
                # 如果是其他嚴重錯誤，就直接報錯
                raise e
    return False # 重試 5 次都失敗

st.set_page_config(
    page_title="Decision Games Activity",
    page_icon="🎯",
    layout="centered" # 或者用 "wide" 讓表格更寬
)

# 使用 T1~T12
questions = [f'T{i}' for i in range(1, 13)]

def get_initial_results_df():
    data = [
        {"題號": "T1", "A": "(0.8, 40)+(0.2, -20)", "B": "(1,10)", "Score_B": 10, "Score_A_Win": 40, "Score_A_Lose": -20},
        {"題號": "T2", "A": "(0.5, 60)+(0.5, -40)", "B": "(1,10)", "Score_B": 10, "Score_A_Win": 60, "Score_A_Lose": -40},
        {"題號": "T3", "A": "(0.2, 200)+(0.8, -10)", "B": "(1,10)", "Score_B": 10, "Score_A_Win": 200, "Score_A_Lose": -10},
        {"題號": "T4", "A": "(0.9, 20)+(0.1, -80)", "B": "(1,10)", "Score_B": 10, "Score_A_Win": 20, "Score_A_Lose": -80},
        {"題號": "T5", "A": "(0.8, 50)+(0.2, -50)", "B": "(1,20)", "Score_B": 20, "Score_A_Win": 50, "Score_A_Lose": -50},
        {"題號": "T6", "A": "(0.25, 120)+(0.75, 0)", "B": "(1,20)", "Score_B": 20, "Score_A_Win": 120, "Score_A_Lose": 0},
        {"題號": "T7", "A": "(0.1, 400)+(0.9, -40)", "B": "(1,10)", "Score_B": 10, "Score_A_Win": 400, "Score_A_Lose": -40},
        {"題號": "T8", "A": "(0.5, 100)+(0.5, -80)", "B": "(1,0)", "Score_B": 0, "Score_A_Win": 100, "Score_A_Lose": -80},
        {"題號": "T9", "A": "(0.95, 20)+(0.05, -100)", "B": "(1,10)", "Score_B": 10, "Score_A_Win": 20, "Score_A_Lose": -100},
        {"題號": "T10", "A": "(0.8, -10)+(0.2, -60)", "B": "(1,-20)", "Score_B": -20, "Score_A_Win": -10, "Score_A_Lose": -60},
        {"題號": "T11", "A": "(0.5, 150)+(0.5, -120)", "B": "(1,15)", "Score_B": 15, "Score_A_Win": 150, "Score_A_Lose": -120},
        {"題號": "T12", "A": "(0.5, 250)+(0.5, -250)", "B": "(1,0)", "Score_B": 0, "Score_A_Win": 250, "Score_A_Lose": -250},
    ]
    df = pd.DataFrame(data)
    df["Score_A_Result"] = np.nan
    return df

def calculate_scores(df_students, df_results):
    df_scores = df_students[['學號']].copy()
    for q in questions:
        # 若該題尚未開獎 (Score_A_Result 為 NaN)
        if pd.isna(df_results.loc[q, 'Score_A_Result']):
            df_scores[q] = 0   
        # 該題已經開獎
        else:
            score_a = df_results.loc[q, 'Score_A_Result']
            score_b = df_results.loc[q, 'Score_B']
            conditions = [df_students[q] == 'A', df_students[q] == 'B']
            choices = [score_a, score_b]
            df_scores[q] = np.select(conditions, choices, default=0)

    df_scores['當前總分'] = df_scores[questions].sum(axis=1)
    return df_scores

# ================= 網頁介面 =================

st.title("Certainty Effect")

conn = st.connection("gsheets", type=GSheetsConnection)
spreadsheet_url = "https://docs.google.com/spreadsheets/d/1obDpN_1etpPWK-CBhMCX8hFBjbntCydNGjdpjc1M_gM/edit"

# 1. 讀取資料
try:
    df_students = conn.read(spreadsheet=spreadsheet_url, worksheet="Student_Answers", ttl=10)

    if df_students.empty or '學號' not in df_students.columns:
        df_students = pd.DataFrame(columns=['學號'] + questions)
        conn.update(spreadsheet=spreadsheet_url, worksheet="Student_Answers", data=df_students)
    
    raw_df_results = conn.read(spreadsheet=spreadsheet_url, worksheet="TA_Draw_Results", ttl=10)
    
    if raw_df_results.empty or 'Score_A_Result' not in raw_df_results.columns:
        df_results = get_initial_results_df().set_index("題號")
        conn.update(spreadsheet=spreadsheet_url, worksheet="TA_Draw_Results", data=df_results.reset_index())
    else:
        df_results = raw_df_results.set_index("題號")

except Exception as e:
    st.error(f"讀取失敗，請檢查 Google Sheets 權限或網址：{e}")
    st.stop()

st.write("---")

# 1. 學生登入區
user_id = st.text_input("請輸入您的學號登入：").strip()

if user_id:
    if not df_students.empty and '學號' in df_students.columns:
        df_students['學號'] = df_students['學號'].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()

    # --- A. 顯示當前總分與明細 ---
    df_all_scores = calculate_scores(df_students, df_results)
    student_score_data = df_all_scores[df_all_scores['學號'] == user_id]

    st.subheader("📊 您的當前成績")
    if not student_score_data.empty:
        total_score = student_score_data.iloc[0]['當前總分']
        st.metric(label=f"學號 {user_id} 總得分", value=f"{total_score} 分")
        
        # 建立一個折疊區塊放明細，避免畫面太雜亂
        with st.expander("點擊查看各題得分明細"):
            details_df = student_score_data[questions].T
            details_df.columns = ['得分']
            st.dataframe(details_df.style.highlight_max(axis=0, color='#e6f3ff'))
    else:
        st.info("目前尚無計分紀錄，請開始作答！")

    st.write("---")
    
    # --- B. 判斷並顯示當前關卡 (一題一題來) ---
    st.subheader("📝 遊戲作答區")
    
    df_students['學號'] = df_students['學號'].astype(str).str.replace(r'\.0$', '', regex=True).str.strip()

    # 取得該名學生的作答紀錄，若無則建立空字典
    student_record = df_students[df_students['學號'] == user_id]
    if student_record.empty:
        student_data = {q: None for q in questions}
    else:
        student_data = student_record.iloc[0].to_dict()

    # 依序檢查 T1 到 T12
    for q_id in questions:
        # 1. 檢查學生是否已經作答這題
        ans = student_data.get(q_id)

        # 判斷是否作答：確保不是 NaN, 不是 None, 不是空字串
        has_answered = pd.notna(ans) and str(ans).strip() not in ["", "nan", "None", "NaN", "<NA>"]

        if not has_answered:
            # 狀態一：還沒作答 -> 顯示這題的表單
            st.markdown(f"### 📍 目前題目：{q_id}")
            desc_a = df_results.loc[q_id, "A"]
            desc_b = df_results.loc[q_id, "B"]
            
            with st.form(f"form_{q_id}"):
                choice = st.radio(
                    "請選擇您的策略：", 
                    ["A", "B"], 
                    help=f"選項 A: {desc_a} | 選項 B: {desc_b}", 
                    horizontal=True
                )
                submitted = st.form_submit_button(f"確認送出 {q_id} 答案")

                if submitted:
                    # 直接修改最上面已經讀取好的 df_students
                    if user_id in df_students['學號'].values:
                        idx = df_students[df_students['學號'] == user_id].index[0]
                        df_students.at[idx, q_id] = choice
                    else:
                        new_row = {"學號": user_id, q_id: choice}
                        df_students = pd.concat([df_students, pd.DataFrame([new_row])], ignore_index=True)

                    # --- 使用安全寫入函數，並給予使用者提示 ---
                    with st.spinner("🚀 伺服器排隊寫入中，請勿關閉網頁..."):
                        success = safe_update_sheet(
                            conn, 
                            spreadsheet_url=spreadsheet_url, 
                            worksheet="Student_Answers", 
                            data=df_students
                        )
                    
                    if success:
                        st.success("✅ 答案已成功送出！")
                        time.sleep(1) 
                        st.rerun()
                    else:
                        st.error("⚠️ 伺服器目前太擁擠，寫入失敗，請再按一次送出！")
            
            # 找到當前需要作答的題目後，就中斷迴圈，不顯示後面的題目
            break 
            
        else:
            # 狀態二：已經作答了，檢查助教開獎沒
            ta_score = df_results.loc[q_id, 'Score_A_Result']
            is_drawn = pd.notna(ta_score) and str(ta_score).strip() not in ["", "nan", "None", "NaN", "<NA>"]
            
            if not is_drawn:
                # 學生作答了，但還沒更新抽球結果 -> 顯示等待畫面
                st.info(f"⏳ 您已送出 **{q_id}** 的答案（選擇了 **{ans}**）。\n\n請等待抽球開獎...")
                
                # 讓學生可以手動刷新畫面抓取最新分數
                if st.button("已開獎？點我更新分數與下一題"):
                    st.cache_data.clear()
                    st.rerun()
                    
                # 卡在這題等開獎，不顯示下一題
                break 
            else:
                # 狀態三：已經作答且已經開獎 -> 迴圈繼續檢查下一題
                continue
    else:
        # 當 for 迴圈平安跑完 (沒有被 break)，代表 12 題全部作答且開獎完畢
        st.success("🎉 恭喜！12 道題目皆已完成，感謝您的參與。")