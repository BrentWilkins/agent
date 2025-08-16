#!/bin/bash
# Setup script for agent CLI completion

echo "Setting up agent CLI completion..."

# Get the project root directory (parent of scripts)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGENT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

# Create completion directory if it doesn't exist
mkdir -p ~/.zfunc

# Copy completion file
cp "$AGENT_DIR/_agent_completion.zsh" ~/.zfunc/_agent

# Add to .zshrc if not already present
ZSHRC="$HOME/.zshrc"

# Check if fpath is already configured
if ! grep -q "fpath=(~/.zfunc \\$fpath)" "$ZSHRC" 2>/dev/null; then
    echo "" >> "$ZSHRC"
    echo "# Agent CLI completion" >> "$ZSHRC"
    echo "fpath=(~/.zfunc \\$fpath)" >> "$ZSHRC"
    echo "autoload -U compinit && compinit" >> "$ZSHRC"
fi

# Remove old aliases if they exist
if grep -q "alias agent=" "$ZSHRC" 2>/dev/null; then
    echo "⚠️  Found existing agent alias in ~/.zshrc"
    echo "Please remove the old alias manually and install the package instead:"
    echo "  uv pip install -e ."
    echo ""
fi

echo "✅ Completion setup complete!"
echo ""
echo "To use the agent CLI:"
echo "1. Install the package: uv pip install -e ."
echo "2. Restart your terminal or run: source ~/.zshrc"
echo ""
echo "Then you can use:"
echo "  uv run agent --help"
echo "  uv run agent interactive"
echo "  uv run agent llm generate \"your prompt\""
echo ""
echo "Or if installed globally in a virtual environment:"
echo "  agent --help"
echo ""
echo "Tab completion will work with the 'agent' command."
echo ""
echo "Note: For 'uv run agent' completion, uv handles its own completion."
echo "Make sure uv completion is set up: uv generate-shell-completion zsh > ~/.zfunc/_uv"