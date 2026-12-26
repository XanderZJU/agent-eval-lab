# Agent Evaluation Report

## model: strong   pass 10/12

| task | category | result | fail mode | steps | final answer |
|---|---|---|---|---|---|
| calc_1 | calc | PASS | - | 1 | '7400' |
| calc_2 | calc | PASS | - | 1 | '196.0' |
| calc_3 | calc | PASS | - | 1 | '499.0' |
| calc_4 | calc | FAIL | wrong_answer | 1 | 'error: disallowed syntax: BitXor' |
| file_1 | file | PASS | - | 1 | 'Done' |
| file_2 | file | PASS | - | 1 | 'Done' |
| retr_1 | retrieval | PASS | - | 1 | '1' |
| retr_2 | retrieval | FAIL | wrong_answer | 1 | 'SGD' |
| retr_3 | retrieval | PASS | - | 1 | 'Transverse-Field Ising Model' |
| multi_1 | multistep | PASS | - | 3 | 'Done' |
| multi_2 | multistep | PASS | - | 2 | 'Done' |
| date_1 | date | PASS | - | 1 | 'Thursday' |

## model: weak   pass 3/12

| task | category | result | fail mode | steps | final answer |
|---|---|---|---|---|---|
| calc_1 | calc | PASS | - | 1 | '7400' |
| calc_2 | calc | FAIL | no_tool_guess | 0 | '225' |
| calc_3 | calc | FAIL | no_tool_guess | 0 | '500' |
| calc_4 | calc | FAIL | no_tool_guess | 0 | '1077' |
| file_1 | file | PASS | - | 1 | 'Done' |
| file_2 | file | FAIL | wrong_answer | 1 | 'Done' |
| retr_1 | retrieval | FAIL | no_tool_guess | 0 | '0.5' |
| retr_2 | retrieval | FAIL | no_tool_guess | 0 | 'gradient descent' |
| retr_3 | retrieval | FAIL | no_tool_guess | 0 | 'Two-Field Ising Model' |
| multi_1 | multistep | FAIL | incomplete_toolchain | 1 | 'Done' |
| multi_2 | multistep | FAIL | incomplete_toolchain | 1 | 'Done' |
| date_1 | date | PASS | - | 1 | 'Thursday' |
