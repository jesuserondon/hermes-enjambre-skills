#!/usr/bin/env python3
"""
gen_totp.py — Genera código TOTP desde un secret base32 (almacenado en BD).

Caso de uso: cuando un master de Next.js / SaaS tiene 2FA habilitado y
necesitas automatizar login con curl para qa-visual o e2e tests.

Uso:
  # Desde secret en BD (sqlite query)
  python3 scripts/gen_totp.py --db /home/jesuserondon/automatizacion-ebooks/prisma/ebooks.db \
                               --email jrondon@tmsve.com

  # Desde secret explícito
  python3 scripts/gen_totp.py --secret HYHACO35KNTH2OBD

Salida: imprime el código TOTP actual (6 dígitos) a stdout, válido por 30s.

Seguridad: el secret es un dato sensible. Este script NO lo loguea por defecto.
           El secret de 2FA es tan sensible como una password.
"""
import argparse
import base64
import hashlib
import hmac
import sqlite3
import struct
import sys
import time


def gen_totp(secret_b32: str) -> str:
    """Genera TOTP actual (RFC 6238, 6 dígitos, HMAC-SHA1, período 30s)."""
    secret_b32 = secret_b32.strip().replace(" ", "")
    # Padding base32 si falta
    padding = "=" * ((8 - len(secret_b32) % 8) % 8)
    try:
        key = base64.b32decode(secret_b32 + padding)
    except Exception as e:
        print(f"ERROR: secret base32 inválido: {e}", file=sys.stderr)
        sys.exit(1)

    counter = int(time.time()) // 30
    counter_bytes = struct.pack(">Q", counter)
    h = hmac.new(key, counter_bytes, hashlib.sha1).digest()
    offset = h[-1] & 0x0F
    code_int = (struct.unpack(">I", h[offset : offset + 4])[0] & 0x7FFFFFFF) % 1000000
    return f"{code_int:06d}"


def fetch_secret_from_db(db_path: str, email: str) -> str:
    """Lee el twoFactorSecret desde la tabla User de Prisma (sqlite)."""
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT twoFactorSecret FROM User WHERE email = ? AND is2faEnabled = 1",
            (email.lower().strip(),),
        )
        row = cur.fetchone()
        if not row or not row[0]:
            print(
                f"ERROR: no se encontró twoFactorSecret para email={email} (o is2faEnabled=false)",
                file=sys.stderr,
            )
            sys.exit(1)
        return row[0]
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser(
        description="Genera código TOTP actual (RFC 6238) desde secret base32 o BD Prisma."
    )
    ap.add_argument("--secret", help="Secret base32 (alternativa a --db/--email)")
    ap.add_argument("--db", help="Path al sqlite de Prisma")
    ap.add_argument(
        "--email", help="Email del master (requiere --db). Filtra is2faEnabled=1"
    )
    ap.add_argument(
        "--seconds-left",
        action="store_true",
        help="Imprime también los segundos restantes hasta el próximo código",
    )
    args = ap.parse_args()

    if args.secret:
        secret = args.secret
    elif args.db and args.email:
        secret = fetch_secret_from_db(args.db, args.email)
    else:
        ap.error("Proporciona --secret O (--db + --email)")

    code = gen_totp(secret)
    print(code, end="")
    if args.seconds_left:
        secs_left = 30 - (int(time.time()) % 30)
        print(f" (válido {secs_left}s más)", end="")
    print()


if __name__ == "__main__":
    main()