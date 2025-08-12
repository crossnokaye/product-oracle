#!/usr/bin/env python3
"""
Docker command scripts for Product Oracle v2
Python-idiomatic build and deployment commands using subprocess
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path
from typing import List, Optional

# Configuration
PROJECT_NAME = "product-oracle"
DEFAULT_TAG = "latest"
DEFAULT_PORT = 8000


def run_command(
    cmd: List[str], check: bool = True, capture_output: bool = False
) -> subprocess.CompletedProcess:
    """Execute a command and handle errors gracefully."""
    print(f"Running: {' '.join(cmd)}")
    try:
        result = subprocess.run(
            cmd, check=check, capture_output=capture_output, text=True
        )
        if capture_output and result.stdout:
            print(result.stdout)
        return result
    except subprocess.CalledProcessError as e:
        print(f"Error running command: {e}")
        if capture_output and e.stderr:
            print(f"Error output: {e.stderr}")
        sys.exit(1)


def get_image_name(stage: str = "", tag: str = DEFAULT_TAG) -> str:
    """Generate Docker image name with optional stage suffix."""
    if stage:
        return f"{PROJECT_NAME}-{stage}:{tag}"
    return f"{PROJECT_NAME}:{tag}"


def docker_build(target: str = "development", tag: Optional[str] = None) -> None:
    """Build Docker image for specified target."""
    image_tag = tag or DEFAULT_TAG
    image_name = get_image_name(target, image_tag)

    cmd = [
        "docker",
        "build",
        "--target",
        target,
        "-t",
        image_name,
        "-f",
        "Dockerfile",
        ".",
    ]

    run_command(cmd)
    print(f"✅ Built {image_name}")


def docker_build_dev() -> None:
    """Build development Docker image."""
    docker_build("development", "dev")


def docker_build_prod() -> None:
    """Build production Docker image."""
    docker_build("production", "prod")


def docker_build_test() -> None:
    """Build testing Docker image."""
    docker_build("testing", "test")


def docker_run(
    image: str = "development", tag: str = "dev", port: int = DEFAULT_PORT
) -> None:
    """Run Docker container with appropriate settings."""
    image_name = get_image_name(image, tag)
    container_name = f"{PROJECT_NAME}-{image}"

    # Check if container already exists
    result = run_command(
        ["docker", "ps", "-a", "-q", "-f", f"name={container_name}"],
        capture_output=True,
        check=False,
    )

    if result.stdout.strip():
        print(f"Removing existing container: {container_name}")
        run_command(["docker", "rm", "-f", container_name])

    # Prepare docker run command
    cmd = [
        "docker",
        "run",
        "--name",
        container_name,
        "-p",
        f"{port}:{DEFAULT_PORT}",
        "-v",
        f"{os.getcwd()}/.langgraph_api:/app/.langgraph_api",
    ]

    # Add .env file if it exists
    env_file = Path(".env")
    if env_file.exists():
        cmd.extend(["-v", f"{env_file.absolute()}:/app/.env"])
        cmd.extend(["--env-file", str(env_file.absolute())])

    # Add interactive terminal for development
    if image == "development":
        cmd.extend(["-it", "--rm"])
    else:
        cmd.append("-d")

    cmd.append(image_name)

    run_command(cmd)

    if image != "development":
        print(f"✅ Container {container_name} started on port {port}")
        print(f"   View logs: uv run docker-logs")
        print(f"   Stop: docker stop {container_name}")


def docker_run_dev() -> None:
    """Run development Docker container interactively."""
    print("Starting development server...")
    print("Access LangGraph Studio at: http://localhost:8000")
    docker_run("development", "dev", DEFAULT_PORT)


def docker_run_prod() -> None:
    """Run production Docker container in background."""
    docker_run("production", "prod", DEFAULT_PORT)


def docker_test() -> None:
    """Run tests in Docker container."""
    image_name = get_image_name("testing", "test")
    container_name = f"{PROJECT_NAME}-test"

    cmd = [
        "docker",
        "run",
        "--rm",
        "--name",
        container_name,
        "-v",
        f"{os.getcwd()}/.langgraph_api:/app/.langgraph_api",
    ]

    # Add .env.test if it exists
    env_test = Path(".env.test")
    if env_test.exists():
        cmd.extend(["--env-file", str(env_test.absolute())])

    cmd.append(image_name)

    run_command(cmd)
    print("✅ Tests completed")


def docker_shell() -> None:
    """Open shell in running container or start new one."""
    container_name = f"{PROJECT_NAME}-development"

    # Check if container is running
    result = run_command(
        ["docker", "ps", "-q", "-f", f"name={container_name}"],
        capture_output=True,
        check=False,
    )

    if result.stdout.strip():
        # Exec into running container
        cmd = ["docker", "exec", "-it", container_name, "/bin/bash"]
    else:
        # Start new container with shell
        image_name = get_image_name("development", "dev")
        cmd = [
            "docker",
            "run",
            "--rm",
            "-it",
            "--name",
            container_name,
            "-v",
            f"{os.getcwd()}/.langgraph_api:/app/.langgraph_api",
            "-v",
            f"{os.getcwd()}:/app",
            "--entrypoint",
            "/bin/bash",
            image_name,
        ]

    run_command(cmd)


def docker_logs() -> None:
    """Show logs from running containers."""
    containers = [
        f"{PROJECT_NAME}-development",
        f"{PROJECT_NAME}-production",
    ]

    for container in containers:
        result = run_command(
            ["docker", "ps", "-q", "-f", f"name={container}"],
            capture_output=True,
            check=False,
        )

        if result.stdout.strip():
            print(f"\n=== Logs for {container} ===")
            run_command(
                ["docker", "logs", "--tail", "50", "-f", container], check=False
            )
            break
    else:
        print("No running containers found")
        print("Start a container with: uv run docker-run-dev")


def docker_clean() -> None:
    """Clean up Docker resources."""
    print("Cleaning up Docker resources...")

    # Stop and remove project containers
    result = run_command(
        ["docker", "ps", "-a", "-q", "-f", f"name={PROJECT_NAME}"],
        capture_output=True,
        check=False,
    )

    if result.stdout.strip():
        containers = result.stdout.strip().split("\n")
        print(f"Removing {len(containers)} container(s)...")
        for container in containers:
            run_command(["docker", "rm", "-f", container], check=False)

    # Remove project images
    result = run_command(
        ["docker", "images", "-q", f"{PROJECT_NAME}*"], capture_output=True, check=False
    )

    if result.stdout.strip():
        images = result.stdout.strip().split("\n")
        print(f"Removing {len(images)} image(s)...")
        for image in images:
            run_command(["docker", "rmi", "-f", image], check=False)

    # Clean up volumes (optional, asks for confirmation)
    volume_path = Path(".langgraph_api")
    if volume_path.exists():
        response = input("Remove .langgraph_api directory? (y/N): ")
        if response.lower() == "y":
            shutil.rmtree(volume_path)
            print("Removed .langgraph_api directory")

    print("✅ Docker cleanup complete")


def docker_compose_up() -> None:
    """Start services using docker-compose."""
    if not Path("docker-compose.yml").exists():
        print("docker-compose.yml not found!")
        sys.exit(1)

    cmd = ["docker", "compose", "up", "-d"]
    run_command(cmd)
    print("✅ Services started")
    print("   View logs: docker compose logs -f")
    print("   Stop: uv run docker-compose-down")


def docker_compose_down() -> None:
    """Stop services using docker-compose."""
    if not Path("docker-compose.yml").exists():
        print("docker-compose.yml not found!")
        sys.exit(1)

    cmd = ["docker", "compose", "down"]
    run_command(cmd)
    print("✅ Services stopped")


if __name__ == "__main__":
    # Allow running scripts directly
    if len(sys.argv) > 1:
        func_name = sys.argv[1].replace("-", "_")
        if hasattr(sys.modules[__name__], func_name):
            getattr(sys.modules[__name__], func_name)()
        else:
            print(f"Unknown command: {sys.argv[1]}")
            print("Available commands:")
            for name in dir(sys.modules[__name__]):
                if name.startswith("docker_"):
                    print(f"  {name.replace('_', '-')}")
    else:
        print("Usage: python scripts/docker_commands.py <command>")
        print("Available commands:")
        for name in dir(sys.modules[__name__]):
            if name.startswith("docker_"):
                print(f"  {name.replace('_', '-')}")
