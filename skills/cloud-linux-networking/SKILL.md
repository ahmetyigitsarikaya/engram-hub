---
name: cloud-linux-networking
description: >-
  Harden Linux servers, author least-privilege systemd units, configure
  Nginx/Caddy reverse proxies with TLS/HTTP2, manage DNS/firewalls (nftables/ufw),
  apply Docker/KVM/Firecracker isolation, and debug network/TCP issues.
triggers:
  - linux
  - systemd
  - nginx
  - caddy
  - tls
  - dns
  - firewall
  - kvm
  - firecracker
  - networking
tools:
  - tools/docker_infra_auditor.py
  - memory:search_memory
priority: high
---

# Cloud, Linux Hardening & Networking

Assume every exposed port on the public internet is probed within minutes. Default-deny ingress, isolate services, and make every network hop observable.

## 1. Linux Host & systemd Hardening
- **Least-Privilege Services**: Run daemons under dedicated unprivileged system users (`DynamicUser=yes` or `User=app`), with systemd sandboxing (`NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `ReadWritePaths=/var/lib/app`). See [references/systemd-hardening.md](./references/systemd-hardening.md).
- **SSH & Firewall Baseline**: Disable SSH password auth and root login (`PasswordAuthentication no`, `PermitRootLogin no`), enforce key-only access, and configure default-deny ingress (`ufw` / `nftables`) allowing only `22` (or WireGuard/Tailscale), `80`, and `443`.
- **Virtualization & Containers**: Use Docker with non-root users, read-only rootfs (`--read-only`), and dropped capabilities (`--cap-drop=ALL`); use KVM/Firecracker microVMs when running untrusted multi-tenant code.

## 2. Reverse Proxy, TLS & Network Debugging
- **Nginx / Caddy Discipline**: Enforce TLS 1.2/1.3, HSTS, explicit `proxy_read_timeout`/`proxy_connect_timeout`, `client_max_body_size`, and forward `X-Forwarded-For` + `X-Forwarded-Proto` only from trusted proxies.
- **Systematic Network Diagnostics**: Isolate layers in order: DNS (`dig`/`resolvectl`) -> routing/port (`ss -tulpn`, `ip route`) -> TLS (`openssl s_client -connect host:443`) -> HTTP (`curl -svI`).

## 3. Anti-Patterns (Kesinlikle Yapma)
- **NEVER** expose internal databases (`5432`, `3306`, `6379`, `27017`) or admin panels directly on `0.0.0.0` without firewall/VPN isolation.
- **NEVER** run custom application binaries as `root` in systemd or Docker.
- **NEVER** ignore `nginx -t` or `systemd-analyze verify` before reloading production daemons.

## 4. Verification Commands
```bash
python tools/docker_infra_auditor.py . --fail-on high
# Linux: nginx -t && systemd-analyze security <unit>.service
```

## 5. Pre-Delivery Checklist
- [ ] All services run non-root with explicit restart policies, resource limits, and log rotation.
- [ ] Default-deny firewall verified; internal ports bound to `127.0.0.1` or private overlay network.
- [ ] Reverse proxy config tested (`nginx -t` / `caddy validate`) and TLS verified.
