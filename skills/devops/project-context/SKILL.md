---
name: project-context
description: "Use when a kanban task card has metadata project_context=<project>. Reads a YAML config from ~/.hermes/project-contexts/<project>.yaml and injects SERVER_ROOT, SNAPSHOT_ROOT, PROJECT_OWNER, and project rules into your context. Automatically loaded by the dispatcher for workers that need project-specific paths and constraints. COMPLEMENTARIA de meta-orquestador-v2 (paso 8 de diagnóstico pre-acción)."
version: 1.1.0
created: 2026-06-23
updated: 2026-06-23
author: Enjambre Tu Mente Sabia
platforms: [linux, macos, windows]
environments: [kanban]
metadata:
  hermes:
    tags: [project-context, paths, configuration, kanban, multi-agent]
    related_skills: [devops:meta-orquestador-v2, kanban-worker]
---

# Project Context Skill

> **Esta skill se carga automáticamente** cuando un kanban task card tiene `project_context=<nombre>` en su body (en el formato `## Metadata` o `project_context: <nombre>`). El dispatcher de kanban la detecta, setea `HERMES_PROJECT_CONTEXT=<nombre>` y te carga esta skill vía `--skills project-context`.

## Qué hace esta skill

Cuando un worker kanban tiene esta skill cargada:

1. Lee el archivo `~/.hermes/project-contexts/$HERMES_PROJECT_CONTEXT.yaml`
2. Inyecta en tu contexto las variables del proyecto:
   - `SERVER_ROOT` — ruta absoluta al servidor real (código que corre en producción)
   - `SNAPSHOT_ROOT` — ruta absoluta al snapshot/referencia (copia estática, puede estar desactualizada)
   - `PROJECT_OWNER` — responsable del proyecto (formato `usuario:equipo`)
   - `TECH_STACK` — tecnologías del proyecto (lista)
   - `RULES` — reglas específicas del proyecto que DEBES seguir

3. **Las reglas del proyecto son vinculantes.** Si el proyecto dice "AUDITA SIEMPRE CONTRA server_root, NUNCA contra snapshot_root", lo cumples sin excepción.

## Variables inyectadas

Cuando esta skill está activa, las siguientes variables de entorno están disponibles en tu shell:

| Variable | Descripción | Ejemplo |
|----------|------------|--------|
| `HERMES_PROJECT_CONTEXT` | Nombre del proyecto actual | `ebook` |
| `SERVER_ROOT` | Ruta al código del servidor real | `/home/user/project` |
| `SNAPSHOT_ROOT` | Ruta al snapshot estático | `/home/user/snapshots/project` |
| `PROJECT_OWNER` | Dueño del proyecto | `username:team` |

Estas variables también se describen en el contexto del worker vía `build_worker_context` para que puedas consultarlas sin leer el archivo YAML manualmente.

## Cómo funciona

### Flujo completo

```
1. Alguien crea un kanban task card con metadata:
   ## Metadata
   project_context: ebook

2. El dispatcher de kanban (_default_spawn en kanban_db.py):
   - Detecta "project_context: ebook" en el body
   - Setea HERMES_PROJECT_CONTEXT=ebook en el entorno del worker
   - Carga esta skill con --skills project-context

3. El worker (tú) recibe:
   - La variable HERMES_PROJECT_CONTEXT=ebook en su entorno
   - Las variables SERVER_ROOT, SNAPSHOT_ROOT, PROJECT_OWNER en worker_context
   - Esta skill en su system prompt
```

### Detección en el body

El dispatcher busca estas formas en el body del task card:

```markdown
## Metadata
project_context: ebook
```

O:

```markdown
project_context: ebook
```

Siempre usa el formato `project_context: <nombre>` (con dos puntos y espacio).

## Crear una configuración de proyecto

Crea un archivo YAML en `~/.hermes/project-contexts/<nombre>.yaml`:

```yaml
project: ebook
server_root: /home/user/server-code
snapshot_root: /home/user/snapshots/project
project_owner: username:ops-team
tech_stack: [next.js, prisma, sqlite, bullmq]
rules:
  - AUDITA SIEMPRE CONTRA server_root, NUNCA contra snapshot_root
  - Si el código en server_root difiere del snapshot, server_root manda
```

Campos:
- `project` (requerido): nombre del proyecto
- `server_root` (requerido): ruta absoluta al código del servidor real
- `snapshot_root` (opcional): ruta al snapshot/referencia
- `project_owner` (opcional): responsable
- `tech_stack` (opcional): lista de tecnologías
- `rules` (opcional): lista de reglas vinculantes

## Reglas vinculantes

Las `rules` en el YAML del proyecto **no son sugerencias**. Son restricciones que debes seguir siempre. Si una regla contradice tu instinto, la regla gana.

Ejemplos de reglas comunes:
- `AUDITA SIEMPRE CONTRA server_root, NUNCA contra snapshot_root`
- `NO uses credenciales hardcodeadas; lee de .env en server_root`
- `Los tests deben correr en server_root, no en el workspace`
- `NUNCA modifiques archivos en snapshot_root; es solo referencia`

## Common Pitfalls

1. **No leer el YAML**: si `HERMES_PROJECT_CONTEXT` está seteado pero no lees el archivo, trabajarás sin las reglas del proyecto. Siempre verifica `echo $HERMES_PROJECT_CONTEXT` al iniciar y lee el YAML correspondiente.

2. **Confundir server_root con snapshot_root**: el problema que esta skill resuelve. server_root es el código VIVO. snapshot_root es una FOTO estática (puede estar desactualizada). Las auditorías, tests y deploys siempre van contra server_root.

3. **Ignorar reglas**: las reglas del proyecto son vinculantes. Si el proyecto dice "NUNCA modifiques X", no lo modificas aunque técnicamente puedas.

4. **Proyecto no configurado**: si `HERMES_PROJECT_CONTEXT` apunta a un proyecto sin YAML en `~/.hermes/project-contexts/`, reporta el error y bloquea la tarea.

## Verificación

Para verificar que la skill funciona correctamente:

```bash
# 1. Verifica que la variable está seteada
echo $HERMES_PROJECT_CONTEXT

# 2. Lee el archivo YAML del proyecto
cat ~/.hermes/project-contexts/$HERMES_PROJECT_CONTEXT.yaml

# 3. Verifica que las variables están en el worker_context
#    (deberían aparecer en el output de kanban_show)
```

## Ejemplo: Proyecto Ebook

```bash
# El dispatcher detecta project_context: ebook en el body del task
# Setea: HERMES_PROJECT_CONTEXT=ebook
# Carga: --skills project-context

# El worker ejecuta:
cat ~/.hermes/project-contexts/ebook.yaml
# {
#   "server_root": "/home/jesuserondon/automatizacion-ebooks",
#   "snapshot_root": "/home/mentoria/workspace/Proyecto Ebook/produccion/",
#   "project_owner": "jesuserondon:ops-team",
#   ...
# }

# El worker sabe que:
# - Debe auditar SIEMPRE contra server_root, NUNCA contra snapshot_root
# - server_root es /home/jesuserondon/automatizacion-ebooks
# - snapshot_root es solo una referencia estática
