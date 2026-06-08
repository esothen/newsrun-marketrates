from pathlib import Path

import requests


KOFIA_FINAL_QUOTE_PAGE_URL = (
    "https://kofiabond.or.kr/websquare/websquare.html"
    "?w2xPath=/xml/bondint/lastrop/BISLastAskPrcDay.xml"
    "&divisionId=MBIS01010000000000"
    "&divisionNm=%25EC%25B5%259C%25EC%25A2%2585%25ED%2598%25B8%25EA%25B0%2580%25EC%2588%2598%25EC%259D%25B5%25EB%25A5%25A0"
    "&tabIdx=1"
    "&w2xHome=/xml/"
)

KOFIA_XMLSERVICES_URL = "https://kofiabond.or.kr/proframeWeb/XMLSERVICES/"


def build_payload(yyyymmdd: str) -> str:
    return f'''<?xml version="1.0" encoding="utf-8"?>
<message>
  <proframeHeader>
    <pfmAppName>BIS-KOFIABOND</pfmAppName>
    <pfmSvcName>BISLastAskPrcROPSrchSO</pfmSvcName>
    <pfmFnName>listDay</pfmFnName>
  </proframeHeader>
  <systemHeader></systemHeader>
  <BISComDspDatDTO>
    <val1>{yyyymmdd}</val1>
  </BISComDspDatDTO>
</message>
'''


def main():
    yyyymmdd = "20260602"

    session = requests.Session()

    # Establish fresh KOFIA cookies. Do not use copied browser cookies.
    page_response = session.get(
        KOFIA_FINAL_QUOTE_PAGE_URL,
        timeout=20,
        headers={"User-Agent": "Mozilla/5.0"},
    )
    page_response.raise_for_status()

    payload = build_payload(yyyymmdd)

    response = session.post(
        KOFIA_XMLSERVICES_URL,
        data=payload.encode("utf-8"),
        timeout=20,
        headers={
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "User-Agent": "Mozilla/5.0",
            "Referer": KOFIA_FINAL_QUOTE_PAGE_URL,
            "Origin": "https://kofiabond.or.kr",
        },
    )
    response.raise_for_status()

    out = Path(f"tests/fixtures/kofia_final_quote_listDay_{yyyymmdd}.xml")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(response.text, encoding="utf-8")

    print(f"Saved {out}")
    print(f"Status: {response.status_code}")
    print(f"Length: {len(response.text):,}")
    print("3000 count:", response.text.count("3000"))
    print("3007 count:", response.text.count("3007"))
    print("3013 count:", response.text.count("3013"))
    print("3009 count:", response.text.count("3009"))
    print()
    print(response.text[:1000])


if __name__ == "__main__":
    main()