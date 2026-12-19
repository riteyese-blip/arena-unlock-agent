"""9장 StateGraph, InMemorySaver, interrupt/Command를 이용한 게임 상담."""
import argparse
import json
import sys
from contextlib import contextmanager
from time import perf_counter
from typing import TypedDict
from uuid import uuid4
from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command, interrupt
import config as C
import agents
from mcp_client import Session

class State(TypedDict, total=False):
    message: str
    emotion: str
    raw_label: str
    uncertain: bool
    evidence: list
    style: str
    route: str
    slot: str
    mode: str
    docs: list
    query: str
    selected: str
    record: dict
    sources: list
    facts: str
    result: str
    reply: str
    opener: str
    choice: str
    generation_checked: bool
    status: str

def build_graph(model,session):
    def analyze(s):
        return agents.analyze(s["message"],model)
    def supervise(s):
        return agents.supervise(s["message"])
    def policy(s):
        return agents.document_worker(s,model)
    def system(s):
        return agents.system_worker(s,session)
    def write(s):
        return agents.write(s,model)
    def handoff(s):
        reason = s.get("facts","운영자 연결 요청이나 계정·결제 관련 문의입니다.")
        notice = "" if "운영팀 확인 대상" in reason else " 운영팀 확인 대상으로 분류했습니다."
        return {"result":"review","status":"handoff_mock","facts":reason,
                "reply":reason+notice+" 실제 전달은 하지 않았습니다."}
    def approve(s):
        value = interrupt({"draft":s["reply"],"target":"안내문 검토만 수행. 발송·해금 없음"})
        if value not in ("approve","reject"):
            raise ValueError("승인 또는 반려를 선택하세요.")
        return {"status":"approved_mock" if value=="approve" else "rejected_mock"}
    b = StateGraph(State)
    for name,fn in [("analyze",analyze),("supervise",supervise),("policy",policy),("system",system),
                    ("combine",agents.combine),("write",write),("approve",approve),("handoff",handoff)]:
        b.add_node(name,fn)
    b.add_edge(START,"analyze")
    b.add_edge("analyze","supervise")
    b.add_conditional_edges("supervise",lambda s: "handoff" if s["route"]=="direct" else ["policy","system"],
                            ["handoff","policy","system"])
    b.add_edge(["policy","system"],"combine")
    b.add_conditional_edges("combine",lambda s: "handoff" if s["result"]=="review" else "write",["handoff","write"])
    b.add_edge("write","approve")
    b.add_edge("approve",END)
    b.add_edge("handoff",END)
    return b.compile(checkpointer=InMemorySaver())

@contextmanager
def create_runtime(engine="ollama",path=C.SAVE_FILE):
    model = agents.load_model(engine)
    try:
        with Session(path) as mcp:
            yield build_graph(model,mcp)
    finally:
        if hasattr(model,"close"):
            model.close()

def run_case(graph,message,decision="ask",echo=True):
    if not message.strip() or len(message)>400:
        raise ValueError("가상 문의를 1~400자로 작성하세요.")
    cfg = {"configurable":{"thread_id":uuid4().hex},"recursion_limit":C.GRAPH_LIMIT}
    start = perf_counter()
    events = []
    state = {"message":message}
    def show(text):
        if echo:
            print(text,flush=True)
    def step(arg):
        for packet in graph.stream(arg,cfg,stream_mode="updates"):
            for name,delta in packet.items():
                if name=="__interrupt__":
                    events.append({"node":"interrupt","ms":round((perf_counter()-start)*1000),"target":delta[0].value["target"]})
                    show("[승인 대기] "+delta[0].value["target"])
                    continue
                values = delta or {}
                events.append({"node":name,"ms":round((perf_counter()-start)*1000),"data":values})
                state.update(values)
                if name=="analyze":
                    label = "불확실" if state["uncertain"] else state["emotion"]
                    show(f"[감정] {label} / {state['style']}")
                if name=="policy" and state.get("docs"):
                    show("[RAG] "+" · ".join(f"§{d['article']} {d['title']} ({d['score']})" for d in state["docs"]))
                    show("[문서 담당] 선택 §"+state["selected"])
                if name=="system" and state["record"]:
                    show("[MCP] get_progress → "+json.dumps(state["record"],ensure_ascii=False))
                if name=="combine":
                    show("[판정] "+state["result"])
                if name=="write":
                    show("[검토용 초안]\n"+state["reply"])
                if name=="handoff":
                    show("[이관 모사] "+state["reply"])
    show("\n[사용자] "+message)
    step({"message":message})
    if "status" not in state:
        if not events or events[-1]["node"]!="interrupt":
            raise RuntimeError("예기치 않은 그래프 종료")
        if decision=="ask":
            decision = input("안내문 검토 (approve / reject / pause) > ").lower().strip()
        if decision=="pause":
            state["status"]="paused_memory_only"
        elif decision in {"approve","reject"}:
            step(Command(resume=decision))
        else:
            raise ValueError("잘못된 선택입니다. 승인하지 않고 종료합니다.")
    show("[종료] "+state["status"]+" / 외부 발송 없음")
    return {"state":state,"events":events,"seconds":round(perf_counter()-start,3)}

def main():
    parser = argparse.ArgumentParser(description=C.SERVICE+" 난이도 상담 · 가상 데이터 전용")
    g = parser.add_mutually_exclusive_group()
    g.add_argument("--case",choices=C.CASES,default="neutral")
    g.add_argument("--message")
    parser.add_argument("--engine",choices=("ollama","rules","native"),default="ollama")
    parser.add_argument("--decision",choices=("ask","approve","reject","pause"),default="ask")
    parser.add_argument("--log",action="store_true",help="내장 가상 사례만 로그로 저장")
    args=parser.parse_args()
    print("[실행]", args.engine, C.MODEL if args.engine!="rules" else "규칙 시험 · LLM 미사용")
    with create_runtime(args.engine) as graph:
        message = args.message if args.message is not None else C.CASES[args.case]
        row = run_case(graph,message,args.decision)
    if args.log and args.message is None:
        folder=C.ROOT/"results"
        folder.mkdir(exist_ok=True)
        (folder/(uuid4().hex+".json")).write_text(json.dumps({"engine":args.engine,**row},ensure_ascii=False,indent=2),encoding="utf-8")

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("실행 중단",type(exc).__name__,"· Ollama 모델과 설치 환경을 확인하세요. 키 없는 경로 시험은 --engine rules",file=sys.stderr)
        raise SystemExit(1)

