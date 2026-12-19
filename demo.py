"""임시 저장 파일의 실제 값을 바꿔 동일 문장을 재실행한다. 운영 데이터와 원본은 건드리지 않는다."""
import argparse,json,tempfile
from pathlib import Path
from datetime import datetime
from project import create_runtime,run_case
import config as C

PLAN = [
    ("neutral",False,"approve"), ("anxious",False,"approve"), ("angry",False,"approve"),
    ("neutral",True,"approve"), ("neutral",True,"reject"), ("conflict",True,"approve"),
    ("handoff",True,"approve"), ("policy",True,"approve"), ("missing",True,"approve"),
    ("private",True,"approve"), ("unknown",True,"approve"), ("extreme",True,"approve"),
    ("mixed",False,"approve"), ("negative",False,"approve"), ("sad",False,"approve"),
    ("happy",True,"approve")
]

def demo(engine,full=True,echo=True):
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"saves.json"
        db=json.loads(C.SAVE_FILE.read_text(encoding="utf-8-sig"))
        with create_runtime(engine,path) as graph:
            for i,(case,flag,decision) in enumerate(PLAN if full else PLAN[:6],1):
                db["P1001"]["normal_clear"]=flag
                path.write_text(json.dumps(db,indent=2),encoding="utf-8")
                if echo:
                    print(f"\n===== {i:02} · {case} · P1001.normal_clear = {flag} · {decision} =====",flush=True)
                row=run_case(graph,C.CASES[case],decision,echo)
                rows.append({"case":case,"normal_clear":flag,"decision":decision,**row})
    return rows

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--engine",choices=["ollama","native","rules"],default="ollama")
    p.add_argument("--full",action="store_true")
    args=p.parse_args()
    print("모델",C.MODEL if args.engine!="rules" else "없음", "실행 방식",args.engine,flush=True)
    rows=demo(args.engine,args.full)
    out=C.ROOT/"results"
    out.mkdir(exist_ok=True)
    target=out/f"{args.engine}_{datetime.now():%Y%m%d_%H%M%S}.json"
    target.write_text(json.dumps({"engine":args.engine,"model":C.MODEL if args.engine!="rules" else None,
                                  "runs":rows},ensure_ascii=False,indent=2),encoding="utf-8")
    print("기록",target.name)

