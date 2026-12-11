"""Run the TCMS CI checks against a new, isolated SQL Server TEST project."""

import argparse
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from time import monotonic
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[2]
PIP_CHECK = ("python", "-m", "pip", "--no-cache-dir", "check")


def local_docker():
    context = subprocess.check_output(["docker", "context", "show"], text=True).strip()
    endpoint = subprocess.check_output(
        [
            "docker",
            "context",
            "inspect",
            context,
            "--format",
            "{{.Endpoints.docker.Host}}",
        ],
        text=True,
    ).strip()
    if not endpoint.startswith(("unix://", "npipe:////./pipe/")):
        raise RuntimeError("CI requires a local Docker engine.")
    return ["docker", "--context", context]


def verify_compose(config, project):
    services = config["services"]
    if (
        config["name"] != project
        or config.get("volumes")
        or any(
            service.get("ports") or service.get("volumes")
            for service in services.values()
        )
        or not config["networks"]["database"]["internal"]
    ):
        raise RuntimeError(
            "CI Compose must use an isolated project with no published ports or volumes."
        )
    for name in ("backend", "backend-tests", "db-admin", "db-provision"):
        environment = services[name]["environment"]
        if environment["APP_ENV"] != "test" or environment["DB_NAME"] != "TCMS_TEST":
            raise RuntimeError("CI is restricted to TCMS_TEST.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--accept-sql-server-eula",
        action="store_true",
        help="Confirm you have read and accept the SQL Server Developer container license for TEST.",
    )
    if (
        not parser.parse_args().accept_sql_server_eula
        and os.environ.get("TCMS_CI_ACCEPT_SQL_SERVER_EULA") != "Y"
    ):
        parser.error(
            "Pass --accept-sql-server-eula or configure TCMS_CI_ACCEPT_SQL_SERVER_EULA=Y after review."
        )

    project = f"tcms-ci-{uuid4().hex[:12]}"
    report_dir = ROOT / "test-results" / "ci" / project
    report_dir.mkdir(parents=True)
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith("COMPOSE_")
        and key.upper() not in {"DOCKER_HOST", "DOCKER_CONTEXT"}
    }
    environment.update(
        COMPOSE_DISABLE_ENV_FILE="1",
        TCMS_CI_PROJECT=project,
        MSSQL_ACCEPT_EULA="Y",
        MSSQL_SA_PASSWORD="Aa9!" + secrets.token_hex(24),
        DB_PASSWORD="Aa9!" + secrets.token_hex(24),
        DB_MIGRATION_PASSWORD="Aa9!" + secrets.token_hex(24),
    )
    print(f"TCMS CI project: {project}", flush=True)
    steps = []
    compose = None
    cleanup = False

    def run(label, command, *, check=True, capture=False):
        print(f"== {label} ==", flush=True)
        start = monotonic()
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=environment,
            text=True,
            capture_output=capture,
            check=False,
        )
        steps.append(
            {
                "step": label,
                "exit_code": result.returncode,
                "seconds": round(monotonic() - start, 2),
            }
        )
        if check and result.returncode:
            raise subprocess.CalledProcessError(result.returncode, command)
        return result

    def compose_run(label, *arguments, **options):
        return run(label, [*compose, *arguments], **options)

    def one_off(label, service, *arguments):
        return compose_run(label, "run", "-T", "--rm", "--no-deps", service, *arguments)

    def collect_suite(label, service, report, arguments, *, options=()):
        container = f"{project}-{service}"
        report_path = f"/tmp/{report}"
        result = compose_run(
            label,
            "run",
            "-T",
            "--no-deps",
            "--name",
            container,
            *options,
            service,
            *arguments,
            check=False,
        )
        copied = run(
            f"Collect {report}",
            [*docker, "cp", f"{container}:{report_path}", str(report_dir / report)],
            check=False,
        )
        removed = run(f"Remove {service} container", [*docker, "rm", container], check=False)
        return result.returncode or copied.returncode or removed.returncode

    exit_code = 0
    try:
        docker = local_docker()
        compose = [
            *docker,
            "compose",
            "--project-name",
            project,
            "--profile",
            "ops",
            "--profile",
            "checks",
            "-f",
            "compose.yaml",
            "-f",
            "compose.test.yaml",
            "-f",
            "compose.ci.yaml",
        ]
        config = compose_run(
            "Validate Compose", "config", "--format", "json", capture=True
        )
        verify_compose(json.loads(config.stdout), project)
        cleanup = True
        compose_run(
            "Build backend and frontend images",
            "build",
            "backend",
            "backend-tests",
            "frontend",
            "frontend-tests",
        )
        one_off("Runtime pip check", "backend", *PIP_CHECK)
        one_off("TEST pip check", "backend-tests", *PIP_CHECK)
        one_off(
            "Ruff",
            "backend-tests",
            "python",
            "-m",
            "ruff",
            "check",
            "--no-cache",
            "--select=E4,E7,E9,F",
            "app",
            "migrations",
            "scripts",
            "tests",
        )
        compose_run(
            "Start fresh SQL Server",
            "up",
            "--detach",
            "--wait",
            "--wait-timeout",
            "150",
            "db",
        )
        one_off("Provision TEST", "db-provision")
        one_off("Alembic upgrade", "db-admin")
        one_off("Grant runtime schema access", "db-provision")
        one_off(
            "Seed synthetic rows",
            "db-admin",
            "python",
            "-m",
            "scripts.db.migrate",
            "seed",
        )
        one_off(
            "Verify SQL Server baseline",
            "db-admin",
            "python",
            "-m",
            "scripts.db.verify_baseline",
        )
        compose_run(
            "Start API and static frontend",
            "up",
            "--detach",
            "--wait",
            "--wait-timeout",
            "90",
            "backend",
            "frontend",
        )
        python_result = collect_suite(
            "pytest",
            "backend-tests",
            "pytest.xml",
            (
                "python",
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                "--junitxml=/tmp/pytest.xml",
            ),
        )
        browser_result = collect_suite(
            "Playwright",
            "frontend-tests",
            "playwright.xml",
            (
                "node",
                "node_modules/@playwright/test/cli.js",
                "test",
                "--reporter=line,junit",
            ),
            options=("-e", "PLAYWRIGHT_JUNIT_OUTPUT_FILE=/tmp/playwright.xml"),
        )
        exit_code = python_result or browser_result
    except subprocess.CalledProcessError as error:
        exit_code = error.returncode
    except KeyboardInterrupt:
        print("CI interrupted.", file=sys.stderr)
        exit_code = 130
    except (OSError, RuntimeError, ValueError) as error:
        print(f"CI setup failed: {error}", file=sys.stderr)
        exit_code = 1
    finally:
        if cleanup:
            removed = compose_run(
                "Clean CI containers and networks",
                "down",
                "--remove-orphans",
                check=False,
            )
            exit_code = exit_code or removed.returncode
        summary = {
            "test_case": "TC-ENV-07",
            "project": project,
            "exit_code": exit_code,
            "steps": steps,
        }
        (report_dir / "summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
        print(
            f"CI reports: {report_dir.relative_to(ROOT)} (exit {exit_code})", flush=True
        )
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
