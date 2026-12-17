## Getting Started

Install the `requirements_dev.txt` dependencies to set up a full dev environment.

## Building the docs

From main lt-maker directory:
`./docs/make.bat html`
to build html documentation
It will appear in _build/html

## Useful commands

To launch the editor, run `python run_editor.py`.

To run the tests, `./utilities/build_tools/run_tests.sh`, which itself is a wrapper around `python -m unittest discover -s app/tests -p 'test*.py'` - the real test-running command.

To type check, run `mypy app/`, which will run the `mypy` type checker on the entire project.

## Windows GPU display

Double-click `LT-Maker.cmd` and choose `E` to open the editor or `P` to play
`default.ltproj` from the title screen. To play another project, drag its
`.ltproj` folder onto the launcher or use PowerShell from the engine directory.

```powershell
.\LT-Maker.cmd edit
.\LT-Maker.cmd play 'D:\Games\My Project.ltproj'
```

The launcher and the editor's test commands use this checkout's engine and
`saves/config.ini`. The default `screen_size=4` sets a 960 × 640 window.

Set the following environment variable before launching the editor or the game
to let SDL scale the native game surface on the GPU. The engine logs the
selected renderer and falls back to the regular display if acceleration is unavailable.

```powershell
$env:LT_GPU_DISPLAY = '1'
python run_editor.py
```

The setting also applies to a Windows game exported with this engine when its
launcher inherits the variable.
