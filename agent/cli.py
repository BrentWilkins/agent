#!/usr/bin/env python3
"""Main CLI application using Typer and Rich for interactive agent operations."""

import datetime
from pathlib import Path
from typing import Annotated

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.syntax import Syntax
from rich.table import Table
import typer

from .agent_core import AgentCore
from .docker_runner import DockerRunner
from .logging_config import get_logger, init_logging

logger = get_logger(__name__)

# Initialize Rich console
console = Console()

# Initialize Typer app with command groups
app = typer.Typer(
    name='agent',
    help='Interactive AI Agent for code generation and execution',
    rich_markup_mode='rich',
    add_completion=True,  # Enable built-in completion installation
)

# Command groups
llm_app = typer.Typer(name='llm', help='LLM interaction commands')
docker_app = typer.Typer(name='docker', help='Docker execution commands')
config_app = typer.Typer(name='config', help='Configuration management')
conversation_app = typer.Typer(name='conversation', help='Conversation management commands')

app.add_typer(llm_app, name='llm')
app.add_typer(docker_app, name='docker')
app.add_typer(config_app, name='config')
app.add_typer(conversation_app, name='conversation')


@app.callback()
def main(
    verbose: bool = typer.Option(False, '--verbose', '-v', help='Enable verbose logging'),
    quiet: bool = typer.Option(False, '--quiet', '-q', help='Reduce console output to warnings and errors'),
    debug: bool = typer.Option(False, '--debug', '-d', help='Enable debug mode'),
) -> None:
    """Interactive AI Agent CLI."""
    init_logging(verbose=verbose, quiet=quiet)

    if debug:
        import debugpy  # NoQA: PLC0415

        debugpy.listen(5678)
        console.print('[yellow]Debug mode enabled. Waiting for debugger on port 5678...[/yellow]')
        debugpy.wait_for_client()


def _show_welcome_message() -> None:
    """Display the welcome message for interactive mode."""
    console.print(
        Panel.fit(
            '[bold blue]AI Agent Interactive Mode[/bold blue]\nGenerate code, test it, and iterate until it works!\n[dim]Files are '
            'saved to agent_workspace/ for iteration.[/dim]',
            border_style='blue',
        )
    )


def _show_existing_files(docker_runner: DockerRunner) -> None:
    """Show existing workspace files if any."""
    existing_files = docker_runner.list_workspace_files()
    if existing_files:
        console.print(f'\n[dim]Found {len(existing_files)} existing files in workspace:[/dim]')
        for file in existing_files:
            console.print(f'  [dim]• {file.name}[/dim]')


def _generate_code_with_context(
    agent: AgentCore, docker_runner: DockerRunner, prompt: str, current_filename: str, attempts: int
) -> str | None:
    """Generate code with context from existing file if available."""
    try:
        current_content = docker_runner.get_file_content(current_filename)
        if current_content:
            logger.debug(f'{current_content[:50] = }')
        if current_content and attempts > 1:
            context_prompt = (
                f'{prompt}\n\nCurrent code in {current_filename}:\n```python\n{current_content}\n```\n\nPlease modify or improve this code.'
            )
            logger.debug(f'{context_prompt = }')
            return agent.generate_code(context_prompt)
        else:
            return agent.generate_code(prompt)
    except Exception as e:
        console.print(f'[red]Error generating code: {e}[/red]')
        return None


def _display_generated_code(code: str, attempts: int, current_filename: str) -> None:
    """Display the generated code with syntax highlighting."""
    console.print(f'\n[bold yellow]Generated Code (Attempt {attempts}) - {current_filename}:[/bold yellow]')
    syntax = Syntax(code, 'python', theme='monokai', line_numbers=True)
    console.print(Panel(syntax, border_style='yellow'))


def _ask_user_to_run_code() -> bool:
    """Ask user if they want to run the generated code."""
    if not Confirm.ask('\n[bold cyan]Run this code in Docker?[/bold cyan]', default=True):
        return Confirm.ask('[bold cyan]Try generating different code?[/bold cyan]')
    return True


def _execute_code(docker_runner: DockerRunner, code: str, current_filename: str) -> str | None:
    """Execute code in Docker and return the result."""
    with console.status('[bold blue]Running code in Docker...[/bold blue]'):
        try:
            status_code, output = docker_runner.run_code(code, filename=current_filename, keep_file=True)
            return output
        except Exception as e:
            console.print(f'[red]Error running code: {e}[/red]')
            return None


def _is_execution_successful(result: str) -> bool:
    """Check if code execution was successful."""
    return 'error' not in result.lower() and 'traceback' not in result.lower()


def _handle_successful_execution(current_filename: str) -> tuple[str, str, int] | None:
    """Handle successful code execution and get next action."""
    console.print('\n[bold green]Success! Code executed without errors.[/bold green]')
    console.print(f'[dim]Code saved to: agent_workspace/{current_filename}[/dim]')

    console.print('\n[bold cyan]What would you like to do next?[/bold cyan]')
    next_action = Prompt.ask('Choose an option', choices=['iterate', 'new', 'quit'], default='iterate')

    if next_action == 'iterate':
        prompt = Prompt.ask('\n[bold green]How would you like to modify the current code?[/bold green]')
        return prompt, current_filename, 0
    elif next_action == 'new':
        prompt = Prompt.ask('\n[bold green]What would you like me to code next?[/bold green]')
        filename = Prompt.ask('Filename', default='main.py')
        return prompt, filename, 0
    else:
        return None


def _handle_execution_failure(prompt: str, result: str, attempts: int, max_attempts: int) -> tuple[str, int] | None:
    """Handle failed code execution."""
    updated_prompt = prompt + f'\n\nYour previous code had this error:\n{result}\nPlease fix the problem and try again.'

    if attempts >= max_attempts:
        console.print(f'\n[red]Maximum attempts ({max_attempts}) reached.[/red]')
        if Confirm.ask('[bold cyan]Would you like to try a completely different approach?[/bold cyan]'):
            new_prompt = Prompt.ask('\n[bold green]What would you like me to code?[/bold green]')
            return new_prompt, 0
        return None

    return updated_prompt, attempts


def _show_final_workspace_status(docker_runner: DockerRunner) -> None:
    """Show final workspace status and offer cleanup."""
    final_files = docker_runner.list_workspace_files()
    if final_files:
        console.print('\n[bold green]Session complete![/bold green] Files saved in agent_workspace/:')
        for file in final_files:
            console.print(f'  • {file.name}')

        if Confirm.ask('\n[dim]Clean up workspace files?[/dim]', default=False):
            docker_runner.cleanup_workspace()
            console.print('[dim]Workspace cleaned up.[/dim]')


@app.command()
def interactive(
    timeout: Annotated[int, typer.Option('--timeout', '-t', help='Timeout for code execution in seconds')] = 30,
) -> None:
    """Start interactive mode for iterative code generation."""
    _show_welcome_message()

    agent = AgentCore()
    docker_runner = DockerRunner(auto_cleanup=False, timeout=timeout)  # Keep files for iteration

    _show_existing_files(docker_runner)

    # Get initial prompt
    prompt = Prompt.ask('\n[bold green]What would you like me to code?[/bold green]')
    current_filename = 'main.py'
    attempts = 0
    max_attempts = 5

    while attempts < max_attempts:
        attempts += 1

        # Generate code
        attempt_info = f'(attempt {attempts}/{max_attempts})' if attempts > 1 else ''
        with console.status(f'[bold blue]Generating code {attempt_info}...[/bold blue]'):
            code = _generate_code_with_context(agent, docker_runner, prompt, current_filename, attempts)

        if code is None:
            continue

        # Display generated code
        _display_generated_code(code, attempts, current_filename)

        # Ask if user wants to run it
        should_run = _ask_user_to_run_code()
        if not should_run:
            # User wants to try different approach
            prompt += '\n\nPlease try a different approach.'
            continue

        # Execute code
        result = _execute_code(docker_runner, code, current_filename)
        if result is None:
            continue

        # Display results
        console.print('\n[bold green]Execution Result:[/bold green]')
        console.print(Panel(result, border_style='green'))

        # Handle execution result
        if _is_execution_successful(result):
            next_step = _handle_successful_execution(current_filename)
            if next_step is None:
                break
            prompt, current_filename, attempts = next_step
        else:
            failure_result = _handle_execution_failure(prompt, result, attempts, max_attempts)
            if failure_result is None:
                break
            prompt, attempts = failure_result

    _show_final_workspace_status(docker_runner)


@llm_app.command('generate')
def generate_code(
    prompt: Annotated[str, typer.Argument(help='The coding prompt (use quotes for multi-word prompts)')],
    model: Annotated[str | None, typer.Option('--model', '-m', help='Override default model')] = None,
    output: Annotated[Path | None, typer.Option('--output', '-o', help='Save code to file')] = None,
) -> None:
    """Generate code from a prompt.

    Examples:
        agent llm generate "write a hello world function"
        agent llm generate "create a sorting algorithm" --output sort.py
        agent llm generate "build a web scraper" --model gpt-4
    """
    agent = AgentCore(model=model)

    with console.status('[bold blue]Generating code...[/bold blue]'):
        try:
            code = agent.generate_code(prompt)
        except Exception as e:
            console.print(f'[red]Error: {e}[/red]')
            raise typer.Exit(1) from e

    # Display code
    syntax = Syntax(code, 'python', theme='monokai', line_numbers=True)
    console.print(Panel(syntax, title='Generated Code', border_style='blue'))

    # Save to file if requested
    if output:
        output.write_text(code)
        console.print(f'[green]Code saved to {output}[/green]')


@docker_app.command('run')
def run_code_file(
    file: Annotated[Path, typer.Argument(help='Python file to run')],
    image: Annotated[str, typer.Option('--image', '-i', help='Docker image to use')] = 'python:3.13',
    keep: Annotated[bool, typer.Option('--keep/--no-keep', help='Keep the file after execution')] = True,
    timeout: Annotated[int, typer.Option('--timeout', '-t', help='Timeout for code execution in seconds')] = 30,
) -> None:
    """Run a Python file in Docker."""
    if not file.exists():
        console.print(f'[red]File not found: {file}[/red]')
        raise typer.Exit(1)

    code = file.read_text()
    docker_runner = DockerRunner(image=image, auto_cleanup=not keep, timeout=timeout)

    with console.status(f'[bold blue]Running {file.name} in Docker...[/bold blue]'):
        try:
            status_code, output = docker_runner.run_code(code, filename=file.name, keep_file=keep)
        except Exception as e:
            console.print(f'[red]Error: {e}[/red]')
            raise typer.Exit(1) from e

    console.print(Panel(output, title='Execution Result', border_style='green'))

    if keep:
        console.print(f'[dim]File copied to: agent_workspace/{file.name}[/dim]')


@docker_app.command('list')
def list_workspace_files() -> None:
    """List files in the agent workspace."""
    docker_runner = DockerRunner()
    files = docker_runner.list_workspace_files()

    if not files:
        console.print('[dim]No files found in agent_workspace/[/dim]')
        return

    table = Table(title='Agent Workspace Files')
    table.add_column('Filename', style='cyan')
    table.add_column('Size', style='green')
    table.add_column('Modified', style='yellow')

    for file in files:
        stat = file.stat()
        size = f'{stat.st_size} bytes'
        modified = file.stat().st_mtime

        modified_str = datetime.datetime.fromtimestamp(modified).strftime('%Y-%m-%d %H:%M:%S')
        table.add_row(file.name, size, modified_str)

    console.print(table)


@docker_app.command('show')
def show_workspace_file(
    filename: str = typer.Argument(..., help='Name of the file to show'),
) -> None:
    """Show the content of a file in the workspace."""
    docker_runner = DockerRunner()
    content = docker_runner.get_file_content(filename)
    logger.debug(f'{content = }')

    if content is None:
        console.print(f'[red]File not found: {filename}[/red]')
        raise typer.Exit(1)

    syntax = Syntax(content, 'python', theme='monokai', line_numbers=True)
    console.print(Panel(syntax, title=f'Content of {filename}', border_style='blue'))


@docker_app.command('clean')
def clean_workspace() -> None:
    """Clean up all files in the agent workspace."""
    docker_runner = DockerRunner()
    files = docker_runner.list_workspace_files()

    if not files:
        console.print('[dim]No files to clean up.[/dim]')
        return

    console.print(f'Found {len(files)} files in workspace:')
    for file in files:
        console.print(f'  • {file.name}')

    if Confirm.ask('\n[bold red]Delete all these files?[/bold red]', default=False):
        docker_runner.cleanup_workspace()
        console.print('[green]Workspace cleaned up successfully.[/green]')
    else:
        console.print('[dim]Cleanup cancelled.[/dim]')


@config_app.command('show')
def show_config() -> None:
    """Show current configuration."""
    agent = AgentCore()

    table = Table(title='Agent Configuration')
    table.add_column('Setting', style='cyan')
    table.add_column('Value', style='green')

    table.add_row('Model', agent.model)
    table.add_row('API Key', '***' + agent.api_key[-4:] if agent.api_key else 'Not set')
    table.add_row('Min Delay', f'{agent.min_delay}s')
    table.add_row('Max Retries', str(agent.max_retries))

    console.print(table)


@config_app.command('test')
def test_connection() -> None:
    """Test API connection."""
    agent = AgentCore()

    with console.status('[bold blue]Testing API connection...[/bold blue]'):
        try:
            result = agent.test_connection()
            if result:
                console.print('[green]API connection successful![/green]')
            else:
                console.print('[red]API connection failed[/red]')
                raise typer.Exit(1)
        except Exception as e:
            console.print(f'[red]Connection error: {e}[/red]')
            raise typer.Exit(1) from e


@conversation_app.command('export')
def export_conversation(
    filename: Annotated[str | None, typer.Option('--filename', '-f', help='Custom filename for export')] = None,
) -> None:
    """Export current conversation to a JSON file."""
    agent = AgentCore()

    try:
        exported_path = agent.export_conversation(filename)
        if exported_path:
            console.print(f'[green]Conversation exported to: {exported_path}[/green]')
        else:
            console.print('[yellow]No conversation to export or conversation management disabled[/yellow]')
    except Exception as e:
        console.print(f'[red]Export failed: {e}[/red]')
        raise typer.Exit(1) from e


@conversation_app.command('load')
def load_conversation(
    filepath: Annotated[Path, typer.Argument(help='Path to conversation JSON file to load')],
) -> None:
    """Load a conversation from a JSON file."""
    if not filepath.exists():
        console.print(f'[red]File not found: {filepath}[/red]')
        raise typer.Exit(1)

    agent = AgentCore()

    try:
        if agent.conversation:
            agent.conversation.load_conversation(filepath)
            console.print(f'[green]Conversation loaded from: {filepath}[/green]')
        else:
            console.print('[yellow]Conversation management is disabled[/yellow]')
    except Exception as e:
        console.print(f'[red]Load failed: {e}[/red]')
        raise typer.Exit(1) from e


@conversation_app.command('clear')
def clear_conversation() -> None:
    """Clear the current conversation history."""
    agent = AgentCore()

    if not agent.conversation:
        console.print('[yellow]Conversation management is disabled[/yellow]')
        return

    if Confirm.ask('[bold red]Clear all conversation history?[/bold red]', default=False):
        agent.clear_conversation()
        console.print('[green]Conversation history cleared[/green]')
    else:
        console.print('[dim]Clear cancelled[/dim]')


@conversation_app.command('summary')
def show_conversation_summary() -> None:
    """Show a summary of the current conversation."""
    agent = AgentCore()

    summary = agent.get_conversation_summary()
    console.print(Panel(summary, title='Conversation Summary', border_style='blue'))


@conversation_app.command('save-context')
def save_context(
    key: Annotated[str, typer.Argument(help='Unique key for the context entry')],
    content: Annotated[str, typer.Argument(help='Content to save to context')],
) -> None:
    """Save important information to persistent context."""
    agent = AgentCore()

    try:
        agent.save_to_context(key, content)
        console.print(f'[green]Saved context: {key}[/green]')
    except Exception as e:
        console.print(f'[red]Failed to save context: {e}[/red]')
        raise typer.Exit(1) from e


@conversation_app.command('stats')
def show_conversation_stats() -> None:
    """Show conversation and agent statistics."""
    agent = AgentCore()

    stats = agent.get_stats()

    table = Table(title='Agent & Conversation Statistics')
    table.add_column('Metric', style='cyan')
    table.add_column('Value', style='green')

    # Agent stats
    table.add_row('Model', stats['model'])
    table.add_row('Min Delay', f'{stats["min_delay"]}s')
    table.add_row('Max Retries', str(stats['max_retries']))
    table.add_row('Total Requests', str(stats['total_requests']))
    table.add_row('Failed Requests', str(stats['failed_requests']))
    table.add_row('Conversation Enabled', str(stats['conversation_enabled']))

    # Conversation stats (if available)
    if stats['conversation_enabled']:
        table.add_row('Total Messages', str(stats.get('total_messages', 0)))
        table.add_row('Max History', str(stats.get('max_history', 0)))
        table.add_row('Has System Prompt', str(stats.get('has_system_prompt', False)))
        table.add_row('Saved Context Items', str(stats.get('saved_context_items', 0)))
        table.add_row('Context Files', str(stats.get('context_files', 0)))
        table.add_row('Auto Save', str(stats.get('auto_save', False)))

    console.print(table)


if __name__ == '__main__':
    app()
