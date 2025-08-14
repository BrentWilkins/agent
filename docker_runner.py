"""
Docker code execution functionality.
"""
import logging
from pathlib import Path
from typing import Optional

import docker
from docker import APIClient
from rich.console import Console

logger = logging.getLogger(__name__)
console = Console()


class DockerRunner:
    """Handles code execution in Docker containers."""

    def __init__(
        self,
        image: str = "python:3.13",
        workdir: Optional[Path] = None,
        network_disabled: bool = True
    ):
        """Initialize Docker runner.

        Args:
            image: Docker image to use for execution
            workdir: Working directory for temporary files
            network_disabled: Whether to disable network access in container
        """
        self.image = image
        self.workdir = workdir or Path("./agent_workspace")
        self.network_disabled = network_disabled

        # Ensure workdir exists
        self.workdir.mkdir(exist_ok=True)

        try:
            self.client = APIClient(base_url='unix:///var/run/docker.sock', version='auto')
            # Test Docker connection
            self.client.ping()
            logger.info(f"Docker connection established, using image: {image}")
        except Exception as e:
            logger.error(f"Failed to connect to Docker: {e}")
            raise

    def run_code(self, code: str, filename: str = "main.py") -> str:
        """Execute Python code in a Docker container.

        Args:
            code: Python code to execute
            filename: Name for the temporary file

        Returns:
            Execution output (stdout + stderr)

        Raises:
            Exception: If execution fails
        """
        logger.debug(f"Running code in Docker container with image: {self.image}")

        # Create temporary file in workdir
        temp_file = self.workdir / filename

        try:
            # Write code to temporary file
            temp_file.write_text(code)
            logger.debug(f"Created temporary file: {temp_file}")

            # Create and run container
            output = self._run_container(filename)

            logger.info("Code execution completed successfully")
            return output

        except Exception as e:
            logger.error(f"Code execution failed: {e}")
            raise
        finally:
            # Clean up temporary file
            try:
                if temp_file.exists():
                    temp_file.unlink()
                    logger.debug(f"Cleaned up temporary file: {temp_file}")
            except OSError as e:
                logger.warning(f"Failed to clean up temporary file: {e}")

    def _run_container(self, filename: str) -> str:
        """Run the container and return output.

        Args:
            filename: Name of the file to execute

        Returns:
            Container output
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
                    network_mode='none' if self.network_disabled else 'bridge'
                ),
                working_dir='/app',
            )

            logger.debug(f"Created container: {container['Id'][:12]}")

            # Start container
            self.client.start(container['Id'])
            logger.debug("Container started")

            # Wait for completion
            exit_code = self.client.wait(container['Id'])
            logger.debug(f"Container finished with exit code: {exit_code}")

            # Get logs
            output = self.client.logs(container['Id'], stdout=True, stderr=True)
            return output.decode('utf-8', errors='replace')

        finally:
            # Clean up container
            if container:
                try:
                    self.client.remove_container(container['Id'])
                    logger.debug(f"Removed container: {container['Id'][:12]}")
                except Exception as e:
                    logger.warning(f"Failed to remove container: {e}")

    def pull_image(self) -> None:
        """Pull the Docker image if not available locally."""
        try:
            logger.info(f"Pulling Docker image: {self.image}")

            # Use high-level client for pulling (easier progress handling)
            high_level_client = docker.from_env()
            high_level_client.images.pull(self.image)

            logger.info(f"Successfully pulled image: {self.image}")
        except Exception as e:
            logger.error(f"Failed to pull image {self.image}: {e}")
            raise

    def list_images(self) -> list:
        """List available Docker images.

        Returns:
            List of image information
        """
        try:
            images = self.client.images()
            return [
                {
                    'id': img['Id'][:12],
                    'tags': img['RepoTags'] or ['<none>'],
                    'size': img['Size'],
                    'created': img['Created']
                }
                for img in images
            ]
        except Exception as e:
            logger.error(f"Failed to list images: {e}")
            raise

    def test_docker(self) -> bool:
        """Test Docker functionality.

        Returns:
            True if Docker is working, False otherwise
        """
        try:
            test_code = "print('Docker test successful!')"
            result = self.run_code(test_code, "test.py")
            return "Docker test successful!" in result
        except Exception as e:
            logger.error(f"Docker test failed: {e}")
            return False

    def cleanup_workspace(self) -> None:
        """Clean up the workspace directory."""
        try:
            for file in self.workdir.glob("*.py"):
                file.unlink()
                logger.debug(f"Removed file: {file}")
            logger.info("Workspace cleaned up")
        except Exception as e:
            logger.warning(f"Failed to clean workspace: {e}")

    def get_stats(self) -> dict:
        """Get Docker runner statistics.

        Returns:
            Dictionary with runner statistics
        """
        return {
            'image': self.image,
            'workdir': str(self.workdir),
            'network_disabled': self.network_disabled,
            'workdir_exists': self.workdir.exists(),
            'workdir_files': len(list(self.workdir.glob("*"))) if self.workdir.exists() else 0,
        }