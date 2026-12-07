# Security Policy

## Supported Versions

Security fixes are provided for the latest published release of
`interactive-video-labs-core` and the current `main` branch. Older releases may
receive fixes when maintainers determine that an issue is severe or otherwise
appropriate for backporting.

| Version | Supported |
| :------ | :-------- |
| Latest published PyPI release | Yes |
| `main` branch | Yes |
| Older releases | No, except by maintainer discretion |

## Reporting a Vulnerability

Please report suspected vulnerabilities privately through GitHub:

1. Open the [security advisory form](https://github.com/interactive-video-labs/interactive-video-backend-core/security/advisories/new).
2. Describe the affected component and version, reproduction steps, potential
   impact, and any proof of concept or suggested remediation.
3. Do not include credentials, personal data, signed media URLs, or live
   service data in a public issue or report.

If private vulnerability reporting is unavailable, open a minimal GitHub issue
without sensitive details and note that you need a private channel. Do not
publish a full proof of concept or exploit before maintainers coordinate a
disclosure.

Reports are reviewed as time permits. We will acknowledge credible reports,
confirm whether the issue is accepted, and work with the reporter on an
appropriate fix and disclosure timeline. Timelines may vary based on severity,
reproducer quality, and maintainer availability.

Please allow maintainers to investigate and release a fix before public
disclosure. We will credit reporters who want to be acknowledged, unless they
prefer to remain anonymous.

## Security Considerations

This package provides backend models, decision and live-session logic, and
storage interfaces/adapters. Applications that integrate it remain responsible
for their API, WebSocket services, authentication, authorization, and
deployment security.

- Authenticate and authorize every API or WebSocket request in the host
  application, including access to users, sessions, rooms, and videos.
- Use HTTPS/WSS and short-lived, appropriately scoped credentials for media and
  API access. Never expose privileged API keys or secrets in client code or
  package configuration.
- Treat decision submissions and live-session events as untrusted input.
  Model validation checks data shape, but does not establish identity,
  permissions, room membership, or ownership.
- Establish playback entitlements using trusted server-side data before using
  the stream-token helpers. Keep signing credentials secure, scope issued
  credentials narrowly, and avoid logging signed URLs or tokens.
- Configure database access and protect stored decision and session data
  according to the host application's security requirements.

## Out of Scope

The following reports are not considered vulnerabilities by themselves unless
they demonstrate a security impact caused by this package:

- Issues that require physical access to an unlocked end-user device.
- Information exposed through application logs, database access, or other
  host-application configuration, without a package defect.
- Deployment weaknesses caused solely by missing authentication,
  authorization, or transport security in the integrating application.
- Vulnerabilities only in third-party dependencies, without a demonstrated
  impact in this package.
- Denial-of-service findings that require access to local development tooling
  or rely on unrealistic resource assumptions.

## Safe Testing

Do not test vulnerabilities against systems or accounts you do not own or have
explicit permission to test. Minimize test data, avoid modifying production
content, and stop testing if it could affect availability or privacy.
