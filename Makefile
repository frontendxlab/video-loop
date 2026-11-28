.PHONY: dev dev-backend dev-frontend check-tech-checklist

# Run all 12 verification checks from the success criteria.
# Stops on the first failure and exits with the failing command's exit code.
check-tech-checklist:
	@echo "==> Running tech checklist..."
	@bash -c 'set -e; \
		_run_check() { name="$$1"; shift; "$$@"; echo "PASS: $$name"; }; \
		_run_check "Spring tokens loaded by all 4 engines" uv run pytest tests/engine/test_spring_tokens_loaded.py -q; \
		_run_check "No fabricated timings" uv run pytest tests/audio/test_no_fabricated_timings.py -q; \
		_run_check "Word alignment accuracy" uv run pytest tests/audio/test_word_alignment_accuracy.py -q; \
		_run_check "WorkflowAgent base contract" uv run pytest tests/agents/test_base_contract.py -q; \
		_run_check "Six workflow agents registered with deterministic prefs" uv run pytest tests/agents/test_registry.py -q; \
		_run_check "Director workflow routing" uv run pytest tests/director/test_workflow_routing.py -q; \
		_run_check "Remotion spring flyout" uv run pytest tests/engine/test_remotion_flyout.py -q; \
		_run_check "Animotion spring flyout" uv run pytest tests/engine/test_animotion_flyout.py -q; \
		_run_check "Hyperframes + Manim spring flyout" uv run pytest tests/engine/test_hyperframes_flyout.py tests/engine/test_manim_spring.py -q; \
		_run_check "E2E 6 workflows" uv run pytest tests/e2e/test_six_workflows.py -q; \
		_run_check "Frame reviewer L1-L5 zero issues" uv run pytest tests/e2e/test_frame_reviewer_pass.py -q; \
		_run_check "Tech-checklist CI presence" grep -q "check-tech-checklist" .github/workflows/ci.yml; \
		echo "==> All 12 checks passed."'

# Start both backend (FastAPI) and frontend (Vite) for local development.
# Uses uv for Python env and pnpm for web.
# Trap ensures both processes are killed on Ctrl-C.
dev:
	@echo "==> Starting VideoForge dev environment..."
	@trap 'echo "==> Shutting down..."; kill 0' EXIT; \
		uv run uvicorn videoforge.api.app:create_app --factory --reload --host 0.0.0.0 --port 8000 & \
		cd web && pnpm dev & \
		wait

# Python backend only
dev-backend:
	uv run uvicorn videoforge.api.app:create_app --factory --reload --host 0.0.0.0 --port 8000

# Web frontend only (proxy /api to localhost:8000)
dev-frontend:
	cd web && pnpm dev
