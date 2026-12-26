# Repair Dispatch

**Ashutosh Bux Rai · Voice AI Agent · Hindi and English text simulation**

Ten repair visits are booked for tomorrow. Which homes are ready, and who can take an opening? This mock run produces eight appointments from the original list, two from standby and one urgent review. The cancelled visit and the held visit stay visible in the decision log.

[LangSmith trace review](evidence/traces.md) · [Three-minute narrated walkthrough](Repair-Dispatch-Demo.mp4) · [One-page integration design](integration.pdf) · [Eight cases](evidence/cases.json) · [Training examples](examples.jsonl) · [Saved database output](evidence/database.json)

## Run locally

Use Python 3.12 from the project directory. The basic run needs no API key, model download, database, phone or billing account.

~~~powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r lock.txt
.venv\Scripts\python.exe main.py demo
.venv\Scripts\python.exe main.py call
~~~

On Linux or macOS run `python3.12 -m venv .venv`, then `source .venv/bin/activate` and `python -m pip install -r lock.txt`. For subsequent commands on Windows replace `python` with `.venv\Scripts\python.exe` or activate the environment first. Use UTF-8. The locked environment was tested on Linux. requirements.txt lists direct dependencies.

Try key 1, then “फ्रिज ठंडा नहीं हो रहा, मंदिर के पास, सुबह 9 बजे” and leave the question blank. Or use key 3, “My washer is leaking near Tulip School at 4 pm” and “What is the inspection fee?” Empty key means no answer. Enter a stop request at either input. Use mock data only.

The interactive command previews one call for an 11 am reservation with all slots open. The demo plans a batch in memory. Only **db** persists a whole batch. Supply a ten-row JSON file with `--file calls.json`. Each row holds the keypad response, detail reply and optional question. The supplied fixture contains no phone numbers.

## Flow

```mermaid
flowchart TD
  A[Visit and consent] --> B{Calling agent}
  B -->|Confirm or move| C[Detail agent]
  B -->|Other key or risk| E[Decision agent]
  C --> D[FAQ retrieval and field validation]
  D --> E
  E -->|Unresolved| F[Human review queue]
  E -->|Cancel| G[Release slot]
  E -->|Available| H[Reserve slot]
  F --> I[Hold capacity]
  G --> J[Match standby customers]
  H --> J
  I --> J
  J --> K[PostgreSQL transaction]
  K --> L[Outbox to MongoDB]
```

- **agent.py** uses a typed LangGraph state per call. The handoff node adds a reason and a review flag. A dispatcher can query that queue. The simulation does not contact an operator. Hazard detection and opt-out are independent so both can be recorded.
- **language.py** runs a local logistic regression model inside a LangChain runnable, with character TF-IDF, prompts and Pydantic parsers. It classifies faults from 27 seed phrases. Low model scores below 0.40 route to review. This threshold is heuristic. The default field parser handles ordered comma-separated Hindi or English replies and some English location phrases. Slots are 09, 11, 14 and 16 in India. Optional Ollama extraction requires langchain-ollama and OLLAMA_MODEL. That alternate extractor was not tested.
- **grounded.py** uses extractive retrieval by default. A short authored FAQ covers inspection, operating hours, payment and filter cleaning. Retrieval ranks character n-grams, requires a known phrase and rejects unsupported combinations. In generative mode a local model produces a structured yes/no decision before quoting the retrieved text. No generated number is used. A total repair estimate always requires review.
- **plan** handles cancellations first, then preserves outstanding reservations while processing moves in input order. Only confirmed customers receive dispatches. Standby customers have already accepted their requested hour. FIFO applies within compatible slots, including initially empty capacity. Every technician is assumed equally qualified. The planner does not solve route optimization or simultaneous swaps.

## Local language model

For the [verified model run](evidence/gguf.json), install the optional CPU wheel in the same environment. The download is about 491 MB. Use a compatible wheel for your platform.

~~~powershell
python -m pip install llama-cpp-python==0.3.38 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu --only-binary llama-cpp-python
curl.exe -fL https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf -o faq.gguf
$env:FAQ_GGUF = (Resolve-Path faq.gguf).Path
python main.py demo
Remove-Item Env:FAQ_GGUF
~~~

The small model can reject a valid FAQ. A missing or failed model with FAQ_GGUF set sends the question to staff. The demo video shows the inspection-fee model run separately from the default database run.

## Persistence and recovery

Use a fresh local Docker Compose project or equivalent PostgreSQL 16 and MongoDB 7 servers. Only use the supplied loopback configuration for disposable mock data. Start Docker and wait for both servers to be ready.

~~~powershell
docker compose up -d
$env:PG_URL = "postgresql://demo:local_mock_only@127.0.0.1:5432/demo"
$env:MONGO_URL = "mongodb://127.0.0.1:27017"
python main.py db
python main.py retry
~~~

On POSIX shells use `export PG_URL="..."` and `export MONGO_URL="..."` with the same URLs. Stop services with `docker compose down`. The named volumes retain data.

[PostgreSQL schema](schema.sql) uses foreign keys for customers, visits, technicians, waiting list, responses and assignments. Date, technician and hour form the schedule primary key. Date and customer are also unique. [This SQL](schedule.sql) lists tomorrow by technician using Kolkata time. One immutable batch per date makes a repeated identical import safe. A different payload for a committed date fails. Use a fresh database for a new scenario. A transaction-level advisory lock serializes mock imports. Production workers should avoid holding a transaction across model calls.

MongoDB keeps variable-length transcripts, extracted fields and decision evidence together. PostgreSQL commits a pending copy in the same transaction as the assignments. The retry command upserts documents by date and customer before acknowledging pending writes. PostgreSQL remains authoritative if MongoDB is temporarily offline. Read the review queue in mongosh with

~~~javascript
db.getSiblingDB("dispatch").events.find({human:true}, {customer:1,status:1,reason:1})
~~~

## Verification

~~~powershell
python -m unittest -v
python evaluate.py
~~~

The storage test is skipped by default. For a fresh disposable database pair with the environment above, set `$env:TEST_DISPOSABLE="yes"` and rerun the suite once. It writes synthetic dates in 2035, including a deliberate conflicting insert. Never run on production data.

[11 passing test methods](evidence/tests.txt) include the database test on PostgreSQL 16.2 and MongoDB 7.0.14 running directly on Linux. Compose itself was not run. [Full plan](evidence/plan.json) and [model evaluation](evidence/faults.json) are reproducible. The classifier matched 9 of 10 hand-authored examples. Always guessing noise matched 3. “Drum rattles” was rejected as unknown. This tiny separate set measures neither speech accuracy nor generalization in the field. The ten JSONL examples are illustrative and excluded from fitting.

| Case | Observed action |
|---|---|
| 7 | Invalid key, hold |
| Silence | No answer, hold |
| Confirm then unavailable | Withdraw and clarify |
| Maybe after lunch | Ask for one definite time |
| Full 09 slot | Keep original reservation pending review |
| Burning smell | Urgent review |
| Unknown repair cost | Explicit uncertainty and human response |
| Stop calling | Persist suppression and skip future calls |

## LangSmith

[Successful booking](https://aws.smith.langchain.com/public/1bedb5cf-cf08-4f46-b4b0-a3b073b61d29/r) · [Intentional validation failure](https://aws.smith.langchain.com/public/a0615714-7305-4ded-bc24-fd9a64b93e2f/r)

These two hosted runs were generated on Windows using the AWS US endpoint. The public LangSmith API returned the matching root run IDs and statuses without credentials. The successful call contains 15 steps including the root. The failed call stops at the 500-character input limit. The local exports below are separate runs of the same scenarios.

[Successful local trace](evidence/success.json) and [failed local trace](evidence/failure.json) are summaries exported from real LangSmith SDK RunTree objects in local mode. Run `python traces.py` followed by `python trace_report.py` to regenerate and validate the run hierarchy. An overlength reply deliberately fails validation. A business handoff is a successful execution, so it is unsuitable as an error trace.

Hosted links require a LangSmith account with available tracing quota. On Windows with Python 3.12 installed, extract the repository and double-click Run-Traces.cmd to install dependencies and start the hidden key prompt. Choose the region of your LangSmith workspace and supply its ID from Settings > General if the key covers multiple workspaces. Use a personal access token authorized to submit, read and share traces. A Tracing Only key cannot read the runs. See the [LangSmith key guide](https://docs.langchain.com/langsmith/create-account-api-key). For manual setup, use the commands above. Run `python main.py traces` in a terminal and enter the key at the hidden prompt or use LANGSMITH_API_KEY. The script checks the repair-dispatch agent, asks before registering RepairDesk if missing, traces two synthetic calls in its Local environment, reads each result back and asks before making those traces public. Check any links in a signed-out window. Only share synthetic data.

## Scope and attribution

No live calls or third-party booking writes. No user interface or API server is required for this simulator. A production version needs authenticated operators, consent auditing, more language coverage, human response targets and event-level deduplication. See the integration design for that proposed boundary. The walkthrough uses synthetic narration over saved run outputs. AI coding assistance was used for implementation, tests, documentation and presentation.
