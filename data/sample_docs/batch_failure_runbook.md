# Runbook: Scheduled Batch Failure

Document ID: RUNBOOK-BATCH-001
Application: Investment Processing
Owner: Production Engineering
Last reviewed: 2026-10-15

## Symptoms
- Scheduler reports a non-zero exit code.
- Expected output file is missing or has an unexpected record count.
- Downstream processing remains in a waiting state.

## Initial triage
1. Confirm the affected job name, business date, environment, and scheduler execution ID.
2. Check scheduler logs for the first failing task and capture the exact error code.
3. Check whether upstream input files arrived and whether file size and naming conventions match the interface contract.
4. Check available disk space and filesystem permissions on the worker.
5. Review application logs around the failure window and correlate using the execution ID.

## Recovery
1. Do not rerun a production batch until duplicate-processing risk and downstream state are understood.
2. Engage the application owner if data validation failed or the output is partially written.
3. Follow the approved restart procedure for the specific job.
4. Verify output record counts and downstream completion before closing the incident.

## Escalation
Escalate to the application owner and incident manager when data integrity is uncertain, the business processing window is at risk, or the same job fails after an approved restart.

## Required incident notes
Record job name, business date, environment, execution ID, first error, checks performed, restart approval, and validation results.
