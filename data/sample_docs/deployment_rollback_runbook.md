# Runbook: Deployment and Rollback

Document ID: RUNBOOK-DEPLOY-002
Application: Shared Platform Services
Owner: Platform Engineering
Last reviewed: 2026-09-20

## Pre-deployment checks
- Confirm approved change record and implementation window.
- Confirm deployment artifact version and checksum.
- Review service health, dependency health, and current error rate.
- Confirm the rollback artifact and rollback owner are available.
- Notify impacted support teams.

## Post-deployment validation
- Confirm instances are healthy and registered.
- Run smoke tests and validate key business transactions.
- Review logs, latency, error rate, and dependency failures.
- Monitor for the agreed observation window.

## Rollback decision
Initiate the approved rollback process when critical smoke tests fail, error rates breach the change's rollback threshold, or a material service regression is confirmed.
The change owner or incident commander must coordinate the rollback decision.

## Closure
Record deployed version, validation evidence, issues observed, rollback decision if applicable, and final change status.
