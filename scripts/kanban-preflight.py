#!/usr/bin/env python3
"""
kanban-preflight.py — Valida ANTES de crear una card Kanban.

Regla de origen: R29 (agent-discipline) + R31 + Hermes issue #44675
(worker crashes silently cuando --skill referencia skill inexistente en el profile destino).

Dos niveles de validación:
  NIVEL 1 (filesystem): ¿la skill existe en el bundle de Hermes?
  NIVEL 2 (semántica): ¿la skill aplica al dominio del profile destino?

Uso:
    python3 kanban-preflight.py --skills "agent-discipline,kanban-worker" --assignee code-builder
    python3 kanban-preflight.py --skills "agent-discipline" --assignee code-builder --strict
    python3 kanban-preflight.py --validate-task t_abc12345

Exit codes:
    0 = OK
    1 = skills faltantes o incompatibles (con --strict)
    2 = task ya tiene skills inválidas (modo --validate-task)
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

HERMES_HOME = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes"))
HERMES_AGENT = HERMES_HOME / "hermes-agent"

# Skills visuales/UI que SOLO aplican a qa-visual
UI_ONLY_SKILLS = {
    "playwright-ui-qa",
    "browser",  # si existiera como skill
}

# Skills operacionales que NO aplican a workers de código puro
OPS_ONLY_SKILLS = {
    "server-watchdog",
    "docker-watchdog",
}


def resolve_skills_dirs(profile: str) -> list[Path]:
    """Busca skills en orden de precedencia."""
    candidates = [
        HERMES_AGENT / "skills",  # bundle del repo
        HERMES_HOME / "skills",  # user skills
        HERMES_HOME / "profiles" / profile / "skills",  # profile-scoped
    ]
    return [d for d in candidates if d.exists()]


def discover_available_skills(profile: str = None) -> set[str]:
    """Lee todos los SKILL.md del bundle de Hermes y retorna nombres disponibles.

    Si se especifica profile, tambien escanea ~/.hermes/profiles/<profile>/skills/.
    Esto permite que el preflight encuentre skills sincronizadas al profile destino
    (R37, R37b, R38 — las skills profile-scoped no son encontradas por el scan del bundle).
    Soporta profiles como glm-dev, strategist, etc. que tienen skills en su propio dir.
    """
    available = set()
    # Skills builtin (auto-injectadas por el dispatcher)
    builtin = {"kanban-worker"}
    available.update(builtin)

    scan_dirs = [HERMES_AGENT / "skills", HERMES_HOME / "skills"]
    # Profile-scoped skills (R38): glm-dev y otros profiles tienen skills en su propio dir
    if profile:
        scan_dirs.append(HERMES_HOME / "profiles" / profile / "skills")

    for d in scan_dirs:
        if not d.exists():
            continue
        for skill_md in d.rglob("SKILL.md"):
            try:
                txt = skill_md.read_text(errors="ignore")[:1024]
                for line in txt.splitlines():
                    if line.startswith("name:"):
                        name = line.split(":", 1)[1].strip().strip('"').strip("'")
                        if name and re.match(r"^[a-z0-9-]+$", name):
                            available.add(name)
                        break
            except Exception:
                pass
    return available


def auto_sync_skill(skill_name: str, assignee: str) -> bool:
    """Copia una skill desde ~/.hermes/skills/ al perfil del assignee si falta.

    Busca recursivamente en ~/.hermes/skills/ un SKILL.md cuyo `name:` coincida
    con skill_name. Si lo encuentra y no existe en
    ~/.hermes/profiles/<assignee>/skills/, lo copia preservando la estructura
    de categoria (devops/<skill_name>/, etc.).

    Retorna True si la skill quedo disponible en el profile (ya existia o se copio).
    Retorna False si la skill no se encontro en ~/.hermes/skills/.
    """
    import shutil

    source_base = HERMES_HOME / "skills"
    profile_skills_dir = HERMES_HOME / "profiles" / assignee / "skills"

    # Verificar si ya existe en el profile destino
    if profile_skills_dir.exists():
        for skill_md in profile_skills_dir.rglob("SKILL.md"):
            try:
                txt = skill_md.read_text(errors="ignore")[:1024]
                for line in txt.splitlines():
                    if line.startswith("name:"):
                        name = line.split(":", 1)[1].strip().strip('"').strip("'")
                        if name == skill_name:
                            return True
                        break
            except Exception:
                pass

    # Buscar en ~/.hermes/skills/ (source)
    if not source_base.exists():
        return False

    source_skill_dir = None
    for skill_md in source_base.rglob("SKILL.md"):
        try:
            txt = skill_md.read_text(errors="ignore")[:1024]
            for line in txt.splitlines():
                if line.startswith("name:"):
                    name = line.split(":", 1)[1].strip().strip('"').strip("'")
                    if name == skill_name:
                        source_skill_dir = skill_md.parent
                    break
        except Exception:
            pass

    if source_skill_dir is None:
        return False

    # Copiar al profile destino, preservando la estructura de categoria
    relative = source_skill_dir.relative_to(source_base)
    dest_dir = profile_skills_dir / relative
    shutil.copytree(str(source_skill_dir), str(dest_dir))
    return True


def validate_semantic(skills: list[str], assignee: str) -> list[str]:
    """
    NIVEL 2: validación semántica.
    Retorna lista de skills que NO aplican al profile destino.
    """
    issues = []
    # code-builder / code-reviewer / test-writer: NO debe recibir UI_ONLY_SKILLS
    if assignee in ("code-builder", "code-reviewer", "test-writer", "qa"):
        for s in skills:
            s_base = s.strip().split(":", 1)[-1]
            if s_base in UI_ONLY_SKILLS:
                issues.append(
                    f"{s} es UI-only (aplica solo a qa-visual). "
                    f"Pasarla a {assignee} causa crash silencioso en spawn (Hermes issue #44675)."
                )
    # ops-only profiles no son workers típicos
    if assignee in ("code-builder", "code-reviewer", "test-writer", "qa", "qa-visual"):
        for s in skills:
            s_base = s.strip().split(":", 1)[-1]
            if s_base in OPS_ONLY_SKILLS:
                issues.append(f"{s} es ops-only. No aplica a {assignee}.")
    return issues


def validate(skills: list[str], assignee: str) -> tuple[bool, list[str], list[str], list[str]]:
    """
    Returns: (ok, missing_skills, semantic_issues, suggestions)
    """
    available = discover_available_skills(assignee)  # pass assignee for profile-scoped scan (R38)
    missing = []
    suggestions = []
    for s in skills:
        s_clean = s.strip()
        if not s_clean:
            continue
        s_base = s_clean.split(":", 1)[-1]
        if s_base not in available and s_clean not in available:
            missing.append(s_clean)
            similar = sorted(
                [a for a in available if s_base[:4] in a or a in s_base],
                key=lambda x: -len(set(s_base) & set(x))
            )[:3]
            suggestions.extend(similar)

    semantic_issues = validate_semantic(skills, assignee)
    ok = len(missing) == 0 and len(semantic_issues) == 0
    return (ok, missing, semantic_issues, list(set(suggestions)))


def validate_task(task_id: str, db_path: Path = HERMES_HOME / "kanban.db") -> int:
    """Valida una task existente en la BD."""
    import sqlite3
    if not db_path.exists():
        print(f"❌ BD no encontrada: {db_path}", file=sys.stderr)
        return 2
    conn = sqlite3.connect(str(db_path))
    row = conn.execute(
        "SELECT id, assignee, skills FROM tasks WHERE id=?",
        (task_id,),
    ).fetchone()
    conn.close()
    if not row:
        print(f"❌ Task {task_id} no encontrada", file=sys.stderr)
        return 2
    tid, assignee, skills_json = row
    try:
        skills = json.loads(skills_json) if skills_json else []
    except Exception:
        skills = []
    ok, missing, semantic_issues, suggestions = validate(skills, assignee)
    if not ok:
        print(f"❌ Task {tid} (@{assignee}) tiene skills problemáticas:", file=sys.stderr)
        if missing:
            print(f"   Faltantes: {missing}", file=sys.stderr)
        if semantic_issues:
            for issue in semantic_issues:
                print(f"   Semántica: {issue}", file=sys.stderr)
        if suggestions:
            print(f"💡 Skills disponibles: {sorted(suggestions)[:5]}", file=sys.stderr)
        return 2
    print(f"✅ Task {tid} (@{assignee}) — skills válidas: {skills}")
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Valida skills antes de crear card Kanban")
    p.add_argument("--skills", help="comma-separated skills")
    p.add_argument("--assignee", help="profile destino")
    p.add_argument("--strict", action="store_true", help="exit 1 si hay problemas")
    p.add_argument("--validate-task", metavar="TASK_ID", help="valida task existente")
    p.add_argument("--list-available", action="store_true", help="lista skills disponibles")
    p.add_argument("--filter", metavar="SUBSTRING", help="filtra --list-available por substring")
    args = p.parse_args()

    if args.list_available:
        available = sorted(discover_available_skills(args.assignee))  # include profile-scoped if --assignee set (R38)
        if args.filter:
            available = [s for s in available if args.filter.lower() in s.lower()]
            print(f"Skills que matchean '{args.filter}' ({len(available)}):")
        else:
            print(f"Skills disponibles en el bundle ({len(available)}):")
        for s in available:
            print(f"  - {s}")
        sys.exit(0)

    if args.validate_task:
        sys.exit(validate_task(args.validate_task))

    if not args.skills or not args.assignee:
        p.error("--skills y --assignee son obligatorios")

    skills = [s.strip() for s in args.skills.split(",") if s.strip()]
    ok, missing, semantic_issues, suggestions = validate(skills, args.assignee)

    if ok:
        print(f"✅ Skills válidas para @{args.assignee}: {skills}")
        sys.exit(0)

    print(f"❌ Skills problemáticas para @{args.assignee}:", file=sys.stderr)
    if missing:
        print(f"   FALTANTES en el bundle: {missing}", file=sys.stderr)
    if semantic_issues:
        for issue in semantic_issues:
            print(f"   SEMÁNTICA: {issue}", file=sys.stderr)
    if suggestions:
        print(f"💡 ¿Quisiste decir?: {sorted(suggestions)[:5]}", file=sys.stderr)
    sys.exit(1 if args.strict else 0)
