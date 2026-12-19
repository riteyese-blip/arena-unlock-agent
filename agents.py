"""감정 분석, 문서, 시스템, 답변 작성 워커. 도구와 응대 권한을 분리한다."""
import re
import config as C
from rag_tools import search_policy

LABELS = {"불안": r"불안|걱정|초조|두려|무서", "분노": r"화가 나|화나|짜증|열받|분통",
          "실망": r"실망|속상|슬프|아쉬|허탈", "기쁨": r"기쁘|기뻐|신나|행복|좋았"}
NEGATED = r"(?:불안|초조|속상|기쁘|슬프|화가 나|화나)(?:하)?지\s*않|걱정(?:이|은)?\s*없|안\s*(?:불안|화나|기뻐)"

def load_model(engine):
    if engine == "rules":
        return None
    if engine == "native":
        from native import Native
        return Native()
    from langchain_ollama import ChatOllama
    def chat(role,msg,limit):
        llm = ChatOllama(model=C.MODEL, temperature=0, num_predict=limit, num_ctx=2048,
                         base_url="http://127.0.0.1:11434", client_kwargs={"timeout":90})
        return llm.invoke([("system",role),("human",msg)]).text.strip()
    return chat

def analyze(message, model):
    """명시적 표현과 모델 추정을 대조한다. 부정·혼합 감정은 단정하지 않는다."""
    visible = re.sub(NEGATED,"",message)
    hits = {k:m.group() for k,pattern in LABELS.items() if (m:=re.search(pattern,visible))}
    raw = ""
    if model:
        raw = model("명시된 감정 어휘만 분류하세요. 감정을 추론하지 마세요. "
                    "걱정·초조·불안은 불안, 화·짜증은 분노, 아쉬움·속상함·슬픔은 실망, 즐거움·기쁨은 기쁨, "
                    "부정하거나 혼합된 감정은 불확실. 단어가 없으면 무조건 중립. "
                    "예시: 메뉴가 잠겼어요 → 중립. 왜 안 되죠 → 중립. 한 단어만 출력하세요.",
                    message,12).strip(" .\n'\"")
    # 모델이 범주 대신 가까운 명사형을 반환한 경우에도 원문 단서와 교차 확인한다.
    candidate = {"속상함":"실망","슬픔":"실망","아쉬움":"실망","걱정":"불안",
                 "화":"분노","짜증":"분노","즐거움":"기쁨"}.get(raw,raw)
    label = candidate if candidate in C.STYLE_RULES else "중립"
    if not hits:
        label = "중립"
    elif not model:
        label = next(iter(hits),"중립")
    uncertain = (len(hits)>1 or bool(re.search(NEGATED,message))
                 or bool(model and hits and (candidate not in C.STYLE_RULES or label not in hits)))
    if uncertain:
        label = "중립"
    return {"emotion":label, "uncertain":uncertain, "raw_label":raw,
            "evidence":list(hits.values()), "style":C.UNCERTAIN_STYLE if uncertain else C.STYLE_RULES[label][0]}

def supervise(message):
    ids = list(dict.fromkeys(re.findall(r"(?<![A-Z0-9])P[0-9]{4}(?![A-Z0-9])",message.upper())))
    mode = "익스트림" if re.search("익스트림|extreme",message,re.I) else (
        "하드" if re.search("하드|hard",message,re.I) else "")
    routing = "research"
    if re.search(r"결제|환불|도용|해킹|계정\s*복구|(?:운영자|상담사|상담원|사람|담당자).{0,10}(?:연결|이관|대화|직접)",message):
        routing = "direct"
    elif len(ids)>1 or re.search(r"하드\s*(와|랑|및|하고|,|/)\s*익스트림",message):
        routing = "clarify"
    elif not mode or re.search(r"골드|드롭|확률|보상|스킨|비용|가격",message):
        routing = "unknown"
    elif not ids and re.search(r"(?<![A-Z0-9])P\d",message,re.I):
        routing = "clarify"
    return {"route":routing,"mode":mode,"slot":ids[0] if len(ids)==1 else ""}

def document_worker(state, model=None):
    if state["route"] != "research":
        return {"docs":[]}
    query = state["mode"]+" 모드 해금 조건"
    hits = search_policy.invoke({"query":query})
    selected = hits[0]["article"] if hits else ""
    if model and hits:
        evidence = "\n".join(d["article"]+" "+d["body"] for d in hits)
        output = model("문서 담당입니다. 질문에 대한 선행 조건을 직접 규정한 조항 번호 하나만 반환하세요. 예시 형식 9.9",
                       query+"\n"+evidence,8)
        found = re.search(r"\d+\.\d+", output)
        selected = found.group() if found else ""
    return {"docs":hits,"query":query,"selected":selected}

def system_worker(state, session):
    if state["route"] != "research" or not state["slot"]:
        return {"record":{}}
    try:
        return {"record":session.progress(state["slot"],state["mode"])}
    except (ValueError,OSError,KeyError,IndexError):
        return {"record":{"error":"transport"}}

def combine(s):
    mode, record = s["mode"], s["record"]
    if s["route"]=="unknown":
        return {"result":"unsupported","facts":"이 상담에서는 하드와 익스트림 모드의 해금 조건 및 기록만 확인할 수 있습니다.","sources":[]}
    if s["route"]=="clarify":
        return {"result":"clarify","facts":"조회할 슬롯 한 개(P와 숫자 네 자리)와 목표 난이도 한 가지를 알려 주세요.","sources":[]}
    prior,key,article = C.MODES[mode]
    rule = next((d for d in s["docs"] if d["article"]==article),None)
    if (not rule or s["selected"]!=article or prior not in rule["body"] or mode not in rule["body"] or "CLEAR" not in rule["body"]):
        return {"result":"review","facts":"해금 기준을 문서에서 확인할 수 없습니다.","sources":[]}
    sources = [rule]
    facts = rule["body"]
    result = "policy"
    query = None
    if not s["slot"]:
        facts += " 개인 기록은 본인의 가상 저장 슬롯 번호(P와 숫자 네 자리)로 확인할 수 있습니다."
    elif record.get("error")=="unavailable":
        result = "unavailable"
        facts += " 이 슬롯의 기록을 조회할 수 없습니다."
        query = ("3.2","저장 슬롯 확인")
    elif record.get("error")=="inconsistent":
        result = "review"
        facts = "저장된 난이도 기록이 서로 맞지 않아 해금 여부를 판단할 수 없습니다."
        query = ("3.1","기록 모순 이관")
    elif (record.get("error") or record.get("slot")!=s["slot"] or record.get("field")!=key
          or record.get("prior")!=prior or record.get("mode")!=mode or type(record.get("eligible")) is not bool):
        return {"result":"review","facts":"기록을 검증할 수 없어 자동 안내를 보류합니다.","sources":sources}
    elif record["eligible"]:
        result = "eligible"
        facts += f" {s['slot']}에 {prior} CLEAR 기록이 있어 {mode} 해금 조건을 충족합니다."
        query = ("2.2","기록 반영 후 메뉴 잠김")
    else:
        result = "pending"
        facts += f" {s['slot']}에는 {prior} CLEAR 기록이 아직 확인되지 않습니다."
        query = ("2.1","처치 후 기록 미반영")
    queries = [query] if query else []
    if result in ("eligible","pending"):
        queries.append(("2.3","재실행 후 증빙"))
    for number,term in queries:
        extra = search_policy.invoke({"query":term})
        d = next((d for d in extra if d["article"]==number),None)
        if not d:
            return {"result":"review","facts":"절차의 근거가 부족해 자동 안내를 보류합니다.","sources":sources}
        sources.append(d)
        facts += " "+d["body"]
    return {"result":result,"facts":facts,"sources":sources}

def write(s,model):
    """검색 근거와 지침으로 첫 문장을 생성하고 허용된 문구와 대조한다. 사실 본문은 유지한다."""
    options = C.STYLE_RULES[s["emotion"]][1]
    choice = options[0]
    if model:
        prompt = (f"문의={s['message']}\n검증된 정보={s['facts']}\n응대 지침={s['style']}\n"
                  f"A={options[0] or '바로 사실 안내'}\nB={options[-1] or '바로 사실 안내'}")
        choice = model("게임 안내문 작성자입니다. 근거와 지침에 더 잘 맞는 A 또는 B의 문장을 그대로 출력하세요. "
                       "기호는 생략하세요. '바로 사실 안내'인 경우 검증된 정보의 첫 문장을 복사하세요.",prompt,70)
    normalized = re.sub(r"^[AB]\s*[=:：.]\s*", "", choice.strip()).strip(' "')
    opener = normalized if normalized in options else options[int(choice.strip()=="B" and len(options)>1)]
    body = s["facts"]
    # 생성된 첫 문장이 검증된 첫 문장과 완전히 같을 때만 사용한다.
    first,sep,rest = body.partition(". ")
    generated = normalized.split(". ")[0].rstrip(".")
    matched = not opener and generated == first.rstrip(".")
    if matched and sep:
        body = generated+sep+rest
    # 불안한 경우 확인 절차를 두 번째 단락으로 구분한다.
    if s["emotion"]=="불안" and s["result"] in {"pending","eligible"}:
        body = body.replace(" "+s["sources"][1]["body"],"\n"+s["sources"][1]["body"],1)
    reply = (opener+"\n"+body).strip()
    if s["sources"]:
        reply += "\n[근거] "+s["sources"][0]["source"]+" §"+", ".join(d["article"] for d in s["sources"])
    if " ".join(s["facts"].split()) not in " ".join(reply.split()):
        raise ValueError("안내문 검수 실패")
    return {"reply":reply,"opener":opener,"choice":choice,"generation_checked":matched or bool(opener and normalized==opener)}

