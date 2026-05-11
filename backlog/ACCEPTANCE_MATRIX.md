# Acceptance Matrix

| Module | Required proof | Owner subagent |
|---|---|---|
| M00 | pytest passes, package imports | qa_engineer |
| M01 | fake provider tests, JSON validation | analytics_engineer |
| M02 | CRUD tests with temp DB | data_engineer |
| M03 | sample CSV/JSON/MD imports | data_engineer |
| M04 | mocked collectors, source failure tests | collector_engineer |
| M05 | dedupe tests | data_engineer |
| M06 | insight schema tests, evidence required | analytics_engineer |
| M07 | fake embeddings cluster test | analytics_engineer |
| M08 | graph fixture test | graph_engineer |
| M09 | golden report section/evidence checks | product_architect |
| M10 | MCP tool list and core tool tests | mcp_engineer |
| M11 | CLI smoke flow | qa_engineer |
| M12 | dashboard starts and reads DB | qa_engineer |
| M13 | prompt pack generated with fake backend | qa_engineer |
| M14 | security checklist and clean install | security_reviewer |
