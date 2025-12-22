#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import posixpath
from jinja2 import Environment, FileSystemLoader, StrictUndefined


@dataclass
class Options:
    template_dir: Path
    name: str
    out_dir: Path
    force: bool
    dry_run: bool
    strict: bool
    vars_file: Path | None
    kv_vars: list[str]


def _parse_args(argv: list[str]) -> Options:
    p = argparse.ArgumentParser(prog='aask-scaffold')
    p.add_argument('--template', required=True, help='Path to a template directory tree')
    p.add_argument('--name', required=True, help='Name for the generated output directory')
    p.add_argument('--out', default='.', help='Output base directory (default: current dir)')
    p.add_argument('--vars', dest='vars_file', default=None, help='Vars file (YAML or JSON)')
    p.add_argument('--var', dest='kv_vars', action='append', default=[], help='Repeatable key=value')
    p.add_argument('--force', action='store_true', help='Overwrite existing output directory')
    p.add_argument('--dry-run', action='store_true', help='Show actions without writing')
    p.add_argument('--no-strict', dest='strict', action='store_false', help='Allow missing vars (renders empty)')
    p.set_defaults(strict=True)

    a = p.parse_args(argv)

    return Options(
        template_dir=Path(a.template).expanduser(),
        name=a.name,
        out_dir=Path(a.out).expanduser(),
        force=bool(a.force),
        dry_run=bool(a.dry_run),
        strict=bool(a.strict),
        vars_file=Path(a.vars_file).expanduser() if a.vars_file else None,
        kv_vars=list(a.kv_vars),
    )


def _parse_kv(kv: str) -> tuple[str, str]:
    if '=' not in kv:
        raise ValueError(f'Invalid --var (expected key=value): {kv}')
    k, v = kv.split('=', 1)
    k = k.strip()
    if not k:
        raise ValueError(f'Invalid --var key: {kv}')
    return k, v


def _load_vars_file(path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f'Vars file not found: {path}')

    suffix = path.suffix.lower()
    text = path.read_text(encoding='utf-8')

    if suffix == '.json':
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError('JSON vars must be an object at the top level')
        return data

    if suffix in ('.yml', '.yaml'):
        try:
            import yaml  # type: ignore
        except Exception as e:
            raise RuntimeError(
                'YAML vars requested but PyYAML is not installed. '
                "Install it with: python3 -m pip install 'pyyaml'"
            ) from e

        data = yaml.safe_load(text)
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise ValueError('YAML vars must be a mapping at the top level')
        return data

    raise ValueError(f'Unsupported vars file type: {path.suffix} (use .yml/.yaml or .json)')


def _build_context(opts: Options) -> dict[str, Any]:
    ctx: dict[str, Any] = {}

    if opts.vars_file:
        ctx.update(_load_vars_file(opts.vars_file))

    for kv in opts.kv_vars:
        k, v = _parse_kv(kv)
        ctx[k] = v

    # Always provide 'name' so templates can use it without the user repeating it.
    ctx.setdefault('name', opts.name)
    return ctx


def _make_env(template_dir: Path, strict: bool) -> Environment:
    undefined = StrictUndefined if strict else None

    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=False,
        keep_trailing_newline=True,
        undefined=undefined,  # type: ignore[arg-type]
        # Custom delimiters to avoid clashing with Ansible/Jinja `{{ ... }}` in your files
        variable_start_string='<<',
        variable_end_string='>>',
        block_start_string='<%',
        block_end_string='%>',
        comment_start_string='<#',
        comment_end_string='#>',
    )
    return env


def _is_within_dir(path: Path, base: Path) -> bool:
    try:
        path.resolve().relative_to(base.resolve())
        return True
    except Exception:
        return False


def scaffold(template_dir: Path, target_dir: Path, ctx: dict[str, Any], *, force: bool, dry_run: bool, strict: bool) -> None:
    template_dir = template_dir.resolve()
    target_dir = Path(target_dir).expanduser().resolve()


    if not template_dir.exists() or not template_dir.is_dir():
        raise NotADirectoryError(f'Template directory not found: {template_dir}')

    if target_dir.exists():
        if not force:
            raise FileExistsError(f'Output directory already exists: {target_dir} (use --force to overwrite)')
        if dry_run:
            print(f'[dry-run] remove {target_dir}')
        else:
            shutil.rmtree(target_dir)

    env = _make_env(template_dir, strict=strict)

    for src in template_dir.rglob('*'):
        rel = src.relative_to(template_dir)

        # Render only files ending in .tmpl, and drop that suffix in the output
        is_template = src.is_file() and src.name.endswith('.tmpl')
        out_rel = Path(str(rel)[:-5]) if is_template else rel
        dst = target_dir / out_rel

        if src.is_dir():
            if dry_run:
                print(f'[dry-run] mkdir {dst}')
            else:
                dst.mkdir(parents=True, exist_ok=True)
            continue

        if not _is_within_dir(dst, target_dir):
            raise RuntimeError(f'Refusing to write outside output dir: {dst}')

        if dry_run:
            action = 'render' if is_template else 'copy'
            print(f'[dry-run] {action} {src} -> {dst}')
            continue

        dst.parent.mkdir(parents=True, exist_ok=True)

        if is_template:
            template_name = str(rel).replace('\\', '/')
            try:
                rendered = env.get_template(template_name).render(**ctx)
            except Exception as e:
                raise RuntimeError(f'Template render failed: {src}') from e

            dst.write_text(rendered, encoding='utf-8')

            # Preserve file mode (including executable bit)
            st = src.stat()
            os.chmod(dst, st.st_mode)
        else:
            shutil.copy2(src, dst)


def main(argv: list[str] | None = None) -> None:
    opts = _parse_args(sys.argv[1:] if argv is None else argv)
    ctx = _build_context(opts)

    target_dir = (opts.out_dir / opts.name)

    scaffold(
        template_dir=opts.template_dir,
        target_dir=target_dir,
        ctx=ctx,
        force=opts.force,
        dry_run=opts.dry_run,
        strict=opts.strict,
    )


if __name__ == '__main__':
    main()

# aask-scaffold --template /Users/vsantiag/repos/automation-ai-starter-kits/Ansible/scaffolds/aask_role_init/myrole --name my_role --var author='Me' --var license=MIT
