# ADAPTIVE AI ARENA · 난이도 해금 상담

보스를 쓰러뜨렸는데 하드 모드가 열리지 않는다면 무엇을 먼저 확인해야 할까? 이 프로젝트는 게임 안내서와 사용자의 가상 저장 기록을 함께 읽는다. 플레이어가 걱정하거나 화가 나도 해금 조건을 바꾸지 않는다.

> 수업용 가상 게임과 슬롯만 사용한다. Unity나 실제 계정 서버에 연결하지 않는다. 승인·반려는 안내문 검토 상태이고, 이관은 운영팀 확인이 필요하다는 표시다. 이메일 발송, 실제 해금, 티켓 접수는 수행하지 않는다.

## 1. 빠른 시작

Python 3.12를 기준으로 한다. 압축을 풀고 이 README가 있는 폴더에서 실행한다. Windows PowerShell 예시다.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe demo.py --engine rules
~~~

이미 수업 환경에서 패키지를 설치했다면 아래 예시처럼 해당 환경의 python을 사용해도 된다. rules는 모델을 사용하지 않고 그래프 경로와 실제 문서 검색, MCP 통신을 확인하는 시험 모드다.

### 로컬 모델로 실행

Ollama를 켜고 `ollama list`로 아래 모델을 확인한다. 설치되지 않았으면 먼저 `ollama pull qwen3:4b-instruct-2507-q4_K_M`을 실행한다. 별도 API 키나 .env가 필요 없다. 표준 실행은 127.0.0.1:11434의 Ollama를 사용한다.

~~~powershell
python project.py --case neutral
python project.py --case anxious --decision approve
python project.py --case neutral --decision reject
python project.py --case conflict
python project.py --message "P1002 익스트림 해금 조건을 확인해 주세요."
python demo.py
python demo.py --full
~~~

기본 명령은 검토용 초안에서 멈춘다. 터미널에 approve, reject, pause 중 하나를 입력한다. approve와 reject는 같은 스레드를 재개한다. pause는 메모리 대기 상태를 보여준 뒤 종료하므로 새 프로세스에서 복원할 수 없다. `--decision`을 명시하면 사람의 선택을 모사한다. 시연은 모사값을 사용한다.

`--engine native`는 실험 당시 Windows x64 Ollama 0.40.8의 llama.cpp와 기존 Qwen3 GGUF 파일을 직접 사용한 재현용 옵션이다. 지정 DLL 해시와 경로를 확인하고 버전이 다르면 실행을 거부한다. 이 어댑터는 해당 설치 환경에 종속된다. 일반 사용자는 기본 ollama를 사용한다. 모델 가중치와 DLL은 배포하지 않는다. 모델 실행 실패 시 규칙 시험을 모델 실행 결과처럼 대체하지 않는다.

## 2. 시연과 데이터

`python demo.py`는 임시 사본에서 6번 실행한다. 기본 질문은 “P1001 노말 보스를 잡았는데 하드 모드가 안 열려요. 어떻게 해야 하나요?”이다. 1~3회는 같은 저장 기록에 감정 문장만 바꾼다. 4회는 1회와 같은 질문을 유지하고 P1001.normal_clear 하나만 true로 바꾼다. 5회에는 반려하고 6회에는 모순된 기록으로 이관한다. `--full`은 총 16회다. 원본 JSON은 수정하지 않는다.

| 슬롯 | 노말 | 하드 | 확인할 점 |
|---|---|---|---|
| P1001 | false | false | 처치 후 CLEAR 화면 확인 |
| P1002 | true | true | 익스트림 조건 충족 |
| P1003 | false | true | 기록 모순, 이관 |
| P2001 | true | false | 다른 소유자, 조회 거부 |
| P9999 | 없음 | 없음 | 타인 슬롯과 같은 비공개 응답 |

수동 시연은 data/saves.json에서 P1001의 normal_clear만 false에서 true로 바꾼 뒤 같은 명령을 실행한다. 시연 후 원래 값을 복원한다. 테스트용 ID에 개인정보를 넣지 않는다.

## 3. 코드와 결과 해석

| 파일 | 담당 |
|---|---|
| config.py | 9장 서비스 설정·감정 지침·가상 입력을 난이도 문의로 교체 |
| project.py | StateGraph, 병렬 조사, 분기, InMemorySaver, interrupt와 Command 재개 |
| agents.py | Qwen3 감정 추정, 감독, 조항 판독, 사실 검수, 응대 작성 |
| rag_tools.py | LangChain 도구로 TXT 조항을 분할하고 문자 2·3그램 TF-IDF 코사인 검색 |
| mcp_server.py | 가상 세션, 슬롯 소유자, bool 자료형, 난이도 선행 조건을 서버에서 검증 |
| mcp_client.py | 별도 Python 프로세스에 표준 입출력으로 MCP 요청. 조회 도구 하나만 사용 |
| demo.py | 원본과 분리된 데이터 사본, 시나리오 반복, JSON 실행 기록 |
| test_graph.py / test_server.py | 그래프 경로와 실제 MCP 통신에 대한 자동 시험 |
| evidence/ | 가상 입력으로 얻은 모델 실행 증거와 재검사 도구 |

감독이 운영자 연결 등 민감 문의를 먼저 분기한다. 나머지 경로에서 문서와 시스템 노드를 동시에 예약한다. 각 노드는 필요한 질의일 때만 외부 도구를 호출한다. 일반 규정 질문에는 슬롯 조회가 없다. 조항이 일치하지 않거나 저장 기록이 모순되면 이관한다. 응대 담당은 감정에 맞는 문장을 고르고, 문서·시스템에서 확정된 사실은 코드로 유지한다. 허용 문구나 검증된 첫 문장과 맞지 않는 생성 결과는 채택하지 않는다.

9장 강의용 뼈대와 6장 게임 QNA 실습을 바탕으로 재구현했다. Gemini 임베딩과 FastMCP 패키지는 이 구성에 필요하지 않다. 표준 MCP의 initialize → notifications/initialized → tools/list → tools/call 절차를 직접 구현했다. 도구 제공 범위만 다루며 범용 MCP SDK를 대체하지 않는다. 서버는 JSON을 조회마다 다시 읽는다.

- 단일 실행의 `--log`는 내장 예문만 저장한다. demo.py는 가상 문장·이벤트·시간을 results에 남긴다. 사용자가 직접 입력한 문장은 별도로 저장하지 않는다.
- 관심 범위는 하드·익스트림 해금이다. 한 문장에 여러 의도가 섞이거나 반어법, 어휘 목록 밖의 감정은 놓칠 수 있다. 슬롯 소유자 검사는 교육용 고정 세션이다.
- 코드 설명과 시험 설계에는 코딩 보조 AI를 사용했다. 실제 모델 실험과 규칙 시험을 구별한다. 자세한 결과는 evidence 폴더에서 확인한다.

## 참고

- [LangGraph interrupt](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [MCP stdio](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)
- [Retrieval-Augmented Generation](https://arxiv.org/abs/2005.11401)

