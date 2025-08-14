#!/usr/bin/env python3
# import tempfile
import os
import re
import textwrap
from pathlib import Path

import debugpy
import docker
from docker import APIClient
from dotenv import load_dotenv

from rate_limited_request import RateLimitedRequester

load_dotenv()

if os.getenv('DEBUG_ATTACH') == '1':
    debugpy.listen(5678)
    print('Waiting for debugger attach...')
    debugpy.wait_for_client()


# Initialize the rate-limited requester
llm_requester = RateLimitedRequester(min_delay=3, max_retries=3, backoff_factor=2)

# ----- CONFIG -----
OPENROUTER_KEY = os.environ['OPENROUTER_API_KEY']
MODEL = 'deepseek/deepseek-chat-v3-0324:free'
MAX_ATTEMPTS = 5
PROMPT = """
Write a Python function that computes the nth Fibonacci number using recursion.
Return only the Python code, no explanations.
The function should be named fibonacci(n) and should print the result for n=10.
"""
WORKDIR = Path('./agent_workspace')
# -------------------


def call_llm(prompt):
    """Call the LLM."""
    json_payload = {
        'model': MODEL,
        'messages': [
            {'role': 'user', 'content': prompt}
        ]
    }

    headers = {
        'Authorization': f'Bearer {OPENROUTER_KEY}',
        'HTTP-Referer': 'https://yourapp.example',
        'X-Title': 'Coding Agent Demo'
    }

    resp_json = llm_requester.post(
        'https://openrouter.ai/api/v1/chat/completions',
        json=json_payload,
        headers=headers
    )

    return extract_code(resp_json['choices'][0]['message']['content'])


def run_code_in_docker(code, file_name='main.py'):
    client = APIClient(base_url='unix:///var/run/docker.sock', version='auto')
    WORKDIR.mkdir(exist_ok=True)

    file_path = WORKDIR / file_name
    file_path.write_text(code)

    # # Create a temporary file in the current directory so Docker can see it
    # with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, dir='.') as temp_file:
    #     temp_file.write(code)
    #     temp_filename = temp_file.name

    try:
        # # Get just the filename for the container command
        # container_filename = os.path.basename(temp_filename)

        # Create container
        container = client.create_container(
            image='python:3.13',
            command=f'python {file_name}',
            volumes=['/app'],
            host_config=client.create_host_config(
                binds={str(WORKDIR.resolve()): {'bind': '/app', 'mode': 'rw'}},
                network_mode='none'
            ),
            working_dir='/app',
        )

        # Start container
        client.start(container['Id'])

        # Wait for completion and get logs
        client.wait(container['Id'])
        output = client.logs(container['Id'], stdout=True, stderr=True)

        # Remove container
        client.remove_container(container['Id'])

        return output.decode(), None
    except docker.errors.ContainerError as e:
        return None, e.stderr.decode()
    except Exception as e:
        return None, str(e)
    # finally:
    #     # Clean up the temporary file
    #     try:
    #         os.unlink(temp_filename)
    #     except OSError:
    #         pass  # File might already be deleted


def main():
    memory = ''
    attempts = 0
    prompt = PROMPT

    while attempts < MAX_ATTEMPTS:
        attempts += 1
        print(f'\n--- Attempt {attempts} ---')

        code = call_llm(prompt)
        print('Generated code:\n', textwrap.indent(code, '    '))

        output, error = run_code_in_docker(code)
        if output:
            print('Execution result:\n', output)
        if error:
            print('Execution error:\n', error)

        if output and '55' in output:  # Expected Fibonacci(10) = 55
            print('Success!')
            break

        # Update memory with results
        feedback = f'Output:\n{output}\nError:\n{error}' if error else f'Output:\n{output}'
        memory += f'\nAttempt {attempts}:\nCode:\n{code}\nResult:\n{feedback}\n'

        # Update prompt for retry
        prompt = (
            'The previous code did not produce the correct result.\n'
            'Here is the feedback:\n'
            f'{feedback}\n'
            'Please fix the code so it meets the original requirements.'
        )

def extract_code(text):
    """Try to match fenced code blocks first."""
    match = re.search(r"```(?:python)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    # If no fences, return original
    return text.strip()


if __name__ == '__main__':
    main()
