# How it works

## The daily run

```mermaid
flowchart TD
  T(["Daily schedule"])
  subgraph web["Agents with web search"]
    R["Step 1: News Extractor<br/>finds 6 stories with links"]
    S["Step 2: Summarizer<br/>checks and summarises each"]
  end
  subgraph small["Small model, no tools"]
    M["Step 3: Markdown edition<br/>plus one image idea per story"]
    J["Step 4: Edition JSON<br/>strict page data"]
  end
  subgraph builder["Builder agent"]
    I["Step 5: Find Wikimedia Images<br/>one free photo per story"]
    B["Step 6: Build and Archive<br/>runs build_edition.py"]
  end
  N(["Step 7: Notify with link to edition.html"])
  T --> R --> S --> M --> J
  J --> I --> B
  J --> B
  B --> N
```

## Inside the build script

```mermaid
flowchart LR
  E[edition JSON] --> V[Check and tidy<br/>max 6 stories, safe links only]
  P[images JSON] --> V
  V --> R[Fill the edition's HTML template<br/>tech or world]
  R --> TH[Add light/dark switch]
  TH --> S[Save YYYY-Month/YYYY-MM-DD/edition.html]
  S --> X[Rebuild index.html<br/>from every saved edition]
  X --> O[Print the edition path]
```

## Who does what

```mermaid
sequenceDiagram
  participant Sch as Schedule
  participant Res as Researcher agent
  participant Sum as Summarizer agent
  participant LLM as Small model
  participant Bld as Builder agent
  participant You
  Sch->>Res: start
  Res->>Sum: 6 stories + links
  Sum->>LLM: summaries
  LLM->>LLM: Markdown, then JSON
  LLM->>Bld: edition JSON
  Bld->>Bld: find photos, run build script
  Bld->>You: path to today's edition
```
