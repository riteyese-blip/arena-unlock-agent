"""저장된 가상 시연의 사실·상태·호출 경로 검증. 새 LLM 호출은 발생하지 않는다."""
import json, sys, statistics
from pathlib import Path
from collections import Counter
path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).with_name("runs.json")
log = json.loads(path.read_text(encoding="utf8"))
rows=log["runs"]
assert len(rows)==16
states=[r["state"] for r in rows]
results="pending pending pending eligible eligible review review policy unavailable unavailable unsupported eligible pending pending pending eligible".split()
status=["approved_mock"]*16
status[4:7]=["rejected_mock","handoff_mock","handoff_mock"]
def label(s):
    return "불확실" if s["uncertain"] else s["emotion"]
expected="중립 불안 분노 중립 중립 중립 중립 중립 중립 중립 중립 중립 불확실 불확실 실망 기쁨".split()
for i,(s,r) in enumerate(zip(states,rows)):
    nodes=[e["node"] for e in r["events"]]
    assert s["result"]==results[i] and s["status"]==status[i],i
    if s["status"]!="handoff_mock":
        assert nodes[-2:]==["interrupt","approve"]
        assert " ".join(s["facts"].split()) in " ".join(s["reply"].split())
    else:
        assert "approve" not in nodes and "write" not in nodes
    if s.get("record"):
        assert "system" in nodes
    if s.get("docs"):
        assert s["selected"]==s["docs"][0]["article"]
    print(f"{i+1:02d} {r['case']:<10} {r['seconds']:>5.2f}s  {label(s)}  {s['result']}  {s['status']}")
assert len({s["facts"] for s in states[:3]})==1
assert len({s["reply"] for s in states[:3]})==3
assert states[0]["message"]==states[3]["message"]
assert [states[i]["record"]["eligible"] for i in (0,3)]==[False,True]
assert states[8]["record"]==states[9]["record"]=={"error":"unavailable"}
print("종료 상태",Counter(s["status"] for s in states))
print("조항 조회 사례",sum(bool(s.get("docs")) for s in states))
print("시스템 조회 사례",sum(bool(s.get("record")) for s in states))
print("사전 설정 감정과 일치",sum(label(s)==e for s,e in zip(states,expected)),"/ 16")
print("모델 원문과 지정 범주의 문자열 일치",sum(s["raw_label"]==e for s,e in zip(states,expected)),"/ 16")
assert all(label(s)==e for s,e in zip(states,expected))
assert states[3]["reply"]==states[4]["reply"]
assert [states[i]["sources"][1]["article"] for i in (0,3)]==["2.1","2.2"]
print("평균 및 중앙값(초)",round(statistics.mean(r["seconds"] for r in rows),3),round(statistics.median(r["seconds"] for r in rows),3))
