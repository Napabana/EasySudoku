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
