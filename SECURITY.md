# Security

使用自己的采集与模型密钥。将密钥保存在本地，并通过私密渠道向维护者报告疑似泄露。

## Credentials and review data

- Store Qovia credentials in a local `.env` or shell environment. Supply model credentials via environment variables.
- Treat generated reports, snapshots, and debug output as review data. Review their contents before sharing and remove secrets and any personal data that the recipient does not need.
- With model analysis enabled, selected review text and related context are sent to the configured provider. Check that this use is appropriate for the data being analyzed.

## Reporting a vulnerability

Contact the repository maintainer privately with the affected file or workflow, a reproducible description, and the likely impact. Use GitHub private vulnerability reporting if the repository makes it available. Keep credentials and sensitive evidence out of issues, pull requests, and screenshots. Revoke an exposed key through its provider and replace it in your local configuration.
