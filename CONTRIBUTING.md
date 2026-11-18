# Contributing to Recruiter Agent

Thank you for your interest in contributing to Recruiter Agent!

## Development Workflow

1. Fork the repository and create your feature branch:
   ```bash
   git checkout -b feature/my-feature
   ```

2. Backend Development:
   ```bash
   cd backend
   python -m venv venv
   .\venv\Scripts\activate
   pip install -r requirements.txt
   pytest -v
   ```

3. Frontend Development:
   ```bash
   cd frontend
   npm install
   npm test
   npm run build
   ```

4. Code Style & Commit Guidelines:
   - Ensure all Pytest and Vitest test suites pass with 100% pass rate.
   - Do not commit `.env` or credential files.
   - Keep candidate scoring deterministic in `matching.py`.

5. Submit a Pull Request with a clear description of changes.
