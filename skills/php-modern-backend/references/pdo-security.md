# PHP PDO & Security Hardening Reference

```php
<?php
declare(strict_types=1);

$pdo = new PDO($dsn, $user, $pass, [
    PDO::ATTR_ERRMODE            => PDO::ERRMODE_EXCEPTION,
    PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
    PDO::ATTR_EMULATE_PREPARES   => false,
]);
```
- **CSRF Verification**: `if (!hash_equals($_SESSION['csrf_token'] ?? '', $_POST['_token'] ?? '')) { http_response_code(403); exit; }`
- **Upload Safety**: Disable PHP execution in `uploads/` via Nginx/Apache config and verify magic bytes with `finfo`.
