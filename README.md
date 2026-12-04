# EasySudoku

EasySudoku is a solver-verified, step-by-step Sudoku tutor for learners who want to understand the next move instead of receiving a finished grid. A user can upload a puzzle photo or enter givens manually; local OCR extracts the board, human-readable rules explain approachable deductions, and Z3 verifies harder eliminations. Runtime answers are produced by deterministic Sudoku rules and an SMT solver—not by an LLM guessing a move.

中文简介：EasySudoku 是一个支持拍照识别、中英文讲解与历史回放的可解释数独导师。它优先展示符合人类思路的规则，并以 Z3 作为复杂局面的验证后盾。

Use the [web tutor](https://easysudoku.onrender.com/) or [install the Tutor Skill and local MCP](#install-the-tutor-skill-and-local-mcp).

## Why it exists

Most Sudoku apps optimize for completing a puzzle. EasySudoku is designed for people learning how to solve one: it exposes candidates, identifies the target cell, explains why a value is forced, records each step, and lets the learner replay the reasoning. It deliberately separates OCR confidence from solver correctness—the recognized givens remain editable before confirmation.

## Features

- Local image recognition with OpenCV perspective correction and an ONNX digit model; no external OCR API.
- Human rules first: Hidden Single and Naked Pair, with Z3 UNSAT Core verification as the general fallback.
- Brief, Teaching, and Technical explanation modes in Simplified Chinese and English.
- Candidate display, cell hints, step history, back/forward replay, and refresh restoration.
- Responsive Vue 3 interface for desktop and mobile.
- Structured API errors, bounded uploads, health/version endpoints, and explicit production frontend checks.
- A reproducible synthetic demo fixture, automated Python/API/Playwright verification, and CI-verified production image and container-health checks.

## Quick start

Requirements: Python 3.10+ and Node.js 22+ with npm.

```bash
python -m venv venv

# Linux / macOS
source venv/bin/activate
# Windows PowerShell
# .\venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
cd frontend
npm ci
npm run build
cd ..
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. The repository also provides `run.sh` and `run.bat` for local setup.

### Fixed demonstration puzzle

Click **Load demo puzzle / 加载演示题目** in the app, or upload `examples/demo_sudoku.png`. The PNG is deterministically generated from `examples/demo_grid.json`; it validates the clean integration path but is not evidence of real-photo OCR accuracy.

### Docker

```bash
docker build -t easysudoku .
docker run --rm -p 8000:8000 easysudoku
```

The production image builds the Vue app with `npm ci`, runs FastAPI as a non-root user, and exposes a `/health` Docker health check. A missing Vue build is a startup-facing `503` response unless legacy mode is explicitly enabled with `ALLOW_LEGACY_FRONTEND=1`.

## How the product works

1. Choose Chinese or English.
2. Upload a puzzle image, load the fixed demo, or type givens manually.
3. Review and correct OCR output, then confirm the givens.
4. Select a cell for candidates or request the next deduction.
5. Change explanation depth and replay the history.
6. Refresh to restore the board, history, language, mode, and uploaded preview.

## Architecture

```mermaid
flowchart LR
    A["Image upload or manual givens"] --> B["Local OpenCV + ONNX OCR"]
    B --> C["Editable 9×9 board"]
    C --> D["Candidate analysis"]
    D --> E["Human rules: Hidden Single / Naked Pair"]
    E --> F["Z3 SMT + UNSAT Core fallback"]
    F --> G["Structured deduction step"]
    G --> H["Vue i18n explanations"]
    H --> I["History + browser persistence"]
```

The solver pipeline is layered: Python bitmask prechecks remove direct row/column/box conflicts; human rules find teachable moves; Z3 verifies the remaining forced values. The frontend renders structured fields such as `rule_type`, `target_cell`, `candidate_changes`, and `verification_type`, instead of relying on an LLM-generated explanation.

See [architecture details](docs/architecture.md) for trust boundaries and deployment behavior.

## OCR Model Provenance

The bundled [`models/sudoku_chars74k.onnx`](models/sudoku_chars74k.onnx) is an
author-trained 10-class digit model, not a downloaded third-party pretrained
model. The EasySudoku project author trained and exported it from Chars74K digit
data using a modified training workflow initially based on Karnika Kapoor's
Kaggle Notebook, [*Sudoku Solutions From Image: Computer
Vision*](https://www.kaggle.com/code/karnikakapoor/sudoku-solutions-from-image-computer-vision).

The Notebook page did not display an explicit software license when checked on
2026-07-21, so EasySudoku does not describe it as Apache-2.0 or MIT. The raw
Chars74K images are not redistributed in this repository. Chars74K should be
acknowledged by citing T. E. de Campos, B. R. Babu, and M. Varma, “Character
Recognition in Natural Images,” VISAPP 2009; see the [official dataset
page](https://teodecampos.github.io/chars74k/) and [publication
record](https://www.microsoft.com/en-us/research/publication/character-recognition-in-natural-images/).

The repository's MIT License applies only to original EasySudoku code. Neither
the Kaggle Notebook, Chars74K, nor the author-trained ONNX artifact is described
by this project as MIT- or Apache-2.0-licensed. The repository does not contain
the original Chars74K images. Full
attribution, licensing caveats, and model details are recorded in
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and the
[`models/MODEL_CARD.md`](models/MODEL_CARD.md).

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Frontend and OCR resource readiness |
| `GET` | `/version` | Sanitized application version and optional commit |
| `POST` | `/upload` | Bounded image upload to a 9×9 recognized grid |
| `POST` | `/next-step` | Next deduction plus structured step and compatibility fields |
| `POST` | `/hint-cell` | Candidates and eliminations for one cell |
| `POST` | `/solve` | Deterministic complete solution, if one exists |

## Verification

```bash
source venv312/bin/activate
python test_phase1.py
python test_phase2.py
python test_phase3.py
python test_demo.py
python test_api.py

./scripts/npm-safe.sh --prefix frontend run type-check
./scripts/npm-safe.sh --prefix frontend run build

# Start FastAPI first, then:
cd frontend
EASYSUDOKU_BASE_URL=http://127.0.0.1:8000 npm run test:smoke
```

The current checked-in evaluation records only commands actually run. Real-photo OCR accuracy, latency percentiles, and a real-world sample count remain unmeasured for this submission; see [evaluation](docs/evaluation.md).

## Build Week

The following nine commits cover the original Build Week submission:

- Before Build Week (4 commits, `8e8e856` through `639f9da`, 2026-05-26 to 2026-05-27): FastAPI/HTML prototype, Z3 and UNSAT Core solver, basic human rules, OpenCV/ONNX OCR, launch scripts, and an initial Docker setup.
- Build Week (4 commits: `171a34c`, `8ee8689`, `b621577`, and `915a61c`, 2026-07-17 to 2026-07-18): Vue 3/TypeScript responsive UI, bilingual structured explanations, MIT License, candidate/history/persistence flows, expanded Playwright coverage, production API hardening, reproducible demo assets, CI production-container verification, and submission documentation.
- Final public-release cleanup (1 commit, 2026-07-21): synchronized repository status, completed the GPT-5.6 contribution audit, added OCR model provenance, and removed internal process artifacts from the tracked tree.

The detailed evidence table is in [docs/build_week.md](docs/build_week.md).

## Human decisions and Codex contributions

### Human decisions

- Product direction: teach the next logically justified move rather than reveal only a full answer.
- Trust model: deterministic human rules and Z3 verification own runtime correctness; OCR output is reviewable.
- Architecture and scope: local OCR, structured bilingual explanations, browser-side history/persistence, and preservation of the existing solver core.
- Submission constraints: do not invent metrics, links, contribution records, or external-platform status.

### Codex contributions

Codex GPT-5.6 sol completed the Build Week repository audit; Vue/FastAPI hardening; structured bilingual step integration; fixed demo fixtures; API and Playwright test expansion; persistence-race fix; Docker/CI configuration; documentation; and the recorded local test runs. Its historical solver-module changes added structured response metadata around the existing deterministic rules and Z3 fallback rather than replacing their algorithms.

The project author made the product, trust-model, architecture, scope, and submission-claim decisions and remains responsible for review, licensing, deployment, and submission. The completed contribution audit is in [docs/gpt56_contribution_audit.md](docs/gpt56_contribution_audit.md). No Codex Session ID is published until the project author verifies the correct value.

## Original Build Week submission status

- At submission time, no live demo URL was published. The repository now lists [the Render service](https://easysudoku.onrender.com/).
- Three-minute walkthrough: [docs/demo_script.md](docs/demo_script.md)

The repository is public and includes an MIT License. Recorded GitHub Actions run [29636708583](https://github.com/Napabana/EasySudoku/actions/runs/29636708583) verified the production image build, container health, `/health`, and Vue root page for implementation commit `915a61c`. Later repository-hygiene documentation does not change the verified runtime implementation. The original submission did not include a full local Docker run. Current acceptance results are in [the implementation record](docs/IMPLEMENTATION_STATUS.md). External deployment, video publishing, Devpost fields, Codex Session ID disclosure, and confirmation of upstream reuse and ONNX weight-distribution terms remain manual tasks tracked outside the public repository.

## Repository map

```text
EasySudoku/
├── main.py, smt_engine.py, heuristic_engine.py, vision.py
├── frontend/                 # Vue 3 + Vite + TypeScript application and Playwright tests
├── examples/                 # deterministic puzzle, solution, generator, and demo PNG
├── models/                   # local ONNX model
├── docs/                     # public architecture, Build Week, evaluation, audit, and demo docs
├── test_phase*.py            # solver and vision structure tests
├── test_demo.py, test_api.py # demo contract and FastAPI tests
├── Dockerfile
└── .github/workflows/ci.yml
```

## Roadmap

- Add Pointing Pair, Box-Line Reduction, Naked Triple, Hidden Pair, and later X-Wing.
- Build a labeled, consented real-photo OCR evaluation set and publish the exact methodology.
- Add richer candidate-change narration and complete deduction-chain playback.
- Deploy only after validating privacy, upstream reuse and model-weight terms, public links, and clean-browser behavior.

## Install the Tutor Skill and local MCP

**Skill only.** From a clone of this repository, Codex discovers the Tutor in the project. For use in other repositories, copy the self-contained directory to your personal skills directory. Start a new chat and select `$easysudoku-tutor`.

```sh
git clone https://github.com/Napabana/EasySudoku.git
cd EasySudoku
mkdir -p ~/.agents/skills
cp -R .agents/skills/easysudoku-tutor ~/.agents/skills/
```

PowerShell, from the clone:

```powershell
New-Item -ItemType Directory -Force "$HOME/.agents/skills" | Out-Null
Copy-Item -Recurse .agents/skills/easysudoku-tutor "$HOME/.agents/skills/"
```

**MCP only.** Install Git and uv, ensure `uvx` is on PATH, then register the local STDIO server. Initial package installation requires network access. To launch directly from a local checkout use `uvx --from . easysudoku-mcp`.

```sh
codex mcp add easysudoku -- uvx --from git+https://github.com/Napabana/EasySudoku.git easysudoku-mcp
codex mcp get easysudoku
```

Equivalent entry in `~/.codex/config.toml`:

```toml
[mcp_servers.easysudoku]
command = "uvx"
args = ["--from", "git+https://github.com/Napabana/EasySudoku.git", "easysudoku-mcp"]
startup_timeout_sec = 120
```

On a slow first download, start the uvx command once in a terminal, allow the package installation to finish, then press Ctrl+C. The next launch can reuse the cache.

**Skill + MCP.** Complete both installations, start a new Codex chat, select the Tutor and provide a puzzle. Agent Vision transcribes images; confirm the transcription before applying a step. The Skill can teach independently and labels unverified reasoning. The installed MCP has no dependency on the website, FastAPI or OCR weights. Web uploads continue to use local OCR.

| Tool | Arguments | Result |
| --- | --- | --- |
| validate_grid | grid | Format, duplicate locations, satisfiability, solution_count capped at 2, is_unique. |
| get_candidates | grid, optional row and col together | Solution-compatible digits and explanations for one or all empty cells; filled_cell identifies an occupied cell. |
| verify_deduction | grid, claim | verified, conclusion_valid, rule_valid, verification_method and reason_code. |
| next_step | grid | deduction_found with structured step, updated_grid and independent verification; no_deduction_found when no forced placement is available. |
| solve | grid | A solution plus unique_solution or multiple_solutions, or a failure status and null solution. |

Use nine rows of nine integers, 0 for empty, and zero-based coordinates. Board failures include invalid_format, conflict and unsatisfiable. Schema errors are MCP tool errors. For verification, start with a local pencil mark (digit absent from row, column and box). The claim `{"action":"place","row":0,"col":2,"value":4}` asks whether every solution has 4 there. For elimination use `"action":"eliminate"`. Add rule_type for a naked_single, hidden_single (unit_type row/col/box and unit_index), or naked_pair elimination (two row/col objects in pair_cells). A rejected rule can accompany a valid conclusion. Unsupported rules return unsupported_rule and null rule_valid.

### Developer checks and deployment

Follow the commands in .github/workflows/ci.yml. Build and install a wheel in a fresh virtual environment, then run `python test_mcp.py PATH_TO_INSTALLED_CLI`. Run `python test_core.py` and `python scripts/check_skills.py` in the environment with the package and PyYAML installed. Teaching cases are in [docs/tutor-cases.md](docs/tutor-cases.md).

For an optional pre-commit check, inspect `git config --get core.hooksPath` and existing hooks first. If you have custom hooks, add `git diff --cached --check` to the existing pre-commit hook. Otherwise use `git config --local core.hooksPath .githooks`. The project Codex Stop hook runs a working-tree diff check.

For a GitHub-connected Render Docker service, select **After CI Checks Pass** under Auto-Deploy in service settings. Check the public home page, /health and /version after deployment; compare the reported commit to the release SHA. Dashboard configuration and deploy history are external to Git. [Render auto-deploy documentation](https://render.com/docs/deploys)

[Codex MCP configuration](https://developers.openai.com/codex/mcp/) · [Skill discovery](https://developers.openai.com/codex/skills/) · [Project hooks](https://developers.openai.com/codex/hooks/)
