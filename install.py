#!/usr/bin/env python3
"""
AiSkillSet Interactive Installer Wizard & CLI (Antigravity).

Pure Python stdlib — zero external dependencies.
Supports interactive TUI menu as well as non-interactive flags:
  python install.py                  # Interactive wizard
  python install.py --yes            # Install with smart defaults
  python install.py --doctor         # Health check only
  python install.py --uninstall      # Safe uninstall (preserves brain.db)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, Optional

REPO_ROOT = Path(__file__).resolve().parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from installer_core import (
    Ansi,
    AntigravityAdapter,
    discover_repo_skills,
    discover_repo_workflows,
    get_brain_dir,
    install_or_reconfigure,
    load_install_state,
    read_repo_version,
    run_doctor,
    test_symlink_support,
    uninstall_aiskillset,
    update_installation,
)


def _prompt(label: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    val = input(f"{label}{suffix}: ").strip()
    return val if val else default


def _prompt_yes_no(label: str, default: bool = True) -> bool:
    hint = "E/h" if default else "e/H"
    val = input(f"{label} ({hint}): ").strip().lower()
    if not val:
        return default
    return val in ("e", "evet", "y", "yes", "1")


def print_doctor_report(c: Ansi, report: Dict) -> None:
    print()
    print(c.bold("=== AiSkillSet Durum & Sağlık Kontrolü (Doctor) ==="))
    for chk in report.get("checks", []):
        badge = c.green("[OK]  ") if chk["ok"] else c.red("[FAIL]")
        print(f"  {badge} {chk['name']:18s} — {chk['detail']}")
    overall = c.green("SAĞLIKLI (PASS)") if report.get("ok") else c.red("SORUN TESPİT EDİLDİ (FAIL)")
    print(f"  Genel Durum: {overall}")
    print()


def run_interactive_install(c: Ansi, home_dir: Optional[Path] = None) -> int:
    version = read_repo_version(REPO_ROOT)
    prev_state = load_install_state(home_dir)
    detected = AntigravityAdapter.detect_paths(home_dir)
    if prev_state and prev_state.get("antigravity_paths"):
        detected.update(prev_state["antigravity_paths"])

    print()
    print(c.cyan(c.bold(f"--- Adım 1/4: Antigravity Yolları (v{version}) ---")))
    for k, v in detected.items():
        print(f"  {c.dim(k + ':'):20s} {v}")

    if _prompt_yes_no("Tespit edilen yolları özelleştirmek ister misiniz?", default=False):
        for k in list(detected.keys()):
            detected[k] = _prompt(f"  {k}", detected[k])

    print()
    print(c.cyan(c.bold("--- Adım 2/4: Kurulum Modu ---")))
    print("  1) register (Önerilen) — skills.json üzerinden doğrudan repo klasörünü kaydeder")
    print("  2) copy                — skill klasörlerini ~/.gemini/config/skills altına kopyalar")
    print("  3) symlink             — sembolik bağlantı oluşturur (Windows'ta yetki gerektirir)")
    default_mode = prev_state.get("mode", "register") if prev_state else "register"
    mode_map = {"1": "register", "2": "copy", "3": "symlink"}
    raw_mode = _prompt("Mod seçin (1/2/3 veya register/copy/symlink)", default_mode).lower()
    mode = mode_map.get(raw_mode, raw_mode if raw_mode in ("register", "copy", "symlink") else "register")

    if mode == "symlink":
        ok_sym, msg_sym = test_symlink_support(Path(detected["skills_dir"]))
        if not ok_sym:
            print(c.yellow(f"  [UYARI] {msg_sym}"))
            fallback = _prompt("  Güvenli geçiş modu seçin (register / copy)", "register").lower()
            mode = fallback if fallback in ("register", "copy") else "register"

    print()
    print(c.cyan(c.bold("--- Adım 3/4: Kalıcı Hafıza (Brain DB) ve Python Ortamı ---")))
    default_db = (
        prev_state.get("brain_db_path")
        if prev_state and prev_state.get("brain_db_path")
        else str(get_brain_dir(home_dir) / "brain.db")
    )
    brain_db = _prompt("BRAIN_DB_PATH yolu", default_db)
    default_venv = bool(prev_state.get("use_venv", False)) if prev_state else False
    use_venv = _prompt_yes_no("Proje içinde izole .venv oluşturulsun mu? (Hayır = mevcut Python)", default=default_venv)

    skills_count = len(discover_repo_skills(REPO_ROOT))
    wf_count = len(discover_repo_workflows(REPO_ROOT))

    print()
    print(c.cyan(c.bold("--- Adım 4/4: Kurulum Özeti ---")))
    print(f"  Sürüm          : v{version}")
    print(f"  Repo Klasörü   : {REPO_ROOT}")
    print(f"  Mod            : {mode}")
    print(f"  Skill / Workflow: {skills_count} skill, {wf_count} slash workflow")
    print(f"  Brain DB       : {brain_db}")
    print(f"  Global Rules   : {detected['global_rules']} (yalnızca AISKILLSET bloğu)")
    print(f"  MCP Config     : {detected['mcp_config']} (yalnızca agent-brain birleştirilir)")
    print(f"  .venv          : {'Evet' if use_venv else 'Hayır (mevcut Python)'}")

    if not _prompt_yes_no("\nKuruluma devam edilsin mi?", default=True):
        print(c.yellow("Kurulum iptal edildi."))
        return 0

    res = install_or_reconfigure(
        REPO_ROOT,
        mode=mode,
        use_venv=use_venv,
        brain_db_path=brain_db,
        antigravity_paths=detected,
        home_dir=home_dir,
        previous_state=prev_state,
    )
    print(c.green(f"\nKurulum tamamlandı! Durum dosyası: {res['state_path']}"))
    if res["backups"]:
        print(c.dim(f"Alınan yedekler ({len(res['backups'])}): {', '.join(res['backups'])}"))

    doc = run_doctor(REPO_ROOT, home_dir=home_dir)
    print_doctor_report(c, doc)
    print(c.cyan("Antigravity'yi yeniden başlatın veya MCP sunucularını yenileyin."))
    return 0 if doc["ok"] else 1


def run_interactive_menu(c: Ansi, home_dir: Optional[Path] = None) -> int:
    ver = read_repo_version(REPO_ROOT)
    state = load_install_state(home_dir)
    status_line = (
        c.green(f"Kurulu (v{state.get('installed_version')}, mod={state.get('mode')})")
        if state
        else c.yellow("Henüz kurulmadı")
    )

    print(c.bold(c.cyan(f"\n===================================================")))
    print(c.bold(c.cyan(f"   AiSkillSet Antigravity Kurulum Sihirbazı v{ver}")))
    print(c.bold(c.cyan(f"===================================================")))
    print(f"  Durum: {status_line}\n")
    print("  1) Kur / Yeniden Kur (Install / Reconfigure)")
    print("  2) Güncelle (Update)")
    print("  3) Durum & Sağlık Kontrolü (Doctor)")
    print("  4) Kaldır (Uninstall — brain.db korunur)")
    print("  0) Çıkış\n")

    choice = _prompt("Seçiminiz", "1")
    if choice == "1":
        return run_interactive_install(c, home_dir=home_dir)
    if choice == "2":
        plan = update_installation(REPO_ROOT, home_dir=home_dir)
        if not plan.get("ok"):
            print(c.red(f"Hata: {plan.get('error')}"))
            return 1
        print(c.green(f"\nGüncelleme tamamlandı: v{plan['old_version']} -> v{plan['new_version']}"))
        if plan.get("doctor"):
            print_doctor_report(c, plan["doctor"])
        return 0 if plan.get("doctor", {}).get("ok", True) else 1
    if choice == "3":
        doc = run_doctor(REPO_ROOT, home_dir=home_dir)
        print_doctor_report(c, doc)
        return 0 if doc["ok"] else 1
    if choice == "4":
        if not _prompt_yes_no("AiSkillSet Antigravity'den kaldırılsın mı? (brain.db ve diğer ayarlarınız korunur)", default=False):
            print(c.yellow("İptal edildi."))
            return 0
        res = uninstall_aiskillset(REPO_ROOT, home_dir=home_dir)
        if not res.get("ok"):
            print(c.red(f"Hata: {res.get('error')}"))
            return 1
        print(c.green("Kaldırma tamamlandı."))
        print(f"  Korunan hafıza veritabanı: {res.get('preserved_brain_db')}")
        return 0
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="AiSkillSet Antigravity Installer (pure Python stdlib)")
    p.add_argument("--yes", "-y", action="store_true", help="Non-interactive install with smart defaults")
    p.add_argument("--mode", choices=("register", "copy", "symlink"), default="register")
    p.add_argument("--profile", default=None, help="Activate a skill profile from profiles/*.json (e.g. fullstack-web, all)")
    p.add_argument("--venv", action="store_true", help="Create/use local .venv (default: current Python)")
    p.add_argument("--brain-db", default=None, help="Custom path for brain.db")
    p.add_argument("--doctor", action="store_true", help="Run health checks and exit")
    p.add_argument("--uninstall", action="store_true", help="Safely remove AiSkillSet without touching brain.db")
    p.add_argument("--no-color", action="store_true", help="Disable ANSI colors")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    c = Ansi(enabled=False if args.no_color else None)

    if args.doctor:
        doc = run_doctor(REPO_ROOT)
        print_doctor_report(c, doc)
        return 0 if doc["ok"] else 1

    if args.uninstall:
        res = uninstall_aiskillset(REPO_ROOT)
        if not res.get("ok"):
            print(c.red(f"Error: {res.get('error')}"))
            return 1
        print(c.green("AiSkillSet uninstalled cleanly."))
        print(f"Preserved Brain DB: {res.get('preserved_brain_db')}")
        return 0

    if args.yes:
        prev = load_install_state()
        mode = args.mode
        if mode == "symlink":
            detected = AntigravityAdapter.detect_paths()
            ok_sym, msg_sym = test_symlink_support(Path(detected["skills_dir"]))
            if not ok_sym:
                print(c.yellow(f"[WARN] {msg_sym} Falling back to 'register' mode."))
                mode = "register"
        res = install_or_reconfigure(
            REPO_ROOT,
            mode=mode,
            use_venv=args.venv,
            brain_db_path=args.brain_db,
            previous_state=prev,
            profile=args.profile,
        )
        print(c.green(f"Installed AiSkillSet v{res['state']['installed_version']} (mode={mode})."))
        doc = run_doctor(REPO_ROOT)
        print_doctor_report(c, doc)
        return 0 if doc["ok"] else 1

    try:
        return run_interactive_menu(c)
    except KeyboardInterrupt:
        print("\nİptal edildi.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
