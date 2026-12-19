"""9장 config.py를 게임 난이도 문의로 변경. 모든 ID와 기록은 가상이다."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOC_FILE = ROOT / "data" / "arena_policy.txt"
SAVE_FILE = ROOT / "data" / "saves.json"
MODEL = "qwen3:4b-instruct-2507-q4_K_M"
SERVICE = "ADAPTIVE AI ARENA"
GRAPH_LIMIT = 20
TOP_K = 3
MODES = {"하드": ("노말", "normal_clear", "1.1"),
         "익스트림": ("하드", "hard_clear", "1.2")}
STYLE_RULES = {
    "중립": ("조건과 현재 기록부터 제시", [""]),
    "불안": ("걱정을 인정하고 확인 순서를 제시",
           ["기록이 남았을지 걱정되실 수 있어요.", "걱정되실 만해요. 확인할 순서부터 짚어 볼게요."]),
    "분노": ("불편을 인정하고 원인 단정은 피함",
           ["진행이 막혀 답답하셨겠어요.", "불편을 겪으셨군요. 확인된 내용을 먼저 말씀드릴게요."]),
    "실망": ("들인 노력을 인정하고 재도전을 강요하지 않음",
           ["애써 도전하셨는데 속상하셨겠어요.", "기대하셨던 만큼 아쉬우실 수 있어요."]),
    "기쁨": ("성취에 짧게 호응", ["기쁜 마음을 나눠 주셔서 감사해요.", "좋은 소식이네요."]),
}
UNCERTAIN_STYLE = "감정을 추측하지 않고 확인된 내용부터 제시"
BASE = "P1001 노말 보스를 잡았는데 하드 모드가 안 열려요. 어떻게 해야 하나요?"
CASES = {
    "neutral": BASE, "anxious": BASE + " 너무 불안해요.", "angry": BASE + " 정말 화가 나요.",
    "mixed": BASE + " 기쁘지만 불안해요.", "negative": BASE + " 불안하지 않아요.",
    "missing": "P9999 하드 모드가 잠겨 있어요.", "private": "P2001 하드 해금 기록을 확인해 주세요.",
    "unknown": "보스 처치 보상으로 골드를 몇 개 주나요?", "handoff": "P1001 하드 모드 문제로 운영자와 연결해 주세요.",
    "policy": "하드 모드 해금 조건이 뭔가요?", "extreme": "P1002 익스트림 해금 여부를 알려 주세요.",
    "conflict": "P1003 하드 모드가 안 열려요.", "sad": BASE + " 너무 속상해요.",
    "happy": "P1002 익스트림 모드에 도전할 수 있나요? 너무 기뻐요.",
}

