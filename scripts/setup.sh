#!/usr/bin/env bash
# Semantic MCP Search - Development Environment Setup Script
# This script sets up the development environment, installs dependencies,
# and configures pre-commit hooks.

set -e  # Exit on error
set -u  # Exit on undefined variable
set -o pipefail  # Exit on pipe failure

# Colors for output
readonly RED='\033[0;31m'
readonly GREEN='\033[0;32m'
readonly YELLOW='\033[1;33m'
readonly BLUE='\033[0;34m'
readonly NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Check Python version
check_python() {
    log_info "Checking Python version..."

    if ! command_exists python3; then
        log_error "Python 3 is not installed!"
        exit 1
    fi

    local python_version
    python_version=$(python3 --version | awk '{print $2}')
    local major minor
    major=$(echo "$python_version" | cut -d. -f1)
    minor=$(echo "$python_version" | cut -d. -f2)

    if [ "$major" -lt 3 ] || ([ "$major" -eq 3 ] && [ "$minor" -lt 11 ]); then
        log_error "Python 3.11 or higher is required (found $python_version)"
        exit 1
    fi

    log_success "Python version $python_version is compatible"
}

# Check pip
check_pip() {
    log_info "Checking pip installation..."

    if ! command_exists pip3; then
        log_error "pip3 is not installed!"
        log_info "Install pip: https://pip.pypa.io/en/stable/installation/"
        exit 1
    fi

    log_success "pip is available"
}

# Check git
check_git() {
    log_info "Checking git installation..."

    if ! command_exists git; then
        log_error "git is not installed!"
        exit 1
    fi

    log_success "git is available"
}

# Create virtual environment
create_venv() {
    log_info "Creating virtual environment..."

    if [ -d "venv" ]; then
        log_warning "Virtual environment already exists"
        read -p "Do you want to recreate it? (y/N) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            log_info "Removing existing virtual environment..."
            rm -rf venv
        else
            log_info "Using existing virtual environment"
            return 0
        fi
    fi

    python3 -m venv venv
    log_success "Virtual environment created"
}

# Activate virtual environment
activate_venv() {
    log_info "Activating virtual environment..."

    if [ -f "venv/bin/activate" ]; then
        # shellcheck source=/dev/null
        source venv/bin/activate
        log_success "Virtual environment activated"
    else
        log_error "Failed to activate virtual environment"
        exit 1
    fi
}

# Upgrade pip
upgrade_pip() {
    log_info "Upgrading pip..."
    python -m pip install --upgrade pip
    log_success "pip upgraded"
}

# Install dependencies
install_dependencies() {
    log_info "Installing dependencies..."

    if [ -f "pyproject.toml" ]; then
        pip install -e ".[dev]"
        log_success "Dependencies installed"
    else
        log_error "pyproject.toml not found!"
        exit 1
    fi
}

# Install pre-commit hooks
install_pre_commit() {
    log_info "Installing pre-commit hooks..."

    if ! command_exists pre-commit; then
        log_warning "pre-commit not found, installing..."
        pip install pre-commit
    fi

    if [ -f ".pre-commit-config.yaml" ]; then
        pre-commit install
        log_success "Pre-commit hooks installed"
    else
        log_warning ".pre-commit-config.yaml not found, skipping pre-commit setup"
    fi
}

# Run initial checks
run_checks() {
    log_info "Running initial quality checks..."

    log_info "Running ruff format check..."
    if ruff format --check . 2>/dev/null; then
        log_success "Code formatting check passed"
    else
        log_warning "Code formatting issues found. Run 'make format' to fix."
    fi

    log_info "Running ruff linter..."
    if ruff check . 2>/dev/null; then
        log_success "Linting check passed"
    else
        log_warning "Linting issues found. Run 'make lint' for details."
    fi
}

# Print summary
print_summary() {
    echo ""
    echo "=========================================="
    log_success "Setup completed successfully!"
    echo "=========================================="
    echo ""
    echo "Next steps:"
    echo "  1. Activate the virtual environment:"
    echo "     source venv/bin/activate"
    echo ""
    echo "  2. Run development commands:"
    echo "     make help        - Show all available commands"
    echo "     make test        - Run tests"
    echo "     make lint        - Run linter"
    echo "     make format      - Format code"
    echo "     make all         - Run all quality checks"
    echo ""
    echo "  3. Start development:"
    echo "     make dev         - Install development dependencies"
    echo ""
}

# Main setup function
main() {
    echo "=========================================="
    echo "Semantic MCP Search - Development Setup"
    echo "=========================================="
    echo ""

    # Environment checks
    check_python
    check_pip
    check_git
    echo ""

    # Setup
    create_venv
    activate_venv
    upgrade_pip
    install_dependencies
    install_pre_commit
    echo ""

    # Optional checks
    read -p "Run initial quality checks? (y/N) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        run_checks
    fi

    print_summary
}

# Run main function
main "$@"
