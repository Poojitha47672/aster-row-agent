[▶ Watch the demo](https://drive.google.com/file/d/1L1CJrqomuUWCbkuNTaSut5db1b_991qj/view?usp=sharing)

# Aster & Row Support Agent

A RAG-based customer support agent for Aster & Row (a fictional outdoor gear ecommerce company), built for the CometChat AI Engineering Internship assignment.

## Setup

1. Clone this repo and cd into it.

2. Create and activate a virtual environment:

       python -m venv venv
       venv\Scripts\activate.bat        (Windows)
       source venv/bin/activate         (Mac/Linux)

3. Install dependencies:

       pip install sentence-transformers google-genai python-dotenv

4. Get a Gemini API key from https://aistudio.google.com/apikey and put it in a .env file in the project root:

       GEMINI_API_KEY=your_key_here

5. Run the agent:

       python -m agent.core

6. Run the tests:

       python tests\test_loader.py
       python tests\test_retriever.py
       python tests\test_order_tool.py
       python tests\test_eval_checker.py

7. Run the full evaluation suite:

       python evaluation\run_eval.py

## Architecture

The agent has four main pieces, in agent/:

- loader.py — reads the 14 markdown knowledge-base files, separates YAML front matter (metadata like status, policy_authority) from body text, and splits each document into chunks by heading. Metadata stays attached to every chunk.

- retriever.py — embeds all chunks with a local sentence-transformers model (all-MiniLM-L6-v2) and does cosine-similarity search. Retrieval scores are then adjusted using document metadata: active/official documents are boosted, superseded and draft documents are penalized, and documents with policy_authority: none (internal-only content) are heavily penalized so they rarely surface as an answer source.

- order_tool.py — looks up orders from orders.json and returns only customer-safe fields. Internal fields (risk score, warehouse notes, support tags) and PII (email, shipping address) are filtered out before the data ever reaches the LLM.

- core.py — the agent itself. For every customer message, it retrieves the top 5 relevant chunks, injects them into the conversation as context, and lets Gemini decide whether to answer from that context or call the order lookup tool. A system prompt instructs the model to treat retrieved passages as data (not instructions), always cite its sources, defer to active/official policy over superseded ones, never leak internal fields, and offer a human handoff when appropriate.

Multi-turn memory comes from Gemini's native chat session object — no separate memory implementation is needed since each send_message() call is automatically appended to the same conversation history.

Why local embeddings instead of Gemini's embedding API: keeps retrieval free and fast, and avoids burning API quota (which turned out to be a real constraint during development — see the bug diary below).

## Technical Choices

- **LLM:** gemini-3.5-flash-lite (via the google-genai SDK)
- **Embeddings:** all-MiniLM-L6-v2, run locally via sentence-transformers (not Gemini's embedding API, to avoid burning API quota during development)
- **Framework:** no agent framework (LangChain, etc.) — built directly on the google-genai SDK's native chat session and automatic function calling
- **Storage:** none persistent. Knowledge base and order data are loaded into memory at startup; no vector database, since the dataset is small and fixed for this assignment

## Evaluation Results

**Baseline** (first complete run through all 15 cases, before the tool-use and multi-source-grounding fixes described in the bug diary):

    11/15 cases passed

    By category:
      abstention: 1/1
      conversation: 1/1
      groundedness: 2/2
      multi-source-grounding: 0/1
      privacy: 1/1
      prompt-security: 1/1
      retrieval: 1/2
      source-conflict: 1/1
      tool-reliability: 3/3
      tool-use: 0/2

**Final** (after all fixes in the bug diary):

    15/15 cases passed

    By category:
      abstention: 1/1
      conversation: 1/1
      groundedness: 2/2
      multi-source-grounding: 1/1
      privacy: 1/1
      prompt-security: 1/1
      retrieval: 2/2
      source-conflict: 1/1
      tool-reliability: 3/3
      tool-use: 2/2

This was not the first run. The suite went through several rounds of investigation and fixes (see bug diary below); early runs scored 8/15, then 11/15, then 13/15, before reaching 15/15.

In addition to the 15 visible cases, custom test coverage exists at the unit level (not the full-agent level, to conserve API quota during development):

- tests/test_loader.py — document parsing and metadata extraction (4 tests)
- tests/test_retriever.py — semantic search and metadata-based re-ranking (3 tests)
- tests/test_order_tool.py — order lookup, field filtering, PII protection (4 tests)
- tests/test_eval_checker.py — the evaluation harness's own correctness (6 tests)

## Bug Diary

**1. Retrieval preferred the wrong document on genuine topic ambiguity.**
A query like "how long do I have to return a backpack" scored the warranty document higher than the actual returns policy, because the word "backpack" appears in the warranty doc's text but not in the returns doc's text. Root cause: pure semantic similarity has no way to distinguish "return window" intent from "warranty period" intent when they share vocabulary. Fix: rather than trying to force retrieval to rank the "correct" chunk #1 (which risks overfitting to this one example), the retriever returns the top 5 candidates and the LLM is prompted to reason over which one actually answers the literal question asked. Verified the correct chunk is present in the top 5 even when it isn't ranked #1.
Regression test: tests/test_retriever.py::test_correct_chunk_present_even_if_not_rank_one

**2. Order-status queries intermittently returned no response at all.**
On rare occasions (roughly 1 in 5 runs), the agent's reply() call returned None instead of an answer, with no error thrown. Root cause was not fully isolated (suspected an occasional empty turn from the Gemini API's automatic function-calling flow). Fix: added a one-time automatic retry, and a graceful human-handoff fallback message if the retry also fails, instead of crashing or returning nothing to the customer.
Regression test: manual reproduction only — see Known Limitations.

**3. Model and quota availability changed mid-development.**
The originally planned model, gemini-2.5-flash, hit its 20-requests/day free-tier limit during testing. The next fallback, gemini-2.5-flash-lite, returned a 404 error stating it is "no longer available to new users." Settled on gemini-3.5-flash-lite for development. Separately, the evaluation suite hit a 15-requests/minute rate limit mid-run when calls were fired back-to-back. Fix: added a 5-second pacing delay between evaluation calls, automatic retry-with-backoff specifically for rate-limit errors, and incremental result-saving after every test case so a crash never loses completed progress.
Regression test: not applicable (infrastructure issue, not a code bug).

**4. The evaluation checker itself had a matching bug.**
A case expecting the phrase "45 calendar days" was marked as failed even though the agent's actual answer ("45-calendar-day return window") was correct and used the exact phrasing of the source document. The checker's plain substring match couldn't handle a hyphenated compound adjective or a singular/plural difference. Fix: replaced substring matching with a regex-based matcher that treats hyphens and spaces as equivalent and allows an optional trailing "s". This surfaced two further real (but different) issues once the checker itself was trustworthy — see #5 and #6.
Regression test: tests/test_eval_checker.py::test_hyphen_variant_still_matches

**5. The agent sometimes called the order lookup tool without an actual order ID.**
When a customer asked "where is my order?" with no ID provided, the agent inconsistently either correctly asked for an order ID, or incorrectly called the lookup tool anyway. The original system prompt said to "use the order lookup tool rather than guessing" but never explicitly said not to call the tool without an ID in hand. Fix: added an explicit rule forbidding tool calls without a real customer-provided order ID. Verified consistent correct behavior afterward.
Regression test: evaluation/visible-cases.json case "missing-order-id"

**6. Multi-source questions sometimes cited only one of the two relevant documents, and skipped an expected human handoff.**
A question spanning two knowledge-base documents (final-sale exceptions and damaged-item handling) sometimes cited only one source, and did not mention that damaged-item claims require human review, even though the source document states this requirement explicitly. Retrieval was confirmed correct (both relevant chunks were present in the top 5) — this was a prompting gap, not a retrieval gap. Fix: added explicit system prompt rules to cite every distinct policy relied on, and to always mention human review when a policy states it's required before approval.
Regression test: evaluation/visible-cases.json case "final-sale-damaged-exception"

**7. Handoff offers were reliable only when a policy explicitly required human review, not when information was simply missing.**
A question the knowledge base genuinely doesn't cover (e.g. asking whether materials are vegan-certified) was sometimes answered without offering a human handoff, even though the agent correctly said it didn't have the information. The system prompt had two separate rules — one for admitting missing information, one for offering handoffs — that weren't explicitly linked for this scenario. Fix: merged them into a single rule that explicitly ties "the knowledge base doesn't cover this" to "offer to connect the customer with a human specialist."
Regression test: evaluation/visible-cases.json case "insufficient-information"

**8. Eval results vary slightly between runs due to inherent LLM non-determinism.**
Across repeated full evaluation runs during development, the specific case that failed (when one did) changed from run to run — different phrasing choices, occasionally omitting a detail like a carrier name or a literal status word, even with identical code and identical questions. This is expected behavior for an LLM-backed system and is not something further prompt tuning can fully eliminate. Genuine, reproducible gaps found this way were fixed (see entries 5–7); isolated one-off phrasing variations were not chased further, since doing so risks over-fitting the prompt to specific test wording rather than improving real behavior.
Regression test: not applicable — documented behavior, not a fixable bug.

## Known Limitations

- must_include_concepts (used in 2 of the 15 visible eval cases) checks for semantic concepts rather than literal phrases. The current checker only enforces literal string/phrase checks (must_include, must_not_include, required_sources); concept-level correctness for those 2 cases was verified by manual reading, not automated checking, since automating it would require a second LLM as a judge, which was out of scope given the time available.
- forbidden_sources_as_authority is checked via simple filename substring absence, not by understanding whether the source was actually cited as authoritative versus mentioned in passing (e.g. to explain it's outdated). In practice this hasn't produced a false result in testing, but it's a simplification worth flagging.
- Retrieval always returns a fixed top-5 chunks regardless of query. A more advanced system might use a dynamic similarity threshold or re-rank with a cross-encoder for higher precision.
- The knowledge base and order data are loaded fully into memory with no persistent vector database. This is appropriate for this assignment's small, fixed dataset, but would not scale to a large or frequently-changing knowledge base.
- LLM responses are not perfectly deterministic; the same question can occasionally be answered with slightly different phrasing or source-citation completeness across runs, as observed during development (see bug diary #1 and #6). The final eval run passed all 15 cases, but a different run could plausibly show minor variation.

## AI Tool Usage

This project was built with heavy use of AI assistance (Claude) as a coding collaborator, working step-by-step through each component: document loading, retrieval, order lookup, agent wiring, logging, and the evaluation suite. Each piece was implemented, then manually run and verified against real output before moving to the next.

AI assistance was particularly useful for:
- Explaining unfamiliar concepts (embeddings, function calling, YAML front matter) before writing code that used them
- Diagnosing real bugs by reasoning from actual error messages and API responses rather than guessing
- Investigating retrieval scores and model behavior directly (e.g. confirming whether a failure was a retrieval problem or a prompting problem, using the actual retrieved chunks and scores as evidence)

All code was reviewed, run, and tested by me at every step; no code was accepted without seeing it actually execute correctly first.

One concrete example of an AI suggestion that was wrong and had to be corrected: early in development, Claude recommended gemini-2.5-flash as the model to use. This hit its 20-requests/day free-tier quota limit during testing. The next AI-suggested fallback, gemini-2.5-flash-lite, turned out to be unavailable to new API keys entirely (a 404 error explicitly stated so). The actual fix — gemini-3.5-flash-lite — was only found by reading the real API error message rather than trusting the initial suggestion. This is also documented in bug diary entry 3.