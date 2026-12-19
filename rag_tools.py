"""9장 조항 분할과 LangChain 도구를 유지하고 외부 임베딩 대신 문자 TF-IDF를 사용한다."""
from collections import Counter
from functools import lru_cache
from math import log, sqrt
import re
from langchain_core.tools import tool
from config import DOC_FILE, TOP_K

def split_articles(text):
    matches = re.findall(r"^(\d+\.\d+)\s+([^|\n]+)\|\s*(.+)$", text, re.M)
    if not matches or len({a for a,_,_ in matches}) != len(matches):
        raise ValueError("조항 형식 또는 중복 번호 확인")
    return [{"article": a,"title": title.strip(),"body": body.strip(),"source": DOC_FILE.name}
            for a,title,body in matches]

def grams(text):
    text = re.sub(r"[^a-z가-힣0-9]", "", text.lower())
    return Counter(text[i:i+n] for n in (2,3) for i in range(len(text)-n+1))

def normalize(tf, idf):
    v = {w:(1+log(c))*idf[w] for w,c in tf.items() if w in idf}
    length = sqrt(sum(x*x for x in v.values())) or 1.
    return {w:x/length for w,x in v.items()}

@lru_cache(maxsize=1)
def build_store(text):
    docs = split_articles(text)
    terms = [grams(d["title"]+" "+d["title"]+" "+d["body"]) for d in docs]
    df = Counter(w for t in terms for w in t)
    idf = {w:log((1+len(docs))/(1+count))+1 for w,count in df.items()}
    return docs,idf,[normalize(t,idf) for t in terms]

@tool
def search_policy(query: str) -> list[dict]:
    """게임 매뉴얼에서 질의와 유사한 조항, 검색 점수, 파일명을 반환한다."""
    docs,idf,index = build_store(DOC_FILE.read_text(encoding="utf-8-sig"))
    q = normalize(grams(query),idf)
    hits = []
    for doc,v in zip(docs,index):
        score = sum(x*v.get(w,0) for w,x in q.items())
        if score >= 0.09:
            hits.append({**doc,"score":round(score,4)})
    return sorted(hits, key=lambda d:-d["score"])[:TOP_K]

