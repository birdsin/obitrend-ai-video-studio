# Security and launch gates

- Do not store secrets in Git or client-side environment variables.
- Use separate development, staging and production environments.
- Enforce authentication and per-resource ownership checks server-side.
- Require MFA for administrators.
- Use signed, short-lived media URLs and private buckets.
- Validate MIME type, file size and media duration.
- Keep an append-only credit transaction ledger.
- Verify payment webhooks server-side and make them idempotent.
- Apply per-user concurrency, duration and spend limits.
- Record model license approval and dataset provenance.
- Provide user reporting, takedown and deletion workflows.
- Back up database metadata and test restoration.
- Never expose worker endpoints or GPU credentials publicly.
- Do not enable paid generation until real worker tests, credit settlement and refunds pass.
