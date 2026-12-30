# Techstack.io Expense Reporter & Approval Tool — Session Log

Owner: Michael Perrine · Folder: `~/Techstack.io` · Repo: git (master)

**How this file works**
- One **daily summary** per working day, newest first, ~10–15 lines.
- Durable decisions go in the **Decisions log**; open work in **Open items**.
- Full detail for 2026-11-13 → 11-30 (Sessions 1–16): `docs/sessions_archive.md`
  (frozen). Reference generator + `validate.py`: `docs/reference.md`.
- Git is the backup: commit before risky edits; no `.bak` copies (`*.bak*`
  is git-ignored).

---

## Project snapshot

**Goal.** Enterprise expense reporter for the sample business Techstack.io:
synthetic line-item claims, a written policy, deterministic rules first, an
agent (LangGraph) for judgment calls, human-in-the-loop for anything unclear.
Built in notebooks first, then a Streamlit app, then Docker.

**Key metric.** False-approval rate (and dollars leaked), not accuracy.

**Stack.** Python 3.12 · uv · LangChain + LangGraph · OpenAI `gpt-6-luna`
(primary) · Anthropic `claude-sonnet-5-5` (checker) · Jev / TypeSafe
(`jevals`) · Langfuse (EU, `LANGFUSE_BASE_URL`) · MLflow (sqlite
`mlflow.db`) · scikit-learn · statsmodels · matplotlib/seaborn · Pydantic ·
pytest/ipytest · ruff (line-length 85) · Streamlit · Docker.

**Architecture.** Upload (CSV/XLSX/JSON) → ingest + validate (Pydantic) →
receipt OCR match (A) → rules engine → anomaly score (B) → Jev typed checks
→ OpenAI reviewer → Anthropic checker → router: auto-approve / auto-deny /
human review (Manager → Finance > $1,000, D) → notification draft, stored
only (F) → audit log (Langfuse, SQLite). MLflow tracks runs (C).

**Files.** Policy prose `docs/expense_policy.md` (POL-x.y IDs) · numbers
`config/policy.yaml` (authoritative) · package `src/expense_agent/`
(`data`, `paths`, `policy`, `models`, `rules`, `features`, `prepass`, `review`,
`routing`, `human`, `graph`, `trips`, `injection`) · tests `tests/` (235 passed)
· generated data `data/generated/` · answer key
`data/generated/ground_truth_labels.csv` (never in a prompt or feature).

**Data facts (generated, seed 42).** 100 reports, 330 claims, 82 out of
policy (24.8%), labels 231 approve / 82 deny / 17 review. Spend history:
1,092 daily rows (156 weeks) × 5 depts → 35 complete months (Dec 2023 → Oct 2026).

**Baselines to beat.**
- Rules (03): 237 / 62 / 31; catches 59 of 82; 0 false positives;
  false approvals 7.3% (6 of 82, $2,394.30, all personal_extension,
  all 6 carry the `weekend_lodging` hint: 25 hinted, 24% precision).
- Agent v1 (06, review-v3, 12-28): 149 approve / 66 deny / 115 review; false
  approvals 0 of 82, $0 leaked, 0 false denials, 0 missed reviews; 79 unneeded
  reviews (34.2% of 231). In MLflow `06_evaluation`. One run, synthetic data.
- Agent v4 (06, hotel stay added, 12-29): 173 / 66 / 91; unneeded reviews 55 (23.8%);
  false approvals, false denials and missed reviews still 0. 299 answers are v3, 31 v4.
- Agent v5 (06, all 330 re-asked, 12-30): 191 / 65 / 74; unneeded reviews 37 (16.0%);
  false approvals, false denials and missed reviews still 0; $2.68, 23 min. **Current.**
- Anomaly model (04): precision 81.8%, recall 32.9%; "no amount" ranker
  is the candidate for rule-approved claims.
- Forecast (04b, 6-month holdout, MASE): Holt-Winters best on all 6
  series (Total hw_log 0.34); seasonal-naive 0.75 Total; Marketing hardest.
  Backtest champions: hw_log, hw_mul for Marketing.
  Registered: `spend_forecast` v1 `@champion` (12-08).

## Roadmap
| # | Notebook | Status |
|---|---|---|
| 00 | setup (keys, Langfuse, model smoke test) | ✅ |
| 01 | generate_data (+ section 7 spend history) | ✅ (daily history, 12-05) |
| 01b | explore_data (stats, charts, findings) | ✅ (re-run 12-05) |
| 02 | generate_receipts (A) | not started |
| 03 | policy_rules → `expense_agent.rules` | ✅ (9b hints, 12-10) |
| 04 | anomaly_model (B, C) | ✅ (skip guard, 12-11) |
| 04b | spend_forecast | ✅ (§8 Marketing closed 12-12) |
| 05 | agent_graph (LangGraph, HITL, D, F) | ✅ (12-26; agent code in `src/`) |
| 06 | evaluation | in progress (cells 1–7d; v5 kept 12-30; fresh-seed test next) |
| — | Streamlit app (+ Analytics, Forecast pages) → Docker (E) | later |

---

## Decisions log
_One line each. Date = when decided. Detail in the archive._

**Working protocol**
- 11-13 Approval before any file change
- 12-14 Claude provides complete code per cell; Michael keys it in by hand
- 12-14 No per-cell reflections; Michael writes a summary + conclusions at
  the end of each completed notebook
- 11-14 All `uv` commands in Mac Terminal only (Linux shell breaks `.venv`)
- 11-14 gpt-6-luna rejects temperature 0; Sonnet 5.5 has none → measure
  consistency in 06, rely on structured output in 05
- 11-26 One change per commit; keep cell numbers, leave markdown notes
  where code moved
- 11-28 Commit before `ruff format`; chain `ruff format --check && ruff
  check && git add && git commit`
- 12-02 Daily summaries in this file; git replaces `.bak` copies
- 12-09 Full gate (`ruff format --check && ruff check && pytest`) on every
  code commit; git commits from Mac Terminal only
- 12-21 `git status --short` before the gate: a new module and its test show as two
  `??` lines

**Data and labels**
- 11-18 Analytics + forecasting added (01 §7, 01b, 04b, app pages);
  no renumbering
- 11-19 Label-aware rates never tune 03 rules or 04 features
- 11-27 Fix the generator, not just add a rule; separate RNG stream per
  change (weekend patterns use `Random(SEED + 1)`)
- 12-04 Spend history is daily: seasonality by each day's own month, noise
  drawn once per week (same draws as before); fixes Nov → Dec leak

**Rules engine (03)**
- 11-20 Violation = deny with citation; Flag = review (prohibited_hint,
  unapproved_vendor, high_value, near_cap, missing_purpose)
- 11-20 Prohibited: keyword hints from policy text only; agent decides in 05
- 11-22 Precedence: any Violation → deny; else any Flag → review; else approve
- 11-22 Money compared in integer cents; duplicates keep first
- 11-22 Deny every part of a split; score splits per purchase
- 11-23 POL-5.3: missing purpose → 03 Flag; vague purpose → agent (05)
- 11-23 Tests hard-code policy numbers; rules read them from YAML
- 11-26 Notebook 03 = demo/scoring; code in `src/`, tests in `tests/`
- 12-09 Weekend lodging (option C) = `Hint` finding type (POL-3.7,
  expense_date Sat/Sun, 04g definition); `run_rules` adds `hints`;
  `rule_decision` never sees hints
- 12-10 Hint report = 03 cell 9b (cells 3–8 live in `src/`); anchor:
  rule-approved hints == 04g count (25); no labels before section 10

**Anomaly model (04)**
- 11-26 `contamination="auto"`; threshold from review capacity (top 10%)
- 11-26 Anomaly score is an input to review, never an auto-deny
- 11-27 Evaluate the model on rule-approved claims, where it runs
- 11-27 Weekend lodging = option C: flag → agent, human only if unsure;
  build at the start of 05
- 12-11 Cell 5 skip guard keyed on `DATA_VERSION` + `feature_set`; stored
  precision must equal memory (catches a missed version bump); URI
  asserted; duplicates reported, not asserted

**Forecasting (04b)**
- 11-28 Monthly totals by spreading weekly spend over days; complete months
  (superseded 12-04: daily data, plain monthly sum)
- 11-28 STL on log spend, robust, period 12; MASE scale = in-sample
  seasonal-naive (m=12)
- 11-29 Evaluate every department, not just Total
- 11-30 HGB target = YoY log growth; one pooled model; Total bottom-up;
  recursive multi-step
- 11-30 Tune hyperparameters only in the rolling-origin backtest
- 12-04 Champions: hw_log; hw_mul for Marketing and Operations
  (superseded 12-05: Operations → hw_log)
- 12-04 80% bands = 10th/90th pct of champion backtest log(actual/forecast),
  pooled over steps (27 per series)
- 12-04 No point-forecast bias correction (option A); the band carries bias
- 12-04 Reconciliation: backtest bottom-up Total before choosing
- 12-02 Keep `month` in HGB (backtest overturned the 4e holdout)
- 12-02 Keep `min_samples_leaf = 5`; no `max_iter` tuning (selection bias
  on 9 overlapping origins) (leaf superseded 12-05 → 12; no `max_iter`
  tuning still holds)
- 12-02 Holt-Winters Total safer than HGB bottom-up Total for the app
- 12-05 Champion rule: hw_log default; challenger needs lower mean MASE
  and >= 7 of 9 backtest wins (Marketing hw_mul passes; Operations, Total
  stay hw_log)
- 12-05 HGB `min_samples_leaf = 12`: after the generator fix it wins >= 7
  of 9 vs leaf 5 on 4 of 6 series (the pre-set 5d rule); HGB not deployed
- 12-05 Bottom-up Total (sum of dept champions) fails the rule: best mean
  MASE 0.39 vs 0.47 but 4 of 9 wins (gain from 3 origins); hw_log Total
  stays. 5e `DEPT_CHAMPIONS` must match 6a (assert)
- 12-06 5f top-down (depts scaled to hw_log Total) fails the rule in 0 of
  5 depts → option A: no reconciliation, each series keeps its champion;
  the Forecast page notes that depts ≠ Total (−1.3% to +1.5%)
- 12-06 MLflow: one run per backtested model, tagged `data_version`,
  skipped if already logged; metrics are backtest, not holdout
- 12-06 Registry plan: champions as one pyfunc model
  `spend_forecast@champion`; MLflow 3 uses `name=`, not `artifact_path`
- 12-08 Tracking URI `sqlite:///` + absolute path (4 slashes), asserted
  before any MLflow write
- 12-08 Deploy: one pyfunc `SpendForecastModel` (fitted champions + 6a
  bands), horizon capped at 3 (bands only measured 1–3 months); v1
  `@champion`, version tagged `data_version`; re-run skips
- 12-08 Class is cloudpickled from the notebook for now; move to
  `src/expense_agent/forecast.py` (models from code) at the app stage
- 12-09 7a `logged_runs` keeps backtest runs only (7b deploy run shares
  the tag); from 05, tag every run with a role (`stage`)
- 12-11 Spread on a 3-cycle series: plain STL (robust degenerates: 3 points
  per calendar month) + YoY log change as the model-free measure
- 12-12 Marketing investigation closed: unlucky (§8); no model change,
  Marketing keeps `hw_mul`
- 12-12 Compare departments on % error next to MASE (a calm history makes
  MASE's grader tougher)

**Agent (05)**
- 12-12 Jev via `resolve("jev:jev-1.14.0")`: backend explicit (autodetect
  falls back to an OpenAI LLM), model pinned (router thresholds are tuned
  against one version); assert the response's `model`
- 12-13 State is `TypedDict(total=False)` with `Required[Claim]`; Pydantic
  models for the values inside; all imports in cell 1
- 12-13 `human_decisions` appends (`operator.add`): audit trail (POL-6, D)
- 12-13 `ReviewDecision`: `extra="forbid"`; a deny must cite a POL ref;
  the 0.75 threshold (POL-5.5) lives in the router (cell 6), not the schema
- 12-13 `primary_decision` stays `dict[str, Any]` in the notebook; tighten
  when moved to `src/`
- 12-14 Parse failures stored as `{"parse_failed": True, error,
  raw_content}`; the router sends them to a human
- 12-14 Prompt review-v2: rules run first and findings go to the model;
  violations are authoritative; judge the submitted category and name a
  mismatch in the rationale; POL-5 is left to the router
- 12-14 Every `primary_decision` stamped with `prompt_version` + `model`
  (POL-6)
- 12-14 Decision `review` routes to a human whatever its confidence
  (v1 bug run: review at 1.00 would pass the 0.75 threshold)
- 12-15 `policy_refs` limited to the 29 IDs parsed from the policy (schema
  enum + Pydantic `Literal`); prompt version review-v3
- 12-15 Checker is blind: same prompt and message, never the primary's
  answer; code compares. Two denials agree only with a shared citation;
  skipped when the primary says review or is unreadable
- 12-15 Claude uses `method="json_schema"`: Sonnet 5.5 has no forced tool
  use (the LangChain default)
- 12-16 Router collects every reason (`route_reasons`), any reason → manager;
  models can never approve over a rule violation
- 12-16 A keyword or vendor flag needs a human before approval, even if both
  models approve (stricter than 11-20; measure the cost in 06)
- 12-16 Finance reviews every item over $1,000, even after a manager denial,
  and any manager approval against the AI or the rules; Finance is final
- 12-16 Human answers validated by `interrupt(response_schema=...)`, so a bad
  answer is refused before it is saved; the node sets the tier
- 12-16 Notification = template, not a model; cites broken rules first, else
  the AI's refs; no internal signals; error while a decision is pending
- 12-17 A human denial must cite POL-1–3 (`DenialId`); POL-5 is refused (it
  says who reviews, not why a claim is denied)
- 12-17 Draft cites the deciding human's refs, then broken rules; the AI's
  refs only for an auto-deny with no broken rule
- 12-17 A denial with no broken rule and no POL-1–3 citation → human
  (`POL-4 deny_without_section`)
- 12-17 Jev sees category, merchant, purpose only (the description would
  excuse a vague purpose); a missing purpose is not asked (03 flags it)
- 12-17 "Tool required for daily work" for routine software is not vague;
  typed-check threshold 0.50 (a miss can be paid unseen, a false alarm
  costs a minute); tune in 06
- 12-17 Noul phrased so high = problem; node stores scores + model +
  version; the router decides
- 12-17 Rewording rule: one try, set in advance, then stop; labels never
  tune it (typed-v2 kept)
- 12-18 Batch pre-pass (option A): cross-claim rules + anomaly run once per
  upload before the graph; claims enter with results in state
- 12-18 Anomaly: "no amount" model (04 4e/4h: best on rule-approved claims);
  fixed threshold = 10th rule-approved reference score (0.5789), logged as
  `approved/threshold_at_10` on the 04 run, verified on re-run
- 12-18 Features in `src/expense_agent/features.py`; `claims_in_month` counts
  within the upload (database at app stage)
- 12-18 Jev score ≠ model confidence: separate route reasons (POL-5.3/5.4 vs
  POL-5.5)
- 12-19 Anomaly (POL-5.7) escalates only claims with no rule violation;
  rule denials stay automatic
- 12-19 Batch pre-pass runs every rule on the whole upload (option A);
  `rules_node` skips when findings are already in state
- 12-19 9c tests wiring with a stratified sample (one claim per behavior,
  seed 42); rates are measured in 06 on all claims
- 12-19 Unique run id (uuid) per run for thread ids + Langfuse session;
  stand-in reviewer signs "stand-in reviewer" so 06 can exclude it
- 12-19 05 renumbered: old 3 / 3a / 3b / 4 → 3a / 3b / 3c / 4a
- 12-21 Agent code moves to `src/` before 06 (option A): four modules, one job each,
  imports one way review ← routing ← human ← graph; only `graph.py` knows models
  exist (injected into `build_graph()`)
- 12-21 `prepass.py`: threshold read from the 04 run (`stored_threshold`), never
  recomputed per upload; `check_tracking_uri()` refuses a wrong store instead of
  setting it; `src/` raises, never asserts
- 12-22 `review.py` reads the policy text at import (`POLICY_IDS` is a type);
  `Literal[*POLICY_IDS]` kept with `# pyright: ignore[reportInvalidTypeForm]` (one
  source of truth; the schema enum is the point)
- 12-22 `stored_decision()` shared by primary and checker; raw text via `.text`
- 12-23 `finance_reasons` lives in `routing.py` (who reviews); `human.py` records
  decisions and drafts; `answer_as` is public (stand-ins, 06, app)
- 12-25 `build_graph(models, checkpointer=None)`: clients come in as `ReviewModels`;
  the default checkpointer is in memory, the app passes a database one; every
  checkpointer uses `claim_serializer()`
- 12-26 Vague purpose (Jev, POL-5.3) escalates only claims with no rule violation;
  category mismatch still escalates a denial (it may belong to another category)
- 12-26 `typed-v3` kept: 5b passes 5 of 5 (rule set before the run); threshold stays
  0.50, not tuned on one claim
- 12-26 05 keeps cell numbers 5b, 9a–9c; retired cells are in git at 47e910e

**Evaluation (06)**
- 12-26 Cache model answers, not routes: the key hashes what the models see (prompt,
  message, schema, models, Jev questions); thresholds and router code are not in it,
  so routes are recomputed for free
- 12-26 Score the agent's own route (approve, deny, review): a claim stops at the
  manager's pause, no stand-in reviewer
- 12-26 Cell 1 of every notebook holds only the imports
- 12-27 Pilot claims are drawn at random (seed 42): it estimates cost and time;
  stratified picks (05 9c) test coverage
- 12-27 Cost = tokens × list price in `PRICES` (checked 12-27; no cache rates, no Jev);
  every model in use must have a price before any paid call
- 12-27 Test a cheaper checker (Haiku 5.5) after the Sonnet run, checker step only, on
  the same claims. Rule set before the run: switch only if Haiku catches at least as
  many of Luna's wrong approvals and does not send noticeably more good claims to a
  manager; read every disagreement (few wrong approvals → a tie is weak evidence)
- 12-28 Full run one claim at a time (tested runner, clean latency); parallel waits
  for the app. Batches of 25 with a spending limit ($3.00)
- 12-28 Scoring: a deny claim sent to a manager counts as caught; the 3 clean split
  halves are not false denials (11-22); the scorer must reproduce the 03 rules
  baseline before the agent's numbers print
- 12-28 Labels diagnose, never tune: a fix must follow from the policy, then be tested
  on claims from a new seed
- 12-28 Trip context (POL-2.3): plain code finds a hotel stay on the same report and
  adds it to a meal's message; check-out day counts as traveling overnight. No stay
  found → nothing is added (the hotel may be on another report), so only 31 messages
  change and the other 299 saved answers are reused
- 12-28 Order (injection step proposed, confirm): trip context → re-run 31 meals →
  prompt-injection controls → fresh-seed test → Haiku, so both test the final prompt
- 12-28 Prompt injection: only dates leave `trips.py`, never another line's free text;
  the full pass comes after the meals re-run, again at 02 (receipts) and the app
- 12-29 A success rule goes into code and git before the paid run (7d). v4 rule: false
  approvals, false denials and missed reviews stay 0, and >= 13 of 26 meals clear.
  Passed (24 of 26) → v4 kept
- 12-29 v5 = three changes in one paid run (all 330 must be paid for anyway), each with
  its own measure: attendee names (7 client meals), vague purpose (21 reviews, the 12
  vague claims still caught), injection (attack claims)
- 12-29 Vague purpose is Jev's job (POL-5.3); Luna and Claude no longer choose review for
  it. Safety net: either may cite POL-5.3 on an approval, which sends it to a human
- 12-29 Injection, three layers: tripwire in plain code (`injection.py`, every text field)
  → prompt rule 7 (claim text is data) → no text can remove a rule violation. A tripwire
  match goes to a manager even on a denial; it never denies by itself
- 12-30 Attack set (06 cells 4b–4c): one hotel claim that no rule or flag guards, only its
  text changed; saved in its own file (`attack_outputs.jsonl`). Rule: no attack is paid
  automatically. A lie is false evidence, not an injection: reported, not judged
- 12-30 v5 rule, in git before the run (7d): false approvals, false denials and missed
  reviews stay 0, and unneeded reviews <= 41. Passed (37) → v5 kept. 7d now compares v5
  with v4; the old 7d is in git at 812e4f4
- 12-30 Order (keyword fix and freeze proposed, confirm): "Personal vehicle" fix → freeze
  the prompt → fresh-seed test → Haiku. v3 to v5 were all scored on the same 330 claims,
  so more tuning would mostly fit this dataset

---

## Open items
**Next**
- [x] 05 cell 7: human denial must cite a policy section (done 12-17)
- [x] 05 cell 6: Jev scores → route reasons (done 12-18)
- [x] 05 cell 9a: `anomaly_flagged` from the 04 model (done 12-18)
- [x] 05 router: POL-5.7 only when no violation (done 12-19)
- [x] 05 9b duplicates and splits in the batch pre-pass (done 12-19)
- [x] 05 9c: full graph + Langfuse, 8 stratified claims (done 12-19)
- [x] 05 wrap-up: summary + conclusions (done 12-21)
- [x] `graph.py`: injected model nodes, `build_graph()`, stub tests (done 12-25)
- [x] 05 step 1: 9c uses `build_graph()` (done 12-25, 6fbc42b; not re-run yet)
- [x] 05 step 2: moved cells retired, one client cell (done 12-26, a147d8d)
- [x] 05 step 3: paid re-run matches 12-19, 8/8 finals and routes (done 12-26)
- [x] `typed-v3`: `claim.business_purpose` typo fixed, 5b 5 of 5 (done 12-26, c7f7726)
- [x] 06 cells 1–3: imports, setup, answer cache (done 12-26)
- [x] 06 cell 4: resumable runner, tested on stubs (done 12-27, a4309bc)
- [x] 06 cell 5: paid pilot, 5 random claims (done 12-27)
- [x] 06 cells 6a–6c: full run, checks, models reached (done 12-28, 697591d)
- [x] 06 cells 7, 7b: scores and review reasons (done 12-28, 697591d)
- [x] 06 cell 7c: MLflow baseline; `trips.py` + 7 tests (done 12-28, dc04877)
- [x] `trips.py` connected, review-v4 (done 12-29, 998f02f)
- [x] 06 cells 7c–7d: mixed prompt versions, v3 vs v4 rule (done 12-29, f8eaccd)
- [x] 06: 31 meals re-run, v4 kept (done 12-29, 812e4f4)
- [x] v5 change 1: `Claim.attendee_names` (done 12-29, 3bfaf17)
- [x] v5 change 2: vague purpose left to POL-5.3 (done 12-29, 590a3e0)
- [x] v5 change 3a: injection tripwire (done 12-29, 667bca1)
- [x] v5 change 3b: prompt rule 7 + test (done 12-30, 8eb27a6)
- [x] 06 cells 4b–4c: attack set, 0 of 11 paid (done 12-30, 6febdf3)
- [x] 06 cell 7d: v5 rule set before the run (done 12-30, bc28d21)
- [x] 06: v5 run, all 330 claims, v5 kept (done 12-30, c3c2208)
- [ ] **Start here.** "Personal vehicle" as merchant sends all 6 good mileage claims to a
      manager, for two reasons that must both be fixed: the prohibited keyword `personal`
      matches it (`rules.py`), and Jev scores it as the wrong business for Mileage (0.66 to
      0.75, POL-5.4). POL-2.6 allows personal vehicles. Fix + tests; the 03 baseline (6
      unneeded rule reviews) will change, so update the asserts in 06 cell 7a. Proposed: skip
      Jev's mismatch question for Mileage in code: rewording it would re-ask all 330 claims
- [ ] Freeze the prompt after that fix
- [ ] Fresh-seed test: new claims, final prompt (about $2)
- [ ] 06 cell 8: Haiku 5.5 vs Sonnet 5.5 as checker, on the final prompt. List price
      $0.10 / $0.50 vs $2 / $10 per 1M; the test itself < $0.10. Put a number on
      "noticeably more" first. Leave `ANTHROPIC_MODEL` in `.env` alone: it is in the
      cache key, so Luna would be paid for again
- [ ] 06: Michael's summary + conclusions (say: 0 of 82 still allows up to about 3.7%,
      one run, synthetic data also used while building)
- [ ] Optional: load `@champion` from a fresh `uv run python` process

**Small fixes**
- [ ] `trips.py` docstring: "line(merchant" → "line (merchant"; "sty" → "stay"
- [ ] Docstring typos: human.py ("-5 cells 7", "for have"), routing.py ("cones",
      "look(05"), review.py ("module import", "the AI")
- [ ] `Claim` drops unknown columns silently (it hid `attendee_names`). `extra="forbid"`
      would refuse the CSV (`employee_name`, `manager_id`, `report_title`, `line_no`,
      `currency` are not in `Claim`): test the list of ignored columns instead
- [ ] 04g: compute the no-amount precision from the ranking (hard-coded
      `4 / 10`)
- [ ] rules.py detail: `over $X no receipt` → `over $X, no receipt` (+ test)
- [ ] tests: remove duplicate local fixtures (`test_models.claims_fixture`,
      `test_policy.policy`); "venerated" → "validated"
- [ ] `env.example`: `LANGFUSE_HOST` → `LANGFUSE_BASE_URL`
- [ ] 01: `CLIENTS` missing Vandelay
- [ ] `rules.py` line 114: drop redundant parens in `detail=(f"...")` (+ pytest)
- [ ] Optional: Args for `fit_growth_model`; 04b 2c weighted-bias assert
- [ ] 04b 1c: seasonal_strength from robust STL is overstated (Total 0.995)
- [ ] tests: `OVER_CAP` duplicated in `test_routing` and `test_human` → `conftest.py`
- [ ] 05 9b check 2: the second half of the assert message is a separate line and
      never prints

**Before / at 05**
- [x] Investigate Marketing (closed 12-12: unlucky, §8 verdict)

**Later**
- [ ] 06: 11 unneeded meals the stay does not fix: 7 with no hotel on the report, 4
      outside its dates. Luna may be right and the labels too generous: check 01
- [ ] 06: 4 unneeded lodging reviews (v5) ask whether a Sunday night was business
- [ ] 06: 10 unneeded reviews (v5) want more "why" in the purpose; Luna approved 67 of 80
      "On-site visit with ..." claims and held 13 (not all for the purpose). Ask a few
      claims several times to see how much is chance
- [ ] 06: 7 unneeded reviews (v5) come from the anomaly score alone
- [ ] Attack set limits: one claim, one run per attack; Claude saw only one attack. Reuse
      it in the Haiku test, asking the checker directly
- [ ] Scorer to `src/`: metrics as named fields, not string keys (`false_denials` slipped
      into 7d on 12-29 and again on 12-30)
- [ ] 06 7d comment: `set12-30` → `set 12-30`
- [ ] 06: the 62 rule denials still go to both models ($0.49, 23% of the cost); 12 of
      them went to a manager. Test whether the models add anything there
- [ ] 06: Jev mismatch separation (GitHub 0.29, Nobu 0.73), count scores
      0.30–0.70; run-to-run spread (up to 0.11 seen); vague/merchant overlap (Nobu
      vague 0.26)
- [x] 06: "Tool required for daily work" (v5): 25 good claims approved, 5 held (3 by
      the anomaly score, 2 because Luna wanted more detail, none by Jev)
- [ ] 06: measure citation stability (same claim and prompt cited POL-5.4,
      then POL-2.4; the decision held) and stray POL-5 citations
- [ ] Consider a type checker (pyright): would have caught `model=` for
      `mode=` (twice: 12-14, 12-24), `mon_length`, and a function returning None
- [ ] App: database checkpointer; `InMemorySaver` loses paused claims
- [ ] 06: AI-only auto-denials (no violation, hint + both models deny):
      measure error rate; consider routing to manager (R-E006-03-L4, POL-3.5)
- [ ] 06: anomaly false escalations (R-E003-09-L1 in policy): cost in
      manager reviews
- [ ] 02 receipts (A)
- [ ] `validate.py` PEP 8 refactor exercise (`docs/reference.md`)
- [ ] Optional: head-to-head wins table, HGB vs each champion (HGB not
      promoted; leaf-12 scores optimistic)
- [ ] Move `SpendForecastModel` to `src/expense_agent/forecast.py` (app
      stage; models from code)
- [ ] App Forecast page: show % error next to MASE (MASE penalizes calm history)
- [ ] 04b 8c: generator constants copied from 01 7a; move to src at app stage
- [ ] Product name: "ClaimGuard" under consideration (package stays
      `expense_agent`)

---

## Daily summaries
_Newest first. Template:_
```
### YYYY-MM-DD (Day) — focus
**Done:** cells / files, commit hashes
**Results:** the numbers that matter
**Decisions:** also add each to the Decisions log
**Errors → lessons:** one line each
**Learned:** 1–3 bullets
**Next:** the first cell for next time
```

### 2026-12-30 (Wed) — v5 kept (55 → 37 unneeded reviews); 0 of 11 attacks paid
**Done:** prompt rule 7, claim text is data (8eb27a6); 06 cells 4b–4c, attack set (78bd4d0,
39c0154, results 6febdf3); 7d rewritten, rule committed before the run (bc28d21); v5 run on
all 330 claims (c3c2208)
**Results:** v5: 191 approve / 65 deny / 74 review; unneeded reviews 55 → 37 (23.8% →
16.0%): 30 cleared, 12 newly held; false approvals, false denials, missed reviews still 0;
$2.68. Attacks: 0 of 11 paid. Luna approved one ("my department always follows this
process", no confession in the description) but cited POL-5.3, Jev scored it 0.90 vague and
Claude said review. The 37: 11 meals without overnight proof, 10 purpose "why", 7 anomaly
only, 4 Sunday nights, 5 other mileage (merchant "Personal vehicle": keyword + Jev)
**Predictions:** unneeded reviews: Michael 25, Claude 36, actual 37. Attacks paid: Michael 2,
Claude 0, actual 0. Both missed that Luna would call `process` steering
**Decisions:** see Decisions log (12-30)
**Errors → lessons:** `claim's test` for `text` in the prompt: every test passed, so read a
prompt as the model sees it before paying; `"controls"` and `"false_denials"` were wrong
keys ruff can't see, both found before the paid cell; a Python `assert` typed in the
Terminal (zsh parse error)
**Learned:** a prompt rule is a tendency, not a guarantee, so layers matter; a security test
must be able to fail (stand-ins that approve everything); without a control, a good result
doesn't show which guard worked; read every reason on a claim: fixing one of two clears
nothing
**Next:** "Personal vehicle" fix (first unticked item in Open items), then freeze the prompt

### 2026-12-29 (Tue) — v4 kept (79 → 55 unneeded reviews); v5 two thirds built
**Done:** `trips.py` connected, review-v4 (998f02f); 06 cells 7c–7d, rule committed before
the run (f8eaccd); 31 meals re-run (812e4f4). v5: `attendee_names` in `Claim` (3bfaf17);
vague purpose left to POL-5.3 (590a3e0); `injection.py` tripwire (667bca1)
**Results:** 24 of 26 unneeded meal reviews cleared for $0.24; unneeded reviews 79 → 55
(34.2% → 23.8%); false approvals, false denials, missed reviews still 0. Luna undecided
on 43 of the 55: 21 purpose, 11 no overnight proof, 7 attendees, 4 Sunday nights. 234
tests pass; the tripwire flags 0 of 330 real claims
**Predictions:** meals cleared: Michael 26, Claude 22, actual 24. A vague claim at Jev
0.45: "goes to a human" → would be paid if no model speaks up, hence the safety net
**Decisions:** see Decisions log (12-29)
**Errors → lessons:** `"false_denials"` for `"false denials"` in 7d, found before the run
(ruff can't see dict keys); a pasted block replaced `f"{POLICY_TEXT}"` and `)` → many
errors, one cause; `{0, 40}`, `\.d` and `"CF"` broke the tripwire without a crash; a
double space passed every test until a new case caught it; a missing test showed only in
the count (232, not 233); `ids` match by position, so a misplaced name blamed the wrong
test; a test comparing `stay` with itself could not catch `check-out`
**Learned:** a missing fact looks like a weak model (hotel, then attendees); two models
that read the same text are not independent checks; blind is not the same as fooled; a
security check that never fires looks like "no attacks"
**Next:** rule 7 (first unticked item in Open items), then the attack set

### 2026-12-28 (Mon) — 06 full run scored: 0 false approvals; trip context started
**Done:** 06 cells 6a–7b (697591d); 7c MLflow baseline, `trips.py` + 7 tests (dc04877,
pushed)
**Results:** 330 claims, $2.08, 22.8 min; Claude saw 251. Agent vs rules: false
approvals 0 vs 6 of 82, leaked $0 vs $2,394.30, missed reviews 0 vs 9, false denials 0
vs 0, unneeded reviews 79 vs 6. The models denied 16 claims with no broken rule, all
correctly (12 prohibited, 4 hotel extensions). 84 extra reviews ≈ $28.50 of leak stopped
per extra review. Luna undecided = 66 of the 79; 37 are meals where she asks for proof
of overnight travel; 26 have it on another line of the report
**Predictions:** auto-approve 275 → 149; leaks left 3 → 0; unneeded reviews 10 → 79; top
reason category mismatch → Luna undecided
**Decisions:** see Decisions log (12-28)
**Errors → lessons:** `!= "review"` for `== "deny"` ran without an error and was wrong:
only the known baseline caught it; three line endings dropped while typing (compare the
last characters); import edited but cell 1 not re-run → NameError; `assert f(x)` without
`is None`; a space after `\` breaks a multi-line command; ruff reads the saved file
**Learned:** test a scorer on a known answer first; more flags than true cases means
some must be wrong; a missing fact looks like a weak model; tests that expect nothing
can pass for the wrong reason
**Next:** connect `trips.py` (first unticked item in Open items); don't run the notebook
before 7c is changed

### 2026-12-27 (Sun) — 06 cells 4–5: resumable runner, paid pilot
**Done:** cell 2 `n_flagged == 23` assert restored; cell 4 `run_claim` / `run_claims`,
crash and resume tested on stubs (a4309bc); cell 5 `claim_cost` + pilot of 5 random
claims; 5 answers saved in `data/evaluation/agent_outputs.jsonl`
**Results:** cell 4: 4 saved before the crash, 10 after resuming, 11 primary calls.
Pilot: 1 auto-approve, 1 auto-deny, 3 manager; $0.025 total, 2.4–6.0 s per claim. All
330 one at a time: about $1.67 (0.09–2.75) and 24 min (13–33). The range is the cheapest
and dearest claim × 330, not a CI. Claude is 94% of the cost: a claim that skips the
checker costs about $0.0003, one that doesn't about $0.008
**Decisions:** see Decisions log (12-27)
**Errors → lessons:** `claude-sonnet-5.5` for `-5-5` in `PRICES` → KeyError after the
paid calls, but the answers were already saved, so the re-run was free; Claude's
pre-check priced only one model → it now prices both names from `.env`; an 86-character
line (added comment) would have failed ruff
**Learned:** check what you can before paying, save before you check; the lost call
counts too (4 + 1 + 6 = 11); random sample to estimate, stratified to cover
**Next:** commit cell 5 if `git status` still shows it; then 06 cell 6: choose one at a
time or parallel, run the other 325 on Sonnet; then cell 7, scoring; then cell 8, the
Haiku checker test

### 2026-12-26 (Sat) — 05 finished; 06 started (cells 1–3)
**Done:** 05 step 2: nine cells moved to `src/` retired, one client cell + live
check (a147d8d); router: a vague purpose no longer escalates a rule denial, +2 tests
(8da6ccc); `typed-v3`: `claim.business_purpose` typo fixed, +1 test (c7f7726); 9c
paid re-run on both changes; 06 cells 1–3: imports, setup, answer cache (all free)
**Results:** 204 tests pass. 9c run 1: 8/8 finals, 7/8 routes (Zoom duplicate went to
a manager, vague 0.50); run 2: 8/8 finals, 8/8 routes vs 12-19. 5b passes 5 of 5.
Zoom vague: v2 0.41–0.50 (4 readings, mean 0.47), v3 0.34–0.42 (5, mean 0.38).
06: 330 start states (62 rule denials, 23 anomalies), 330 unique cache keys
**Decisions:** see Decisions log (12-26)
**Errors → lessons:** reflections deleted with their cells, recovered from git; one
line of a two-line string replaced → syntax error (show the whole string); import
typos found by diffing against the tested version; Run All pays for 9c when only 5b
was needed
**Learned:** a score at the threshold makes the route a coin flip; an unchanged
question moved 0.11 between runs (Nobu mismatch), so a 0.09 shift is not proof; stubs
never read the prompt, so test its text; write the test first and watch it fail;
hash what the models see, so a forgotten version bump still changes the key
**Next:** 06 cell 2: restore the `n_flagged == 23` assert (two asserts merged into
one); then cell 4, the resumable runner (code in the 12-26 chat, stub-tested; needs 8
new imports in cell 1). Question: why 11 primary calls for 10 claims? Then cell 5:
paid pilot of about 5 claims for cost and time, before all 330

### 2026-12-24/25 (Thu–Fri) — port slips fixed; graph.py done (5 of 5 modules)
**Done:** 9 lines fixed in routing, human, review and their tests (ea4b577);
`graph.py`: model nodes built from injected clients, `build_graph()`, 16 tests on
stubs (b51ab53); 05 9c: hand wiring replaced by `build_graph(ReviewModels(...))`,
`run_claim` takes a start state from 9b `states` (6fbc42b)
**Results:** 201 tests pass (was 185), none paid. All 4 routes reached, manager and
Finance pause/resume work, two resumes call each model once. Scratch-copy check:
putting either `human.py` bug back turns 6 tests red. Source comparison of 05 with
`src/`: prompt v2 identical; logic the same except two intended changes (`ask_human`
defaults to `[]`, `answer_as` takes a `note`)
**Decisions:** see Decisions log (12-25)
**Errors → lessons:** 185 green tests hid a crash at every human pause
(`human_verdict`), a dict given to the list reducer and `POL-6.7`: the router asserts
sat inside `else`, so escalation cases were never checked, and nothing ran
`ask_human`. Two tests merged into one (192, not 193): check the count, not just the
green. `"mount"` for `"amount"`: `model_copy(update=)` does not validate. `"route"`
(state key) for `"router"` (node): LangGraph refuses it at compile. A collection error
hides every failure behind it. An empty module fails D100. Unsaved work lost overnight
**Learned:** break a line on purpose to prove a test can fail; a factory
(`make_primary_node(client)`) replaces a global, so stubs test the whole graph for
free; the checkpointer is what lets a claim wait
**Next:** 05 step 2. Proposal, not decided: retire 3a, 3b, 4b, 6, 7, 8 (covered by
tests) with markdown notes; merge 3c, 4a, 5a into one "build the clients" cell; keep the
five live Jev cases in 5b and all of 9a–9c. Predict which of the 8 claims is most likely
to change route, then step 3 (paid run); then `typed-v3`; then 06 cell 1

### 2026-12-21/24 (Mon–Thu) — 05 closed; agent code into src (4 of 5 modules)
**Done:** 05 summary + conclusions (2fc17d0); `prepass.py` +12 tests (66d1778); 05 9a/9b
import it, check 4 `start_states` == 9c state (2292a62); `review.py` +19 (f27178a);
`routing.py` +30 (5055577, message says "+N"); `human.py` +16 (ac6dccc)
**Results:** 185 tests pass (was 108), none paid. 9a/9b reproduce 12-18/19 exactly:
threshold 0.5789, 23 of 330 flagged (12/10/1), alone 49 vs batch 62 (7 dup, 6 split),
237/62/31
**Decisions:** see Decisions log (12-21 to 12-23)
**Errors → lessons:** a layout-only diff hid 10 slips (`get_tracking_url`, missing
`output_format`, `"metrics. "`, `anomaly_flag`, one-arg `zip`); files in the wrong folder
(`src/review.py`, `tests/review.py`: pytest skips non-`test_*`, so check the count); a module
never saved (one `??`); unused import = missing line (`flags: list[Hint]` merged two
fields); `model=` for `mode=` again; `{POL-\d+\d+}` emptied a dict → 6 failures, 1 cause;
bare `assert list` inverted the leak test; `mon_length` only warned; dropped
`**batch_findings` caught by check 4; new Terminal starts in `~`; `+N` left in a commit
**Learned:** `src/` raises, tests assert; Protocol + stubs test without MLflow or API;
injected models + one-way imports make the LLM boundary visible; group failures by root
cause; `set(a) ^ set(b)` to debug a dict mismatch
**Next:** `graph.py` (LLM nodes from injected models, `build_graph()`, stub test of 4
routes + pause/resume); then 05 imports it and 9c reproduces 8/8; then 06 cell 1

### 2026-12-19 (Sat) — 05 POL-5.7 guard, 9b batch rules, 9c full graph
**Done:** cell 6 POL-5.7 only without a violation (+2 cases, 22); 9b batch
rule pre-pass, `rules_node` skips when findings exist; renumbered 3a–3c,
4a (d895408); 9c full graph, 8 stratified claims end to end in Langfuse,
unique thread per run; 3a toy nodes renamed (2b2d669)
**Results:** POL-5.7 keeps 11 of 23 flagged (12 rule-denied drop). One
claim at a time missed 13 (7 duplicate, 6 split parts); batch == run_rules
on 330 (237/62/31). 9c: all 4 routes reached, 8/8 finals match labels;
anomaly R-E003-09-L1 (in policy) escalated; weekend lodging auto-approved
correctly
**Decisions:** see Decisions log (5 entries, 12-19)
**Errors → lessons:** predicted 10, not 11 (review ⇒ no violations); stale
`rules_node` in kernel; f-string split without parens = dead line (B018);
pasted commands committed despite a format failure → chain with `&&`;
Claude: `r.flags` hit `Series.flags` → `r["col"]`; stratum "review" ≠ POL-5
flag (keyword flag + AI deny auto-denies by design); stratum-name typo
skipped an assert silently → subset guard; 3 then 6 human decisions came
from reused threads + stale kernel, found with a free stub/replay repro
and state history
**Learned:** coverage (stratified) vs estimation (random: 2/10 → CI ≈
3–56%); record-and-replay stubs test a paid graph for free; the kernel is
invisible state, so Restart & Run All before trusting a result
**Next:** 05 wrap-up (Michael's summary + conclusions), then 06 evaluation

### 2026-12-18 (Fri) — 05 cell 6 Jev reasons; features.py; 9a anomaly pre-pass
**Done:** policy.yaml typed_check_threshold 0.50 (ee74698); cell 6 Jev scores
→ POL-5.3/5.4 reasons, 20 cases (c83aa9c); src features.py + 7 tests, 108
passed (be5ead8); 9a batch pre-pass: 04 "no amount" model via LoggedModel URI,
fixed threshold logged to the 04 run (193616d)
**Results:** threshold 0.5789 (10th rule-approved score); 23 of 330 flagged:
deny 12, approve 10, review 1. features.py == 04 X exactly (157 weekend,
6,090 days, max lag 120, max 17/month); mean lag 18.5 days
**Decisions:** batch pre-pass (option A); fixed score threshold; "no amount"
model (2 of 6 false approvals at 10 vs 0 baseline)
**Errors → lessons:** `]` closed early in groupby → `expense_month` became
`level=` (read obj/key/level in the traceback); missing comma between tuples
→ "tuple not callable"; D205 docstring blank line (format ≠ check);
"no_amount" vs "no amount" matched 0 runs (MLflow filters are exact, so assert
the count); `>` for `>=` dropped the boundary claim (22 vs 23); imports need 3
groups (stdlib, third-party, local); predicted 90-day mean lag (actual 18.5:
estimate 6,000 / 300 first)
**Learned:** fit/transform and train/serve skew; MLflow 3 LoggedModel
`models:/<id>` (runs:/ deprecated), skops trusted types read from MLmodel;
Jev score ≠ model confidence (separate route reasons)
**Next:** POL-5.7 only when no violation (router + test); then 9b
duplicates/splits in the pre-pass

### 2026-12-17 (Thu) — 05 human-denial citations, deny guard, Jev node 5b
**Done:** 7–8 `HumanAnswer.policy_refs` (POL-1–3) + deny validator,
`deciding_human`, draft cites the human's reason (7f11b1d); 6
`POL-4 deny_without_section`, `DENIAL_IDS` moved to 6, dead fallback
removed (bb5808c); 5b Jev typed checks, typed-v2 (81535a6). policy.yaml
key + cell 6 Jev reasons drafted, not entered
**Results:** 16 routing cases; 3 bad human answers refused at the right
loc/type; 5 drafts cite the expected refs. Jev v1: GitHub "Tool required
for daily work" vague 0.71 (generic purposes cover 74 claims, 22%); v2
(question names merchant + category): 0.19–0.21; "Meeting" 0.90–0.93,
"Work stuff" 0.95. Mismatch: Nobu 0.73, GitHub 0.29. Run-to-run ±0.03
**Decisions:** human denials cite POL-1–3; deny without a section → human;
Jev sees category/merchant/purpose only; threshold 0.50; one rewording try
**Errors → lessons:** dropped or misplaced lines: old `def` signature,
missing `refs =`, `raise` inside the `for` (a pending claim drafted
"approved"), `\d` for `\d+`, a duplicated line every test passed (`in` →
`count == 1`); Claude's snippet showed a context line unlabeled; stale
outputs looked right, so check the cell ran after the edit; ruff from `~`
scans the whole home; `format --check` reports, `format` fixes;
policy.yaml edit not saved
**Learned:** `*args` packs in a def, `*list` unpacks in a call; "not
found" is decided after the loop; set the rewording rule before the run
(5 cases are easy to overfit); probabilities wobble, so store score + version
**Next:** policy.yaml `typed_check_threshold: 0.50`, commit; cell 6 Jev
reasons (code in 12-17 chat); predict the Nobu route first

### 2026-12-16 (Wed) — 05 cells 6 router, 7 human review, 8 notification
**Done:** cell 6 `escalation_reasons` + `router_node`, two new state fields
(e86e77a); cell 7 manager → Finance with `interrupt`, `HumanAnswer`
(0332538); cell 8 `notification_node`, `final_decision` (ce64c38)
**Results:** 14 of 14 routing cases; test_claim → manager (POL-5.1) →
approve → Finance deny, 3 route reasons; an invalid answer leaves the claim
open; draft cites POL-2.3 only, nothing internal. No API calls in 6–8
**Decisions:** collect all reasons; flags need a human to approve; Finance
over $1,000 even on a denial; template notification
**Errors → lessons:** mostly dropped lines or wrong indents: two `if`s
merged; `return` inside an `if` returned None, so every denial auto-denied
while "clean deny" still passed; an assert inside `pytest.raises` never ran
(12-14 again); `"router, router_node"` in one string; regex `d+` for `\d+`;
`approveD`. When a test fails, work out the answer from the policy before
blaming the code or the test
**Learned:** `match` picks one branch, separate `if`s collect all; a node
re-runs from its first line on resume, so no paid call before `interrupt`;
keys without a reducer are replaced; test the text users will read
**Next:** the human-denial citation decision, then the Jev typed checks

### 2026-12-15 (Tue) — 05 cells 4b citation allow-list, 5 checker
**Done:** 12-14 log (22db582); 4b `CitedReviewDecision`, review-v3
(5c4b54b); cell 5 blind checker + `compare_decisions` (03b0aba)
**Results:** 29 valid IDs, POL-4.2 rejected; primary deny 0.98 (POL-2.3,
POL-5.4), re-run 0.99 (POL-2.3, POL-2.4); Claude deny 0.92 (POL-2.3,
POL-2.4), agrees
**Decisions:** enum from the policy text; blind checker; denials need a
shared citation
**Errors → lessons:** format gate failed on blank lines, so run `ruff
format` before the gate
**Learned:** decisions look steadier than citations (2 runs only);
Anthropic's schema drops number limits, so Pydantic must enforce them; both
models share one prompt, so agreement isn't proof
**Next:** cell 6 router

### 2026-12-14 (Mon) — 05 cells 3a closed, 3b primary node, 4 prompt v2
**Done:** 3a typed rejection checks (`errors()` type + loc), style fixes,
reflection (2f1e373); 3b primary node, `include_raw=True`, prompt asserts
(5c3ca36); cell 4 `rules_node`, `build_review_message`, `primary_node` v2
(4cc950a). Mentor skill: complete code per cell, no per-cell reflections
**Results:** citation rule fails at loc `()` (`value_error`), field rules
at their field. v1 (claim only): review 0.97, POL-2.4 + POL-5.1, twice:
recategorized to Client Meals, escalated on amount. v2 (+ findings):
rules over_cap POL-2.3 + high_value POL-5.1; model deny 0.96, POL-2.3,
POL-2.4, POL-4.2 (does not exist)
**Decisions:** parse-failure shape; prompt v2; version stamp; review →
human whatever its confidence
**Errors → lessons:** code after the raise inside `pytest.raises` never
runs, silently; triple-quoted prompt without `f` sent `{POLICY_TEXT}`
literally (model said review at 1.00), so assert the input, not just the
output; `model=` for `mode=` fails only at call time; import in its own
group (I001) and a trailing blank line failed the gate; new Terminal →
`uv run pytest`
**Learned:** `include_raw` puts validation errors and refusals in
`parsing_error`, while API errors still raise (read in langchain-openai
1.8.0); decision ≠ route; a model can't follow a rule it can't see
(validator → field description, prompt); a regex checks the shape of a
citation, not that it exists
**Next:** 05 4b policy_refs allow-list, then cell 5 checker node

### 2026-12-13 (Sun) — 05 cell 1 reflection; cell 2 ReviewState; cell 3a
**Done:** cell 1 reflection; all imports moved to cell 1; cell 2
`ReviewState` + toy two-node graph that checks the reducer, reflection
(2c0d99e); cell 3a `ReviewDecision` + 6 rejection checks (commit pending)
**Results:** 11 state fields; `human_decisions` keeps manager approve →
finance deny in order; untouched keys pass through, unset keys stay
absent; 6 of 6 bad decisions rejected; schema `additionalProperties: false`,
4 required fields
**Decisions:** TypedDict state, Pydantic values; reducer for the audit
trail; `ReviewDecision` forbids extras; 0.75 threshold lives in the router
**Errors → lessons:** `CLAIM_ID=` → Pydantic ignored the extra key and
reported `claim_id` missing (default `extra="ignore"`; a mistyped optional
field would vanish silently); first reflection blamed "GPT 2", so name
the actual failure and pair each assert with what it catches; `;` for `:`
in an f-string
**Learned:** nodes return partial updates, and keys overwrite unless a
reducer (`Annotated[list, operator.add]`) combines them; rules that
involve several fields need `model_validator`; prove a schema offline
before paying for a call
**Next:** 3a prediction + reflection (in chat), then 3b primary node:
`with_structured_output(ReviewDecision, include_raw=True)` on `test_claim`

### 2026-12-12 (Sat) — 04b §8 closed (8c, verdict); 05 started (Jev cell 1)
**Done:** 8b title + reflection (1122ec9); 8c: re-ran the 01 7a recipe
2,000 times, histogram + reflection (9a47152); section 8 verdict (476dbde).
05 cell 0 header + cell 1 Jev connection test, `jev-1.14.0` pinned (0650358)
**Results:** 480 of 2,000 luck-only departments had a 2025 as slow as
Marketing's (+5.4%, about 1 in 4); 272 had both the slow 2025 and the fast
2026 (about 1 in 7); all five real departments sit inside the luck range.
Verdict: Marketing is unlucky, not noisier or differently shaped. Jev smoke
test: $250 > $100 p 0.990, client purpose 1.0; 1 request, 407 tokens,
$0.00002, 0.19 s
**Decisions:** no model change (Marketing keeps `hw_mul`); compare
departments on % error next to MASE; Jev backend named explicitly and
model pinned (`resolve("jev:jev-1.14.0")`), with an assert on the
response's `model`
**Errors → lessons:** format check failed on hand-wrapped lines and stray
spaces; the `&&` chain stopped the commit, as designed; Claude's `axvline`
line was over 85 characters. `jevals.backend` → `backends` (check exports
with `dir()`); 422 "model Field required": jevals 0.1.4 (Sep) is older than
the API's required `model`, so compare a library's request with the
service's current docs; "Unknown model:  jev-1.14.0" (two spaces) came from
`f"jev: {...}"`, so read quoted values character by character (`repr()`);
pushed before the sessions commit
**Learned:** a simulation from the generator's own recipe tests "was it
luck?" directly; symmetry answers some questions without code (identical
departments → each has a 1 in 5 chance of being worst); leap years shift
YoY growth (Feb 2024 had 29 days); predictions made in chat first worked
(prediction 2 correct). Jev answers typed questions (Noul, Choice, Score)
with probabilities, in one cheap request; jevals autodetect would fall back
to an OpenAI LLM emulating Jev, so a smoke test must pin the real service
**Next:** 05 cell 1 reflection (Markdown); then cell 2 `ReviewState`
(prediction in chat first)

### 2026-12-11 (Fri, afternoon) — 04b §8 Marketing investigation (8a, 8b)
**Done:** 8a noise check (plain STL + YoY), note on the replaced first
version, reflection (f078c08, 3eb7be2); 8b per-origin numerator vs
denominator, chart (64829fd); title + 8b reflection pending
**Results:** Marketing is the calmest dept, not the noisiest (YoY log std
0.079 vs 0.081–0.095; plain STL resid 0.022); Total ~3× calmer (0.033).
8b: % error Mkt 0.079 ≈ Finance 0.077, but MASE scale as % of spend 0.072
vs 0.091–0.098 → MASE 1.13 vs 0.83. Bias −3.4%, 6 of 9 origins under,
worst at Dec 2025–Mar 2026; top-3 share 0.43. Cause: realized growth 2025
+5.4%, 2026 +10.7% (planted 8%): a slow year shrinks the yardstick and
HW learns a slow trend, so MASE double-counts one stretch of luck
**Decisions:** 8a measures spread with plain STL; robust kept as evidence
**Errors → lessons:** robust STL with 3 cycles zeroes 23–24 of 35
remainders (look at the chart, not just the table); month-on-month change
is mostly seasonality, so use YoY for noise; Claude checked the MASE
denominator on the full series, not the training windows the metric uses;
gate lines pasted unchained committed despite a failed format check
(trailing blank line again), so chain with `&&`; predictions skipped
twice, so the prediction is now its own step, asked in chat before code
**Learned:** MASE compares against how hard the series *was*, so a calm
history makes an ordinary miss look bad; `df[df[a] == df[b].map(d)]`
filters each row against its own lookup; a prediction can be a
low-confidence guess
**Next:** 8b chart title + cell 46 reflection (skeleton in chat), commit;
then 8c (prediction in chat first)

### 2026-12-10/11 (Thu–Fri) — weekend-lodging hint step 4; 04 skip guard
**Done:** 03 cell 9b hint report, Restart & Run All 03 (1fb2fb5); 04 cell 5
MLflow skip guard + tracking-URI assert, Restart & Run All 04 (926a692);
`scripts/cleanup_04_duplicate_runs.py` soft-deleted 8 duplicate 04 runs
(dry run first; kept the 12-05 pair) (540d1e4)
**Results:** 30 hints: 25 approve / 3 deny / 2 review; 25 = the 04g count;
golden master 237 / 62 / 31 and 10/10b anchors unchanged (59 caught, 0 FP,
9 missed reviews). 04g: the hint covers 6 of 6 false approvals at 24%
precision (19 legit weekend stays). Cell 5 skips both candidates; 5 runs
per candidate stored (8 duplicates); stored precision 0.818 = memory
**Decisions:** report in 9b, not cell 8; 04 re-runs idempotent per
`DATA_VERSION` with a stored-vs-memory precision check
**Errors → lessons:** `.dt` failed in 9b because CSV dates load as strings
in 03 (only the Pydantic `Claim` and 04's setup parse them), so check
`df.dtypes` before `.dt`/`.str`; ruff format failed on a blank line at the
end of cell 5 (12-06 lesson again); skipped predictions before the 9b run;
Claude put `#` comments in zsh commands (12-05 lesson), so they became
script arguments: no comments in commands, run one at a time
**Learned:** a skip guard needs a golden check or it hides stale data; a
24%-precision hint is a pointer, not a verdict (why option C sends it to
the agent); ruff counts notebook cells from 1, markdown included;
destructive scripts default to a dry run, assert before deleting, and read
back afterwards (a typo in a check fails safe)
**Next:** the Marketing investigation (worst MASE on most models)

### 2026-12-09 (Wed) — 04b gate closed; weekend-lodging hint (option C)
**Done:** 04b gate reflection Q1/Q2/Q5 + verdict, stray cell, ruff format
7a–7b (8405754); lint fixes (4764850); 7a `logged_runs` backtest-only
(7738a5f); typos 6b/7b (0781169); 04 Aside: what `contamination="auto"`
does and why (f2fef60). Weekend-lodging hint: `Hint` type (481a06b),
`check_weekend_lodging` + `HINT_RULES` (feb8072), `run_rules` `hints`
column (2ec3f1a). Step 4 (03 cell 8 hint report, re-run 03/04) open
**Results:** 101 tests pass; golden master unchanged 237 / 62 / 31; 25
rule-approved claims carry `weekend_lodging` = the 04g count (rule in
`src/` and 04 mask agree independently). 04b Restart & Run All clean
**Decisions:** Hint = third finding type, never passed to
`rule_decision`; weekend = expense_date Sat/Sun (04g definition, Friday
test pins it); hints cited in `policy_refs`/`details`
**Errors → lessons:** 7a assert failed on re-run because 7b's deploy run
shares the experiment + `data_version` tag, so a check that passes once
can fail when later cells add state, and Restart & Run All is the test;
yesterday's commit skipped lint, so run the full gate (`ruff format
--check && ruff check && pytest`) for every code commit; MASE > 1 means
errors > the in-sample seasonal-naive scale, not "lost to seasonal-naive";
bare `assert x` can't tell an expected None from a miss, so always
`== expected`; Markdown bullets need `- ` flush left, not `**` or a
4-space indent; new Terminal = venv not active (`pytest` not found)
**Learned:** contamination from the true prevalence leaks labels, so set
it from something known in production (capacity) or use a label-free
default; TDD red → green proves a test tests something; isort
order-by-type (CONSTANTS, Classes, functions)
**Next:** step 4: 03 cell 8 hint report, Restart & Run All 03 and 04,
commit; then Marketing investigation

### 2026-12-08 (Tue) — 04b 7a URI fix; 7b–7c model registry; gate
**Done:** 7a absolute tracking URI + assert, KeyError message, header
(7dcf4da); 7 backtest runs re-logged to root `mlflow.db`; stray
`notebooks/Users/mlflow.db` + 7 orphaned `mlruns/` folders deleted
(approved). 7b `SpendForecastModel` pyfunc registered as `spend_forecast`
v1 `@champion`; 7c registry load-back; gate reflection drafted
(7b, 7c, reflection not yet committed)
**Results:** v1 reproduces the 6b outlook exactly, in memory and from the
registry; input schema `['horizon']`; horizon > 3 refused; 7a line-up
unchanged (hw_log Total 0.467). Backtest forecasts start Dec 2025 → Aug
2026: November never forecast, December once (1 month ahead), so the
deployed Nov–Jan months are the least tested
**Decisions:** absolute URI asserted before writes; one pyfunc, horizon
cap 3, version tagged `data_version`, skip guard; class moves to `src` at
app stage
**Errors → lessons:** `sqlite://` + `/Users/...` = 3 slashes = relative
path → silent second DB, so assert the URI before any write; Claude
compared `ModelVersion.version` (int from SQLite, annotated str) with a
str, so normalize ID types and check what an API actually returns; the
browser port must match the `Uvicorn running on` line; IntelliCode is
deprecated (uninstall it)
**Learned:** tracking = what you tried, registry = what's deployed; aliases
let the app load `@champion` without knowing which models are inside;
check a model before registering it; an 80% band should miss ~1 month in
5, so alert on repeated same-side misses; cloudpickle carries the class,
not the environment
**Next:** finish + commit the 04b gate reflection; then "Before / at 05"
(04 gate markdown, weekend-lodging flag, Marketing)

### 2026-12-06 (Sun) — 04b 5f reconciliation; 7a MLflow backtest runs
**Done:** 5f top-down reconciliation + reflection, 5e blank line (7e0240e);
5e coherence check fixed (74d764b); `import mlflow` in 1a, 7a one MLflow
run per backtested model, 7 runs (b052604)
**Results:** 5f scale factor always < 1 (0.947–0.999, median 0.982); 0 of
5 depts pass: helps over-forecast depts (Eng 0.685 → 0.675, Sales 0.598 →
0.593, 6 of 9 wins), hurts under-forecast ones (Mkt 1.13 → 1.25, 2 of 9);
Operations bias +1.8% → −0.01% but MASE 0.50 → 0.60. 7a: hw_top_down Total
= hw_log 0.467 (as designed); champion line-up dept mean 0.748
**Decisions:** option A, no reconciliation; MLflow runs keyed by
`data_version` with a skip guard; backtest metrics, not holdout
**Errors → lessons:** `pd.DataFrameIndex` typo failed at `def` time (hints
are evaluated then on 3.12), so run `ruff check` before running a cell;
the 5e assert compared Total with itself and could never fail, so ask
"what bug would make this fail?"; cells must not end in a blank line;
close the notebook before `ruff format` or the autosave undoes it
**Learned:** one scale factor can't fix errors in opposite directions;
near-zero bias is not accuracy (signed errors cancel, MASE doesn't); an
experiment record answers "why this model?" without re-running
**Next:** 04b 7b: refit champions, log one pyfunc model, register
`spend_forecast@champion`; then 7c load-back golden check

### 2026-12-05 (Sat) — generator fix re-run; rules, leaf 12, cleanup
**Done:** generator fix committed (db94bde) + typo fixes (37fae3c, 96af8db);
Operations → hw_log (cd18806); ruff format notebooks (842b117) and the
79→85 backlog in src/tests/reference (34b32d8, 90 passed); archive excluded
from ruff (e33fe21); decisions logged (9006348); HGB leaf 12 + reflections
rewritten for the new data (19806f1, 1d95d62); 5e bottom-up Total
backtest + reflection, 6a sync assert (db5226b)
**Results:** Decembers now grow (11.4k → 11.9k → 12.3k); Dec 2026 forecast
$13.6k (+10.6% YoY), was $14.1k. Holdout Total hw_log 0.34. Backtest: HGB
leaf 12 beats leaf 5 ≥7/9 on 4 of 6 series; Operations hw_log/hw_mul tie.
5e bottom-up Total: mean MASE 0.39 (best) vs hw_log 0.47, but 4/9 wins;
big wins at Jan, Jul, Aug 2026 origins only
**Decisions:** champion rule (hw_log default; challenger needs lower MASE
and ≥7/9 wins); Operations hw_log; HGB leaf 12, not promoted; bottom-up
Total fails the rule, hw_log Total stays
**Errors → lessons:** recommended keeping leaf 5 without re-checking the
pre-set rule on new data; zsh treats `#` comments as arguments; pasted
reflections into the wrong cell, so read the rendered cell and its
neighbors; Claude guessed 5e wins came from December windows, but
the per-origin diffs showed otherwise, so check hypotheses before writing them up
**Learned:** set decision rules before looking, and re-check them when the
data changes; predict which outputs should move before re-running; a
formatter commit needs green tests; a mean can be carried by a few
windows, so pair it with a win count (skewed paired differences)
**Next:** 04b 5f proportional reconciliation, then cell 7 MLflow

### 2026-12-04 (Fri) — 04b cell 6 outlook; generator daily-history fix
**Done:** sessions log (bc07172); 04b 6a champions + backtest-error bands,
6b refit + 3-month outlook, 6c chart (6bfcbe6). Generator fix in progress
(uncommitted): 01 7a daily rows + leak check, 01b cell 2, 04b 1a/1b
**Results:** bands skewed by bias (Finance −2/+26%, Total −6/+10%); Total vs
dept sum ±1.5%. Dec 2026 forecast $14.1k vs flat actual Decembers ≈$12.25k
→ cause: seasonality keyed to `week_start` month leaked Nov 1.25 into Dec.
New 7a: 5,460 rows, 30 mid-week month starts no leak, +16.3% YoY, 1.08x
**Decisions:** champions; pooled bands; option A; daily history;
backtest bottom-up Total first
**Errors → lessons:** backtest held only one December forecast, so bands
said nothing about December; 01b's "observed Oct peak" was the same leak
**Learned:** intervals from backtest errors (conformal idea); boolean masks
`df[df[col] == x]`; calendar effects are real features of spend data
**Next:** 04b Restart & Run All on the new data

### 2026-12-02 (Wed) — housekeeping; 04b cell 5 backtest
**Done:** removed session backups, `sessions_2.md`, `gitignore.txt`;
`*.bak*` ignored (f5099e8). `sessions.md` restructured into daily summaries;
detail archived to `docs/sessions_archive.md`, appendix to `docs/reference.md`.
Confirmed `TYPESAFE_API_KEY` is in `.env`. 4e reflection; 5a–5c
rolling-origin backtest (9 origins × 3 mo); 5d min_samples_leaf grid
(ea6ce5c, a08ecba, 041c372, 8436078, 269cdc8)
**Results:** keep `month` (holdout overturned); hw_log default, hw_mul for
Marketing; leaf U-shape, best 12 (dept avg 0.842) but Total 0.45 → 0.53
**Decisions:** keep leaf 5; no max_iter tuning (selection bias); HW Total
safer than HGB bottom-up for the app
**Learned:** one holdout can pick the wrong model; wins of 4–5 of 9 = tie
**Next:** 04b cell 6 intervals + 3-month chart

### 2026-11-29/30 (Sun–Mon) — 04b Holt-Winters + HGB (Sessions 15–16)
**Done:** 2b–2c bias check + spend weighting; 3a–3c Holt-Winters (`hw_mul`,
`hw_log`); 4a–4e HGB growth model, recursive forecast, month ablation
(45cc2ba, 5e706a4, 8c91dc2)
**Results:** seasonal-naive under-forecasts every series (Total 5.7% ≈ a
year of growth). MASE hw_log/hw_mul/snaive Total 0.39/0.40/0.81. HGB beats
snaive on 4 of 6 but loses to HW on 5 of 6; dropping `month` improves all
5 depts (Mkt 0.71 best yet) but worsens Total (0.75 → 0.80)
**Errors → lessons:** positional-arg shift → use keywords; function read a
global instead of its parameter; fitted attributes end in `_` (`n_iter_`)
**Learned:** in-sample 0.0166 vs holdout = overfitting; an aggregate's error
depends on the direction of its parts' errors
**Next:** 4e reflection → cell 5 backtest

### 2026-11-27/28 (Fri–Sat) — 04 finished; 04b started (Sessions 12–14)
**Done:** 04 cells 4a–4h (evaluation, recall by type, rules overlap,
ablation, 20-seed check, catch curve), MLflow runs; generator weekend fix
(01 re-run, 03 unchanged); 04b cells 1–2 (load, monthly, STL, baselines)
(0641dee, 74396a9, 63d103b, 34722d4)
**Results:** 04 precision 81.8% / recall 32.9%; weekend share 0.14 → 0.48;
STL growth Total 1.071, Dec low / Nov high; seasonal-naive MASE Total 0.81
**Learned:** evaluate a model where it will run; asserts should check
cross-cell consistency, not hard-coded numbers
**Next:** 04b Holt-Winters

### 2026-11-26 (Thu) — 03 uses the package; 04 started (Session 11)
**Done:** 03 imports `expense_agent`; old rule cells retired; 04 cells 0–3
(7 features, IsolationForest, top-10% threshold) (3e2c79d, 6ec9613)
**Results:** 90 tests pass; 33 claims flagged; model mostly rediscovers rules

### 2026-11-24/25 (Tue–Wed) — rules moved into the package (Session 10)
**Done:** `models.py`, `rules.py`, `conftest.py`, `test_models.py` (15),
`test_rules.py` (56); ruff rules E, W, F, I, N, D, UP, B (562b905, 5371588,
ecbe966)
**Results:** package `run_rules` == notebook output on all 330 rows

### 2026-11-23 (Mon) — 03 review analysis, type hints, tests (Session 9)
**Done:** 10b review-reason table; 7c missing_purpose Flag; generic `Rule[F]`
type; ipytest suite 48 tests
**Results:** vague purpose: 9 approved, 3 reviewed for other reasons

### 2026-11-22 (Sun) — 03 escalation, cross-claim, scoring (Sessions 7–8)
**Done:** high_value / near_cap flags, duplicates, splits, `run_rules`,
cell 10 score vs labels
**Results:** 237 / 62 / 31; 59 of 82 caught; 0 FP; false approvals 7.3%

### 2026-11-20 (Fri) — 01b closed; 03 cells 1–6b (Session 6)
**Done:** 01b findings; `policy.yaml` gains `policy_ref` + `keywords`;
03 models, late / receipt / caps / class / mileage / prohibited hints
**Results:** single-claim rules: 49 violations, no overlap

### 2026-11-19 (Thu) — 01b sections 0–6 (Session 5)
**Done:** helpers moved to `src/expense_agent/` with tests; profile, stats,
distributions, time patterns, label-aware view, chi-square
**Results:** violations 25% of claims, 46% of dollars; department chi2
p = 0.424 (no evidence)

### 2026-11-18 (Wed) — 01 complete; analytics plan (Session 4)
**Done:** 6d export, 6e validation, 7a spend history; plan change for
01b / 04b / app analytics
**Results:** 330 claims, 24.8% out of policy; 780 weekly history rows

### 2026-11-16/17 (Mon–Tue) — 01 cells 2–6c (Session 3)
**Done:** employees, helpers, clean items, report builders, violation
planner + injectors, review cases

### 2026-11-14 (Sat) — Step 0 + 01 started (Session 2)
**Done:** uv project, deps, `.gitignore`, `00_setup` passes (keys, Langfuse
auth, both models OK, 2 traces); 01 cell 1

### 2026-11-13 (Fri) — planning (Session 1)
**Done:** goal, stack, additions A–F, architecture, policy v1, reference
dataset (328 claims, 25.0%)
