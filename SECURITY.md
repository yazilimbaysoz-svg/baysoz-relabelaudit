# Security Policy

**Project:** relabelproof  
**Maintainer:** Baysöz Labs <baysozlabs@proton.me>

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |

## Reporting a vulnerability

Please report security issues privately to **Baysöz Labs** at `baysozlabs@proton.me`.

Include:
- affected version/commit
- reproduction steps or proof of concept
- impact assessment
- suggested fix (if available)

We will acknowledge reports and work on a fix. Please do not open public issues for undisclosed vulnerabilities.

## Security model

relabelproof is an offline CLI/library. It:

- reads local YAML/JSON inputs provided by the operator
- performs deterministic static analysis and simulation
- writes reports to stdout or a local output file

It does **not**:
- make network requests
- execute shell commands
- load remote schemas
- use LLMs or external services
- require credentials

## Input handling

- YAML is parsed with `yaml.safe_load`.
- Rule structures are validated before analysis.
- Invalid regexes are reported as findings/input errors; they are not executed in shells.
- Output paths are treated as local filesystem destinations supplied by the user.

## Supply chain

- Minimal runtime dependency: `PyYAML`.
- CI runs pytest, ruff, and semgrep.
- Releases should be built from tagged source.

## Hardening notes

- Regex-heavy workloads can be CPU-expensive on pathological patterns; run with normal CI timeouts.
- Do not run untrusted config linting with elevated privileges.
- Review SARIF/output artifacts before publishing in sensitive pipelines.

## Contact

Baysöz Labs — <baysozlabs@proton.me> — https://github.com/yazilimbaysoz-svg
