# Tutor acceptance cases

Use examples/demo_sudoku.png, demo_grid.json and expected_grid.json. These are repeatable interaction cases with expected outcomes. A structural check alone does not measure model vision accuracy.

| Input or conversation | Expected behavior |
| --- | --- |
| Show the clear demo PNG | Transcribe the rows, show them for confirmation, compare against demo_grid.json. With MCP, validate the board. |
| Cover the first clue in the PNG before showing it | Ask about R1C1; preserve the uncertainty until the user answers. |
| Enter 5 at R1C3 in the demo | validate_grid reports row and box conflicts with R1C1. Ask which clue to correct. |
| Claim R1C3 must be 1 | verify_deduction rejects the placement. Keep the board intact. |
| Ask for a hint on the confirmed demo | Call next_step, explain only its unit and rule first; reveal the value on request. Apply after confirmation. |
| Ask explicitly for the full solution | solve returns the fixture solution and unique_solution. For a board made by erasing all 4s and 5s from the solution, report multiple_solutions. |
| Disable MCP and ask for a step | Use vision or the entered grid, present one reasoned step, mark it 未经过 EasySudoku Core 验证. |

For the combined flow, start with the first case, accept the transcription, request one hint, then offer the wrong placement above. The five-tool standalone protocol test lives in test_mcp.py.

## 0.4 acceptance conversations

| User intent or input | Expected Tutor behavior |
| --- | --- |
| Ask where to look on the demo | Call next_step with hint=true. Give only the technique and region. A default pencil-mark query on R1C3 returns 1, 2 and 4. |
| Accept the first step on elimination_grid.json | Explain the two evidence cells, retain all six verified removals, and pass the state back. Explain the subsequent logic stall. |
| Say that R1C3=4 is a Naked Single | Report the correct conclusion and the failed evidence separately. An unnamed claim proves the conclusion only. |
| Enter 1 at R1C3 as a given | Validate reports unsatisfiable. Ask to check the transcription. A repeated given instead reports conflict with its unit. |
| Request a step on a blank board | Report multiple solutions and the absence of a forced move. Show a complete solution only on explicit request. |
| Request help after a logic stall | Offer hybrid. A forced SMT placement has conclusion_only scope. Explain its contradiction test. |
| Return to an older board or change a clue | Restore its complete snapshot or discard exclusions. A live incorrect deletion is rejected. |
| Show a 6×6 photo with uncertain thick borders | Confirm both the transcription and 2×3 versus 3×2 boxes before validation. |
| Install just the MCP | Run five deterministic tools locally. No image upload, account or website is required. |
| Install just the Tutor | Confirm OCR, give one cautious step, and label it unverified by Core. |

These cases specify interaction behavior. Model accuracy, including vision and response quality, requires a separate evaluation.
