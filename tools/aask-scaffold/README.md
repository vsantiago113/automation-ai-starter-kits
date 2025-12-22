# aask-scaffold

Generic scaffolding tool that recreates a template directory tree in your current working directory under a new name, optionally rendering template files with user-provided variables.

## What it does

- Copies a template directory tree to `./<name>` (or `--out/<name>`).
- Files ending in `.tmpl` are rendered using Jinja2 and written **without** the `.tmpl` extension.
- Non-`.tmpl` files are copied as-is.
- Uses custom Jinja2 delimiters to avoid conflicting with Ansible/Jinja `{{ }}`:
  - Variables: `<< var >>`
  - Blocks: `<% ... %>`
  - Comments: `<# ... #>`

## Requirements

- Python 3
- Jinja2
- Optional (only if you use `--vars` with YAML): PyYAML

## Install (recommended)

From `tools/aask-scaffold/`:

```bash
pipx install .
```

## Usage

Basic:

```bash
aask-scaffold --template /path/to/template_dir --name my_output_name
```

Pass variables (repeat `--var` as many times as needed):

```bash
aask-scaffold \
  --template /path/to/template_dir \
  --name my_output_name \
  --var author='Me' \
  --var license=MIT
```

Use a vars file:

```bash
aask-scaffold --template /path/to/template_dir --name my_output_name --vars vars.json
```

YAML vars file requires PyYAML:

```bash
python3 -m pip install 'pyyaml'
aask-scaffold --template /path/to/template_dir --name my_output_name --vars vars.yml
```

## Default variables

The tool always provides:

- `name`: set to the value of `--name` (so templates can use `<<name>>` without requiring `--var name=...`)

## Strict mode

- Default: strict mode is enabled (missing variables referenced in templates raise an error).
- Disable strict mode:

```bash
aask-scaffold --template /path/to/template_dir --name my_output_name --no-strict
```

## Safety and overwrite behavior

- If `./<name>` already exists, the tool fails.
- To overwrite, use `--force`:

```bash
aask-scaffold --template /path/to/template_dir --name my_output_name --force
```

## Dry run

Show what would be created without writing:

```bash
aask-scaffold --template /path/to/template_dir --name my_output_name --dry-run
```

## Template example

Inside a `.tmpl` file:

```text
Project: <<name>>
License: <<license>>
Author: <<author>>
```

Run:

```bash
aask-scaffold --template /path/to/template_dir --name my_project --var license=MIT --var author='Me'
```

## Disclaimer

These materials are provided "as is" with no warranty of any kind.
Use them at your own risk. You are responsible for reviewing, testing, and
validating any code or configuration before using it in your environment.
I am not responsible for any damage, outages, or issues caused by using this tool.
