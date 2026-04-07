# MonTool - Prometheus + Grafana + User-Approval Alerting

This project boots a monitoring stack with a callback approval flow.

## Components
- Prometheus (metrics + alert rules)
- Grafana (visualization)
- Alertmanager (route to webhook)
- Backend (alert approval API)

## Quick start
1. `cd "c:\Users\avani.kulkarni\Avani's folder\MonTool"`
2. `docker compose up --build`
3. Open:
   - Prometheus: http://localhost:9090
   - Grafana: http://localhost:3000 (admin/admin)
   - Alertmanager: http://localhost:9093
   - Backend: http://localhost:8000/api/health

## Demo alert workflow
1. Trigger a synthetic alert in Prometheus (via Expression UI or one of matching rules).
2. Confirm webhook delivery in backend route `POST /api/alerts/webhook`.
3. View pending alerts `GET /api/alerts`.
4. Approve `/api/alerts/{id}/approve` or deny `/api/alerts/{id}/deny`.

## Next enhancements
- add user auth (JWT, RBAC)
- add notifications (Slack, email)
- implement remediation actions
- add UI for manual workflow
