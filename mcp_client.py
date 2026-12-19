"""MCP stdio 클라이언트. 서버를 시작한 후 협상, 도구 탐색, 호출 순서를 지킨다."""
import json, subprocess, sys
from threading import Thread
from queue import Queue, Empty
from config import ROOT, SAVE_FILE

class Session:
    def __init__(self, path=SAVE_FILE):
        self.path = path
        self.serial = 0
        self.responses = Queue()

    def __enter__(self):
        self.proc = subprocess.Popen([sys.executable, "-u", str(ROOT/"mcp_server.py"), str(self.path)],
                                     stdout=subprocess.PIPE, stdin=subprocess.PIPE)
        def reader():
            for line in self.proc.stdout:
                self.responses.put(line)
            self.responses.put(None)
        self.thread = Thread(target=reader, daemon=True)
        self.thread.start()
        try:
            version = "2025-06-18"
            info = self.request("initialize", {"protocolVersion":version, "capabilities":{},
                                "clientInfo":{"name":"arena-worker","version":"1.0"}})
            if info["protocolVersion"] != version or "tools" not in info["capabilities"]:
                raise RuntimeError("MCP 협상 실패")
            self.send({"method":"notifications/initialized"})
            self.tools = [x["name"] for x in self.request("tools/list", {})["tools"]]
            if "get_progress" not in self.tools:
                raise RuntimeError("조회 도구 없음")
            return self
        except Exception:
            self.__exit__()
            raise

    def send(self, obj):
        self.proc.stdin.write((json.dumps({"jsonrpc":"2.0",**obj},ensure_ascii=False)+"\n").encode())
        self.proc.stdin.flush()

    def request(self, method, params):
        self.serial += 1
        self.send({"id":self.serial, "method":method, "params":params})
        try:
            raw = self.responses.get(timeout=8)
        except Empty:
            raise TimeoutError("MCP 응답 시간 초과") from None
        if not raw:
            raise ConnectionError("MCP 서버 종료")
        msg = json.loads(raw)
        if msg.get("id") != self.serial or "error" in msg or msg.get("jsonrpc")!="2.0":
            raise ValueError("MCP 응답 오류")
        return msg["result"]

    def progress(self, slot, mode):
        result = self.request("tools/call", {"name":"get_progress", "arguments":{"slot":slot,"mode":mode}})
        return json.loads(result["content"][0]["text"])

    def __exit__(self, *exc):
        self.proc.stdin.close()
        try:
            self.proc.wait(3)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self.thread.join(2)
        self.proc.stdout.close()

