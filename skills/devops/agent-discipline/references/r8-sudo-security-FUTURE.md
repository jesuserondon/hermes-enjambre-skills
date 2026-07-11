# R8: Seguridad del agente con sudo

> **⚠️ APLICA SOLO cuando se implemente Kaizen #1** (profile con `sudo_user` configurable).
> NO aplicar antes. Esta regla es documentación preparada para cuando el code-builder
> implemente el agente `privileged-worker`. Mientras tanto, R8 NO está activa.

## Regla original (extraída de agent-discipline SKILL.md, 2026-06-17)

**Contexto**: Si el enjambre crea un agente con `sudo_user` configurable (Kaizen #1), ese agente tiene privilegios elevados. Sin barandas, podría borrar el proyecto, formatear el disco, o romper el orquestador.

### Reglas duras del agente `privileged-worker` (NO negociables):

1. **Hard block** (rechazo automático) de comandos destructivos a nivel OS:
   - `rm -rf /` o variantes con paths del sistema (`/home`, `/etc`, `/var`, `/usr`)
   - `dd of=/dev/(sd|nvme|hd)`, `mkfs.*`, `fdisk`, `parted`
   - `shutdown`, `reboot`, `halt`, `init [06]`
   - `kill -9 1` (PID 1 = init), `killall -9`
   - `userdel`, `groupdel`, `chsh`
   - Tocar `/home/mentoria` (usuario del orquestador)
   - Tocar `~/.hermes/` (config del orquestador)
   - `systemctl (stop|disable|mask) hermes`

2. **Backup obligatorio** antes de CUALQUIER operación que modifique archivos del proyecto, con timestamp en `~/backups/<proyecto>-<YYYYMMDD-HHMMSS>/`.

3. **Acciones que requieren autorización humana** (siempre pedir OK):
   - Borrar archivos (rm)
   - Modificar `.env` (secretos)
   - Migrar la BD
   - Cambiar permisos (chmod/chown)
   - Matar procesos del sistema
   - Cambiar config del orquestador
   - Rotar secretos (JWT_SECRET, etc)
   - Desinstalar paquetes

4. **Audit log**: cada acción sudo se registra en `~/.hermes/agents/privileged-worker/audit.log` con timestamp + user + comando. Rotación 90 días.

5. **Blast radius confinado**: el agente solo puede operar dentro de su workdir/proyecto. NO puede salir de su scope.

6. **Límites físicos**: el agente corre con ulimit, cgroups, apparmor/seccomp, disk quota. No puede agotar recursos.

7. **Kill switch**: el usuario puede invocar `~/.hermes/scripts/emergency-stop.sh` para matar al agente + notificar.

**Documentación completa**: `~/tmsve-plans/directiva-seguridad-agente-sudo.md`

**Aplicabilidad**: cuando se implemente Kaizen #1 (profile con sudo_user configurable). El code-builder que implemente Kaizen #1 DEBE incluir estos 7 puntos como requisitos del agente, no como opcionales.

**Jesús, 2026-06-17**: "no valla borrar o explotar algo. debe ser racional. debes colocar esto, como directriz del agente."
