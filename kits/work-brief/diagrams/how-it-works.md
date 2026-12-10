# How it works

## The weekday run

```mermaid
flowchart TD
  T(["Weekday schedule"])
  subgraph runner["Runner agent"]
    S["Step 1: Load Brief State<br/>last run, seen keys, sources.md, projects.md"]
    P["Step 3: Pick Painting<br/>one public-domain painting"]
    B["Step 5: Build Brief<br/>runs build_brief.py"]
  end
  G["Step 2: Gather Work<br/>read-only: the sources in sources.md"]
  W["Step 4: Write Brief<br/>push, to-dos, updates"]
  N(["Step 6: Notify with link to brief.html"])
  T --> S --> G --> W --> B
  T --> P --> B
  B --> N
```

## Inside the build script

```mermaid
flowchart LR
  J[brief JSON] --> V[Check and tidy<br/>safe links, allowed image hosts]
  A[art JSON] --> V
  V --> R[Fill the HTML template<br/>hover cards for PR and issue ids]
  R --> TH[Add light/dark switch]
  TH --> S[Save YYYY-Month/YYYY-MM-DD/brief.html]
  S --> K[Remember shown updates<br/>in seen.json for 30 days]
  K --> X[Rebuild index.html<br/>from every saved brief]
  X --> O[Print the brief path]
```

## Who does what

```mermaid
sequenceDiagram
  participant Sch as Schedule
  participant Run as Runner agent
  participant Gat as Gatherer agent
  participant Wri as Writer agent
  participant You
  Sch->>Run: start (state)
  Sch->>Run: start (painting)
  Run->>Gat: last run, seen keys, sources, projects
  Gat->>Gat: read each source (read-only)
  Gat->>Wri: facts + references
  Wri->>Run: brief JSON
  Run->>Run: run build script with brief + painting
  Run->>You: path to today's brief
```
