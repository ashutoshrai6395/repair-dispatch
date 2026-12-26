# LangSmith trace review

Local SDK exports from two mock calls. Timings describe this run only. Nested timings overlap. Public LangSmith dashboard links require a separate authenticated run.

## Confirmed visit

Key 1 confirmed a noisy fan near River Gate. The agent scheduled the visit for 11 am.

[Inspect the JSON export](success.json) · Run `52e2a26a-ef69-443c-85de-826d891318f1`

| Depth | Step | Type | Milliseconds | Result |
|---:|---|---|---:|---|
| 0 | repair-call | chain | 21.50 | OK |
| 1 | LangGraph | chain | 17.49 | OK |
| 2 | call | chain | 1.53 | OK |
| 3 | RunnableCallable | chain | 0.19 | OK |
| 2 | detail | chain | 6.48 | OK |
| 3 | RunnableSequence | chain | 3.12 | OK |
| 4 | PromptTemplate | prompt | 0.33 | OK |
| 4 | parse | chain | 1.39 | OK |
| 4 | PydanticOutputParser | parser | 0.49 | OK |
| 3 | RunnableSequence | chain | 2.88 | OK |
| 4 | PromptTemplate | prompt | 0.24 | OK |
| 4 | local_logistic_regression | chain | 1.66 | OK |
| 4 | PydanticOutputParser | parser | 0.26 | OK |
| 2 | decide | chain | 1.20 | OK |
| 3 | RunnableCallable | chain | 0.27 | OK |

## Rejected input

A 501-character reply exceeded the 500-character limit. Validation failed before scheduling. This was an intentional boundary test.

[Inspect the JSON export](failure.json) · Run `7b259d35-3b29-4caa-8d11-bb61dbe9b9d9`

| Depth | Step | Type | Milliseconds | Result |
|---:|---|---|---:|---|
| 0 | repair-call | chain | 0.49 | Failed |
