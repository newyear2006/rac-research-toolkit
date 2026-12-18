"""Check the reviewed GitHub Action runtime baseline, without network calls.

This is a targeted regression check, not a YAML parser or a live audit of
third-party/transitive actions. Review upstream action.yml before updating
this policy; use the standard single-line `uses:` form in our workflows.
"""
from pathlib import Path
import re
import sys

# Majors verified against upstream action.yml on 2026-12-18.
# upload-pages-artifact v5 is composite and calls upload-artifact v7.0.1.
REVIEWED = {
    'actions/checkout': {5, 6},
    'actions/setup-node': {5},
    'actions/setup-python': {6},
    'actions/setup-dotnet': {5},
    'actions/upload-artifact': {6, 7},
    'actions/download-artifact': {7},
    'actions/upload-pages-artifact': {5},
    'actions/deploy-pages': {5},
}
USES = re.compile(r'''^\s*(?:-\s+)?uses:\s*["']?([^\s"'#]+)''')
NODE20 = re.compile(r'''^\s*using:\s*["']?node20["']?(?:\s|$)''', re.I)


def issues(text):
    for number, line in enumerate(text.splitlines(), 1):
        match = USES.match(line)
        if match:
            repo, sep, version = match[1].partition('@')
            if sep and repo.lower() in REVIEWED:
                major = re.fullmatch(r'v(\d+)(?:\.\d+){0,2}', version)
                if not major or int(major[1]) not in REVIEWED[repo.lower()]:
                    yield number, f'{match[1]}: runtime not in reviewed baseline; review action.yml'
        if NODE20.match(line):
            yield number, 'local action declares deprecated node20 runtime'


def audit(root):
    workflows = root / '.github/workflows'
    files = sorted([*workflows.glob('*.yml'), *workflows.glob('*.yaml'),
                    *(root / '.github/actions').rglob('action.yml'),
                    *(root / '.github/actions').rglob('action.yaml')])
    if not files:
        print(f'No action files found under {root}', file=sys.stderr)
        return 2
    count = 0
    for path in files:
        for number, message in issues(path.read_text(encoding='utf-8-sig')):
            print(f'{path.relative_to(root)}:{number}: {message}', file=sys.stderr)
            count += 1
    print(f'Checked {len(files)} action files; {count} runtime baseline violations.')
    return 1 if count else 0


if __name__ == '__main__':
    sys.exit(audit(Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()))
