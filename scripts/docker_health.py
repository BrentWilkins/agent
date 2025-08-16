#!/usr/bin/env python3
import sys

import docker
from docker import APIClient

try:
    client = APIClient(base_url='unix:///var/run/docker.sock', version='auto')
    version = client.version()
    print('Docker API version:', version.get('ApiVersion'))
except Exception as e:
    print('Docker API error:', e)


def check_docker():
    try:
        # Explicitly use the Unix socket
        client = APIClient(base_url='unix:///var/run/docker.sock')

        # Ping the daemon
        client.ping()
        print('Docker daemon is reachable')

        # Get Docker version
        version = client.version()
        print(f'Docker Version: {version.get("Version")} (API {version.get("ApiVersion")})')

        # List running containers
        containers = client.containers()
        print(f'Running Containers: {len(containers)}')
        for c in containers:
            print(f' - {c.name} ({c.image.tags[0] if c.image.tags else "untagged"})')

    except docker.errors.DockerException as e:
        print('Docker error:', e)
        sys.exit(1)
    except Exception as e:
        print('Unexpected error:', e)
        sys.exit(1)


if __name__ == '__main__':
    check_docker()
