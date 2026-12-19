import unittest, json
from unittest.mock import patch
from demo import demo
from project import run_case,create_runtime
from agents import analyze
from rag_tools import search_policy
import config as C

class GraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=C.SAVE_FILE.read_bytes()
        cls.rows=demo("rules",echo=False)
        cls.s=[r["state"] for r in cls.rows]
    def test_read_only(self):
        self.assertEqual(self.before,C.SAVE_FILE.read_bytes())
    def test_emotion(self):
        self.assertEqual([s["emotion"] for s in self.s[:3]],["중립","불안","분노"])
        self.assertEqual(len({s["facts"] for s in self.s[:3]}),1)
        self.assertEqual(len({s["reply"] for s in self.s[:3]}),3)
    def test_record_change(self):
        self.assertEqual(self.s[0]["message"],self.s[3]["message"])
        self.assertEqual([self.s[i]["result"] for i in [0,3]],["pending","eligible"])
        self.assertIn("다시 실행",self.s[3]["reply"])
    def test_reject(self):
        self.assertEqual(self.s[4]["status"],"rejected_mock")
        nodes=[e["node"] for e in self.rows[4]["events"]]
        self.assertEqual(nodes[-2:],["interrupt","approve"])
        self.assertEqual(nodes.count("system"),1)
    def test_handoff(self):
        self.assertEqual(self.s[5]["status"],"handoff_mock")
        self.assertEqual(self.s[6]["status"],"handoff_mock")
        self.assertNotIn("record",self.s[6])
        self.assertNotIn("write",[e["node"] for e in self.rows[5]["events"]])
    def test_general(self):
        self.assertEqual(self.s[7]["record"],{})
        self.assertEqual(self.s[7]["result"],"policy")
    def test_unavailable(self):
        self.assertEqual(self.s[8]["reply"],self.s[9]["reply"])
        self.assertNotIn("충족",self.s[8]["reply"])
    def test_unknown(self):
        self.assertEqual(self.s[10]["sources"],[])
        self.assertEqual(self.s[10]["result"],"unsupported")
    def test_extreme(self):
        self.assertEqual(self.s[11]["record"]["field"],"hard_clear")
        self.assertEqual(self.s[11]["sources"][0]["article"],"1.2")
    def test_uncertain(self):
        for s in self.s[12:14]:
            self.assertTrue(s["uncertain"])
            self.assertFalse(s["opener"])
    def test_label_normalization(self):
        self.assertEqual(analyze(C.CASES["sad"],lambda *_:"속상함")["emotion"],"실망")
        self.assertEqual(analyze(C.BASE,lambda *_:"불안")["emotion"],"중립")
        self.assertTrue(analyze(C.CASES["angry"],lambda *_:"기쁨")["uncertain"])
    def test_search(self):
        self.assertEqual(search_policy.invoke({"query":"zzzzzzzz"}),[])
        self.assertEqual(search_policy.invoke({"query":"하드 모드 해금 조건"})[0]["article"],"1.1")
    def test_pause_and_clarify(self):
        with create_runtime("rules") as graph:
            s=run_case(graph,"P1001 P1002 하드 해금","pause",False)["state"]
            self.assertEqual(s["status"],"paused_memory_only")
            self.assertEqual(s["result"],"clarify")
            self.assertFalse(s["record"])
    def test_missing_manual_evidence(self):
        with patch("agents.search_policy") as tool, create_runtime("rules") as graph:
            tool.invoke.return_value=[]
            row=run_case(graph,C.BASE,"approve",False)
            self.assertEqual(row["state"]["status"],"handoff_mock")
    def test_forbidden_decision(self):
        with create_runtime("rules") as graph, self.assertRaises(ValueError):
            run_case(graph,C.BASE,"send",False)

if __name__=="__main__":
    unittest.main()

