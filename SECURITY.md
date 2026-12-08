# Security Policy

## Supported versions

Only the `main` branch is supported.

## Reporting a vulnerability

Do not open a public issue or pull request for a security problem.
Report it privately to the repository owner (menarzullayev) through GitHub's private vulnerability reporting, or by direct message.
Include the affected component, steps to reproduce, and the expected impact.

## Handling secrets

- Secrets are never committed. `.env.example` holds placeholders only.
- Production secrets are sops + age encrypted files (`*.enc.env`, rules in `.sops.yaml`). The age private key lives outside the repository.
- Userbot session files, databases and logs are ignored by git (see `.gitignore`).
- The CI secret scan (gitleaks) runs on every pull request.
- If a secret is exposed, rotate it first, then remove it from the history.

## Known open items

- The public API (`/api/*`) has no authentication and allows all origins (CORS `*`), and its story-monitor endpoints can change state. Owner decision needed: authentication and an origin allow-list before the API is exposed.
