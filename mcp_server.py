"""별도 프로세스에서 실행하는 조회 전용 MCP 서버. stdio, tools 기능만 제공."""
import json
import re
import sys
from pathlib import Path
from config import MODES, SAVE_FILE

SESSION = "local"  # 교육용 고정 세션. 클라이언트가 소유자를 바꾸지 못한다.
TOOL = {
    "name": "get_progress", "description": "세션 소유 슬롯에서 선행 CLEAR 기록과 해금 조건 충족 여부를 조회한다.",
    "inputSchema": {"type": "object", "properties": {
        "slot": {"type": "string", "pattern": "^P[0-9]{4}$"},
        "mode": {"type": "string", "enum": list(MODES)}},
        "required": ["slot", "mode"], "additionalProperties": False},
}

def get_progress(slot, mode, path=SAVE_FILE):
    if not isinstance(slot, str) or not re.fullmatch("P[0-9]{4}", slot) or mode not in MODES:
        return {"error": "invalid"}
    try:
        record = json.loads(Path(path).read_text(encoding="utf-8-sig")).get(slot)
        if not isinstance(record, dict) or record.get("owner") != SESSION:
            return {"error": "unavailable"}
        n, h = record["normal_clear"], record["hard_clear"]
        if type(n) is not bool or type(h) is not bool:
            return {"error": "invalid_data"}
        if h and not n:
            return {"error": "inconsistent"}
        prior, key, _ = MODES[mode]
        return {"slot": slot, "mode": mode, "prior": prior, "field": key, "eligible": record[key]}
    except (OSError, ValueError, AttributeError, KeyError):
        return {"error": "invalid_data"}

def dispatch(req, path):
    method, p = req.get("method"), req.get("params", {})
    envelope = {"jsonrpc": "2.0", "id": req.get("id")}
    def error(code, reason):
        return {**envelope, "error": {"code": code, "message": reason}}
    if method == "initialize":
        versions = ("2025-06-18", "2025-11-25", "2025-03-26", "2024-11-05")
        v = p.get("protocolVersion")
        result = {"protocolVersion": v if v in versions else versions[0],
                  "capabilities": {"tools": {"listChanged": False}},
                  "serverInfo": {"name": "arena-progress", "version": "1.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        a = p.get("arguments")
        if (p.get("name") != TOOL["name"] or not isinstance(a, dict) or set(a) != {"slot","mode"}
                or not isinstance(a["mode"], str)):
            return error(-32602, "invalid tool or arguments")
        row = get_progress(a["slot"], a["mode"], path)
        result = {"content": [{"type": "text", "text": json.dumps(row, ensure_ascii=False)}],
                  "isError": "error" in row}
    else:
        return error(-32601, "method not found")
    return {**envelope, "result": result}

def serve(path):
    for line in sys.stdin.buffer:
        try:
            req = json.loads(line)
            if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
                raise ValueError()
            if "id" not in req:  # notifications/initialized 등에는 응답하지 않는다.
                continue
            result = dispatch(req, path)
        except (TypeError, ValueError, AttributeError):
            result = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
        sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False)+"\n").encode())
        sys.stdout.buffer.flush()

if __name__ == "__main__":
    serve(Path(sys.argv[1]) if len(sys.argv) > 1 else SAVE_FILE)

