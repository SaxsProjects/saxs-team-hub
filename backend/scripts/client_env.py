"""Write the business settings for a new client's Team Hub (white-label step 4).

    python -m scripts.client_env --name "Acme Salon" --legal-name "Acme Salon (Pty) Ltd" --domain acme.co.za \\
        --primary "#AA3366" --owner-name "Naledi Khumalo" --out <file>

It writes only settings that are not secret (names, colours, addresses, roles and feature switches), checked
the same way the API checks them at start-up, so a typo fails here and not on Render. The secrets
(DATABASE_URL, SECRET_KEY, FIELD_ENCRYPTION_KEY, ...) come from `scripts.neon_setup`, never from this script.
See docs/white-label-setup.md.
"""

import argparse
import sys
from pathlib import Path

from pydantic import ValidationError

from app.config import Settings


def client_settings(args: argparse.Namespace) -> dict[str, str]:
    domain = args.domain.strip().lower().removeprefix("https://").strip("/")
    hub, api = f"https://hub.{domain}", f"https://api.{domain}"
    email = args.email or f"admin@{domain}"
    values = {
        "COMPANY_NAME": args.name,
        "COMPANY_LEGAL_NAME": args.legal_name or args.name,
        "COMPANY_WEBSITE": f"https://{domain}",
        "COMPANY_EMAIL": email,
        "SMTP_FROM": email,
        "SMTP_FROM_NAME": args.name,
        "ADMIN_NOTIFY_EMAIL": email,
        "SUPPORT_EMAIL": email,
        "COMPANY_TAGLINE": args.tagline,
        "COMPANY_SLOGAN": "",
        "FRONTEND_URL": hub,
        "CORS_ORIGINS": hub,
        "PRODUCT_NAME": args.product_name,
        "BRAND_PRIMARY": args.primary,
        "BRAND_PRIMARY_HOVER": args.primary_hover or args.primary,
        "BRAND_NAVY": args.navy,
        "ROLE_SET": "general",
        "OWNER_NAME": args.owner_name,
        "SIGNATORY_NAME": args.owner_name,
        "SIGNATORY_TITLE": args.owner_title,
        "CERTIFICATE_PLACE": args.place,
        "FEATURE_PROPOSALS": str(args.proposals).lower(),
        "FEATURE_INTEGRATIONS": "false",
        "FEATURE_VOLUNTEER_TASKS": "false",
    }
    # Check every value as the API will (colours, role set, switches) before anything is deployed.
    Settings(**{k.lower(): v for k, v in values.items()})
    return values | {"_API_URL": api}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--name", required=True, help="Short business name, e.g. Acme Salon")
    p.add_argument("--legal-name", default="", help="Registered name, e.g. Acme Salon (Pty) Ltd")
    p.add_argument("--domain", required=True, help="Their domain: the hub runs at hub.<domain>, the API at api.<domain>")
    p.add_argument("--email", default="", help="Their admin mailbox (default admin@<domain>)")
    p.add_argument("--owner-name", required=True, help="The owner's full name")
    p.add_argument("--owner-title", default="Owner")
    p.add_argument("--primary", default="#0066FF", help="Brand colour, e.g. #AA3366")
    p.add_argument("--primary-hover", default="", help="Darker brand colour for hover (default: the brand colour)")
    p.add_argument("--navy", default="#101E35", help="Menu background colour")
    p.add_argument("--product-name", default="Team Hub")
    p.add_argument("--tagline", default="")
    p.add_argument("--place", default="South Africa", help="Town printed on certificates, e.g. Polokwane, South Africa")
    p.add_argument("--proposals", action="store_true", help="Keep proposals on (off by default for clients)")
    p.add_argument("--out", required=True, type=Path, help="File to write (KEY=value lines)")
    args = p.parse_args(argv)
    try:
        values = client_settings(args)
    except ValidationError as e:
        print(f"Not written: {e.errors()[0]['msg']}", file=sys.stderr)
        return 2
    api = values.pop("_API_URL")
    lines = [f"{k}={v}" for k, v in values.items()]
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {len(lines)} settings to {args.out}.")
    print(f"Web app: set VITE_API_URL={api} in their Vercel project, and add {api} to connect-src and")
    print("form-action in frontend/vercel.json (one list for every Team Hub).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
