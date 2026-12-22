# Mine Ops Assistant (POC)

RAG + tools assistant on Microsoft Foundry over **synthetic** shift reports for a fictional site (Cerro Azul Copper).
Answers cite their source files, calculations run in Python tools, and unanswerable questions get "Not in the reports."

## Results (strict marking, synthetic data)
| Set | Answerable | Trap questions |
|---|---|---|
| File search only | 9/20 | 5/5 |
| + written instructions | 14/20 | 5/5 |
| + Python tools (tuned 25 questions, 2 runs) | 18-19/20 | 2-4/5 |
| Fresh held-out set 1 | 5/8 | 2/2 |
| Fresh held-out set 2 (after tool upgrade) | 6/8 | 2/2 |

The tuned score is optimistic because I adjusted the prompt and tools while looking at those answers; the held-out rows are the fair figure. Model: `gpt-4.1-mini` (the only deployable model on a new subscription).

## Run it
1. `az login` (sign in; no API keys are used or stored)
2. `pip install -r requirements.txt`
3. `streamlit run app.py`

`python agent.py "question"` runs one question in the terminal. `python tools.py` runs the tool self-checks.
`python run_tests.py` scores a question file (set `QUESTIONS` and `OUT` to use another set).

## Layout
- `app.py` Streamlit front end (chat, morning handover button, "how it was answered" panel)
- `agent.py` agent: gpt-4.1-mini + file search + 4 function tools
- `tools.py` equipment_faults, shift_stats, incident_notes, open_actions
- `instructions.txt` system prompt
- `data/` synthetic CSVs read by the tools

## Notes
Reports, glossary and notes are indexed in Foundry file search (not in this repo). Evaluation answer keys are kept out of the repo.

All data is fictional. Not affiliated with any real mine or vendor.
