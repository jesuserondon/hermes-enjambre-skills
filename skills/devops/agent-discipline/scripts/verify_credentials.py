#!/usr/bin/env python3
"""
verify_credentials.py — Receta R5b ejecutable.

Verifica credenciales contra la fuente real (BD + curl) antes de propagarlas
a un body de card o a una respuesta al usuario.

Uso:
    python3 verify_credentials.py \\
        --db /home/jesuserondon/automatizacion-ebooks/prisma/ebooks.db \\
        --server http://localhost:3005 \\
        --email test-master-int@tms-test.com \\
        --password 'MasterPass123!'

Exit codes:
    0 = credenciales verificadas, login 200 OK
    1 = email no existe en BD
    2 = password incorrecto (login 401)
    3 = login OK pero requiere 2FA setup (advertir al orquestador)
    4 = otro error (network, schema change, etc)
"""

import argparse
import json
import sqlite3
import subprocess
import sys
from urllib.parse import urlparse


def main() -> int:
    ap = argparse.ArgumentParser(description="R5b — verificar credenciales contra fuente real")
    ap.add_argument("--db", required=True, help="Path al .db de SQLite")
    ap.add_argument("--server", required=True, help="Base URL del server (ej http://localhost:3005)")
    ap.add_argument("--email", required=True, help="Email a verificar")
    ap.add_argument("--password", required=True, help="Password a verificar")
    ap.add_argument("--login-endpoint", default="/api/auth/login")
    ap.add_argument("--skip-2fa-endpoint", default="/api/auth/skip-2fa")
    ap.add_argument("--me-endpoint", default="/api/auth/me")
    args = ap.parse_args()

    # 1. ¿Existe en BD?
    try:
        con = sqlite3.connect(args.db)
        cur = con.execute(
            "SELECT id, role, is2faEnabled, isActive, twoFactorSecret "
            "FROM User WHERE email = ?",
            (args.email,),
        )
        row = cur.fetchone()
        con.close()
    except Exception as e:
        print(f"❌ Error leyendo BD: {e}", file=sys.stderr)
        return 4

    if not row:
        print(f"❌ Email NO EXISTE en BD {args.db}: {args.email}")
        print("   Candidatos similares (role=master):")
        con = sqlite3.connect(args.db)
        for r in con.execute(
            "SELECT email, role, is2faEnabled FROM User WHERE role='master' LIMIT 10"
        ):
            print(f"     - {r[0]} (2fa={r[2]})")
        con.close()
        return 1

    user_id, role, is2fa, is_active, totp_secret = row
    print(f"✅ BD: {args.email} → role={role}, isActive={is_active}, is2faEnabled={is2fa}")

    if not is_active:
        print(f"⚠️  Usuario INACTIVO. No se puede loguear.")
        return 1

    # 2. ¿Login funciona con curl?
    server = args.server.rstrip("/")
    payload = json.dumps({"email": args.email, "password": args.password})
    try:
        result = subprocess.run(
            [
                "curl", "-s", "-w", "\n---HTTP:%{http_code}",
                "-H", "Content-Type: application/json",
                "-d", payload,
                f"{server}{args.login_endpoint}",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except Exception as e:
        print(f"❌ curl error: {e}", file=sys.stderr)
        return 4

    body, _, http_code = result.stdout.rpartition("---HTTP:")
    http_code = http_code.strip()
    print(f"📡 POST {args.login_endpoint} → HTTP {http_code}")
    print(f"   body: {body[:300]}")

    if http_code.startswith("401") or "Credenciales inválidas" in body:
        print("❌ Password INCORRECTO o cuenta inactiva")
        # Sugerir buscar el password en tests/seed
        print("   Buscar password en tests/:")
        try:
            r = subprocess.run(
                ["grep", "-rE", f"{args.email}.+['\"]([^'\"]+Pass[^'\"]+)",
                 "/home/jesuserondon/automatizacion-ebooks/test/",
                 "--include=*.ts"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            for line in r.stdout.splitlines()[:5]:
                print(f"     {line.strip()}")
        except Exception:
            pass
        return 2

    if not http_code.startswith("200"):
        print(f"❌ Login falló con HTTP {http_code}")
        return 4

    # 3. ¿Requiere 2FA setup?
    try:
        data = json.loads(body)
    except Exception:
        data = {}

    require_setup_2fa = data.get("requireSetup2fa", False)
    require_2fa = data.get("require2fa", False)

    if require_2fa:
        if totp_secret:
            print(f"✅ Login 200. Requiere 2FA con TOTP secret: {totp_secret}")
            print("   Usar: pyotp.TOTP(totp_secret).now() para generar código")
        else:
            print("❌ Login 200. Requiere 2FA pero NO hay twoFactorSecret en BD")
        return 0

    if require_setup_2fa:
        # 4. Probar skip-2fa
        jar_path = "/tmp/r5b_verify.jar"
        # Re-login para obtener cookie limpia
        subprocess.run(
            ["curl", "-s", "-c", jar_path,
             "-H", "Content-Type: application/json",
             "-d", payload, f"{server}{args.login_endpoint}"],
            capture_output=True, text=True, timeout=10,
        )
        result = subprocess.run(
            ["curl", "-s", "-w", "\n---HTTP:%{http_code}",
             "-b", jar_path, "-c", jar_path,
             "-X", "POST", "-H", "Content-Type: application/json",
             "-d", "{}", f"{server}{args.skip_2fa_endpoint}"],
            capture_output=True, text=True, timeout=10,
        )
        skip_body, _, skip_code = result.stdout.rpartition("---HTTP:")
        skip_code = skip_code.strip()
        print(f"📡 POST {args.skip_2fa_endpoint} → HTTP {skip_code}")
        print(f"   body: {skip_body[:200]}")

        if not skip_code.startswith("200"):
            print("⚠️  Login OK pero skip-2fa falló. El worker necesitará TOTP code.")
            return 3

        # 5. Verificar me
        result = subprocess.run(
            ["curl", "-s", "-w", "\n---HTTP:%{http_code}",
             "-b", jar_path, f"{server}{args.me_endpoint}"],
            capture_output=True, text=True, timeout=10,
        )
        me_body, _, me_code = result.stdout.rpartition("---HTTP:")
        me_code = me_code.strip()
        print(f"📡 GET {args.me_endpoint} → HTTP {me_code}")
        print(f"   body: {me_body[:200]}")

        if me_code.startswith("200"):
            try:
                me_data = json.loads(me_body)
                if me_data.get("role") == role:
                    print(f"✅ CREDENCIALES VERIFICADAS: {args.email} → role={role} confirmado")
                    print(f"   Flow 3 pasos para body de card:")
                    print(f"     1. POST {args.login_endpoint}")
                    print(f"     2. POST {args.skip_2fa_endpoint}")
                    print(f"     3. GET {args.me_endpoint}")
                    return 0
            except Exception:
                pass

        return 3

    # Login directo sin 2FA
    print(f"✅ CREDENCIALES VERIFICADAS: {args.email} → role={role}, sin 2FA")
    return 0


if __name__ == "__main__":
    sys.exit(main())
