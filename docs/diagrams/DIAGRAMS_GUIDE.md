# Technical Diagrams Guide — AurumLedger

All diagrams are authored in **editable Mermaid (`.mmd`) format** directly from the actual `AurumLedger` codebase (`app/db/schema.sql`, `app/blueprints/`, `app/services/`, `app/repositories/`).

## Files

| File | Diagram Type | Description |
| :--- | :--- | :--- |
| `01_system_architecture.mmd` | Flowchart (Layered Architecture) | Client tier, security middleware, 10 Flask blueprints, 8 services, 6 repositories, SQLite |
| `02_er_diagram.mmd` | Entity-Relationship Diagram | All 7 SQLite tables, PKs, FKs, UNIQUE/CHECK constraints, and ON DELETE actions |
| `03_dfd_level_0.mmd` | Data Flow Diagram — Level 0 | Context diagram showing User, Administrator, and Flask CLI interactions |
| `04_dfd_level_1.mmd` | Data Flow Diagram — Level 1 | 8 core processes (`1.0`–`8.0`) mapped to data stores `D1`–`D7` |
| `05_application_workflow.mmd` | Flowchart (User Journey) | End-to-end application flow from landing/auth through modules and live polling |

## How to Render / Export Images

- **GitHub / VS Code:** Paste any `.mmd` contents inside a ```` ```mermaid ```` block (VS Code supports Mermaid preview extensions).
- **Mermaid Live Editor:** Open `https://mermaid.live`, paste the `.mmd` file, and export crisp SVG or PNG for insertion into Word/PowerPoint if desired.
- **Mermaid CLI (optional):** `npx @mermaid-js/mermaid-cli -i 01_system_architecture.mmd -o 01_system_architecture.png`


---

📡 free trading signals — daily picks → [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
