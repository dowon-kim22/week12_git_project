import streamlit as st
import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from urllib.parse import urljoin
import pandas as pd


# 공통 컬럼 설정
COLUMNS = ["company", "title", "link", "source"]
COMPANY_COL = "company"
TITLE_COL = "title"
SOURCE_COL = "source"


# 1. 사람인 크롤링 함수
def crawl_saramin():

    url = "https://www.saramin.co.kr/zf_user/search/recruit"

    params = {
        "searchword": "데이터분석",
        "recruitPage": 1
    }

    headers = {
        "User-Agent": "Mozilla/5.0"
    }

    response = requests.get(
        url,
        params=params,
        headers=headers,
        timeout=15
    )

    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    items = soup.select(".item_recruit")

    data = []

    for item in items:
        company = item.select_one(".corp_name a")
        title = item.select_one(".job_tit a")

        if company is None or title is None:
            continue

        data.append({
            "company": company.get_text(strip=True),
            "title": title.get_text(strip=True),
            "link": urljoin(url, title.get("href", "")),
            "source": "사람인"
        })

    return pd.DataFrame(data, columns=COLUMNS)


# 2. 잡코리아 크롤링 함수
def crawl_jobkorea():

    url = "https://www.jobkorea.co.kr/Search/?stext=데이터분석&Page_No=1&tabType=recruit"

    driver = webdriver.Chrome()

    try:
        driver.get(url)

        WebDriverWait(driver, 20).until(
            lambda d: d.find_elements(
                "css selector",
                'a[href*="/Recruit/GI_Read/"]'
            )
        )

        soup = BeautifulSoup(
            driver.page_source,
            "html.parser"
        )

    finally:
        driver.quit()

    items = soup.select('a[href*="/Recruit/GI_Read/"]')

    jobs = {}

    for item in items:
        link = urljoin(url, item.get("href", ""))
        text = item.get_text(strip=True)

        if not text:
            continue

        if link not in jobs:
            jobs[link] = []

        if text not in jobs[link]:
            jobs[link].append(text)

    data = []

    for link, texts in jobs.items():

        if len(texts) < 2:
            continue

        data.append({
            "company": texts[1],
            "title": texts[0],
            "link": link,
            "source": "잡코리아"
        })

    return pd.DataFrame(data, columns=COLUMNS)


# 3. Streamlit 화면 설정
st.set_page_config(
    page_title="채용공고 대시보드",
    layout="wide"
)

st.title("데이터분석 채용공고 통합 대시보드")

st.write("사람인과 잡코리아의 채용공고를 수집합니다.")


# 4. 데이터 상태 유지
if "df" not in st.session_state:
    st.session_state.df = None


# 5. 버튼 클릭 시 채용공고 수집
if st.button("채용공고 수집하기"):

    results = []

    with st.spinner("채용공고 수집 중입니다..."):

        for name, crawler in [
            ("사람인", crawl_saramin),
            ("잡코리아", crawl_jobkorea)
        ]:

            try:
                result = crawler()

                if result.empty:
                    st.warning(f"{name}: 수집된 공고가 없습니다.")

                else:
                    results.append(result)
                    st.success(f"{name}: {len(result)}건 수집 완료")

            except Exception as e:
                st.error(f"{name} 수집 실패: {e}")

    if results:
        st.session_state.df = pd.concat(
            results,
            ignore_index=True
        )

    else:
        st.session_state.df = pd.DataFrame(
            columns=COLUMNS
        )


# 6. 수집 결과 표시
if st.session_state.df is not None:

    df = st.session_state.df.copy()

    # 사이트별 공고 수 집계
    counts = (
        df[SOURCE_COL]
        .value_counts()
        .reindex(["사람인", "잡코리아"], fill_value=0)
    )

    # 주요 수치 표시
    col1, col2, col3 = st.columns(3)

    col1.metric("전체 공고 수", len(df))
    col2.metric("사람인", int(counts["사람인"]))
    col3.metric("잡코리아", int(counts["잡코리아"]))

    # 키워드 입력 및 정렬 옵션
    keyword = st.text_input("공고 제목 키워드 입력")

    sort_option = st.checkbox("회사명 오름차순 정렬")

    filtered_df = df.copy()

    # 7. 키워드 필터
    if keyword:

        filtered_df = filtered_df[
            filtered_df[TITLE_COL].str.contains(
                keyword,
                case=False,
                na=False,
                regex=False
            )
        ]

    # 8. 회사명 정렬
    if sort_option:

        filtered_df = filtered_df.sort_values(
            by=COMPANY_COL,
            ascending=True
        )

    # 9. 데이터프레임 및 시각화
    left, right = st.columns([2, 1])

    with left:

        st.subheader("채용공고 목록")

        st.write(f"검색 결과: {len(filtered_df)}건")

        if filtered_df.empty:

            st.info("해당 조건에 맞는 채용공고가 없습니다.")

        else:

            st.dataframe(
                filtered_df,
                hide_index=True,
                use_container_width=True
            )

    with right:

        st.subheader("사이트별 전체 공고 수")

        st.bar_chart(counts)