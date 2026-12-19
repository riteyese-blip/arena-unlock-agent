import json, tempfile, unittest
from pathlib import Path
from mcp_client import Session
from config import SAVE_FILE

class ServerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"test.json"
        self.db = json.loads(SAVE_FILE.read_text(encoding="utf-8-sig"))
        self.db["P1001"]["normal_clear"] = False
        self.save()
        self.mcp = self.enterContext(Session(self.path))
    def save(self):
        self.path.write_text(json.dumps(self.db),encoding="utf-8")
    def test_filter(self):
        self.assertEqual(self.mcp.tools,["get_progress"])
        with self.assertRaises(ValueError):
            self.mcp.request("tools/call",{"name":"unlock","arguments":{}})
    def test_reread(self):
        self.assertIs(self.mcp.progress("P1001","하드")["eligible"],False)
        self.db["P1001"]["normal_clear"]=True
        self.save()
        self.assertIs(self.mcp.progress("P1001","하드")["eligible"],True)
        self.assertIs(self.mcp.progress("P1001","익스트림")["eligible"],False)
    def test_forbidden_and_missing(self):
        self.assertEqual(self.mcp.progress("P2001","하드"),{"error":"unavailable"})
        self.assertEqual(self.mcp.progress("P9999","하드"),{"error":"unavailable"})
    def test_inconsistent(self):
        self.assertEqual(self.mcp.progress("P1003","하드"),{"error":"inconsistent"})
    def test_type(self):
        self.db["P1001"]["normal_clear"]="false"
        self.save()
        self.assertEqual(self.mcp.progress("P1001","하드"),{"error":"invalid_data"})
    def test_session_argument(self):
        with self.assertRaises(ValueError):
            self.mcp.request("tools/call",{"name":"get_progress","arguments":
                             {"slot":"P2001","mode":"하드","owner":"other"}})
    def test_malformed(self):
        self.path.write_text("!",encoding="utf-8")
        self.assertEqual(self.mcp.progress("P1001","하드")["error"],"invalid_data")

if __name__=="__main__":
    unittest.main()

