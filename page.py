from pathlib import Path
import streamlit as st
import pandas as pd
from common import parse_sales,summarize

st.set_page_config(page_title="재고·물품 대여 관리 페이지", layout="wide")
st.title("📦재고·물품 대여 관리")
st.caption("**대여 등록시 품절 상품 새로고침 주의**")

if "box_orders" not in st.session_state:
    st.session_state["box_orders"] = []

if "messages" not in st.session_state:
    st.session_state["messages"] = [{"role": "assistant", "content": "안녕하세요. 궁금한 내용을 물어보세요."}]

with st.sidebar:
    st.subheader("⚙️대여 관리 메뉴")
    uploaded = st.file_uploader("대여 관리 CSV 업로드", type=["csv"])
    if st.button ("대여/반납 내역 초기화"):
        st.session_state.box_orders = []
        st.warning("대여/반납 내역이 초기화되었습니다.")

    st.divider()

base_rows = []
if uploaded:
    try:
        base_rows = parse_sales(uploaded.getvalue())
        st.sidebar.success(f"CSV에서 {len(base_rows)}행을 불러왔습니다.")
    except ValueError as exc:
        st.sidebar.error(str(exc))
else:
    sample_path = Path(__file__).resolve().parent / "data" / "sales.csv"
    if sample_path.exists():
        base_rows = parse_sales(sample_path.read_bytes())

all_rows = base_rows + st.session_state["box_orders"]
total_sales = sum(int(row["quantity"]) * int(row["price"]) for row in all_rows)
with st.sidebar:
    st.metric("매출 현황", f"{total_sales:,}원")

# 1. 초기 재고 설정 (실제 보유 수량과 대여 단가)
if "inventory" not in st.session_state:
    st.session_state["inventory"] = [
        {"product": "자전거", "price": 11000, "total_stock": 10},
        {"product": "돗자리", "price": 5000, "total_stock": 17},
        {"product": "의자", "price": 7000, "total_stock": 18},
        {"product": "테이블", "price": 10000, "total_stock": 8},
        {"product": "텐트", "price": 45000, "total_stock": 7},
    ]

# 2. 현재 대여 중인 수량 집계 및 남은 재고 계산
rented_qty_map = {}
for row in all_rows:
    prod = row["product"]
    rented_qty_map[prod] = rented_qty_map.get(prod, 0) + int(row["quantity"])

stock_map = {}
available_products = []
for item in st.session_state["inventory"]:
    prod = item["product"]
    remain = max(0, int(item["total_stock"]) - rented_qty_map.get(prod, 0))
    stock_map[prod] = {
        "price": int(item["price"]),
        "remain": remain,
    }
    if remain > 0:
        available_products.append(prod)
        
tab1, tab2, tab3= st.tabs(["📥대여", "📦재고 조회", "💬도우미 챗봇"])

with tab1:


    st.subheader("📥대여")

    if not available_products:
        st.warning("현재 대여 가능한 남은 재고가 없습니다.")
    else:
        selected_product = st.selectbox("대여할 상품 선택", available_products)
        remain_qty = stock_map[selected_product]["remain"]
        unit_price = stock_map[selected_product]["price"]

        st.caption(f"남은 재고: {remain_qty}개 | 단가: {unit_price:,}원")

        with st.form("rental_create_form", clear_on_submit=True):
            col1, col2 = st.columns([2,1])
            with col1:
                renter_name = st.text_input("대여자 이름", placeholder="예: 홍길동")
            with col2:
                rental_qty = st.number_input("대여 수량", min_value=1,max_value=remain_qty, value=1, step=1,)

            submitted = st.form_submit_button("대여 등록")

            if submitted:
                cleaned_name = renter_name.strip()
                if not cleaned_name:
                    st.error("대여자 이름을 입력해 주세요.")
                else:
                    st.session_state["box_orders"].append({
                        "renter": cleaned_name,
                        "product": selected_product,
                        "quantity": int(rental_qty),
                        "price":unit_price,
                    })

                    st.session_state["rental_flash_msg"] = f"{cleaned_name} | '{selected_product}' | {int(rental_qty)}개 대여 등록 완료."
                    st.rerun()

        if "rental_flash_msg" in st.session_state and st.session_state["rental_flash_msg"]:
            st.success(st.session_state["rental_flash_msg"])
            st.session_state["rental_flash_msg"] = None
        st.subheader("현재 대여 내역")

        current_rows = base_rows + st.session_state["box_orders"]
        if current_rows:
            df_rentals = pd.DataFrame(current_rows)
            df_rentals["합계금액"] = df_rentals["quantity"] * df_rentals["price"]
            df_rentals = df_rentals.rename(columns={
                "renter": "대여자",
                "product": "대여 상품",
                "quantity": "수량",
                "price": "단가",
            })
            st.dataframe(df_rentals, use_container_width=True, hide_index=True)
        else:
            st.info("등록된 대여 내역이 없습니다.")

with tab2:
    st.subheader("📦재고 조회")
    stock_rows = [] # 재고 정보를 딕셔너리 형태로 쌓아둘 빈 리스트
    for item in st.session_state["inventory"]: #기존 코드에서 정의한 초기 재고 목록을 하나씩 꺼내 반복
        prod = item["product"] #상품명
        total_stock = int(item["total_stock"]) #총 보유 수량
        unit_price = int(item["price"]) #대여 단가
        rented_qty = rented_qty_map.get(prod, 0) #대여 중 수량
        remain_qty = stock_map[prod]["remain"] #남은 재고 수량

        #재고 상태 판별(status): 남은 재고(remain_qty)에 따라 상태 파악할 수 있도록 라벨 지정
        if remain_qty == 0:
            status = "🔴 품절" 
        elif remain_qty <= 2:
            status = "🟡 재고 부족"
        else:
            status = "🟢 대여 가능"

        #재고 정보를 딕셔너리 형태로 stock_rows 리스트에 추가
        stock_rows.append({ 
            "상품명": prod,
            "상태": status,
            "총 보유 수량": total_stock,
            "대여 중": rented_qty,
            "남은 재고": remain_qty,
            "대여 단가": unit_price,
        })
    # 리스트 안에 담긴 딕셔너리들을 pandas(DataFrame)(표 구조)로 변환 후 
    # 합계 계산, 필터링, 테이블 출력, 차트 그리기에 모두 df_stock을 활용
    df_stock = pd.DataFrame(stock_rows)

    # df_stock["컬럼명"].sum()을 활용하여 모든 품목을 합산한 전체 수치 계산
    rented_all = df_stock["대여 중"].sum() # 전체 대여 중 수량

    st.metric("현재 대여 중", f"{rented_all:,}개")


    st.divider() #요약 카드 영역과 아래 상세 표/차트 영역을 구분하는 구분선

    # 재고 상세 표
    only_available = st.checkbox("대여 가능 상품만 보기", value=False) # 체크박스 생성, 기본값 False
    # 조건부 필터링 체크하지 않으면 전체 df_stock, 체크하면 남은 재고 > 0인 것만 필터링
    display_df = df_stock[df_stock["남은 재고"] > 0] if only_available else df_stock 

    st.dataframe( #필터링된 dispaly_df를 화면에 표 형태로 출력
        display_df,
        use_container_width=True, #화면 가로폭에 맞춰 표 크기 자동 조정
        hide_index=True, #인덱스 번호 숨김
        column_config={ # 컬럼 형식 지정
            "대여 단가": st.column_config.NumberColumn(format="%d원"),
        },
    )

    # 재고 현황 차트
    st.caption("상품별 대여 중 vs 남은 재고 비교") # 차트 제목

    #set_index()로 상품명을 인덱스로 지정하고, 대여 중/남은 재고 컬럼만 추출
    chart_df = df_stock.set_index("상품명")[["대여 중", "남은 재고"]] 

    st.bar_chart(chart_df) #chart_df 막대그래프

with tab3:
    st.subheader("💬도우미 챗봇")

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])

    prompt = st.chat_input("예: 자전거 남은 재고 알려줘, 돗자리 단가 알려줘")
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.write(prompt)

        if "재고" in prompt or "남은" in prompt:
            if "자전거" in prompt:
                bike_remain = stock_map.get("자전거", {}).get("remain", 0)
                reply = f"현재 자전거 남은 재고는 **{bike_remain}개**입니다."
            elif "돗자리" in prompt:
                mat_remain = stock_map.get("돗자리", {}).get("remain", 0)
                reply = f"현재 돗자리 남은 재고는 **{mat_remain}개**입니다."
            elif "의자" in prompt:
                chair_remain = stock_map.get("의자", {}).get("remain", 0)
                reply = f"현재 의자 남은 재고는 **{chair_remain}개**입니다."
            elif "테이블" in prompt:
                table_remain = stock_map.get("테이블", {}).get("remain", 0)
                reply = f"현재 테이블 남은 재고는 **{table_remain}개**입니다."
            elif "텐트" in prompt:
                tent_remain = stock_map.get("텐트", {}).get("remain", 0)
                reply = f"현재 텐트 남은 재고는 **{tent_remain}개**입니다."
            else:
                reply = "죄송합니다. 해당 상품에 대한 재고 정보를 찾을 수 없습니다."
        else:
            reply = "죄송합니다. 상품명을 포함하여 '남은', '재고' 키워드를 포함해 질문해 주세요."

        if "단가" in prompt or "가격" in prompt:
            if "자전거" in prompt:
                bike_price = stock_map.get("자전거", {}).get("price", 0)
                reply += f" 현재 자전거 대여 단가는 **{bike_price:,}원**입니다."
            elif "돗자리" in prompt:
                mat_price = stock_map.get("돗자리", {}).get("price", 0)
                reply += f" 현재 돗자리 대여 단가는 **{mat_price:,}원**입니다."
            elif "의자" in prompt:
                chair_price = stock_map.get("의자", {}).get("price", 0)
                reply += f" 현재 의자 대여 단가는 **{chair_price:,}원**입니다."
            elif "테이블" in prompt:
                table_price = stock_map.get("테이블", {}).get("price", 0)
                reply += f" 현재 테이블 대여 단가는 **{table_price:,}원**입니다."
            elif "텐트" in prompt:
                tent_price = stock_map.get("텐트", {}).get("price", 0)
                reply += f" 현재 텐트 대여 단가는 **{tent_price:,}원**입니다."
            else:
                reply = "죄송합니다. 해당 상품에 대한 단가 정보를 찾을 수 없습니다."
        else:
            reply = "죄송합니다. 상품명을 포함하여 '단가', '가격' 키워드를 포함해 질문해 주세요."


        st.session_state.messages.append({"role": "assistant", "content": reply})
        with st.chat_message("assistant"):
            st.write(reply)
