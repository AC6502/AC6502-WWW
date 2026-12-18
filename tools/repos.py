"""The KiCad repositories this repository reads, and the tools it borrows from them.

The five AC6502 KiCad repositories are cloned beside this repository, in the same folder:
../AC6502-ACE and the rest, from here. This repository reads them and never copies their data. It also imports
the CAD tools that made their parts as they are (cad/assembly.py, plate.py, boards.py and the rest), from AC6502-FORGE,
beside them, and runs them under its Python environment (work/venv, which its core/setup.sh builds), which has
build123d. Nothing here writes into any of them.

  KICAD, TOOLS, PYTHON       the folder holding the KiCad repositories (this one's parent), AC6502-FORGE, and the Python that has build123d
  KICAD_CLI, BLENDER         KiCad's command-line tool and Blender, the renderer of the stills and close-ups
  repo_dir(r)                a KiCad repository's folder: repo_dir('COB')
  use_venv()                 run this script again under PYTHON when build123d isn't importable here
  sources()                  {repository: its commit, and whether its working tree has changes}, for the record kept
                             beside every output
"""
import json, os, subprocess, sys

WWW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KICAD = os.path.normpath(os.path.join(WWW, '..'))
REPOS = ('ACE', 'COB', 'DEV', 'KIM', 'VCS')
TOOLS = os.path.join(KICAD, 'AC6502-FORGE')
PYTHON = os.path.join(TOOLS, 'work', 'venv', 'bin', 'python')
WORK = os.path.join(WWW, 'work')
KICAD_CLI = '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
BLENDER = '/Applications/Blender.app/Contents/MacOS/Blender'

# forge's tools work on one repository unless told which; every call here names its own, so which one doesn't matter
os.environ.setdefault('FORGE_REPO', 'ACE')
for d in (TOOLS, os.path.join(TOOLS, 'cad')):
    if d not in sys.path:
        sys.path.insert(0, d)


def repo_dir(r):
    return os.path.join(KICAD, f'AC6502-{r}')


def use_venv():
    """Re-run the calling script under AC6502-FORGE's environment if this Python has no build123d."""
    try:
        import build123d  # noqa: F401
    except ImportError:
        if not os.path.exists(PYTHON):
            raise SystemExit(f'No {PYTHON}: clone AC6502-FORGE beside this repository and run zsh {TOOLS}/core/setup.sh once')
        if os.path.realpath(sys.executable) == os.path.realpath(PYTHON):
            raise
        os.execv(PYTHON, [PYTHON] + sys.argv)


def _git(r, *args):
    return subprocess.run(['git', '-C', repo_dir(r), *args], capture_output=True, text=True).stdout.strip()


def sources():
    """Each KiCad repository's commit and AC6502-FORGE's, and whether its working tree differs from it: what an output was
    made from."""
    out = {}
    for r in (*REPOS, 'FORGE'):
        if os.path.isdir(repo_dir(r)):
            out[f'AC6502-{r}'] = {'commit': _git(r, 'rev-parse', 'HEAD'), 'changed': bool(_git(r, 'status', '--porcelain'))}
    out['AC6502-WWW'] = {'commit': subprocess.run(['git', '-C', WWW, 'rev-parse', 'HEAD'], capture_output=True,
                                                 text=True).stdout.strip(),
                       'changed': bool(subprocess.run(['git', '-C', WWW, 'status', '--porcelain'], capture_output=True,
                                                      text=True).stdout.strip())}
    return out


def record(folder, made):
    """Write folder/sources.json: what was made there and from which commits."""
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, 'sources.json'), 'w') as f:
        json.dump({'made': sorted(made), 'from': sources()}, f, indent=1)
        f.write('\n')
