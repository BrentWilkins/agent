#!/usr/bin/env python3
import os
import re
import tempfile
import textwrap

import debugpy
from docker import APIClient
from dotenv import load_dotenv

from rate_limited_request import RateLimitedRequester

load_dotenv()

if os.getenv('DEBUG_ATTACH') == '1':
    debugpy.listen(5678)
    print('Waiting for debugger attach...')
    debugpy.wait_for_client()


# ----- CONFIG -----
OPENROUTER_KEY = os.environ['OPENROUTER_API_KEY']
MODEL = 'deepseek/deepseek-chat-v3-0324:free'
PROMPT = """
Write a Python function that computes the nth Fibonacci number using recursion.
Return only the Python code, no explanations.
The function should be named fibonacci(n) and should print the result for n=10.
"""
# -------------------

# Initialize the rate-limited requester
llm_requester = RateLimitedRequester(min_delay=3, max_retries=3, backoff_factor=2)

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

def run_code_in_docker(code):
    client = APIClient(base_url='unix:///var/run/docker.sock', version='auto')

    # Create a temporary file in the current directory so Docker can see it
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, dir='.') as temp_file:
        temp_file.write(code)
        temp_filename = temp_file.name

    try:
        # Get just the filename for the container command
        container_filename = os.path.basename(temp_filename)

        # Create container
        container = client.create_container(
            image='python:3.13',
            command=f'python {container_filename}',
            volumes=['/app'],
            host_config=client.create_host_config(
                binds={os.path.abspath('.'): {'bind': '/app', 'mode': 'rw'}},
                network_mode='none'
            ),
            working_dir='/app'
        )

        # Start container
        client.start(container['Id'])

        # Wait for completion and get logs
        client.wait(container['Id'])
        output = client.logs(container['Id'], stdout=True, stderr=True)

        # Remove container
        client.remove_container(container['Id'])

        return output.decode()
    except Exception as e:
        return str(e)
    finally:
        # Clean up the temporary file
        try:
            os.unlink(temp_filename)
        except OSError:
            pass  # File might already be deleted

def main():
    attempts = 0
    max_attempts = 5
    prompt = PROMPT

    while attempts < max_attempts:
        attempts += 1
        print(f'\n--- Attempt {attempts} ---')

        code = call_llm(prompt)
        print('Generated code:\n', textwrap.indent(code, '    '))

        result = run_code_in_docker(code)
        print('Execution result:\n', result)

        if '55' in result:  # Expected Fibonacci(10) = 55
            print('Success!')
            break
        else:
            prompt += f'\n\nYour previous code output was:\n{result}\nFix the problem and try again.'


def extract_code(text):
    """Try to match fenced code blocks first."""
    match = re.search(r"```(?:python)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    # If no fences, return original
    return text.strip()


if __name__ == '__main__':
    main()
