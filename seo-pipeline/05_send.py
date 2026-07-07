import argparse
import html as html_lib
import json
import os
import re
import smtplib
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

import config

READY_DIR = Path("blogs/ready")


# ── Frontmatter parsing ───────────────────────────────────────────────────────

def parse_frontmatter(text: str) -> dict:
    """Extract fields from YAML frontmatter block (--- ... ---)."""
    meta = {}
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return meta
    fm = m.group(1)
    for key in ("title", "description", "category", "author"):
        hit = re.search(rf'^{key}:\s*"?([^"\n]+)"?', fm, re.MULTILINE)
        if hit:
            meta[key] = hit.group(1).strip()
    tags_hit = re.search(r"^tags:\s*(\[.*?\])", fm, re.MULTILINE)
    if tags_hit:
        try:
            meta["tags"] = json.loads(tags_hit.group(1))
        except Exception:
            meta["tags"] = []
    return meta


def get_body(text: str) -> str:
    """Return markdown content after the frontmatter block."""
    m = re.match(r"^---\s*\n.*?\n---\s*\n", text, re.DOTALL)
    return text[m.end():] if m else text


# ── Blog loader ───────────────────────────────────────────────────────────────

def load_ready_blogs() -> list[dict]:
    """Scan blogs/ready/ and return structured blog list."""
    if not READY_DIR.exists() or not any(READY_DIR.glob("*.md")):
        return []
    blogs = []
    for md_path in sorted(READY_DIR.glob("*.md")):
        text = md_path.read_text(encoding="utf-8")
        meta = parse_frontmatter(text)
        blogs.append({
            "title":           meta.get("title", md_path.stem),
            "meta_description": meta.get("description", ""),
            "category":        meta.get("category", "—"),
            "keywords_used":   meta.get("tags", []),
            "body":            get_body(text),
            "slug":            md_path.stem,
        })
    return blogs


# ── HTML builder ──────────────────────────────────────────────────────────────

def build_html(blogs: list[dict]) -> str:
    parts = [
        "<html><body style='font-family:sans-serif;max-width:800px;margin:auto;padding:20px'>"
    ]
    parts.append(
        f"<h1 style='border-bottom:2px solid #333;padding-bottom:10px'>"
        f"SEO Blog Batch — {len(blogs)} Articles</h1>"
    )
    for i, blog in enumerate(blogs, 1):
        title    = html_lib.escape(blog.get("title", "Untitled"))
        meta     = html_lib.escape(blog.get("meta_description", ""))
        keywords = html_lib.escape(", ".join(blog.get("keywords_used", [])))
        category = html_lib.escape(blog.get("category", ""))
        body_html = html_lib.escape(blog.get("body", "")).replace("\n", "<br>")
        parts.append(f"""
<div style='margin:30px 0;padding:20px;border:1px solid #ddd;border-radius:8px'>
  <h2 style='color:#1a1a1a;margin-top:0'>[{i}] {title}</h2>
  <p style='color:#666'><strong>Category:</strong> {category}</p>
  <p style='background:#f5f5f5;padding:8px;border-radius:4px'><strong>Meta:</strong> {meta}</p>
  <p><strong>Keywords:</strong> {keywords}</p>
  <hr style='border:none;border-top:1px solid #eee'>
  <div style='line-height:1.6'>{body_html}</div>
</div>""")
    parts.append("</body></html>")
    return "".join(parts)


# ── Email sender ──────────────────────────────────────────────────────────────

def send_email(html: str, blog_count: int) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[SEO Blogs] {blog_count} articles — intellistone-sci.com"
    msg["From"]    = config.EMAIL_USER
    msg["To"]      = config.EMAIL_TO
    msg.attach(MIMEText(html, "html", "utf-8"))
    with smtplib.SMTP_SSL(config.EMAIL_SMTP_HOST, config.EMAIL_SMTP_PORT, timeout=15) as server:
        server.login(config.EMAIL_USER, config.EMAIL_PASSWORD)
        server.sendmail(config.EMAIL_USER, config.EMAIL_TO, msg.as_string())


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Send ready blogs via QQ email.")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview what would be sent without connecting to SMTP.",
    )
    args = parser.parse_args()

    # ── Load blogs from ready/ ────────────────────────────────────────────────
    blogs = load_ready_blogs()

    if not blogs:
        print(
            "No blogs ready to send. "
            "Run pipeline first, then human-review drafts/, move approved to ready/."
        )
        sys.exit(0)

    print(f"Found {len(blogs)} blog(s) in {READY_DIR}:")
    for b in blogs:
        kws = ", ".join(b["keywords_used"][:3])
        print(f"  • {b['title']}  [{b['category']}]  keywords: {kws}…")

    # ── Dry-run: preview and stop ─────────────────────────────────────────────
    if args.dry_run:
        print(f"\n[DRY RUN] Would send to: {config.EMAIL_TO}")
        print(f"[DRY RUN] Subject: [SEO Blogs] {len(blogs)} articles — intellistone-sci.com")
        print(f"[DRY RUN] SMTP: {config.EMAIL_SMTP_HOST}:{config.EMAIL_SMTP_PORT}")
        print("\n[DRY RUN] Body previews:")
        for b in blogs:
            preview = b["body"].strip()[:200].replace("\n", " ")
            print(f"  [{b['slug']}]\n  {preview}…\n")
        print("[DRY RUN] No email sent.")
        sys.exit(0)

    # ── Validate credentials ──────────────────────────────────────────────────
    if not config.EMAIL_PASSWORD:
        print("ERROR: QQ_EMAIL_PASSWORD environment variable not set.")
        print("Get your QQ email authorization code from: QQ Mail Settings → Account → POP3/SMTP")
        sys.exit(1)
    if config.EMAIL_USER == "xxx@qq.com":
        print("ERROR: Set QQ_EMAIL_USER environment variable to your QQ email address.")
        sys.exit(1)

    # ── Send ──────────────────────────────────────────────────────────────────
    print(f"\nSending {len(blogs)} blog(s) to {config.EMAIL_TO} …")
    try:
        html = build_html(blogs)
        send_email(html, len(blogs))
        print("Email sent successfully!")
    except smtplib.SMTPAuthenticationError:
        print("ERROR: SMTP authentication failed. Check QQ_EMAIL_USER and QQ_EMAIL_PASSWORD.")
        print("Note: QQ_EMAIL_PASSWORD should be your QQ Mail authorization code, not your login password.")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR: Failed to send email: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
