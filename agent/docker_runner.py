"""Docker code execution functionality.

This module provides the DockerRunner class for safely executing Python code
in isolated Docker containers with automatic cleanup and comprehensive error handling.

Classes:
    DockerRunner: Handles code execution in Docker containers.

Example:
    Basic usage of the DockerRunner:

    ```python
    from docker_runner import DockerRunner

    runner = DockerRunner()
    result = runner.run_code("print('Hello, World!')")
    print(result)
    ```
"""

from pathlib import Path
import time
from typing import Any

import docker
from docker import APIClient
from rich.console import Console

from .logging_config import get_logger

logger = get_logger(__name__)
console = Console()


class DockerRunner:
    """Handles code execution in Docker containers with safety and isolation.

    This class provides a secure way to execute Python code by running it in
    isolated Docker containers. It handles container lifecycle, file management,
    network isolation, and automatic cleanup.

    Attributes:
        image (str): Docker image used for code execution.
        workdir (Path): Working directory for code files.
        network_disabled (bool): Whether network access is disabled in containers.
        auto_cleanup (bool): Whether to automatically delete files after execution.
        client (APIClient): Docker API client instance.

    Example:
        ```python
        # Basic usage with defaults
        runner = DockerRunner()
        result = runner.run_code("print('Hello, World!')")

        # Custom configuration
        runner = DockerRunner(image='python:3.12', workdir=Path('./custom_workspace'), network_disabled=False)
        ```
    """

    def __init__(
        self,
        image: str = 'python:3.13',
        workdir: Path | None = None,
        network_disabled: bool = True,
        auto_cleanup: bool = False,
        timeout: int = 30,
    ) -> None:
        """Initialize Docker runner with specified configuration.

        Sets up the Docker client connection and creates the working directory
        for temporary files. Tests the Docker connection to ensure it's available.

        Args:
            image (str): Docker image to use for code execution. Must be a valid
                Python image with the python interpreter available.
            workdir (Optional[Path]): Working directory for temporary files. If None,
                defaults to "./agent_workspace".
            network_disabled (bool): Whether to disable network access in containers
                for security. Defaults to True.
            auto_cleanup (bool): Whether to automatically delete files after execution.
                Defaults to False to allow code iteration.
            timeout (int): Maximum time in seconds to wait for code execution.
                Defaults to 30 seconds.

        Raises:
            Exception: If Docker connection fails or the Docker daemon is not available.

        Example:
            ```python
            # Use defaults
            runner = DockerRunner()

            # Custom configuration
            runner = DockerRunner(image='python:3.12-slim', workdir=Path('./my_workspace'), network_disabled=False)
            ```
        """
        self.image = image
        self.workdir = workdir or Path('./agent_workspace')
        self.network_disabled = network_disabled
        self.auto_cleanup = auto_cleanup
        self.timeout = timeout

        # Ensure workdir exists
        self.workdir.mkdir(exist_ok=True)

        try:
            self.client = APIClient(base_url='unix:///var/run/docker.sock', version='auto')
            # Test Docker connection
            self.client.ping()
            logger.info(f'Docker connection established, using image: {image}')
        except Exception as e:
            logger.error(f'Failed to connect to Docker: {e}')
            raise

    def run_code(self, code: str, filename: str = 'main.py', keep_file: bool = True) -> tuple[int, str]:
        """Execute Python code in a Docker container with configurable cleanup.

        Creates a file with the provided code, runs it in an isolated
        Docker container, and returns the execution output. File cleanup
        behavior depends on the auto_cleanup setting and keep_file parameter.

        Args:
            code (str): Python code to execute. Should be valid Python syntax.
            filename (str): Name for the file. Defaults to 'main.py'.
            keep_file (bool): Whether to keep the file after execution. Defaults to True.
                This is overridden by auto_cleanup=True.

        Returns:
            tuple[int, str]: Status code and a combined stdout and stderr output from the code execution.

        Raises:
            Exception: If Docker container creation fails, code execution fails,
                or file operations fail.

        Example:
            ```python
            runner = DockerRunner()

            # Simple code execution
            result = runner.run_code("print('Hello, World!')")

            # Custom filename
            result = runner.run_code('import math; print(math.pi)', filename='math_test.py')
            ```
        """
        logger.debug(f'Running code in Docker container with image: {self.image}')

        # Create file in workdir
        code_file = self.workdir / filename

        try:
            # Write code to file
            code_file.write_text(code)
            logger.debug(f'Created code file: {code_file}')

            # Create and run container
            status_code, output = self._run_container(filename)

            if status_code == 0:
                logger.info('Code execution completed successfully')
            else:
                logger.error('Code execution failed')
            return status_code, output

        except Exception as e:
            logger.error(f'Code execution failed: {e}')
            raise
        finally:
            # Clean up file only if auto_cleanup is enabled or keep_file is False
            should_cleanup = self.auto_cleanup or not keep_file
            if should_cleanup:
                try:
                    if code_file.exists():
                        code_file.unlink()
                        logger.debug(f'Cleaned up code file: {code_file}')
                except OSError as e:
                    logger.warning(f'Failed to clean up code file: {e}')
            else:
                logger.debug(f'Keeping code file for iteration: {code_file}')

    def _run_container(self, filename: str) -> tuple[int, str]:
        """Run the container and return output.

        Creates, starts, and manages a Docker container to execute the specified
        file. Handles container lifecycle and cleanup automatically.

        Args:
            filename (str): Name of the Python file to execute in the container.

        Returns:
            tuple[int, str]: The status code and the combined stdout and stderr output from the container execution.
            A status code of `0` should be success.

        Note:
            This is a private method used internally by run_code().
            The container is automatically removed after execution.
        """
        container = None

        try:
            # Create container
            container = self.client.create_container(
                image=self.image,
                command=f'python {filename}',
                volumes=['/app'],
                host_config=self.client.create_host_config(
                    binds={str(self.workdir.resolve()): {'bind': '/app', 'mode': 'rw'}},
                    network_mode='none' if self.network_disabled else 'bridge',
                ),
                working_dir='/app',
            )

            logger.debug(f'Created container: {container["Id"][:12]}')

            # Start container
            self.client.start(container['Id'])
            logger.debug('Container started')

            # Wait for completion with timeout
            start_time = time.time()
            while True:
                try:
                    # Check if container is still running
                    container_info = self.client.inspect_container(container['Id'])
                    if container_info['State']['Status'] != 'running':
                        status_code = container_info['State']['ExitCode']
                        logger.debug(f'Container finished with status code: {status_code}')
                        break

                    # Check timeout
                    if time.time() - start_time > self.timeout:
                        logger.warning(f'Container execution timed out after {self.timeout} seconds')
                        # Kill the container
                        self.client.kill(container['Id'])
                        status_code = 124  # Standard timeout exit code
                        break

                    # Sleep briefly to avoid busy waiting
                    time.sleep(0.1)

                except Exception as e:
                    logger.error(f'Error checking container status: {e}')
                    status_code = 1
                    break

            # Get logs
            output = self.client.logs(container['Id'], stdout=True, stderr=True)
            output_str = output.decode('utf-8', errors='replace')

            # Add timeout message if applicable
            if status_code == 124:
                output_str += f'\n[TIMEOUT] Code execution exceeded {self.timeout} seconds and was terminated.'

            return status_code, output_str

        finally:
            # Clean up container
            if container:
                try:
                    self.client.remove_container(container['Id'])
                    logger.debug(f'Removed container: {container["Id"][:12]}')
                except Exception as e:
                    logger.warning(f'Failed to remove container: {e}')

    def pull_image(self) -> None:
        """Pull the Docker image if not available locally.

        Downloads the specified Docker image from the registry if it's not
        already available on the local system. This is useful for ensuring
        the image is available before attempting to run containers.

        Raises:
            Exception: If the image pull fails due to network issues, invalid
                image name, or registry access problems.

        Example:
            ```python
            runner = DockerRunner(image='python:3.12')
            runner.pull_image()  # Ensure image is available
            ```
        """
        try:
            logger.info(f'Pulling Docker image: {self.image}')

            # Use high-level client for pulling (easier progress handling)
            high_level_client = docker.from_env()
            high_level_client.images.pull(self.image)

            logger.info(f'Successfully pulled image: {self.image}')
        except Exception as e:
            logger.error(f'Failed to pull image {self.image}: {e}')
            raise

    def list_images(self) -> list[dict[str, Any]]:
        """List available Docker images on the local system.

        Retrieves information about all Docker images available locally,
        including their IDs, tags, sizes, and creation dates.

        Returns:
            list: List of dictionaries containing image information with keys:
                - id: Short image ID (first 12 characters)
                - tags: List of image tags or ['<none>'] if untagged
                - size: Image size in bytes
                - created: Creation timestamp

        Raises:
            Exception: If Docker API call fails or Docker daemon is not accessible.

        Example:
            ```python
            runner = DockerRunner()
            images = runner.list_images()
            for img in images:
                print(f'Image: {img["tags"][0]}, Size: {img["size"]}')
            ```
        """
        try:
            images = self.client.images()
            return [
                {'id': img['Id'][:12], 'tags': img['RepoTags'] or ['<none>'], 'size': img['Size'], 'created': img['Created']}
                for img in images
            ]
        except Exception as e:
            logger.error(f'Failed to list images: {e}')
            raise

    def test_docker(self) -> bool:
        """Test Docker functionality by running a simple test.

        Executes a simple "Hello World" script to verify that Docker
        is working correctly and can execute Python code.

        Returns:
            bool: True if the test succeeds and Docker is working properly,
                False if the test fails or Docker is not available.

        Example:
            ```python
            runner = DockerRunner()
            if runner.test_docker():
                print('Docker is working correctly')
            else:
                print('Docker test failed')
            ```
        """
        try:
            test_code = "print('Docker test successful!')"
            status_code, result = self.run_code(test_code, 'test.py')
            return status_code == 0
        except Exception as e:
            logger.error(f'Docker test failed: {e}')
            return False

    def list_workspace_files(self) -> list[Path]:
        """List all Python files in the workspace directory.

        Returns:
            list[Path]: List of Python file paths in the workspace.

        Example:
            ```python
            runner = DockerRunner()
            files = runner.list_workspace_files()
            for file in files:
                print(f'File: {file.name}')
            ```
        """
        try:
            return list(self.workdir.glob('*.py'))
        except Exception as e:
            logger.warning(f'Failed to list workspace files: {e}')
            return []

    def get_file_content(self, filename: str) -> str | None:
        """Get the content of a file in the workspace.

        Args:
            filename (str): Name of the file to read.

        Returns:
            str | None: File content or None if file doesn't exist.

        Example:
            ```python
            runner = DockerRunner()
            content = runner.get_file_content('main.py')
            if content:
                print('Current code:', content)
            ```
        """
        try:
            file_path = self.workdir / filename
            if file_path.exists():
                return file_path.read_text()
            else:
                logger.warning(f'File not found: {filename}')
                return None
        except Exception as e:
            logger.error(f'Failed to read file {filename}: {e}')
            return None

    def save_file(self, filename: str, content: str) -> Path:
        """Save content to a file in the workspace.

        Args:
            filename (str): Name of the file to save.
            content (str): Content to write to the file.

        Returns:
            Path: Path to the saved file.

        Example:
            ```python
            runner = DockerRunner()
            file_path = runner.save_file('my_script.py', 'print("Hello, World!")')
            print(f'Saved to: {file_path}')
            ```
        """
        try:
            file_path = self.workdir / filename
            file_path.write_text(content)
            logger.info(f'Saved file: {file_path}')
            return file_path
        except Exception as e:
            logger.error(f'Failed to save file {filename}: {e}')
            raise

    def cleanup_workspace(self) -> None:
        """Clean up the workspace directory by removing Python files.

        Removes all .py files from the workspace directory to clean up
        any files that may have been left behind.

        Example:
            ```python
            runner = DockerRunner()
            # ... run some code ...
            runner.cleanup_workspace()  # Clean up files
            ```
        """
        try:
            files_removed = 0
            for file in self.workdir.glob('*.py'):
                file.unlink()
                logger.debug(f'Removed file: {file}')
                files_removed += 1
            logger.info(f'Workspace cleaned up ({files_removed} files removed)')
        except Exception as e:
            logger.warning(f'Failed to clean workspace: {e}')

    def get_stats(self) -> dict[str, Any]:
        """Get comprehensive statistics about the Docker runner.

        Returns detailed information about the runner's configuration
        and current state, including workspace status.

        Returns:
            dict: Dictionary containing statistics with keys:
                - image: Docker image being used
                - workdir: Path to the workspace directory
                - network_disabled: Whether network access is disabled
                - timeout: Execution timeout in seconds
                - workdir_exists: Whether the workspace directory exists
                - workdir_files: Number of files in the workspace

        Example:
            ```python
            runner = DockerRunner()
            stats = runner.get_stats()
            print(f'Using image: {stats["image"]}')
            print(f'Workspace files: {stats["workdir_files"]}')
            ```
        """
        return {
            'image': self.image,
            'workdir': str(self.workdir),
            'network_disabled': self.network_disabled,
            'timeout': self.timeout,
            'workdir_exists': self.workdir.exists(),
            'workdir_files': len(list(self.workdir.glob('*'))) if self.workdir.exists() else 0,
        }
