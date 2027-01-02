# Changelog

## 1.10.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.9.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.8.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.7.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.6.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.5.0 — work-in-progress checkpoint

- Fixed OIDC JWT token signing: changed from HS256 to RS256 in test fixtures
  (backend/tests/conftest.py)
- All 6 OIDC authentication tests pass (TestOIDCAuthentication)
- All 27 backend tests pass

Partial code published for continued development. Known issues: STATUS.md.

## 1.4.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.3.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.2.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.1.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.0.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

All notable changes to this project will be documented in this file.

## [1.0.0] - 2026-10-22

### Added
- FastAPI backend with SQLite persistence
- React + TypeScript + Vite frontend
- Evaluation CRUD API with pagination and filtering
- Evaluation runs with model configuration
- Metrics tracking (accuracy, F1, custom metrics)
- OIDC authentication with Keycloak (realm export included)
- Role-based authorization (admin, operator, analyst)
- Dockerfiles for backend and frontend
- Docker Compose with Keycloak
- CI/CD workflow (backend tests, frontend build/test, Docker builds)
- 21 backend tests (API + service layer)
- 8 frontend tests (components + pages)
- Deterministic offline evaluation engine core
- LLM provider adapters (OpenAI-compatible, Anthropic, Gemini, Ollama)

---

Alan Vo · [alanvo.net](https://alanvo.net) · [X: @alanvoasi](https://x.com/alanvoasi)
