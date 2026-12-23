## Yassine — Generative AI Engineer
**Create virtual environment and install dependencies**


![Create virtual environment and install dependencies](../docs/yassine/createVenvAndInstallDependencies.png)


**Sending a prompt to the Ollama model:**

![Sending a question to the Ollama model](../docs/yassine/askAquestionsForollamaModelQwen4b.png)

**Model response:**

![Ollama model response](../docs/yassine/theModelThingAndRespond.png)

**Testing Ollama integration with Python:**

![Ollama model test](../docs/yassine/testollamamodel.png)

**Testing Pdf information extraction:**

![pdf information extraction](../docs/yassine/testPdfInformationExtraction.png)


**Testing Chunking mvp:**

![Testing Chunking mvp](../docs/yassine/test_chunkingMvp.png)


**Testing embedding:**

![Testing embedding:](../docs/yassine/test_chunkingMvp.png)


**Testing VectorStroe:**

![Testing VectorStroe:](../docs/yassine/test_vectorStore.png)



**Testing retriever:**

![Testing retriever:](../docs/yassine/test_retriever.png)


**Testing agentsSchemas:**

![Testing agentsSchemas:](../docs/yassine/test_agentsSchemas.png)


**Testing knowledgeAgent:**

![Testing knowledgeAgent:](../docs/yassine/test_knowledgeAgent.png)


**Testing TeacherAgent:**

![Testing TeacherAgent:](../docs/yassine/test_teacherAgent.png)

**Testing SupervisorAgent:**

![Testing SupervisorAgent:](../docs/yassine/test_supervisorAgent.png)


**Testing langGraphWorkflow:**

![Testing langGraphWorkflow:](../docs/yassine/test_langGraphWorkflow.png)


**Testing exerciseGenerator:**

![Testing exerciseGenerator:](../docs/yassine/test_exerciseGenerator.png)


## Improved Exercise Generator

The exercise generator now validates the LLM output before returning it to the
workflow. The validation checks:

- required pedagogical fields;
- consistency between the requested concept and difficulty;
- mathematical validity of the generated equation with SymPy;
- existence of a usable solution;
- rejection of the original equation when a new exercise is requested.

The JSON prompt is also formatted without interpreting the JSON braces as
template variables.

The dedicated tests are executed with:

```powershell
python -m pytest tests/test_exerciseGenerator.py -q
```

![Improved exercise generator test](../docs/anass/test_exerciseGenerator_Amelioré.png)

### P2 validation evidence

The following captures document the Agentic AI validation performed locally
with Ollama and the compiled LangGraph workflow. They are evidence of the
corresponding execution paths; unit and integration assertions remain the
authoritative validation mechanism.

#### Supervisor Agent - intent routing

The Supervisor classifies five representative requests and selects the
required agents. The evaluation request correctly sets
`requires_math_verification` to `true`.

![Supervisor Agent intent routing](../docs/anass/test_supervisorAgent.png)

#### Teacher Agent - structured pedagogical response

The Teacher returns a structured response containing the explanation, teaching
steps, sources, key takeaway and next action.

![Teacher Agent structured response](../docs/anass/test_teacherAgent.png)

#### LangGraph - explanation path without RAG

This execution demonstrates the `Supervisor -> Teacher` path with the RAG
agent not configured. The workflow continues with an empty document context
and returns a structured Teacher explanation.

![LangGraph explanation path without RAG](../docs/anass/test_LangGraph.png)

#### LangGraph - mathematical evaluation path

This execution demonstrates the evaluation path with Assessment, Adaptive
Learning, Progress and Teacher. The answer `x = 4` is verified as correct for
`2*x + 6 = 14`.

![LangGraph mathematical evaluation path](../docs/anass/test_LanGraph2.png)

#### End-to-end evaluation result

This capture shows the complete real Ollama evaluation command and the
structured state returned by LangGraph, including the assessment, mastery,
adaptive decision, progress record and Teacher explanation.

![Complete agentic evaluation workflow](../docs/anass/test_evaluation_workflow_runs_all_agentic_nodes.png)

### RAG and P2/P3 integration validation

These captures show the RAG chunking test run and the manual progression from
the P2 workflow API to the P3-integrated API and frontend. The API captures are
manual integration evidence; they are distinct from the automated test results.

#### Targeted workflow and RAG tests

The captured run reports 30 passing tests across the workflow API, routing,
end-to-end workflow and RAG chunking suites.

![Targeted workflow and RAG tests](../docs/anass/test_rag_chunking.png)

#### P2 workflow API with RAG

The direct `POST /workflow/run` call returns the workflow state, including
retrieved course documents and the Teacher response.

![P2 workflow API with RAG](../docs/anass/test_integration_end-to-end_P2.png)

#### P3 API integrated with P2 and RAG

The `POST /api/chat` response demonstrates the P3-to-P2 integration and
includes the answer steps and RAG source.

![P3 API integrated with P2 and RAG](../docs/anass/test_integration_end-to-end_P2_P3_RAG_API.png)

#### Frontend chat response

The Angular capture shows the integrated chat displaying the P2-backed answer
steps.

![Frontend chat with P2 response](../docs/anass/test_integration_end-to-end_P2_P3.png)


## Agentic AI - Assessment increment

This module contains the Supervisor, Knowledge, Teacher and LangGraph prototype
described above. The first implementation increment for the `anass_P2_agentic`
branch adds deterministic mathematical assessment without changing the existing
agents or the LangGraph workflow.

### Current architecture

```text
equation + student answer
          |
          v
    AssessmentAgent
          |
          v
       SymPy
          |
          v
assessment result
```

The Assessment Agent is intentionally independent from Ollama. The language
model must not be responsible for deciding whether a mathematical answer is
correct.

### New contracts

The contracts are defined in `app/core/schemas.py`:

- `AssessmentRequest`: equation, student answer and expected skill.
- `MathVerification`: parsed equation, solutions and verification status.
- `AssessmentResult`: status, score, correct solution, error type, feedback and
  evaluated skill.

The existing contracts remain unchanged:

- `SupervisorDecision`
- `TeacherResponse`
- `ExerciseRequest`
- `GeneratedExercise`
- `SourceReference`
- `TeachingStep`

### AssessmentAgent behavior

`app/agents/assessment_agent.py` exposes:

- `verify_equation(equation)`: parses and solves one equation with SymPy.
- `assess(request)`: compares the learner answer with the symbolic solution.

Supported first-version outcomes:

| Status | Meaning |
| --- | --- |
| `correct` | The learner answer is symbolically equivalent to the solution. |
| `incorrect` | The equation is valid but the answer is wrong. |
| `ungradable` | The answer is empty or cannot be parsed. |
| `invalid_equation` | The equation cannot be evaluated. |

The first version supports a single variable `x`, accepts answers such as
`x = 4` and `4`, and compares symbolic values instead of relying only on
string equality.

### Dependency

SymPy is now listed in `requirements.txt` because mathematical verification is
performed locally and deterministically.

Install or update dependencies from this directory:

```powershell
python -m pip install -r requirements.txt
```

### Targeted tests

The Assessment Agent tests are in `tests/test_assessment_agent.py`:

```powershell
pytest tests/test_assessment_agent.py -q
```

The tests cover:

- correct answer `x = 4`;
- equivalent answer `4`;
- wrong answer `x = 5`;
- empty answer;
- invalid equation.

### Current limitations

This increment does not yet:

- add an Assessment node to `app/graph/workflow.py`;
- modify `TeacherState`;
- persist scores in the P3 database;
- calculate mastery by skill;
- expose the graph through FastAPI;
- connect the result to Angular or the avatar;
- classify detailed pedagogical mistakes such as sign or transposition errors.

These are deliberately separate increments so that the deterministic
assessment contract can be validated before changing the existing graph.

### Next implementation steps

1. Run the targeted Assessment tests in the configured Python environment.
2. Add optional assessment fields to `TeacherState`. **Completed:** the state
   now carries student answer, skill, assessment, mastery, adaptive decision
   and structured error data while preserving all existing fields.
3. Add an Assessment node and the `evaluate_answer` route to LangGraph.
   **In progress:** `evaluate_answer` now routes to `assessment`, and the node
   writes `assessment` plus `verified_solution` into the shared state. Progress
   database persistence remains a separate step. Assessment now transitions
   through the deterministic adaptive policy and emits a P3-compatible
   `ProgressRecord` before Teacher; the policy updates skill history, mastery
   level and next difficulty in the shared state.
4. Connect the result to the P3 `Progress` model.
5. Add the skill-based adaptive learning policy.
6. Expose the complete learning turn through FastAPI.

The exercise generation path is now connected: `generate_exercise` builds an
`ExerciseRequest`, calls `ExerciseGenerator`, and returns a structured
`GeneratedExercise`. Ollama failures are returned as a structured workflow
error instead of the previous `pending` placeholder.

### RAG integration boundary

The LangGraph workflow does not instantiate Qdrant, embeddings or document
retrieval. The RAG implementation is injected through
`configure_knowledge_agent(agent)`. The injected object only needs a
`retrieve_knowledge(question)` method returning the existing shape:

```python
{
    "found": True,
    "documents": [...],
    "message": ""
}
```

If no RAG agent is configured, the graph continues with an empty document
context and exposes `knowledge_agent_not_configured` in the state. This keeps
the Agentic workflow testable and lets the RAG implementation evolve
independently.

The Supervisor decision is also used for routing: `required_agents` determines
whether an explanation goes through Knowledge or directly to Teacher. The
workflow therefore treats the Supervisor as the orchestration authority rather
than hard-coding Knowledge for every explanation.

When `requires_math_verification` is true, the workflow routes to Assessment
before Teacher. Supervisor LLM, invalid JSON and unauthorized-agent failures
are converted into a structured terminal error state.

The other workflow nodes also return structured error data: Knowledge, Teacher,
Assessment, Adaptive Learning and Progress do not expose raw exceptions to the
graph caller.

All P2 agents can also be injected with `configure_agentic_agents(...)`:

- `SupervisorAgent`
- `TeacherAgent`
- `AssessmentAgent`
- `ExerciseGenerator`

This keeps the compiled LangGraph stable while allowing tests and application
bootstrap code to provide alternate implementations.

End-to-end LangGraph tests are in `tests/test_workflow_end_to_end.py`. They
execute the compiled graph with injected test agents and validate both the
direct Teacher path and the complete evaluation path without Ollama or a real
RAG backend.

**End-to-end workflow test result:**

![End-to-end LangGraph workflow tests](../docs/anass/test_workflow_end_to_end.png)


## RAG improvement and handoff to LangGraph

The RAG module has been hardened so it can be injected into the LangGraph
workflow without changing the workflow code.

### What was improved

- **Configuration and paths**: project paths are resolved from
  `generative-ai/` (`PROJECT_ROOT`), so ingestion and retrieval no longer
  depend on the current working directory.
- **Shared embedding model**: `get_embedding_service()` loads
  `intfloat/multilingual-e5-small` once and shares it between `VectorStore`
  and `KnowledgeRetriever`.
- **PDF text normalization**: Unicode mathematical letters extracted from PDFs
  (for example `𝑥`) are normalized with NFKC (`x`).
- **Robust chunking**: fixed the duplicated final sliding-window chunk and
  added a deterministic `chunk_index` metadata field to every chunk.
- **Idempotent ingestion**: point IDs are deterministic (UUID5) and chunks are
  replaced per source, so re-running ingestion does not create duplicates.
  Course metadata (`title`, `concept`, `level`, `language`) comes from
  `data/courses/metadata/sources.json`.
- **Relevance filtering**: retrieval applies a configurable score threshold
  (`RAG_SCORE_THRESHOLD`, default `0.81`), removes duplicate chunk texts,
  ignores blank questions and returns clean `found=false` responses when no
  source is relevant.
- **Stable contract**: `KnowledgeAgent.retrieve_knowledge(question)` always
  returns a dictionary compatible with `KnowledgeDocument`:

```json
{
  "found": true,
  "documents": [
    {
      "text": "...",
      "source": "equations_first_degree.pdf",
      "page": 1,
      "score": 0.8752
    }
  ],
  "message": ""
}
```

### Commands (run from `generative-ai/`)

Rebuild the local Qdrant collection from the course PDFs:

```powershell
python -m app.knowledge.ingestion --reset
```

Evaluate retrieval on the French question set:

```powershell
python -m app.knowledge.evaluation
```

Run the RAG test suite:

```powershell
python -m pytest tests/test_rag_foundation.py tests/test_rag_chunking.py tests/test_rag_ingestion.py tests/test_rag_retrieval.py tests/test_rag_evaluation.py -q
```

If the Hugging Face model is already cached and the machine is offline, set
`HF_HUB_OFFLINE=1` before running the commands above.

### Current local results

- Indexed corpus: 3 PDF documents, 16 pages, 18 chunks.
- Golden set: 11 French questions (9 answerable, 2 out-of-domain).
- Hit rate: `1.0`, MRR: `1.0`, false positive rate: `0.0`.

### Integration guide for the LangGraph workflow

The workflow API configures the RAG agent once during application startup;
the LangGraph definition does not instantiate Qdrant or the embedding model.
Run the API from `generative-ai/`:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8002
```

The `POST /workflow/run` endpoint accepts the LangGraph state as JSON and
returns the final state. This matches the P3 HTTP client defaults
(`P2_BASE_URL=http://127.0.0.1:8002`,
`P2_WORKFLOW_PATH=/workflow/run`). Index the course PDFs first with
`python -m app.knowledge.ingestion` when the local Qdrant collection is empty.

The lifecycle closes the local Qdrant client when the API shuts down. The
embedding model is loaded once and shared by the retriever and vector store.

The RAG agent still uses the `configure_knowledge_agent(agent)` boundary, which
keeps retrieval independent from the graph:

```python
from app.agents.knowledge_agent import KnowledgeAgent
from app.graph.workflow import configure_knowledge_agent

configure_knowledge_agent(KnowledgeAgent())
```

Notes:

- Configure the agent once during startup, not for every request, because it
  holds the embedding model and Qdrant local client.
- The workflow calls `retrieve_knowledge(question)` with a single string
  argument.
- Errors during retrieval are raised to the workflow, which already converts
  them into a structured `knowledge_agent_failed` error state.
- Requests must include a non-empty `question`.
