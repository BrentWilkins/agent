#!/usr/bin/env python3
"""Main CLI application using Typer and Rich for interactive agent operations."""
import logging
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.syntax import Syntax
from rich.table import Table

from agent_core import AgentCore
from docker_runner import DockerRunner

# Initialize Rich console
console = Console()

# Initialize Typer app with command groups
app = typer.Typer(
    name='agent',
    help='Interactive AI Agent for code generation and execution',
    rich_markup_mode='rich'
)

# Command groups
llm_app = typer.Typer(name='llm', help='LLM interaction commands')
docker_app = typer.Typer(name='docker', help='Docker execution commands')
config_app = typer.Typer(name='config', help='Configuration management')

app.add_typer(llm_app, name='llm')
app.add_typer(docker_app, name='docker')
app.add_typer(config_app, name='config')


def setup_logging(verbose: bool = False) -> None:
    """Setup logging with Rich handler."""
    level = logging.DEBUG if verbose else logging.INFO

    logging.basicConfig(
        level=level,
        format='%(message)s',
        datefmt='[%X]',
        handlers=[RichHandler(console=console, rich_tracebacks=True)]
    )


@app.callback()
def main(
    verbose: bool = typer.Option(False, '--verbose', '-v', help='Enable verbose logging'),
    debug: bool = typer.Option(False, '--debug', help='Enable debug mode')
):
    """Interactive AI Agent CLI."""
    setup_logging(verbose)

    if debug:
        import debugpy
        debugpy.listen(5678)
        console.print('[yellow]Debug mode enabled. Waiting for debugger on port 5678...[/yellow]')
        debugpy.wait_for_client()


@app.command()
def interactive():
    """Start interactive mode for iterative code generation"""
    console.print(Panel.fit(
        '[bold blue]AI Agent Interactive Mode[/bold blue]\n'
        'Generate code, test it, and iterate until it works!',
        border_style='blue'
    ))

    agent = AgentCore()
    docker_runner = DockerRunner()

    # Get initial prompt
    prompt = Prompt.ask('\n[bold green]What would you like me to code?[/bold green]')

    attempts = 0
    max_attempts = 5

    while attempts < max_attempts:
        attempts += 1

        with console.status(f'[bold blue]Generating code (attempt {attempts}/{max_attempts})...[/bold blue]'):
            try:
                code = agent.generate_code(prompt)
            except Exception as e:
                console.print(f'[red]Error generating code: {e}[/red]')
                continue

        # Display generated code
        console.print(f'\n[bold yellow]Generated Code (Attempt {attempts}):[/bold yellow]')
        syntax = Syntax(code, 'python', theme='monokai', line_numbers=True)
        console.print(Panel(syntax, border_style='yellow'))

        # Ask if user wants to run it
        if not Confirm.ask('\n[bold cyan]Run this code in Docker?[/bold cyan]', default=True):
            if Confirm.ask('[bold cyan]Try generating different code?[/bold cyan]'):
                prompt += '\n\nPlease try a different approach.'
                continue
            else:
                break

        # Execute in Docker
        with console.status('[bold blue]Running code in Docker...[/bold blue]'):
            try:
                result = docker_runner.run_code(code)
            except Exception as e:
                console.print(f'[red]Error running code: {e}[/red]')
                continue

        # Display results
        console.print('\n[bold green]Execution Result:[/bold green]')
        console.print(Panel(result, border_style='green'))

        # Check if successful (this is a simple check - could be made smarter)
        if 'error' not in result.lower() and 'traceback' not in result.lower():
            console.print('\n[bold green]Success! Code executed without errors.[/bold green]')

            if Confirm.ask('\n[bold cyan]Would you like to try something else?[/bold cyan]'):
                prompt = Prompt.ask('\n[bold green]What would you like me to code next?[/bold green]')
                attempts = 0  # Reset attempts for new task
                continue
            else:
                break
        else:
            # Add error feedback to prompt
            prompt += f'\n\nYour previous code had this error:\n{result}\nPlease fix the problem and try again.'

            if attempts >= max_attempts:
                console.print(f'\n[red]Maximum attempts ({max_attempts}) reached.[/red]')
                if Confirm.ask('[bold cyan]Would you like to try a completely different approach?[/bold cyan]'):
                    prompt = Prompt.ask('\n[bold green]What would you like me to code?[/bold green]')
                    attempts = 0
                    continue
                break


@llm_app.command('generate')
def generate_code(
    prompt: str = typer.Argument(..., help='The coding prompt'),
    model: Optional[str] = typer.Option(None, '--model', '-m', help='Override default model'),
    output: Optional[Path] = typer.Option(None, '--output', '-o', help='Save code to file')
):
    """Generate code from a prompt"""
    agent = AgentCore(model=model)

    with console.status('[bold blue]Generating code...[/bold blue]'):
        try:
            code = agent.generate_code(prompt)
        except Exception as e:
            console.print(f'[red]Error: {e}[/red]')
            raise typer.Exit(1)

    # Display code
    syntax = Syntax(code, 'python', theme='monokai', line_numbers=True)
    console.print(Panel(syntax, title='Generated Code', border_style='blue'))

    # Save to file if requested
    if output:
        output.write_text(code)
        console.print(f'[green]Code saved to {output}[/green]')


@docker_app.command('run')
def run_code_file(
    file: Path = typer.Argument(..., help='Python file to run'),
    image: str = typer.Option('python:3.13', '--image', '-i', help='Docker image to use')
):
    """Run a Python file in Docker"""
    if not file.exists():
        console.print(f'[red]File not found: {file}[/red]')
        raise typer.Exit(1)

    code = file.read_text()
    docker_runner = DockerRunner(image=image)

    with console.status(f'[bold blue]Running {file.name} in Docker...[/bold blue]'):
        try:
            result = docker_runner.run_code(code)
        except Exception as e:
            console.print(f'[red]Error: {e}[/red]')
            raise typer.Exit(1)

    console.print(Panel(result, title='Execution Result', border_style='green'))


@config_app.command('show')
def show_config():
    """Show current configuration"""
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
def test_connection():
    """Test API connection"""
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
            raise typer.Exit(1)


if __name__ == '__main__':
    app()