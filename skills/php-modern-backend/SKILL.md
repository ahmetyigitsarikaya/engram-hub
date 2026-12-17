---
name: php-modern-backend
description: >-
  Engineer secure, strict PHP 8.2+ backends (framework or framework-less) using
  declare(strict_types=1), PDO prepared statements, session/CSRF hardening,
  Composer PSR-4 or zero-Composer clean layouts, and safe media/image handling.
triggers:
  - php
  - pdo
  - composer
  - laravel
  - symfony
  - phpstan
  - csrf
  - session
tools:
  - tools/security_code_auditor.py
  - tools/sql_schema_auditor.py
  - memory:search_memory
priority: high
---

# Modern PHP 8.x Backend Engineering

Write strict, predictable PHP 8.2+ code with typed properties, enums, parameterized PDO queries, and hardened session/upload boundaries—whether inside Laravel/Symfony or a lean framework-less deployment.

## 1. Strict Language & Architecture Standards
- **Strict Types Everywhere**: Begin every PHP file with `declare(strict_types=1);`. Use typed properties, union types, `readonly` DTO classes, backed `enum`s, and `match` expressions.
- **Clean Separation**: Keep HTTP entrypoints (`public/index.php`) outside business logic (`src/`). Support both Composer PSR-4 autoloading and a minimal custom `spl_autoload_register` when running in zero-Composer shared hosting.
- **Database Safety (PDO)**: Always configure `PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION` and `PDO::ATTR_EMULATE_PREPARES => false`. Bind every variable through prepared statements. See [references/pdo-security.md](./references/pdo-security.md).

## 2. Session, CSRF, Output & Media Hardening
- **Output Escaping**: Escape all HTML output with `htmlspecialchars($val, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8')` (or Blade/Twig auto-escaping).
- **Session & CSRF**: Set `session.cookie_httponly=1`, `session.cookie_secure=1`, `session.cookie_samesite=Lax`, call `session_regenerate_id(true)` on login, and verify per-session CSRF tokens with `hash_equals()`.
- **Safe Uploads & Media Optimization**: Validate file size, `finfo_file()` MIME type, and image dimensions (`getimagesize()`), generate random filenames (`bin2hex(random_bytes(16))`), store outside web-executable paths, and convert/resize uploaded images to WebP/AVIF via GD/Imagick.

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** interpolate `$_GET`/`$_POST`/`$_COOKIE` into SQL strings, `shell_exec()`, `eval()`, or `include`/`require` paths (LFI/RFI).
- **NEVER** call `unserialize()` on untrusted input (`json_decode(..., true, 512, JSON_THROW_ON_ERROR)` instead).
- **NEVER** hash passwords with `md5()` or `sha1()`—use `password_hash($pw, PASSWORD_ARGON2ID)` and `password_verify()`.
- **NEVER** leave `var_dump()`, `dd()`, or `display_errors=1` enabled in production.

## 4. Verification Commands
```bash
php -l src/**/*.php
vendor/bin/phpstan analyse --level=8
vendor/bin/phpunit
```

## 5. Pre-Delivery Checklist
- [ ] `declare(strict_types=1);` in all PHP files; `PDO::ATTR_EMULATE_PREPARES => false`.
- [ ] Zero raw SQL concatenation, `eval`, `unserialize`, or unescaped HTML output.
- [ ] `php -l`, static analysis (`phpstan`), and tests executed fresh and passing.
