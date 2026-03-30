# Multi-Agent Workflow Engine

A multi-agent SDLC workflow engine that orchestrates Product, Architect, Dev, PM, and QA agents through specification, planning, task generation, implementation, and quality assurance stages. Powered by FastAPI with a real-time WebSocket UI.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Runtime | Python 3.12 |
| Framework | FastAPI + Uvicorn |
| Container | Azure Container Apps |
| Real-time | WebSockets |
| Storage | SQLite (in-memory/ephemeral in container) |

## Flow Diagram

```mermaid
graph TD
    A[User creates workflow] --> B[Product Agent: Spec Generation]
    B --> C[Architect Agent: Spec Review]
    C --> D[Human Approval Gate]
    D --> E[Architect Agent: Plan Generation]
    E --> F[Dev Agent: Plan Review]
    F --> G[Human Approval Gate]
    G --> H[PM Agent: Task Generation]
    H --> I[Multi-Agent Task Review]
    I --> J[Human Approval Gate]
    J --> K[Dev Agent: Implementation]
    K --> L[QA Agent: Testing]
    L --> M[Final QA + Signoff]
    M --> N[Done]
```

## Project Owner

| Role | Contact |
|------|---------|
| Owning team | SDD Super Agent |
| Primary contact | shlomico@etoro.com |

## Local Development

### Prerequisites

- Python 3.12
- Git
- Node.js 18+ (for Meridian proxy)
- Claude CLI (authenticated)

### Setup

1. Clone the repository
2. Copy the example env file and fill in your local values:
   ```bash
   cp .env.example .env.local
   ```
3. Install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
4. Start the app:
   ```bash
   ./run_local.sh
   ```

The app runs at http://localhost:5000.

> **Note:** Platform-managed variables are set automatically when you deploy.
> You do not need Azure access to develop locally.

### Docker

```bash
docker compose up --build
```

The app runs at http://localhost:5000.
