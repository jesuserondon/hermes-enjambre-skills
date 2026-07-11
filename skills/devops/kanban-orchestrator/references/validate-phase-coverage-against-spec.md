# Validate Phase Coverage Against Original Spec (2026-06-18 user catch)

## The user catch (verbatim)

User: *"segun esta imagen, de la planificaicon inicial.. (ORQUESTADOR_FASES.md) el orquestador creo, en mi opinion, que la falta la fase 2.2 y 2.3, puedes validarlo?"*

Translation: "according to this image, of the initial planning.. the orchestrator created, in my opinion, that phases 2.2 and 2.3 are missing, can you validate it?"

## What I missed

For the Ebook project, the original `ORQUESTADOR_FASES.md` specified 4 phases with 11 sprints:

- **Fase 1**: Sprints 1.1, 1.2, 1.3, 1.4 (auth + admin users)
- **Fase 2**: Sprint 2.1 (Pandoc + sanitizer), Sprint 2.2 (placeholders + watermark), Sprint 2.3 (qpdf encryption + protected ZIP + /download endpoint)
- **Fase 3**: Sprint 3.1 (Monaco + preview), Sprint 3.2 (EPUB/PDF readers)
- **Fase 4**: Sprint 4.1 (WhatsApp), Sprint 4.2 (backups + monitoring)

The enjambre executed: Fase 1 ✅, Fase 2.1 ✅, Fase 3 (Sprint 3.1 + 3.2) ✅, Kaizen #7 (fixes) ✅.

**Missing**: Fase 2.2 (placeholders + watermark) and Fase 2.3 (qpdf + download).

I had not noticed this gap. The user caught it by visually comparing the original spec image with the executed sprints.

## The verification recipe (MUST run before declaring GO)

```bash
# 1. Read the original spec
cat /home/mentoria/workspace/Proyecto\ Ebook/ORQUESTADOR_FASES.md

# 2. Read what was actually planned (via task_links from the master card)
sqlite3 /home/mentoria/.hermes/kanban.db \
  "SELECT t.id, t.title, t.assignee, t.status
   FROM task_links tl
   JOIN tasks t ON t.id = tl.child_id
   WHERE tl.parent_id = '<master_card_id>'
   ORDER BY t.created_at"

# 3. Cross-reference: every item in the original spec must map to ≥1 child card
# (manually compare the two lists)

# 4. If a gap exists, surface to user BEFORE declaring GO
echo "GAP DETECTED: Original spec mentions 'Fase 2.2: placeholders' but no child card exists with this scope"
echo "Decision needed: should this gap be addressed in the current sprint, or as a follow-up?"
```

## The Ebook case (2026-06-18) — confirmed gap

| Spec item | Sprint planned | Files in repo |
|---|---|---|
| F2.2: placeholders `{nombre_comprador}` `{email_comprador}` | ❌ no sprint | 0 files (grep returned empty) |
| F2.2: asciidoctor compilation (.adoc → .pdf/.epub) | ❌ no sprint | docker/asciidoctor-compose.yml exists but with `tail -f /dev/null` (never compiles) |
| F2.3: qpdf 256-bit encryption | ❌ no sprint | 0 files use `qpdf` (binario está instalado pero nunca se llama) |
| F2.3: protected ZIP for EPUBs | ❌ no sprint | 0 files |
| F2.3: `/api/books/[id]/download` endpoint | ❌ no sprint | `ls /api/books/[id]/download/` → NO EXISTE |

**The enjambre skipped F2.2 and F2.3 entirely and jumped from F2.1 → F3 frontend.**

## Why this matters

R-15 in agent-discipline says: don't declare "GO 10/10" without validating the entire user-visible surface. This applies to PLANNING too: don't declare a phase "fully planned" if the planning didn't cover the original scope.

When the user asks "did you plan everything?" or shows you the original spec to compare, the right answer is to run this recipe and surface the gap explicitly. NOT to assume the orchestrator's planning was complete.

## How to fix gaps after the fact

The user said (verbatim): *"Una vez que el panel de administración esté 100% funcional y probado, iniciaremos un Sprint dedicado exclusivamente a implementar lo que quedó pendiente"*.

Translation: "Once the admin panel is 100% functional and tested, we will start a Sprint dedicated exclusively to implementing what was left pending".

The pattern for fixing gaps:

1. **Don't interrupt the current sprint** (R-24 close-then-queue-next)
2. **Document the gap** in the current sprint's veredicto ("F3.3 done, F2.2/F2.3 deferred to follow-up")
3. **Get user confirmation** of the deferral vs immediate-fix tradeoff
4. **Create a new sprint** after the current one closes, specifically for the gap

## Anti-pattern

If you declare "Sprint F3.3 fully planned, all 4 lineamiento validated, GO" without running this recipe, you may miss entire phases of the original spec. The user will catch it eventually and you'll have to redo work or backtrack.

**Rule**: before declaring any "phase planned" or "sprint complete", run the recipe above and either:
- Surface any gaps explicitly to the user, OR
- Include the gap as a documented follow-up item with a date

Never assume coverage without evidence. R-5 / R-15 applies to planning just as much as to execution.