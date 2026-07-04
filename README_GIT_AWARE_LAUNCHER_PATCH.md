# 3.4.6 Git-aware launcher patch

This patch adds `launcher.py`, `VERSION.json`, `.gitignore`, and a small Streamlit version banner.

The goal is to separate:

```text
large stable tools/env   -> C:\BookPipelineTools\book_pipeline_env
small changing code      -> your Git repo folder
large changing book data -> workspace/projects outside Git
```

## Your current style

You currently run:

```powershell
C:\BookPipelineTools\book_pipeline_env\Scripts\streamlit.exe run book_pipeline_milestone3_4_pipeline_app.py
```

That remains valid. The launcher simply makes it repeatable.

## One-time config

From the pipeline code folder:

```powershell
C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe launcher.py init-config ^
  --python-exe C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe ^
  --streamlit-exe C:\BookPipelineTools\book_pipeline_env\Scripts\streamlit.exe ^
  --workspace-dir "%USERPROFILE%\Documents\bk_conv\workspace" ^
  --app-file book_pipeline_milestone3_4_pipeline_app.py
```

This writes:

```text
launcher_config.local.json
```

It is ignored by Git and may contain your local paths.

## Run app

```powershell
C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe launcher.py run-app
```

The launcher sets `BOOK_PIPELINE_WORKSPACE` so Streamlit defaults to your configured workspace.

## Smoke test

```powershell
C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe launcher.py smoke-test
```

This compiles:

```text
book_pipeline.py
book_pipeline_milestone3_4_pipeline_app.py
launcher.py
```

Then runs:

```text
python -m unittest discover -s tests -v
```

using your configured Python executable.

## Install a future patch ZIP

```powershell
C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe launcher.py install-update C:\path\to\patch.zip --dry-run
C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe launcher.py install-update C:\path\to\patch.zip
```

If the folder is a Git repo, the launcher refuses to install over uncommitted changes unless you pass:

```powershell
--allow-dirty
```

Optional commit/tag after tests pass:

```powershell
C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe launcher.py install-update C:\path\to\patch.zip --commit --tag auto
```

## Status / versions

```powershell
C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe launcher.py status
C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe launcher.py list-versions
```

## Rollback

Rollback is Git-backed:

```powershell
C:\BookPipelineTools\book_pipeline_env\Scripts\python.exe launcher.py rollback v3.4.5
```

Use:

```powershell
git checkout main
```

to return to the main branch after a detached-tag rollback test.

## Files added

```text
launcher.py
VERSION.json
.gitignore
README_GIT_AWARE_LAUNCHER_PATCH.md
```

The Streamlit app also reads `VERSION.json` and displays the active pipeline version.
