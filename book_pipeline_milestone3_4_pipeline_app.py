#!/usr/bin/env python3
"""
pipeline_app.py — convenience-first book conversion launcher.

Run from anywhere:
    streamlit run pipeline_app.py

The app expects book_pipeline.py to sit next to this file. It manages many
book projects from one workspace and avoids forcing full-folder operations.
"""
from __future__ import annotations

from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    import pandas as pd
    import streamlit as st
    import streamlit.components.v1 as components
except Exception:
    print("Install optional app dependencies:")
    print("    python -m pip install streamlit pandas")
    raise

APP_DIR = Path(__file__).resolve().parent
SCRIPT = APP_DIR / "book_pipeline.py"


def read_version_info() -> dict:
    path = APP_DIR / "VERSION.json"
    if not path.exists():
        return {"version": "unknown", "name": ""}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"version": "unknown", "name": ""}


VERSION_INFO = read_version_info()

st.set_page_config(page_title="Book Conversion Workbench", layout="wide")
st.title("Book Conversion Workbench")
st.caption("Convenience-first launcher: PDF → upload queue → MinerU returns → normalize/image review. Manual setup should be minimal.")
st.caption(f"Running pipeline version `{VERSION_INFO.get('version', 'unknown')}`"
           + (f" — {VERSION_INFO.get('name', '')}" if VERSION_INFO.get("name") else ""))


def natural_key(s: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(s))]


def sanitize_project_name(name: str) -> str:
    s = Path(str(name)).stem.strip().replace(" ", "_")
    s = re.sub(r"[^A-Za-z0-9._=-]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("._- ")
    return s or "Book_Project"


def short_project_name(name: str, max_len: int = 32) -> str:
    s = sanitize_project_name(name).lower()
    if len(s) <= max_len:
        return s
    import hashlib
    digest = hashlib.sha1(s.encode("utf-8", errors="ignore")).hexdigest()[:6]
    keep = max(12, max_len - 7)
    return s[:keep].rstrip("._-") + "_" + digest


def as_path(value: str) -> Path:
    return Path(value).expanduser().resolve()



def open_path_in_os(path: Path) -> None:
    """Open a file/folder using the local OS from the Streamlit server process."""
    try:
        path = path.expanduser().resolve()
        if not path.exists():
            st.warning(f"Path does not exist yet: {path}")
            return
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
        st.success(f"Opened: {path}")
    except Exception as e:
        st.error(f"Could not open {path}: {e}")

def trigger_browser_notification(title: str, body: str) -> None:
    """Trigger a browser notification; on Windows this appears via the browser if permission is granted."""
    st.toast(body, icon="✅")
    payload_title = json.dumps(str(title))
    payload_body = json.dumps(str(body))
    components.html(
        f"""
        <script>
        (async function() {{
          const title = {payload_title};
          const body = {payload_body};
          try {{
            const N = window.Notification || (window.parent && window.parent.Notification);
            if (!N) return;
            let permission = N.permission;
            if (permission === "default") {{
              permission = await N.requestPermission();
            }}
            if (permission === "granted") {{
              new N(title, {{ body: body }});
            }}
          }} catch (err) {{
            console.log("Book Pipeline notification failed", err);
          }}
        }})();
        </script>
        """,
        height=0,
    )


def run_cmd(args: list[str], cwd: Path | None = None, extra_env: dict[str, str] | None = None) -> bool:
    if not SCRIPT.exists():
        st.error(f"book_pipeline.py not found next to this app: {SCRIPT}")
        return False
    env = os.environ.copy()
    if extra_env:
        env.update({k: v for k, v in extra_env.items() if k and v})
    proc = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(cwd or APP_DIR), text=True, capture_output=True, env=env)
    if proc.stdout:
        st.code(proc.stdout, language="text")
    if proc.stderr:
        st.code(proc.stderr, language="text")
    if proc.returncode != 0:
        st.error(f"Command failed with exit code {proc.returncode}")
        return False
    st.success("Done")
    return True


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path, dtype=str).fillna("")
    except Exception as e:
        st.error(f"Could not read {path}: {e}")
        return pd.DataFrame()


def save_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def is_project(path: Path) -> bool:
    """Return True for book project folders, not the script/toolkit folder."""
    return any((path / marker).exists() for marker in [
        "01_plan",
        "00_source_pdf",
        "03_return_inbox",
        "04_normalized_mineru",
    ])


def discover_projects(workspace: Path) -> list[Path]:
    if not workspace.exists():
        return []
    candidates: list[Path] = []
    scan_roots = [workspace]
    if (workspace / "projects").exists():
        scan_roots.append(workspace / "projects")
    for root in scan_roots:
        try:
            for p in root.iterdir():
                if p.is_dir() and p.resolve() != APP_DIR.resolve() and is_project(p):
                    candidates.append(p)
        except Exception:
            continue
    unique = {str(p.resolve()): p for p in candidates}
    return sorted(unique.values(), key=lambda p: str(p).lower())


def read_page_count(project: Path) -> int | None:
    info = project / "01_plan" / "pdf_info.txt"
    if not info.exists():
        return None
    for line in info.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("physical_page_count:"):
            try:
                return int(line.split(":", 1)[1].strip())
            except Exception:
                return None
    return None


def parse_path_lines(text: str) -> list[Path]:
    paths = []
    for line in text.splitlines():
        line = line.strip().strip('"')
        if line:
            paths.append(as_path(line))
    return paths


def safe_uploaded_relpath(name: str) -> Path:
    """Preserve browser directory-upload structure without allowing path traversal."""
    raw_parts = Path(str(name).replace("\\", "/")).parts
    clean_parts = []
    for part in raw_parts:
        part = part.strip().strip('"').strip("'")
        if not part or part in {".", ".."}:
            continue
        # Avoid Windows drive fragments and unsafe filename characters.
        part = re.sub(r"[:<>|?*]+", "_", part)
        part = re.sub(r"_+", "_", part)
        clean_parts.append(part)
    if not clean_parts:
        clean_parts = ["uploaded_file"]
    return Path(*clean_parts)


def write_uploaded_files(files, dest_dir: Path, preserve_tree: bool = False) -> list[Path]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for f in files or []:
        if preserve_tree:
            rel = safe_uploaded_relpath(f.name)
            dest = dest_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
        else:
            name = Path(str(f.name).replace("\\", "/")).name
            name = re.sub(r"[:<>|?*]+", "_", name)
            dest = dest_dir / name
        dest.write_bytes(f.getvalue())
        written.append(dest)
    return written


def bump_key(name: str) -> None:
    st.session_state[name] = int(st.session_state.get(name, 0)) + 1


def clear_upload_area(key_prefix: str, temp_dir: Path | None = None) -> None:
    """Reset Streamlit upload widgets by changing their keys, and optionally delete temp uploaded files."""
    bump_key(f"{key_prefix}_nonce")
    if temp_dir is not None and temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)
    st.rerun()


def load_image_audit_state(audit_path: Path) -> pd.DataFrame:
    """Keep image_audit.csv edits stable across Streamlit reruns."""
    state_key = "image_audit_work_df"
    path_key = "image_audit_work_path"
    mtime_key = "image_audit_work_mtime"
    current_path = str(audit_path.resolve())
    current_mtime = audit_path.stat().st_mtime if audit_path.exists() else None
    if (
        state_key not in st.session_state
        or st.session_state.get(path_key) != current_path
        or st.session_state.get(mtime_key) != current_mtime
    ):
        st.session_state[state_key] = read_csv(audit_path)
        st.session_state[path_key] = current_path
        st.session_state[mtime_key] = current_mtime
    return st.session_state[state_key].copy()


def save_image_audit_state(audit_path: Path, df: pd.DataFrame) -> None:
    save_csv(df, audit_path)
    st.session_state["image_audit_work_df"] = df.copy()
    st.session_state["image_audit_work_path"] = str(audit_path.resolve())
    st.session_state["image_audit_work_mtime"] = audit_path.stat().st_mtime if audit_path.exists() else None


with st.sidebar:
    st.header("Workspace")
    st.caption(f"Script/app folder: `{APP_DIR}`")
    default_workspace = os.environ.get("BOOK_PIPELINE_WORKSPACE") or str(APP_DIR.parent)
    workspace = as_path(st.text_input("Workspace root / book-projects folder", value=default_workspace))
    workspace.mkdir(parents=True, exist_ok=True)
    projects = discover_projects(workspace)
    project_labels = [str(p.relative_to(workspace)) for p in projects]
    chosen = st.selectbox("Known book projects", project_labels, index=0 if project_labels else None) if projects else None
    default_project = projects[project_labels.index(chosen)] if chosen else workspace
    project_path_text = st.text_input("Active project path", value=str(default_project))
    PROJECT = as_path(project_path_text)
    st.caption(f"Active project: `{PROJECT}`")
    if PROJECT.resolve() == APP_DIR.resolve():
        st.error("Active project is the script/app folder. Select a book project folder instead.")


tab_pdf, tab_queue, tab_returns, tab_images, tab_assemble_regex, tab_reports = st.tabs([
    "1. PDFs / Projects", "2. Upload queue", "3. MinerU returns", "4. Image review", "5. Assemble / Regex", "6. Reports / Actions"
])

with tab_pdf:
    st.subheader("Create safe project(s) from selected PDFs")
    st.write("The app now copies each PDF into a short controlled name: `00_source_pdf/source.pdf`. The original long filename is stored in the manifest instead of becoming the working path.")

    col1, col2 = st.columns(2)
    with col1:
        local_paths_text = st.text_area("Local PDF paths, one per line", height=120)
        default_quality = st.selectbox("Default quality", ["moderate", "noisy", "pristine"], index=0, key="pdf_quality")
        create_mode = st.radio("Initial upload-queue mode", ["page chunks, no chapter plan", "inspect first, then smart outline"], index=0)
        max_pages = st.number_input("Page chunk size", min_value=1, max_value=200, value=180)
    with col2:
        pdf_nonce = int(st.session_state.get("pdf_upload_nonce", 0))
        uploaded_pdfs = st.file_uploader("Or upload selected PDFs", type=["pdf"], accept_multiple_files=True, key=f"multi_pdf_upload_{pdf_nonce}")
        project_short_name_override = st.text_input("Short project name optional", value="", help="Use only when creating one project. Example: klebaner_sc. Physical folders are kept short.")
        display_title_override = st.text_input("Display book title optional", value="", help="Human title stored in book_manifest.yaml. It is not used as the folder/file path.")
        overwrite = st.checkbox("Overwrite generated files", value=True, key="pdf_overwrite")
        if st.button("Clear uploaded PDFs", help="Reset the PDF upload widget and remove temporary uploaded PDFs."):
            clear_upload_area("pdf_upload", workspace / "_uploaded_pdfs")

    if st.button("Create safe project(s) from selected PDFs"):
        pdf_paths = parse_path_lines(local_paths_text)
        if uploaded_pdfs:
            incoming = workspace / "_uploaded_pdfs"
            pdf_paths.extend(write_uploaded_files(uploaded_pdfs, incoming))
        if not pdf_paths:
            st.error("Select or enter at least one PDF.")
        single_pdf = len(pdf_paths) == 1
        if project_short_name_override and not single_pdf:
            st.warning("Short project name override is ignored for multiple PDFs, so projects do not collide.")
        for pdf in pdf_paths:
            if not pdf.exists():
                st.error(f"PDF not found: {pdf}")
                continue
            safe_name = short_project_name(project_short_name_override if (single_pdf and project_short_name_override) else pdf.stem)
            display_title = display_title_override if (single_pdf and display_title_override) else pdf.stem
            project = workspace / "projects" / safe_name
            args = [
                "quick-start-pdf",
                "--workspace", str(workspace),
                "--project", str(project),
                "--pdf", str(pdf),
                "--book-id", safe_name,
                "--short-name", safe_name,
                "--display-title", display_title,
                "--quality-default", default_quality,
            ]
            if overwrite:
                args.append("--overwrite")
            if create_mode.startswith("page chunks"):
                args.extend(["--skip-inspect", "--moderate-pages", str(max_pages), "--pristine-pages", str(max_pages)])
            ok = run_cmd(args)
            if ok and create_mode.startswith("page chunks"):
                # The working PDF is always the short safe name created by quick-start-pdf.
                run_cmd(["make-page-upload-queue", "--project", str(project), "--pdf", str(project / "00_source_pdf" / "source.pdf"), "--max-pages", str(max_pages), "--quality", default_quality, "--overwrite"])

    st.divider()
    st.subheader("Register / lightly adopt an existing project folder")
    st.write("This does not repair old long paths yet. It creates missing standard folders, fills missing manifest fields, and adds the folder to `projects.csv` so the app can see it.")
    c_adopt1, c_adopt2 = st.columns(2)
    with c_adopt1:
        existing_project_path = st.text_input("Existing project folder path", value="", key="existing_project_path")
        adopt_short_name = st.text_input("Adopt as short name", value="", key="adopt_short_name")
    with c_adopt2:
        adopt_display_title = st.text_input("Display title", value="", key="adopt_display_title")
        overwrite_manifest = st.checkbox("Overwrite existing manifest metadata", value=False, key="adopt_overwrite_manifest")
    if st.button("Register existing folder in projects.csv"):
        if not existing_project_path.strip():
            st.error("Enter an existing project folder path first.")
        else:
            old_project = as_path(existing_project_path)
            if not old_project.exists():
                st.error(f"Folder not found: {old_project}")
            else:
                safe_name = short_project_name(adopt_short_name or old_project.name)
                args = [
                    "register-project",
                    "--workspace", str(workspace),
                    "--project", str(old_project),
                    "--short-name", safe_name,
                    "--display-title", adopt_display_title or safe_name,
                ]
                if overwrite_manifest:
                    args.append("--overwrite-manifest")
                run_cmd(args)

    st.divider()
    st.subheader("Rescue / adopt old work into a short safe project")
    st.write("Use this when an old folder, loose Markdown/PDF/ZIP, or semi-finished project should be copied into a new controlled project instead of being trusted in place.")
    r1, r2 = st.columns(2)
    with r1:
        rescue_source_path = st.text_input("Old folder/file path to rescue", value="", key="rescue_source_path")
        rescue_short_name = st.text_input("Rescue as short project name", value="", key="rescue_short_name", help="Example: klebaner_sc_rescue. Used for the safe project folder.")
        rescue_kind = st.selectbox("Return kind hint", ["auto", "client", "web", "zip"], index=0, key="rescue_kind")
    with r2:
        rescue_display_title = st.text_input("Rescue display title", value="", key="rescue_display_title")
        rescue_overwrite = st.checkbox("Overwrite rescue target if pieces already exist", value=False, key="rescue_overwrite")
        rescue_normalize = st.checkbox("Normalize copied inbox returns after rescue", value=True, key="rescue_normalize")

    if st.button("Rescue/adopt old folder or file path"):
        if not rescue_source_path.strip():
            st.error("Enter an old folder/file path first.")
        else:
            src = as_path(rescue_source_path.strip().strip('"'))
            if not src.exists():
                st.error(f"Source not found: {src}")
            else:
                safe_name = short_project_name(rescue_short_name or src.stem or src.name)
                args = [
                    "rescue-adopt-project",
                    "--workspace", str(workspace),
                    "--source", str(src),
                    "--short-name", safe_name,
                    "--display-title", rescue_display_title or safe_name,
                    "--kind", rescue_kind,
                ]
                if rescue_overwrite:
                    args.append("--overwrite")
                    args.append("--overwrite-manifest")
                if rescue_normalize:
                    args.append("--normalize")
                run_cmd(args)

    st.markdown("**Runtime upload rescue for long-path-broken folders**")
    st.write("When the backend cannot walk the old path reliably, upload the folder contents here. The app saves them under a short runtime buffer, then rescues from that buffer.")
    rescue_nonce = int(st.session_state.get("rescue_upload_nonce", 0))
    uploaded_rescue_dir = st.file_uploader("Upload old folder contents for rescue", type=None, accept_multiple_files="directory", key=f"rescue_dir_{rescue_nonce}")
    c_rescue_upload1, c_rescue_upload2 = st.columns(2)
    with c_rescue_upload1:
        if st.button("Rescue uploaded old folder contents"):
            if not uploaded_rescue_dir:
                st.error("Upload a folder first.")
            else:
                safe_name = short_project_name(rescue_short_name or "rescued_project")
                upload_root = workspace / "_rescue_uploads" / safe_name
                if upload_root.exists() and rescue_overwrite:
                    shutil.rmtree(upload_root, ignore_errors=True)
                write_uploaded_files(uploaded_rescue_dir, upload_root, preserve_tree=True)
                args = [
                    "rescue-adopt-project",
                    "--workspace", str(workspace),
                    "--source", str(upload_root),
                    "--short-name", safe_name,
                    "--display-title", rescue_display_title or safe_name,
                    "--kind", rescue_kind,
                    "--notes", "rescued_from_streamlit_directory_upload",
                ]
                if rescue_overwrite:
                    args.append("--overwrite")
                    args.append("--overwrite-manifest")
                if rescue_normalize:
                    args.append("--normalize")
                run_cmd(args)
    with c_rescue_upload2:
        if st.button("Clear rescue upload widget/buffer"):
            clear_upload_area("rescue_upload", workspace / "_rescue_uploads")

with tab_queue:
    st.subheader("Upload queue without bad chapter-plan dependence")
    st.write("If the chapter plan is fragmented, create upload chunks directly by page size. This is the fastest route to MinerU.")
    page_count = read_page_count(PROJECT)
    st.caption(f"PDF page count detected: {page_count if page_count else 'unknown'}")

    col1, col2, col3 = st.columns(3)
    with col1:
        q_quality = st.selectbox("Quality label", ["moderate", "noisy", "pristine"], index=0, key="queue_quality")
        q_max = st.number_input("Max pages per upload file", min_value=1, max_value=200, value=180, key="queue_max")
    with col2:
        q_start = st.number_input("Start page", min_value=1, value=1, key="queue_start")
        q_end = st.number_input("End page blank/0 = full book", min_value=0, value=0, key="queue_end")
    with col3:
        q_prefix = st.text_input("Filename prefix", value="pages")
        q_overwrite = st.checkbox("Overwrite upload queue", value=True, key="queue_overwrite")

    if st.button("Create page-based upload queue"):
        args = ["make-page-upload-queue", "--project", str(PROJECT), "--max-pages", str(q_max), "--quality", q_quality, "--start-page", str(q_start), "--prefix", q_prefix]
        if q_end:
            args.extend(["--end-page", str(q_end)])
        if q_overwrite:
            args.append("--overwrite")
        run_cmd(args)

    st.divider()
    st.subheader("Chapter source chooser")
    st.write("Choose which inspected structure should become chapter_plan.csv. This prevents empty embedded bookmarks from overriding detected PyMuPDF/text headings.")
    missing_inspection = [rel for rel in ["01_plan/pdf_info.txt", "01_plan/pdf_outline.csv", "01_plan/chapter_candidates.csv"] if not (PROJECT / rel).exists()]
    if missing_inspection:
        st.warning("PDF inspection artifacts are missing because the project was likely created with inspection skipped. Building from detected/embedded/merged/auto will now run lightweight inspection automatically first.")
        if st.button("Run/repair PDF inspection now"):
            run_cmd(["inspect", "--project", str(PROJECT)])
    cs1, cs2, cs3 = st.columns(3)
    with cs1:
        chapter_source = st.selectbox(
            "Chapter source",
            ["auto", "approved", "detected", "embedded", "merged"],
            index=0,
            help="auto = approved chapter_plan.csv, then detected headings, then embedded bookmarks, then suggested plan."
        )
        chapter_quality = st.selectbox("Chapter source quality", ["moderate", "noisy", "pristine"], index=0, key="chapter_source_quality")
    with cs2:
        embedded_levels = st.text_input("Embedded/bookmark levels", value="1-2", help="Used for embedded and merged. Examples: 1, 1-2, 1,3")
        detected_level = st.number_input("Detected heading virtual level", min_value=1, max_value=10, value=3, help="Used when merging detected headings under embedded levels.")
    with cs3:
        merge_conflict_policy = st.selectbox("Merge conflict policy", ["prefer-embedded", "prefer-detected", "keep-both"], index=0)
        dedupe_pages = st.number_input("Merge dedupe page window", min_value=0, max_value=10, value=0)
        force_chapter_inspect = st.checkbox("Refresh inspection before building", value=False, help="Useful after creating a project with inspection skipped or after replacing source.pdf.")

    st.markdown("**Post-source page merging**")
    pm1, pm2, pm3 = st.columns(3)
    with pm1:
        merge_small_pages = st.checkbox(
            "Merge short page units after source selection",
            value=False,
            help="Applies to detected, embedded, merged, auto, or approved source. Short units are absorbed into neighbours before upload queue creation."
        )
    with pm2:
        min_pages_after_source = st.number_input("Merge units under N pages", min_value=1, max_value=200, value=10, key="source_merge_min_pages")
    with pm3:
        hard_max_after_source = st.number_input("Hard max during page merge", min_value=1, max_value=500, value=200, key="source_merge_hard_max")

    if st.button("Build chapter_plan.csv from selected source"):
        cmd = [
            "chapter-plan-source",
            "--project", str(PROJECT),
            "--source", chapter_source,
            "--embedded-levels", embedded_levels,
            "--detected-level", str(int(detected_level)),
            "--dedupe-pages", str(int(dedupe_pages)),
            "--merge-conflict-policy", merge_conflict_policy,
            "--quality", chapter_quality,
            "--min-pages", str(int(min_pages_after_source)),
            "--hard-max-pages", str(int(hard_max_after_source)),
            "--overwrite",
        ]
        if force_chapter_inspect:
            cmd.append("--force-inspect-refresh")
        if merge_small_pages:
            cmd.append("--merge-small-pages")
        run_cmd(cmd)

    source_preview = read_csv(PROJECT / "01_plan" / "chapter_source_preview.csv")
    if not source_preview.empty:
        with st.expander("Latest chapter source preview", expanded=False):
            st.dataframe(source_preview, width="stretch")

    page_merge_report = read_csv(PROJECT / "01_plan" / "chapter_plan_page_merge_report.csv")
    if not page_merge_report.empty:
        with st.expander("Latest post-source page merge result", expanded=False):
            st.dataframe(page_merge_report, width="stretch")

    chapter_plan = read_csv(PROJECT / "01_plan" / "chapter_plan.csv")
    if not chapter_plan.empty:
        st.write("Current chapter_plan.csv")
        edited = st.data_editor(chapter_plan, width="stretch", num_rows="dynamic", key="chapter_plan_edit")
        if st.button("Save chapter_plan.csv"):
            save_csv(edited, PROJECT / "01_plan" / "chapter_plan.csv")
            st.success("Saved chapter_plan.csv")
        if st.button("Create upload queue from chapter_plan.csv"):
            run_cmd(["make-upload-queue", "--project", str(PROJECT), "--overwrite"])

with tab_returns:
    st.subheader("MinerU API / returns")
    st.write("Preferred path: submit upload_queue PDFs through the MinerU API, keep the original ZIP as the reversible checkpoint, then promote the extracted evidence into one active normalized/evidence package. Full client/API evidence packages are classified by contents, not folder labels; web Markdown remains the single-MD fallback.")

    st.markdown("**MinerU API-first workflow**")
    st.caption("Token values are never written to project files. The token pool stores only aliases, environment variable names, budgets, and local usage estimates.")
    token_pool_path = PROJECT / "01_plan" / "section3_api_token_pool.csv"
    token_pool_rel = "01_plan/section3_api_token_pool.csv"
    token_pool_columns = [
        "schema_version", "pipeline_version", "created_at", "token_alias", "token_env",
        "token_label", "enabled", "page_limit", "page_budget_this_run",
        "tracked_pages_used", "effective_page_budget", "estimated_remaining_pages",
        "expires_on", "notes_code",
    ]

    api_core_tab, api_token_tab, api_advanced_tab = st.tabs([
        "Core API run",
        "Token pool",
        "Advanced MinerU settings",
    ])

    with api_token_tab:
        tok_a, tok_b, tok_c, tok_d = st.columns(4)
        with tok_a:
            mineru_token_env = st.text_input("Token env var name", value="MINERU_API_TOKEN", key="mineru_token_env", help="Name of the environment variable, not the token itself.")
            mineru_token_value = st.text_input("Paste token for this run optional", value="", type="password", key="mineru_token_value", help="Used only for subprocess environment during this Streamlit session.")
        with tok_b:
            mineru_token_label = st.text_input("Token label / alias", value="", key="mineru_token_label", help="Non-secret label, e.g. mineru_july_token_1.")
            mineru_token_expires_on = st.text_input("Token expires on optional", value="", key="mineru_token_expires_on", help="YYYY-MM-DD reminder only.")
        with tok_c:
            mineru_token_page_limit = st.number_input("Token page reminder limit", min_value=1, max_value=100000, value=1000, step=100, key="mineru_token_page_limit")
            mineru_token_page_budget = st.number_input("Token-pool run budget", min_value=0, max_value=10000, value=1000, step=50, key="mineru_token_page_budget", help="For token-pool rows, 0 disables that token for upload. Refetch ignores tokens.")
        with tok_d:
            mineru_use_token_pool = st.checkbox("Use token pool for partition upload/retry", value=True, key="mineru_use_token_pool")
            if st.button("Add/update token pool row"):
                cmd = [
                    "section3-api-token-pool-init",
                    "--project", str(PROJECT),
                    "--token-pool", token_pool_rel,
                    "--token-env", mineru_token_env.strip() or "MINERU_API_TOKEN",
                    "--token-page-limit", str(int(mineru_token_page_limit)),
                    "--token-page-budget", str(int(mineru_token_page_budget)),
                ]
                if mineru_token_label.strip():
                    cmd.extend(["--token-label", mineru_token_label.strip()])
                if mineru_token_expires_on.strip():
                    cmd.extend(["--token-expires-on", mineru_token_expires_on.strip()])
                run_cmd(cmd)

        token_pool_df = read_csv(token_pool_path)
        if token_pool_df.empty:
            token_pool_df = pd.DataFrame(columns=token_pool_columns)
            st.info("No token pool yet. Add a row above, or set environment variables and use single-token legacy actions.")
        else:
            for col in token_pool_columns:
                if col not in token_pool_df.columns:
                    token_pool_df[col] = ""
            token_pool_df = token_pool_df[token_pool_columns]
            enabled_count = int(token_pool_df.get("enabled", pd.Series(dtype=str)).astype(str).str.lower().isin(["true", "yes", "1", "enabled"]).sum())
            effective_pages = pd.to_numeric(token_pool_df.get("effective_page_budget", pd.Series(dtype=str)), errors="coerce").fillna(0).astype(int).sum()
            st.metric("Enabled token rows", enabled_count)
            st.metric("Currently effective token-pool pages", int(effective_pages))
        edited_token_pool_df = st.data_editor(token_pool_df, width="stretch", num_rows="dynamic", key="section3_token_pool_editor")
        if st.button("Save token pool CSV"):
            save_csv(edited_token_pool_df, token_pool_path)
            st.success("Saved section3_api_token_pool.csv")

    with api_advanced_tab:
        adv_a, adv_b, adv_c, adv_d = st.columns(4)
        with adv_a:
            mineru_model_version = st.selectbox("Model version", ["vlm", "pipeline"], index=0, key="mineru_model_version")
            mineru_language = st.text_input("Language optional", value="", key="mineru_language", help="Leave blank for MinerU default.")
            mineru_is_ocr = st.selectbox("OCR", ["auto", "false", "true"], index=0, key="mineru_is_ocr")
        with adv_b:
            mineru_enable_formula = st.selectbox("Formula", ["auto", "true", "false"], index=0, key="mineru_enable_formula")
            mineru_enable_table = st.selectbox("Table", ["auto", "true", "false"], index=0, key="mineru_enable_table")
            mineru_max_files = st.number_input("API files/request", min_value=1, max_value=50, value=50, step=1, key="mineru_max_files", help="MinerU local batch upload request limit is 50 files.")
        with adv_c:
            mineru_chunks = st.text_input("API chunk filter optional", value="", key="mineru_chunks", help="Comma-separated chunk_id/data_id values.")
            mineru_limit = st.number_input("Trial/file limit", min_value=0, max_value=199, value=0, step=1, key="mineru_trial_limit", help="0 = no local limit.")
            mineru_only_missing = st.checkbox("Only missing API rows", value=True, key="mineru_only_missing")
            mineru_retry_failed = st.checkbox("Legacy retry failed filter", value=False, key="mineru_retry_failed", help="Prefer the separated Retry failed conversions button below.")
        with adv_d:
            mineru_poll_rounds = st.number_input("Bounded poll rounds", min_value=0, max_value=120, value=12, step=1, key="mineru_poll_rounds")
            mineru_poll_interval = st.number_input("Poll interval sec", min_value=0, max_value=300, value=10, step=5, key="mineru_poll_interval")
            mineru_run_mode = st.selectbox("API run mode", ["sequence", "parallel", "manual_step"], index=0, key="mineru_run_mode")
            mineru_target_pages_per_batch = st.number_input("Target pages/API request", min_value=1, max_value=240, value=200, step=10, key="mineru_target_pages_per_batch", help="Plans around 200 pages/request; separate from individual PDF chunk size.")
            mineru_max_pages_per_batch = st.number_input("Max pages/API request", min_value=1, max_value=300, value=240, step=10, key="mineru_max_pages_per_batch")
            mineru_trial_target_pages = st.number_input("Trial target pages", min_value=1, max_value=200, value=80, step=10, key="mineru_trial_target_pages")

    with api_core_tab:
        st.write("Use **Run from Section 3 upload partitions**, **Refetch completed ZIP downloads**, and **Retry failed conversions** below. Advanced MinerU/API knobs are hidden in the advanced tab.")
        token_status_df = read_csv(PROJECT / "07_reports" / "mineru_token_status.csv")
        if not token_status_df.empty:
            st.dataframe(token_status_df, width="stretch")
        if token_pool_path.exists():
            st.caption(f"Token pool: `{token_pool_rel}`. Set each listed environment variable before launching Streamlit, or paste one runtime token for the matching env var above.")

    if mineru_token_env.strip() and len(mineru_token_env.strip()) > 40 and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", mineru_token_env.strip()):
        st.warning("The token env var field looks like a token value. Put the token in the password field instead, or set an environment variable named MINERU_API_TOKEN.")

    def mineru_api_extra_env() -> dict[str, str]:
        return {mineru_token_env.strip() or "MINERU_API_TOKEN": mineru_token_value.strip()} if mineru_token_value.strip() else {}

    def mineru_submit_cmd(dry_run: bool) -> list[str]:
        cmd = [
            "mineru-api-submit",
            "--project", str(PROJECT),
            "--token-env", mineru_token_env,
            "--token-page-limit", str(int(mineru_token_page_limit)),
            "--model-version", mineru_model_version,
            "--is-ocr", mineru_is_ocr,
            "--enable-formula", mineru_enable_formula,
            "--enable-table", mineru_enable_table,
            "--max-files", str(int(mineru_max_files)),
            "--token-page-budget", str(int(mineru_token_page_budget)),
            "--target-pages-per-api-batch", str(int(mineru_target_pages_per_batch)),
            "--max-pages-per-api-batch", str(int(mineru_max_pages_per_batch)),
        ]
        if mineru_language.strip():
            cmd.extend(["--language", mineru_language.strip()])
        if mineru_token_label.strip():
            cmd.extend(["--token-label", mineru_token_label.strip()])
        if mineru_token_expires_on.strip():
            cmd.extend(["--token-expires-on", mineru_token_expires_on.strip()])
        if int(mineru_limit):
            cmd.extend(["--limit", str(int(mineru_limit))])
        if mineru_only_missing and not mineru_retry_failed:
            cmd.append("--only-missing")
        if mineru_retry_failed:
            cmd.append("--retry-failed")
        if mineru_chunks.strip():
            cmd.extend(["--chunks", mineru_chunks.strip()])
        if dry_run:
            cmd.append("--dry-run")
        return cmd

    def section3_api_orchestrated_cmd(command: str, *, dry_run: bool = False) -> list[str]:
        cmd = [
            command,
            "--project", str(PROJECT),
            "--token-pool", token_pool_rel,
            "--token-env", mineru_token_env,
            "--token-page-limit", str(int(mineru_token_page_limit)),
            "--token-page-budget", str(int(mineru_token_page_budget)),
            "--model-version", mineru_model_version,
            "--is-ocr", mineru_is_ocr,
            "--enable-formula", mineru_enable_formula,
            "--enable-table", mineru_enable_table,
            "--max-files", str(int(mineru_max_files)),
            "--run-mode", mineru_run_mode,
            "--target-pages-per-api-batch", str(int(mineru_target_pages_per_batch)),
            "--max-pages-per-api-batch", str(int(mineru_max_pages_per_batch)),
            "--poll-rounds", str(int(mineru_poll_rounds)),
            "--poll-interval", str(int(mineru_poll_interval)),
            "--fetch-complete",
        ]
        if mineru_use_token_pool:
            cmd.append("--use-token-pool")
        if mineru_language.strip():
            cmd.extend(["--language", mineru_language.strip()])
        if mineru_token_label.strip():
            cmd.extend(["--token-label", mineru_token_label.strip()])
        if mineru_token_expires_on.strip():
            cmd.extend(["--token-expires-on", mineru_token_expires_on.strip()])
        if int(mineru_limit):
            cmd.extend(["--limit", str(int(mineru_limit))])
        if mineru_chunks.strip():
            cmd.extend(["--chunks", mineru_chunks.strip()])
        if dry_run:
            cmd.append("--dry-run")
        return cmd

    def section3_api_plan_cmd(scope: str) -> list[str]:
        cmd = [
            "section3-api-plan",
            "--project", str(PROJECT),
            "--scope", scope,
            "--run-mode", mineru_run_mode,
            "--token-env", mineru_token_env,
            "--token-page-limit", str(int(mineru_token_page_limit)),
            "--token-page-budget", str(int(mineru_token_page_budget)),
            "--max-files", str(int(mineru_max_files)),
            "--target-pages-per-api-batch", str(int(mineru_target_pages_per_batch)),
            "--max-pages-per-api-batch", str(int(mineru_max_pages_per_batch)),
            "--trial-target-pages", str(int(mineru_trial_target_pages)),
        ]
        if mineru_use_token_pool:
            cmd.extend(["--token-pool", token_pool_rel, "--use-token-pool"])
        if mineru_token_label.strip():
            cmd.extend(["--token-label", mineru_token_label.strip()])
        if int(mineru_limit):
            cmd.extend(["--limit", str(int(mineru_limit))])
        if mineru_chunks.strip():
            cmd.extend(["--chunks", mineru_chunks.strip()])
        if mineru_only_missing:
            cmd.append("--only-missing")
        return cmd

    def mineru_run_cmd(scope: str) -> list[str]:
        cmd = mineru_submit_cmd(dry_run=False)
        cmd[0] = "mineru-api-run"
        if scope == "return-coverage-missing":
            cmd = [part for part in cmd if part not in {"--only-missing", "--retry-failed"}]
        cmd.extend([
            "--scope", scope,
            "--run-mode", mineru_run_mode,
            "--trial-target-pages", str(int(mineru_trial_target_pages)),
            "--poll-rounds", str(int(mineru_poll_rounds)),
            "--poll-interval", str(int(mineru_poll_interval)),
            "--fetch-complete",
        ])
        return cmd


    st.markdown("**Section 3 MinerU upload partitions**")
    st.caption("Section 2 stays virtual book structure. Section 3 creates physical MinerU-safe PDF chunks.")
    part_a, part_b, part_c, part_d = st.columns(4)
    with part_a:
        part_quality = st.selectbox("Partition quality profile", ["noisy", "moderate", "pristine"], index=1, key="section3_partition_quality")
        part_start = st.number_input("Start page", min_value=1, value=1, step=1, key="section3_part_start")
    with part_b:
        part_end = st.number_input("End page (0 = PDF end)", min_value=0, value=0, step=1, key="section3_part_end")
        part_prefix = st.text_input("Partition prefix", value="mineru", key="section3_part_prefix")
    with part_c:
        if st.button("Build Section 3 upload partitions"):
            cmd = [
                "section3-build-upload-partitions",
                "--project", str(PROJECT),
                "--quality", part_quality,
                "--start-page", str(int(part_start)),
                "--prefix", part_prefix.strip() or "mineru",
                "--target-pages-per-api-batch", str(int(mineru_target_pages_per_batch)),
                "--max-pages-per-api-batch", str(int(mineru_max_pages_per_batch)),
                "--overwrite",
            ]
            if int(part_end):
                cmd.extend(["--end-page", str(int(part_end))])
            run_cmd(cmd)
    with part_d:
        if st.button("Open partition risk report"):
            open_path_in_os(PROJECT / "07_reports" / "section3_upload_partition_risk.csv")

    st.markdown("**Full/evidence return promotion controls**")
    norm_a, norm_b, norm_c, norm_d = st.columns(4)
    with norm_a:
        api_storage_mode = st.selectbox("Storage mode", ["promote", "copy"], index=0, key="api_storage_mode", help="promote = active normalized/evidence package; original ZIP is the fallback when present.")
    with norm_b:
        api_image_scope = st.selectbox("Image evidence scope", ["referenced-evidence", "referenced-only", "candidates", "all"], index=0, key="api_image_scope", help="referenced-evidence scans Markdown, JSON, HTML and keeps likely evidence candidates.")
    with norm_c:
        api_image_name_mode = st.selectbox("Image name mode", ["compact", "preserve"], index=0, key="api_image_name_mode")
    with norm_d:
        api_ref_sources = st.text_input("Image ref sources", value="md,json,html", key="api_ref_sources")
        api_keep_original_zip = st.checkbox("Keep original_return.zip", value=True, key="api_keep_original_zip")
        api_cleanup_source_extracted = st.checkbox("Cleanup extracted API source after promote", value=False, key="api_cleanup_source_extracted", help="Only applies when original_return.zip exists.")

    api_btn1, api_btn2, api_btn3, api_btn4, api_btn5 = st.columns(5)
    with api_btn1:
        if st.button("Plan partition upload"):
            run_cmd(section3_api_plan_cmd("upload-queue"), extra_env=mineru_api_extra_env())
    with api_btn2:
        if st.button("Run from Section 3 upload partitions", help="Uses token-pool allocation and ~200-page API request batches. Upload/retry consumes token quota."):
            if run_cmd(section3_api_orchestrated_cmd("section3-api-run-upload-partitions"), extra_env=mineru_api_extra_env()):
                trigger_browser_notification("Book Pipeline API run finished", "Upload-partition API run finished. Check Section 3 coverage for ZIP/artifact validation.")
    with api_btn3:
        if st.button("Refetch completed ZIP downloads", help="Download/internet recovery only. Does not consume token quota."):
            cmd = [
                "section3-api-refetch-downloads",
                "--project", str(PROJECT),
                "--half-candidate-pages",
                "--max-refetch-attempts", "2",
                "--timeout", "900",
            ]
            if mineru_chunks.strip():
                cmd.extend(["--chunks", mineru_chunks.strip()])
            run_cmd(cmd)
    with api_btn4:
        mineru_confirm_retry = st.checkbox("Confirm retry consumes token", value=False, key="mineru_confirm_conversion_retry")
        if st.button("Retry failed conversions", help="Use only after checking base PDF/partition size. This consumes token quota."):
            if not mineru_confirm_retry:
                st.warning("Confirm the token-consuming retry first. Failed conversions usually need source PDF inspection or smaller partitions.")
            else:
                cmd = section3_api_orchestrated_cmd("section3-api-retry-conversions")
                cmd.append("--confirm-conversion-retry")
                if run_cmd(cmd, extra_env=mineru_api_extra_env()):
                    trigger_browser_notification("Book Pipeline API retry finished", "Conversion retry finished. Check Section 3 coverage and artifact audit.")
    with api_btn5:
        if st.button("Normalize/promote evidence returns"):
            cmd = [
                "normalize-api-returns",
                "--project", str(PROJECT),
                "--overwrite",
                "--storage-mode", api_storage_mode,
                "--image-scope", api_image_scope,
                "--image-name-mode", api_image_name_mode,
                "--image-ref-sources", api_ref_sources,
            ]
            if not api_keep_original_zip:
                cmd.append("--no-keep-original-zip")
            if api_cleanup_source_extracted:
                cmd.append("--cleanup-source-extracted")
            run_cmd(cmd)

    with st.expander("Manual / legacy single-token API controls", expanded=False):
        st.caption("These are kept for compatibility. Prefer the separated token-pool actions above.")
        legacy_a, legacy_b, legacy_c, legacy_d = st.columns(4)
        with legacy_a:
            if st.button("Legacy dry-run submit"):
                run_cmd(mineru_submit_cmd(dry_run=True), extra_env=mineru_api_extra_env())
        with legacy_b:
            if st.button("Legacy single-token submit"):
                run_cmd(mineru_submit_cmd(dry_run=False), extra_env=mineru_api_extra_env())
        with legacy_c:
            if st.button("Poll API batches"):
                run_cmd(["mineru-api-poll", "--project", str(PROJECT), "--token-env", mineru_token_env], extra_env=mineru_api_extra_env())
        with legacy_d:
            if st.button("Fetch API ZIP returns"):
                run_cmd(["mineru-api-fetch", "--project", str(PROJECT)])
        trial_a, trial_b = st.columns(2)
        with trial_a:
            if st.button("Preview trial chunk"):
                run_cmd(section3_api_plan_cmd("trial"), extra_env=mineru_api_extra_env())
        with trial_b:
            if st.button("Run API trial chunk"):
                if run_cmd(mineru_run_cmd("trial"), extra_env=mineru_api_extra_env()):
                    trigger_browser_notification("Book Pipeline API trial finished", "Trial API run finished. Check Section 3 coverage and API artifact audit.")

    if st.button("Refresh return coverage after API run"):
        run_cmd(["section3-return-status", "--project", str(PROJECT)])

    api_btn6, api_btn7, api_btn8 = st.columns(3)
    with api_btn6:
        if st.button("Index MinerU evidence"):
            run_cmd(["index-mineru-evidence", "--project", str(PROJECT)])
    with api_btn7:
        if st.button("Token / storage status"):
            run_cmd(["mineru-api-token-status", "--project", str(PROJECT)])
            run_cmd(["storage-layout-status", "--project", str(PROJECT)])
    with api_btn8:
        api_inspect_chunk = st.text_input("Evidence chunk contains", value="", key="api_inspect_chunk")
        if st.button("Inspect evidence chunk"):
            if api_inspect_chunk.strip():
                run_cmd(["inspect-mineru-evidence", "--project", str(PROJECT), "--chunk", api_inspect_chunk.strip()])
            else:
                st.warning("Enter part of a data_id/upload name first.")

    st.markdown("**Section 3 return coverage**")
    st.caption("Coverage is scoped by Section 3 upload partitions (`upload_manifest.csv` + `02_upload_queue`) while Section 2 stays virtual book structure. Compact UI shows identity/current status only; open full CSVs for debugging.")
    cov_btn1, cov_btn2, cov_btn3, cov_btn4, cov_btn5 = st.columns(5)
    with cov_btn1:
        if st.button("Refresh return coverage"):
            run_cmd(["section3-return-status", "--project", str(PROJECT)])
    with cov_btn2:
        if st.button("Build reupload queue"):
            run_cmd(["section3-reupload-queue", "--project", str(PROJECT)])
    coverage_report_path = PROJECT / "07_reports" / "section3_upload_coverage.csv"
    reupload_report_path = PROJECT / "07_reports" / "section3_reupload_queue.csv"
    api_artifact_audit_path = PROJECT / "07_reports" / "section3_api_artifact_audit.csv"
    api_run_preview_path = PROJECT / "07_reports" / "section3_api_run_preview.csv"
    api_recovery_path = PROJECT / "07_reports" / "section3_api_recovery_classes.csv"
    api_page_coverage_path = PROJECT / "07_reports" / "section3_api_page_coverage.csv"
    with cov_btn3:
        if st.button("Open full coverage report"):
            open_path_in_os(coverage_report_path)
    with cov_btn4:
        if st.button("Open reupload queue report"):
            open_path_in_os(reupload_report_path)
    with cov_btn5:
        if st.button("Open API artifact audit"):
            open_path_in_os(api_artifact_audit_path)
    cov2_a, cov2_b, cov2_c = st.columns(3)
    with cov2_a:
        if st.button("Open API run preview"):
            open_path_in_os(api_run_preview_path)
    with cov2_b:
        if st.button("Open API recovery classes"):
            open_path_in_os(api_recovery_path)
    with cov2_c:
        if st.button("Open API page coverage"):
            open_path_in_os(api_page_coverage_path)

    section3_coverage_ui_df = read_csv(coverage_report_path)
    section3_reupload_ui_df = read_csv(reupload_report_path)
    if section3_coverage_ui_df.empty:
        st.info("No Section 3 coverage report yet. Click **Refresh return coverage** after creating the upload queue or ingesting returns.")
    else:
        ui_cols = [c for c in ["upload_index", "chunk_id", "current_return_status", "best_source_adapter", "upload_pdf_status", "api_zip_status"] if c in section3_coverage_ui_df.columns]
        missing_like = section3_coverage_ui_df.get("current_return_status", pd.Series(dtype=str)).astype(str).str.contains("missing|failed|partial|running|transport", case=False, na=False)
        api_bad_like = section3_coverage_ui_df.get("api_zip_status", pd.Series(dtype=str)).astype(str).str.contains("invalid|degenerate|missing_markdown|missing_json|not_fetched|valid_not_extracted", case=False, na=False)
        problem_count = int((missing_like | api_bad_like).sum())
        passed_count = int(len(section3_coverage_ui_df) - problem_count)
        if problem_count:
            st.warning(f"Section 3 return coverage has {problem_count} item(s) missing/failed/partial/running/transport-only. Open the full report, API artifact audit, or reupload queue before assuming all returns succeeded.")
        else:
            st.success(f"All {len(section3_coverage_ui_df)} expected upload chunk(s) passed Section 3 return coverage.")
        st.dataframe(section3_coverage_ui_df[ui_cols] if ui_cols else section3_coverage_ui_df, width="stretch", height=min(520, 80 + 28 * max(1, min(15, len(section3_coverage_ui_df)))))
        if not section3_reupload_ui_df.empty:
            st.caption(f"Reupload/retry queue rows: {len(section3_reupload_ui_df)}")

    st.markdown("**Existing project evidence migration / cleanup**")
    st.caption("Safe-by-default tools for old projects: audit first, adopt evidence layout, then clean only after a checkpoint ZIP/manifest exists.")
    checkpoint_source_zip = st.checkbox(
        "Adopt: create checkpoint ZIP for folder-style returns",
        value=True,
        help="Recommended for old client/original_return folders. Creates evidence/original_return.zip before duplicate source folders are eligible for cleanup.",
    )
    section3_verbose_log = st.checkbox(
        "Section 3: write compressed per-file debug logs",
        value=False,
        help="Default reports are grouped. Enable only when debugging a broken migration/cleanup.",
    )
    mig1, mig2, mig3, mig4 = st.columns(4)
    with mig1:
        if st.button("Audit evidence storage"):
            cmd = ["audit-evidence-storage", "--project", str(PROJECT)]
            if section3_verbose_log:
                cmd.append("--verbose-file-log")
            run_cmd(cmd)
    with mig2:
        if st.button("Plan evidence layout adoption"):
            cmd = ["adopt-evidence-layout", "--project", str(PROJECT)]
            if not checkpoint_source_zip:
                cmd.append("--no-create-source-zip")
            if section3_verbose_log:
                cmd.append("--verbose-file-log")
            run_cmd(cmd)
    with mig3:
        if st.button("Apply evidence layout adoption"):
            cmd = ["adopt-evidence-layout", "--project", str(PROJECT), "--apply"]
            if not checkpoint_source_zip:
                cmd.append("--no-create-source-zip")
            if section3_verbose_log:
                cmd.append("--verbose-file-log")
            run_cmd(cmd)
    with mig4:
        cleanup_include_extracted = st.checkbox("Cleanup: include API extracted dirs", value=False, help="Only targets extracted dirs when original_return.zip is available.")
        cleanup_include_old_original = st.checkbox("Cleanup: include old original_return dirs", value=True, help="Targets 04_normalized_mineru/<chunk>/original_return after adoption/checkpointing.")
        cleanup_include_client_source = st.checkbox("Cleanup: include client source folders", value=False, help="Targets 03_return_inbox/client folder-style returns only after active evidence + original_return.zip exist.")
        if st.button("Dry-run duplicate cleanup"):
            cmd = ["cleanup-evidence-duplicates", "--project", str(PROJECT)]
            if cleanup_include_extracted:
                cmd.append("--include-extracted")
            if cleanup_include_old_original:
                cmd.append("--include-old-original-return")
            if cleanup_include_client_source:
                cmd.append("--include-client-return-source")
            if section3_verbose_log:
                cmd.append("--verbose-file-log")
            run_cmd(cmd)
        if st.button("Apply duplicate cleanup"):
            cmd = ["cleanup-evidence-duplicates", "--project", str(PROJECT), "--apply"]
            if cleanup_include_extracted:
                cmd.append("--include-extracted")
            if cleanup_include_old_original:
                cmd.append("--include-old-original-return")
            if cleanup_include_client_source:
                cmd.append("--include-client-return-source")
            if section3_verbose_log:
                cmd.append("--verbose-file-log")
            run_cmd(cmd)

    st.markdown("**Derived report freshness**")
    st.caption("Old client/image CSVs are snapshots. After migration/removal, archive stale reports so they stop guiding image decisions.")
    rf1, rf2, rf3 = st.columns(3)
    with rf1:
        if st.button("Audit derived reports"):
            run_cmd(["audit-derived-reports", "--project", str(PROJECT)])
    with rf2:
        if st.button("Plan stale report archive"):
            run_cmd(["archive-stale-reports", "--project", str(PROJECT)])
    with rf3:
        if st.button("Apply stale report archive"):
            run_cmd(["archive-stale-reports", "--project", str(PROJECT), "--apply"])

    api_jobs_df = read_csv(PROJECT / "07_reports" / "mineru_api_jobs.csv")
    api_results_df = read_csv(PROJECT / "07_reports" / "mineru_api_results.csv")
    api_evidence_df = read_csv(PROJECT / "07_reports" / "mineru_evidence_index.csv")
    api_token_status_df = read_csv(PROJECT / "07_reports" / "mineru_token_status.csv")
    api_normalize_df = read_csv(PROJECT / "07_reports" / "api_normalize_report.csv")
    storage_layout_df = read_csv(PROJECT / "07_reports" / "project_storage_layout_status.csv")
    section3_path_groups_df = read_csv(PROJECT / "07_reports" / "section3_path_groups.csv")
    section3_operation_groups_df = read_csv(PROJECT / "07_reports" / "section3_operation_groups.csv")
    section3_chunk_groups_df = read_csv(PROJECT / "07_reports" / "section3_chunk_group_summary.csv")
    section3_storage_df = read_csv(PROJECT / "07_reports" / "section3_storage_summary.csv")
    section3_cleanup_df = read_csv(PROJECT / "07_reports" / "section3_cleanup_plan.csv")
    section3_return_groups_df = read_csv(PROJECT / "07_reports" / "section3_return_groups.csv")
    section3_upload_coverage_df = read_csv(PROJECT / "07_reports" / "section3_upload_coverage.csv")
    section3_reupload_queue_df = read_csv(PROJECT / "07_reports" / "section3_reupload_queue.csv")
    section3_return_objects_df = read_csv(PROJECT / "07_reports" / "section3_return_objects.csv")
    section3_exceptions_df = read_csv(PROJECT / "07_reports" / "section3_exceptions.csv")
    evidence_storage_audit_df = read_csv(PROJECT / "07_reports" / "evidence_storage_audit.csv")
    evidence_migration_df = read_csv(PROJECT / "07_reports" / "evidence_layout_migration_plan.csv")
    evidence_cleanup_df = read_csv(PROJECT / "07_reports" / "evidence_duplicate_cleanup_report.csv")
    report_freshness_df = read_csv(PROJECT / "07_reports" / "report_freshness_audit.csv")
    if (
        not api_jobs_df.empty or not api_results_df.empty or not api_evidence_df.empty or
        not api_token_status_df.empty or not api_normalize_df.empty or not storage_layout_df.empty or
        not section3_path_groups_df.empty or not section3_operation_groups_df.empty or
        not section3_chunk_groups_df.empty or not section3_storage_df.empty or
        not section3_cleanup_df.empty or not section3_return_groups_df.empty or
        not section3_upload_coverage_df.empty or not section3_reupload_queue_df.empty or
        not section3_return_objects_df.empty or not section3_exceptions_df.empty or
        not evidence_storage_audit_df.empty or not evidence_migration_df.empty or
        not evidence_cleanup_df.empty or not report_freshness_df.empty
    ):
        with st.expander("MinerU API / evidence reports", expanded=False):
            if not api_token_status_df.empty:
                st.markdown("**mineru_token_status.csv**")
                st.dataframe(api_token_status_df, width="stretch")
            if not api_jobs_df.empty:
                st.markdown("**mineru_api_jobs.csv**")
                st.dataframe(api_jobs_df, width="stretch")
            if not api_results_df.empty:
                st.markdown("**mineru_api_results.csv**")
                st.dataframe(api_results_df, width="stretch")
            if not api_evidence_df.empty:
                st.markdown("**mineru_evidence_index.csv**")
                st.dataframe(api_evidence_df, width="stretch")
            if not api_normalize_df.empty:
                st.markdown("**api_normalize_report.csv**")
                st.dataframe(api_normalize_df, width="stretch")
            if not storage_layout_df.empty:
                st.markdown("**project_storage_layout_status.csv**")
                st.dataframe(storage_layout_df, width="stretch")
            if not section3_path_groups_df.empty:
                st.markdown("**section3_path_groups.csv**")
                st.dataframe(section3_path_groups_df, width="stretch")
            if not section3_operation_groups_df.empty:
                st.markdown("**section3_operation_groups.csv**")
                st.dataframe(section3_operation_groups_df, width="stretch")
            if not section3_chunk_groups_df.empty:
                st.markdown("**section3_chunk_group_summary.csv**")
                st.dataframe(section3_chunk_groups_df, width="stretch")
            if not section3_storage_df.empty:
                st.markdown("**section3_storage_summary.csv**")
                st.dataframe(section3_storage_df, width="stretch")
            if not section3_cleanup_df.empty:
                st.markdown("**section3_cleanup_plan.csv**")
                st.dataframe(section3_cleanup_df, width="stretch")
            if not section3_return_groups_df.empty:
                st.markdown("**section3_return_groups.csv**")
                st.dataframe(section3_return_groups_df, width="stretch")
            if not section3_upload_coverage_df.empty:
                st.markdown("**section3_upload_coverage.csv**")
                st.dataframe(section3_upload_coverage_df, width="stretch")
            if not section3_reupload_queue_df.empty:
                st.markdown("**section3_reupload_queue.csv**")
                st.dataframe(section3_reupload_queue_df, width="stretch")
            if not section3_return_objects_df.empty:
                st.markdown("**section3_return_objects.csv**")
                st.dataframe(section3_return_objects_df, width="stretch")
            if not section3_exceptions_df.empty:
                st.markdown("**section3_exceptions.csv**")
                st.dataframe(section3_exceptions_df, width="stretch")
            if not evidence_storage_audit_df.empty:
                st.markdown("**evidence_storage_audit.csv**")
                st.dataframe(evidence_storage_audit_df, width="stretch")
            if not evidence_migration_df.empty:
                st.markdown("**evidence_layout_migration_plan.csv**")
                st.dataframe(evidence_migration_df, width="stretch")
            if not evidence_cleanup_df.empty:
                st.markdown("**evidence_duplicate_cleanup_report.csv**")
                st.dataframe(evidence_cleanup_df, width="stretch")
            if not report_freshness_df.empty:
                st.markdown("**report_freshness_audit.csv**")
                st.dataframe(report_freshness_df, width="stretch")

    st.divider()
    st.markdown("**Manual fallback: client image compaction / normalization controls**")
    c_inbox1, c_inbox2, c_inbox3, c_inbox4 = st.columns(4)
    with c_inbox1:
        artifact_aspect_ratio = st.number_input("Artifact aspect ≥", min_value=1.0, max_value=100.0, value=8.0, step=0.5, help="Also flags vertical extremes at <= 1/N.")
    with c_inbox2:
        artifact_max_bytes = st.number_input("Artifact bytes ≤", min_value=0, max_value=2000000, value=4096, step=512)
    with c_inbox3:
        compact_operation = st.selectbox("Compact operation", ["copy-delete", "rename"], index=0, help="copy-delete is safer on Windows long paths; rename is faster only when paths are already short.")
    with c_inbox4:
        compact_scope = st.selectbox("Compact image scope", ["referenced", "all"], index=0, help="referenced = only images used by full.md; all = old exhaustive behaviour.")
    c_inbox5, c_inbox6 = st.columns(2)
    with c_inbox5:
        keep_original_images = st.checkbox("Keep old image files", value=False)
    with c_inbox6:
        copy_original_return = st.checkbox("Copy original_return snapshot", value=False, help="Slow; duplicates bulky evidence into 04_normalized_mineru. Prefer preserving evidence in the inbox/API layer.")
    c_inbox7, c_inbox8 = st.columns(2)
    with c_inbox7:
        if st.button("Compact client images in inbox"):
            cmd = ["compact-client-images", "--project", str(PROJECT), "--artifact-aspect-ratio", str(artifact_aspect_ratio), "--artifact-max-bytes", str(int(artifact_max_bytes)), "--operation", compact_operation, "--compact-scope", compact_scope]
            if keep_original_images:
                cmd.append("--keep-original-images")
            run_cmd(cmd)
    with c_inbox8:
        if st.button("Normalize existing client inbox only"):
            cmd = ["normalize-client", "--project", str(PROJECT), "--overwrite", "--artifact-aspect-ratio", str(artifact_aspect_ratio), "--artifact-max-bytes", str(int(artifact_max_bytes)), "--operation", compact_operation, "--compact-scope", compact_scope]
            if keep_original_images:
                cmd.append("--keep-original-images")
            if copy_original_return:
                cmd.append("--copy-original-return")
            run_cmd(cmd)

    st.markdown("**Client return storage cleanup**")
    st.caption("Dry-run first, then apply. JSON/PDF evidence is preserved by default; only unreferenced images are targeted unless explicitly enabled.")
    sc1, sc2, sc3, sc4 = st.columns(4)
    with sc1:
        cleanup_remove_pdf_json = st.checkbox("Remove client PDF/JSON evidence", value=False, help="Off by default. Turn on only after evidence is indexed/preserved elsewhere.")
    with sc2:
        cleanup_keep_unref_images = st.checkbox("Keep unreferenced images", value=False, help="Off = target images not referenced by full.md.")
    with sc3:
        if st.button("Audit client return storage"):
            cmd = ["cleanup-client-returns", "--project", str(PROJECT)]
            if cleanup_remove_pdf_json:
                cmd.append("--remove-pdf-json")
            if cleanup_keep_unref_images:
                cmd.append("--keep-unreferenced-images")
            run_cmd(cmd)
    with sc4:
        if st.button("Apply client return cleanup"):
            cmd = ["cleanup-client-returns", "--project", str(PROJECT), "--apply"]
            if cleanup_remove_pdf_json:
                cmd.append("--remove-pdf-json")
            if cleanup_keep_unref_images:
                cmd.append("--keep-unreferenced-images")
            run_cmd(cmd)

    st.markdown("**Inbox discovery / web Markdown controls**")
    c_web1, c_web2, c_web3 = st.columns(3)
    with c_web1:
        if st.button("Refresh / discover inbox"):
            run_cmd(["discover-inbox", "--project", str(PROJECT)])
        if st.button("Refresh return identity manifest"):
            run_cmd(["return-identity-scan", "--project", str(PROJECT)])

    identity_manifest_df = read_csv(PROJECT / "01_plan" / "return_identity_manifest.csv")
    if not identity_manifest_df.empty:
        st.markdown("**Return identity manifest**")
        id_cols = st.columns(4)
        with id_cols[0]:
            st.metric("Rows", len(identity_manifest_df))
        with id_cols[1]:
            resolved = int(identity_manifest_df.get("upload_name", pd.Series(dtype=str)).astype(str).str.strip().ne("").sum())
            st.metric("Resolved", resolved)
        with id_cols[2]:
            normalized_seen = int(identity_manifest_df.get("status", pd.Series(dtype=str)).astype(str).str.contains("normalized", case=False, na=False).sum())
            st.metric("Normalized seen", normalized_seen)
        with id_cols[3]:
            low_conf = pd.to_numeric(identity_manifest_df.get("confidence", pd.Series(dtype=str)), errors="coerce").fillna(0).lt(200).sum()
            st.metric("Low confidence", int(low_conf))
        with st.expander("Show return_identity_manifest.csv"):
            st.dataframe(identity_manifest_df, width="stretch")
    with c_web2:
        web_sleep = st.number_input(
            "Web image download delay seconds",
            min_value=0.0,
            max_value=10.0,
            value=0.1,
            step=0.1,
            key="returns_web_sleep",
            help="Small pause between remote image downloads. Local images are searched first; remote download is optional."
        )
    with c_web3:
        web_download_missing_remote = st.checkbox(
            "Web: download missing remote images",
            value=False,
            key="returns_web_download_missing_remote",
            help="Off by default. If a Markdown image URL has no matching local image, leave it in the retry report instead of redownloading an expiring URL."
        )
    c_web4, c_web5, c_web6 = st.columns(3)
    with c_web4:
        web_copy_original_return = st.checkbox(
            "Web: copy original_return snapshot",
            value=False,
            key="returns_web_copy_original_return",
            help="Off by default to avoid duplicate storage."
        )
    with c_web5:
        web_asset_operation = st.selectbox(
            "Web repair operation",
            ["rename", "copy-delete", "copy"],
            index=0,
            key="returns_web_asset_operation",
            help="Used by existing-normalized repair. rename is lean; copy-delete is safer if rename fails; copy preserves old files."
        )
    with c_web6:
        if st.button("Normalize existing web inbox only", key="returns_normalize_web_inbox_only"):
            cmd = [
                "normalize-web",
                "--project", str(PROJECT),
                "--overwrite",
                "--sleep", str(web_sleep),
            ]
            if web_copy_original_return:
                cmd.append("--copy-original-return")
            if not web_download_missing_remote:
                cmd.append("--no-download-missing-remote")
            run_cmd(cmd)

    st.markdown("**Existing normalized output repair**")
    st.caption("Use this when Markdown and images already exist under 04_normalized_mineru/<chapter>/ and you only want safe image names plus rewritten Markdown links.")
    c_norm1, c_norm2 = st.columns(2)
    with c_norm1:
        norm_download_missing = st.checkbox(
            "Repair normalized output: download missing remote images",
            value=False,
            help="Off by default. The repair first searches 04_normalized_mineru/<chunk>/images. It downloads only if this is enabled and no local image matches."
        )
    with c_norm2:
        if st.button("Repair/compact existing normalized web output only", key="returns_compact_normalized_web_assets"):
            cmd = ["compact-normalized-web-assets", "--project", str(PROJECT), "--operation", web_asset_operation, "--sleep", str(web_sleep)]
            if norm_download_missing:
                cmd.append("--download-missing-remote")
            run_cmd(cmd)

    return_index = read_csv(PROJECT / "07_reports" / "return_index.csv")
    if not return_index.empty:
        with st.expander("Latest return_index.csv / discovered inbox items", expanded=False):
            st.dataframe(return_index, width="stretch")

    return_identity = read_csv(PROJECT / "01_plan" / "return_identity_manifest.csv")
    if not return_identity.empty:
        with st.expander("Return identity manifest: upload name ↔ return name ↔ normalized name", expanded=False):
            st.dataframe(return_identity, width="stretch")

    identity_resolution = read_csv(PROJECT / "07_reports" / "return_identity_resolution.csv")
    if not identity_resolution.empty:
        with st.expander("Return identity resolution report", expanded=False):
            st.dataframe(identity_resolution, width="stretch")

    st.markdown("**Provenance trace / review package**")
    st.caption("Build Markdown → MinerU JSON → page/bbox trace files without modifying Markdown.")
    tr1, tr2, tr3, tr4 = st.columns(4)
    with tr1:
        trace_input = st.text_input("Trace input folder/ZIP optional", value="", key="trace_input")
    with tr2:
        trace_chunk = st.text_input("Trace chunk contains", value="", key="trace_chunk")
    with tr3:
        trace_pdf_text = st.checkbox("Extract PDF text from bbox", value=False, key="trace_pdf_text")
        trace_crops = st.checkbox("Render anomaly crops", value=False, key="trace_crops")
    with tr4:
        trace_include_client = st.checkbox("Include client inbox", value=False, key="trace_include_client")
        if st.button("Build provenance trace"):
            cmd = ["trace-mineru-evidence", "--project", str(PROJECT)]
            if trace_input.strip():
                cmd.extend(["--input", trace_input.strip()])
            if trace_chunk.strip():
                cmd.extend(["--chunk", trace_chunk.strip()])
            if trace_pdf_text:
                cmd.append("--pdf-text")
            if trace_crops:
                cmd.append("--render-crops")
            if trace_include_client:
                cmd.append("--include-client")
            run_cmd(cmd)

    trace_availability = read_csv(PROJECT / "07_reports" / "provenance" / "evidence_availability.csv")
    if not trace_availability.empty:
        with st.expander("Evidence availability from latest trace", expanded=False):
            st.dataframe(trace_availability, width="stretch")

    trace_summary_path = PROJECT / "07_reports" / "provenance" / "trace_summary.jsonl"
    if trace_summary_path.exists():
        with st.expander("Latest provenance trace summary", expanded=False):
            st.code(trace_summary_path.read_text(encoding="utf-8", errors="replace")[:8000], language="json")

    retry_queue = read_csv(PROJECT / "07_reports" / "web_download_retry_queue.csv")
    if not retry_queue.empty:
        with st.expander("Web image download retry queue / expired URL failures", expanded=True):
            st.write("Remote URLs are treated as volatile. This report stores redacted references and hashes, not full signed URLs.")
            st.dataframe(retry_queue, width="stretch")

    cleanup_report = read_csv(PROJECT / "07_reports" / "client_return_storage_cleanup_report.csv")
    if not cleanup_report.empty:
        with st.expander("Client return storage cleanup report", expanded=False):
            st.write("Dry-run rows show `would_delete`; applied rows show `deleted` or `error`.")
            st.dataframe(cleanup_report, width="stretch")

    cleanup_summary = read_csv(PROJECT / "07_reports" / "client_return_storage_cleanup_summary.csv")
    if not cleanup_summary.empty:
        with st.expander("Client return storage cleanup summary", expanded=False):
            st.dataframe(cleanup_summary, width="stretch")

    compact_report = read_csv(PROJECT / "07_reports" / "normalized_asset_compact_report.csv")
    if not compact_report.empty:
        with st.expander("Latest web/normalized image repair report with compact names", expanded=False):
            st.write("Look at the new_ref column for the compact image names written into Markdown.")
            st.dataframe(compact_report, width="stretch")

    web_asset_map = read_csv(PROJECT / "07_reports" / "web_asset_map.csv")
    if not web_asset_map.empty:
        with st.expander("Latest web asset map", expanded=False):
            st.dataframe(web_asset_map, width="stretch")

    adoption_report = read_csv(PROJECT / "07_reports" / "adoption" / "adopt_project_report.csv")
    if not adoption_report.empty:
        with st.expander("Latest adoption / rescue report", expanded=False):
            st.dataframe(adoption_report, width="stretch")

    st.divider()
    st.markdown("**Unified return drop zone**")
    incoming_dir = PROJECT / "03_return_inbox" / "incoming"
    st.caption("Preferred manual fallback: copy web/client/API returns anywhere under `03_return_inbox/incoming` or the legacy web/client/api folders, then scan coverage. The cross-folder adapter classifies by content shape, not folder label.")
    dz1, dz2, dz3 = st.columns(3)
    with dz1:
        if st.button("Open incoming return folder"):
            incoming_dir.mkdir(parents=True, exist_ok=True)
            open_path_in_os(incoming_dir)
    with dz2:
        if st.button("Scan dropped returns / refresh coverage"):
            run_cmd(["section3-return-status", "--project", str(PROJECT)])
    with dz3:
        if st.button("Normalize available full/evidence returns"):
            run_cmd(["normalize-api-returns", "--project", str(PROJECT), "--overwrite"])

    with st.expander("Legacy selected-return upload controls", expanded=False):
        st.caption("Compatibility fallback. Prefer the unified drop zone above when possible.")
        st.divider()
        col1, col2 = st.columns(2)
        with col1:
            batch_parent_text = st.text_input("Fresh client batch parent folder path", value="", help="External folder containing many MinerU client return folders, each with full.md plus images/ and/or JSON. Do not select this project folder itself.")
            return_paths_text = st.text_area("Other local return file/folder paths, one per line", height=120)
            kind = st.selectbox("Kind", ["auto", "client", "web", "zip"], index=0)
            skip_existing = st.checkbox("Skip already normalized chunks", value=True)
            normalize_after = st.checkbox("Normalize after ingest", value=True)
            overwrite_returns = st.checkbox("Overwrite inbox/normalised outputs", value=False)
        with col2:
            ret_nonce = int(st.session_state.get("return_upload_nonce", 0))
            uploaded_returns = st.file_uploader("Upload selected return files (.zip/.md or mixed)", type=None, accept_multiple_files=True, key=f"return_multi_{ret_nonce}")
            uploaded_return_dir = st.file_uploader("Or upload ONE parent return directory", type=None, accept_multiple_files="directory", key=f"return_dir_{ret_nonce}")
            st.caption("Directory upload preserves subfolders. Local folder path is preferred for MinerU client returns; ZIP is only a fallback.")
            if st.button("Clear uploaded returns", help="Reset return upload widgets and remove temporary selected-upload files."):
                clear_upload_area("return_upload", PROJECT / "03_return_inbox" / "_selected_uploads")

        if st.button("Ingest selected returns / batch folder"):
            sources = parse_path_lines(return_paths_text)
            if batch_parent_text.strip():
                sources.append(as_path(batch_parent_text.strip().strip('"')))
            upload_store = PROJECT / "03_return_inbox" / "_selected_uploads"
            if uploaded_returns:
                sources.extend(write_uploaded_files(uploaded_returns, upload_store, preserve_tree=False))
            if uploaded_return_dir:
                # Preserve the uploaded directory tree and pass the root folder as one source.
                write_uploaded_files(uploaded_return_dir, upload_store, preserve_tree=True)
                sources.append(upload_store)
            if not sources:
                st.error("Select, upload, or enter at least one return file/folder.")
            else:
                effective_kind = "client" if batch_parent_text.strip() else kind
                args = [
                    "ingest-selected-returns",
                    "--project", str(PROJECT),
                    "--kind", effective_kind,
                    "--artifact-aspect-ratio", str(artifact_aspect_ratio),
                    "--artifact-max-bytes", str(int(artifact_max_bytes)),
                    "--operation", compact_operation,
                    "--compact-scope", compact_scope,
                    "--web-sleep", str(web_sleep),
                ]
                if normalize_after:
                    args.append("--normalize")
                if overwrite_returns:
                    args.append("--overwrite")
                if skip_existing:
                    args.append("--skip-existing")
                if keep_original_images:
                    args.append("--keep-original-images")
                if copy_original_return:
                    args.append("--copy-original-return")
                if web_copy_original_return:
                    args.append("--web-copy-original-return")
                if not web_download_missing_remote:
                    args.append("--web-no-download-missing-remote")
                args.append("--sources")
                args.extend([str(p) for p in sources])
                run_cmd(args)
with tab_images:
    st.subheader("Image review")
    st.caption("Edits are kept in Streamlit session state until you save. Filtering and previewing will not wipe selections.")
    if st.button("Run / refresh image audit"):
        run_cmd(["audit-images", "--project", str(PROJECT)])
        for key in ["image_audit_work_df", "image_audit_work_path", "image_audit_work_mtime"]:
            st.session_state.pop(key, None)
        st.rerun()

    audit_path = PROJECT / "05_review" / "image_audit.csv"
    df = load_image_audit_state(audit_path)
    if df.empty:
        st.info("No image audit yet. Run audit-images after normalisation.")
    else:
        # Keep a persistent working table. Do not add helper columns to the saved table.
        work_df = df.copy()
        numeric = work_df.copy()
        for col in ["width", "height", "file_size_bytes"]:
            numeric[col + "_num"] = pd.to_numeric(numeric.get(col, ""), errors="coerce")

        colf1, colf2, colf3, colf4 = st.columns(4)
        with colf1:
            max_w = st.number_input("Max width", min_value=0, value=40, key="img_max_w")
        with colf2:
            max_h = st.number_input("Max height", min_value=0, value=40, key="img_max_h")
        with colf3:
            max_b = st.number_input("Max bytes", min_value=0, value=3000, key="img_max_b")
        with colf4:
            tiny_only = st.checkbox("possible tiny/QED only", value=True, key="img_tiny_only")

        mask = pd.Series([True] * len(work_df), index=work_df.index)
        if max_w:
            mask &= numeric["width_num"].fillna(999999) <= max_w
        if max_h:
            mask &= numeric["height_num"].fillna(999999) <= max_h
        if max_b:
            mask &= numeric["file_size_bytes_num"].fillna(999999999) <= max_b
        if tiny_only and "possible_tiny_or_qed" in work_df.columns:
            mask &= work_df["possible_tiny_or_qed"].astype(str).str.lower().isin(["yes", "true", "1"])

        filtered = work_df[mask].copy()
        st.write(f"Filtered images: {len(filtered)} / {len(work_df)}")
        action = st.selectbox("Set action for filtered rows", ["", "keep", "replace_square", "delete"], key="img_batch_action")

        c_apply, c_clear, c_save, c_actions = st.columns(4)
        with c_apply:
            if st.button("Set action on filtered rows") and action:
                work_df.loc[mask, "action"] = action
                st.session_state["image_audit_work_df"] = work_df.copy()
                st.success(f"Set action={action} for {int(mask.sum())} row(s).")
                st.rerun()
        with c_clear:
            if st.button("Clear actions on filtered rows"):
                work_df.loc[mask, "action"] = ""
                st.session_state["image_audit_work_df"] = work_df.copy()
                st.success(f"Cleared action for {int(mask.sum())} row(s).")
                st.rerun()
        with c_save:
            if st.button("Save image_audit.csv"):
                save_image_audit_state(audit_path, work_df)
                st.success("Saved image_audit.csv")
        with c_actions:
            if st.button("Apply image actions"):
                save_image_audit_state(audit_path, work_df)
                ok = run_cmd(["apply-image-actions", "--project", str(PROJECT)])
                if ok:
                    # Re-audit so deleted/replaced images disappear or update immediately.
                    run_cmd(["audit-images", "--project", str(PROJECT)])
                    for key in ["image_audit_work_df", "image_audit_work_path", "image_audit_work_mtime"]:
                        st.session_state.pop(key, None)
                    st.rerun()

        edited = st.data_editor(work_df, width="stretch", num_rows="fixed", key="image_audit_edit")
        if not edited.equals(work_df):
            st.session_state["image_audit_work_df"] = edited.copy()
            work_df = edited.copy()

        st.subheader("Preview filtered images")
        preview_limit = st.slider("Preview limit", 5, 200, 40, key="img_preview_limit")
        review_base = PROJECT / "05_review"
        cols = st.columns(4)
        preview_rows = filtered.head(preview_limit)
        selected_preview = []
        for i, (row_idx, r) in enumerate(preview_rows.iterrows()):
            rel = str(r.get("relative_path", ""))
            img_path = (review_base / rel).resolve()
            with cols[i % 4]:
                image_label = f"{r.get('chunk_name','')} / {r.get('image_file','')}"
                if img_path.exists():
                    st.image(str(img_path), caption=image_label)
                    checked = st.checkbox("select", key=f"img_select_{row_idx}_{r.get('image_file','')}")
                    if checked:
                        selected_preview.append(row_idx)
                    st.caption(f"{r.get('width','')}×{r.get('height','')} | {r.get('file_size_bytes','')} bytes | action={r.get('action','')}")
                else:
                    st.warning(f"Missing preview: {rel}")
        if selected_preview:
            col_sel1, col_sel2 = st.columns(2)
            with col_sel1:
                if st.button("Set action on selected preview images") and action:
                    work_df.loc[selected_preview, "action"] = action
                    st.session_state["image_audit_work_df"] = work_df.copy()
                    st.success(f"Set action={action} for {len(selected_preview)} selected preview image(s).")
                    st.rerun()
            with col_sel2:
                if st.button("Clear action on selected preview images"):
                    work_df.loc[selected_preview, "action"] = ""
                    st.session_state["image_audit_work_df"] = work_df.copy()
                    st.success(f"Cleared action for {len(selected_preview)} selected preview image(s).")
                    st.rerun()


with tab_assemble_regex:
    st.subheader("Easy OCR / text fixes")
    st.caption("Creates an editable rules CSV, then writes a repaired layer into 04_text_repaired. Use this before assembly when MinerU/OCR has repeated text defects.")
    ocr_col1, ocr_col2, ocr_col3 = st.columns(3)
    with ocr_col1:
        if st.button("Create easy OCR fix table"):
            run_cmd(["ocr-fix-init", "--project", str(PROJECT)])
    with ocr_col2:
        ocr_source_layer = st.selectbox("OCR source layer", ["04_normalized_mineru", "04_text_repaired", "04_marked_md"], index=0, key="ocr_source_layer")
        ocr_overwrite = st.checkbox("Overwrite repaired layer", value=True, key="ocr_overwrite")
    with ocr_col3:
        if st.button("Apply easy OCR fixes"):
            args = ["apply-ocr-fixes", "--project", str(PROJECT), "--source-layer", ocr_source_layer]
            if ocr_overwrite:
                args.append("--overwrite")
            run_cmd(args)
    ocr_rules_path = PROJECT / "05_review" / "easy_ocr_fixes.csv"
    ocr_rules = read_csv(ocr_rules_path)
    if not ocr_rules.empty:
        edited_ocr = st.data_editor(ocr_rules, width="stretch", num_rows="dynamic", key="easy_ocr_rules_edit")
        if st.button("Save easy OCR fix table"):
            save_csv(edited_ocr, ocr_rules_path)
            st.success("Saved easy_ocr_fixes.csv")
    ocr_report = read_csv(PROJECT / "07_reports" / "easy_ocr_fix_report.csv")
    if not ocr_report.empty:
        with st.expander("Latest easy OCR fix report"):
            st.dataframe(ocr_report, width="stretch")

    st.divider()
    st.subheader("Assemble-first working route")
    st.write("Assemble normalized/repaired returns into one book-level Markdown, then run regex/handle operations on the assembled file.")

    col1, col2, col3 = st.columns(3)
    with col1:
        assemble_layer = st.selectbox("Source layer", ["04_normalized_mineru", "04_text_repaired", "04_marked_md"], index=0)
        line_map = st.selectbox("Line map", ["chunk", "full", "none"], index=0)
    with col2:
        assemble_out = st.text_input("Assembled output path", value="")
        assemble_overwrite = st.checkbox("Overwrite assembled output", value=True, key="assemble_overwrite")
    with col3:
        use_assembly_order = st.checkbox("Use saved assembly_order.csv if present", value=True, key="use_assembly_order")
        if st.button("Assemble book-level Markdown"):
            args = ["assemble", "--project", str(PROJECT), "--normalized-dir", assemble_layer, "--line-map", line_map]
            if assemble_out.strip():
                args.extend(["--out", assemble_out.strip()])
            if not use_assembly_order:
                args.append("--ignore-assembly-order")
            if assemble_overwrite:
                args.append("--overwrite")
            run_cmd(args)
        if st.button("Open assembled folder"):
            open_path_in_os(PROJECT / "06_assembled")
        if st.button("Open reports folder"):
            open_path_in_os(PROJECT / "07_reports")

    staleness_report_df = read_csv(PROJECT / "07_reports" / "assembly_order_staleness_report.csv")
    if not staleness_report_df.empty:
        stale_mask = (
            staleness_report_df.get("status", pd.Series(dtype=str)).astype(str).ne("ok")
            | staleness_report_df.get("identity_status", pd.Series(dtype=str)).astype(str).eq("detached_from_return_identity")
        )
        stale_count = int(stale_mask.sum())
        if stale_count:
            st.warning(f"assembly_order.csv has {stale_count} stale/detached row(s). Review 07_reports/assembly_order_staleness_report.csv before trusting saved order.")
        with st.expander("Show assembly order staleness report"):
            st.dataframe(staleness_report_df, width="stretch")

    st.markdown("**Identity-first assembly order**")
    st.caption("Scan the selected source layer, prefer return_identity_manifest.csv for order, then fall back to broad Week/Chapter filename evidence. Edit before assembly when needed.")
    order_col1, order_col2, order_col3 = st.columns(3)
    with order_col1:
        order_mode = st.selectbox("Draft order mode", ["week-first", "chapter-first", "filename-only"], index=0, key="assembly_order_mode")
    with order_col2:
        if st.button("Scan source layer and create identity-first assembly_order.csv"):
            run_cmd(["assembly-order-init", "--project", str(PROJECT), "--source-layer", assemble_layer, "--order-mode", order_mode, "--overwrite"])
    with order_col3:
        if st.button("Open 01_plan folder"):
            open_path_in_os(PROJECT / "01_plan")

    assembly_order_path = PROJECT / "01_plan" / "assembly_order.csv"
    assembly_order_df = read_csv(assembly_order_path)
    if not assembly_order_df.empty:
        st.caption("Editable columns: order, include, display_title, notes. Leave detected fields as evidence for checking.")
        edited_order_df = st.data_editor(assembly_order_df, width="stretch", num_rows="dynamic", key="assembly_order_editor")
        save_col1, save_col2 = st.columns(2)
        with save_col1:
            if st.button("Save assembly_order.csv"):
                save_csv(edited_order_df, assembly_order_path)
                st.success("Saved assembly_order.csv")
        with save_col2:
            st.download_button(
                "Download assembly_order.csv",
                data=edited_order_df.to_csv(index=False).encode("utf-8"),
                file_name="assembly_order.csv",
                mime="text/csv",
            )

    st.divider()
    st.subheader("Clean false MinerU headings")
    st.caption("Use after assembly if MinerU made top-level # Proof / # Example / # Theorem headings that should not act as chapters.")
    clean_col1, clean_col2, clean_col3 = st.columns(3)
    with clean_col1:
        clean_input = st.text_input("Clean input (blank = latest assembled)", value="", key="clean_heading_input")
        clean_mode = st.selectbox("Cleanup mode", ["plain", "demote", "bold"], index=0, key="clean_heading_mode")
    with clean_col2:
        clean_regex = st.text_input("Custom heading regex", value="", key="clean_heading_regex")
        clean_out = st.text_input("Clean output path", value="", key="clean_heading_out")
    with clean_col3:
        if st.button("Clean false headings"):
            args = ["clean-assembled-headings", "--project", str(PROJECT), "--mode", clean_mode, "--overwrite"]
            if clean_input.strip():
                args.extend(["--input", clean_input.strip()])
            if clean_regex.strip():
                args.extend(["--regex", clean_regex.strip()])
            if clean_out.strip():
                args.extend(["--out", clean_out.strip()])
            run_cmd(args)

    st.divider()
    st.subheader("Regex / handle layer on assembled Markdown")
    st.caption("This operates on one assembled Markdown file, not on each chunk. Edit rules and review CSVs before inserting handles.")

    c1, c2 = st.columns(2)
    with c1:
        regex_input = st.text_input("Assembled Markdown input (blank = latest in 06_assembled)", value="", key="regex_input")
        if st.button("Create default regex rules"):
            run_cmd(["regex-init", "--project", str(PROJECT)])
        if st.button("Run regex scan"):
            args = ["regex-scan", "--project", str(PROJECT), "--overwrite-review"]
            if regex_input.strip():
                args.extend(["--input", regex_input.strip()])
            run_cmd(args)
        if st.button("Render regex review HTML"):
            run_cmd(["regex-review-html", "--project", str(PROJECT)])
    with c2:
        marked_out = st.text_input("Marked output path (blank = *_marked.md)", value="", key="marked_out")
        insert_overwrite = st.checkbox("Overwrite marked output", value=True, key="insert_handles_overwrite")
        accept_all_for_insert = st.checkbox("Treat all review rows as accepted for insert", value=False, key="insert_accept_all")
        if st.button("Approve all review rows"):
            run_cmd(["approve-regex-review", "--project", str(PROJECT)])
        if st.button("Insert accepted handles"):
            args = ["insert-handles", "--project", str(PROJECT)]
            if regex_input.strip():
                args.extend(["--input", regex_input.strip()])
            if marked_out.strip():
                args.extend(["--out", marked_out.strip()])
            if insert_overwrite:
                args.append("--overwrite")
            if accept_all_for_insert:
                args.append("--accept-all")
            run_cmd(args)
        if st.button("Approve all + insert handles"):
            ok1 = run_cmd(["approve-regex-review", "--project", str(PROJECT)])
            if ok1:
                args = ["insert-handles", "--project", str(PROJECT)]
                if regex_input.strip():
                    args.extend(["--input", regex_input.strip()])
                if marked_out.strip():
                    args.extend(["--out", marked_out.strip()])
                if insert_overwrite:
                    args.append("--overwrite")
                run_cmd(args)
        if st.button("Regenerate handle map"):
            args = ["handle-map", "--project", str(PROJECT)]
            if marked_out.strip():
                args.extend(["--input", marked_out.strip()])
            run_cmd(args)
        if st.button("Regex status"):
            run_cmd(["regex-status", "--project", str(PROJECT), "--print"])
        if st.button("Build tag cluster map"):
            run_cmd(["tag-cluster-map", "--project", str(PROJECT)])
        if st.button("Open regex review folder"):
            open_path_in_os(PROJECT / "05_review" / "regex")

    st.divider()
    rules_path = PROJECT / "01_plan" / "regex_rules.csv"
    review_path = PROJECT / "05_review" / "regex" / "regex_review.csv"
    col_rules, col_review = st.columns(2)
    with col_rules:
        st.subheader("regex_rules.csv")
        rules_df = read_csv(rules_path)
        if rules_df.empty:
            st.info("No regex_rules.csv yet. Click Create default regex rules.")
        else:
            edited_rules = st.data_editor(rules_df, width="stretch", num_rows="dynamic", key="regex_rules_edit")
            if st.button("Save regex rules"):
                save_csv(edited_rules, rules_path)
                st.success("Saved regex_rules.csv")
    with col_review:
        st.subheader("regex_review.csv")
        review_df = read_csv(review_path)
        if review_df.empty:
            st.info("No regex_review.csv yet. Run regex scan.")
        else:
            edited_review = st.data_editor(review_df, width="stretch", num_rows="dynamic", key="regex_review_edit")
            if st.button("Save regex review"):
                save_csv(edited_review, review_path)
                st.success("Saved regex_review.csv")

    st.divider()
    st.subheader("Assistant packet / patch portal")
    st.caption("Export the current assembled Markdown + regex state for another assistant, then import its assistant_patch.json and preview/apply it here.")

    packet_dir = PROJECT / "05_review" / "assistant_packets"
    imports_dir = PROJECT / "05_review" / "regex" / "imports"
    packet_dir.mkdir(parents=True, exist_ok=True)
    imports_dir.mkdir(parents=True, exist_ok=True)
    patch_report = PROJECT / "07_reports" / "assistant_patch_apply_report.csv"

    ap1, ap2 = st.columns(2)
    with ap1:
        st.markdown("**Export work packet**")
        packet_input = st.text_input("Packet assembled input (blank = latest)", value="", key="assistant_packet_input")
        if st.button("Create assistant work packet"):
            args = ["export-assistant-work-packet", "--project", str(PROJECT)]
            if packet_input.strip():
                args.extend(["--input", packet_input.strip()])
            run_cmd(args)
        packets = sorted(packet_dir.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True) if packet_dir.exists() else []
        if packets:
            selected_packet = st.selectbox("Existing packet", [p.name for p in packets], key="assistant_packet_select")
            packet_path = packet_dir / selected_packet
            st.download_button("Download selected packet", data=packet_path.read_bytes(), file_name=packet_path.name, mime="application/zip")
        if st.button("Open packet folder"):
            open_path_in_os(packet_dir)

        st.markdown("**Template for assistant output**")
        if st.button("Create / refresh assistant patch template"):
            run_cmd(["assistant-patch-template", "--project", str(PROJECT), "--overwrite"])
        template_path = PROJECT / "05_review" / "regex" / "assistant_patch_template.json"
        if template_path.exists():
            st.download_button("Download assistant_patch_template.json", data=template_path.read_text(encoding="utf-8"), file_name="assistant_patch_template.json", mime="application/json")
            with st.expander("Show assistant patch template"):
                st.code(template_path.read_text(encoding="utf-8"), language="json")

    with ap2:
        st.markdown("**Import / preview / apply assistant patch**")
        uploaded = st.file_uploader("Upload assistant_patch.json", type=["json"], key="assistant_patch_upload")
        if uploaded is not None:
            safe_name = re.sub(r"[^A-Za-z0-9._=-]+", "_", uploaded.name).strip("._-") or "assistant_patch.json"
            if not safe_name.lower().endswith(".json"):
                safe_name += ".json"
            dest = imports_dir / safe_name
            dest.write_bytes(uploaded.getvalue())
            rel_dest = str(dest.relative_to(PROJECT)) if dest.is_relative_to(PROJECT) else str(dest)
            try:
                json.loads(dest.read_text(encoding="utf-8"))
                st.success(f"Saved patch JSON: {dest}")
                # Make uploaded patch count immediately. Without this, Streamlit's
                # existing text_input/selectbox state can keep pointing at the previous blank path.
                st.session_state["assistant_patch_path_text"] = rel_dest
                st.session_state["assistant_patch_last_uploaded"] = rel_dest
            except Exception as e:
                st.error(f"Saved file, but JSON validation failed: {e}")
        patch_files = sorted(imports_dir.glob("*.json"), key=lambda p: p.name.lower())
        patch_choices = [""] + [str(p.relative_to(PROJECT)) for p in patch_files]
        current_patch_value = st.session_state.get("assistant_patch_path_text", "")
        if current_patch_value and current_patch_value not in patch_choices:
            patch_choices.append(current_patch_value)
        chosen_patch = st.selectbox("Patch file", patch_choices, key="assistant_patch_choice")
        if chosen_patch and (not st.session_state.get("assistant_patch_path_text")):
            st.session_state["assistant_patch_path_text"] = chosen_patch
        patch_path_text = st.text_input("Patch path", value=st.session_state.get("assistant_patch_path_text", chosen_patch), key="assistant_patch_path_text")
        review_path_text = st.text_input("Target review CSV", value="05_review/regex/regex_review.csv", key="assistant_patch_review_text")
        pc1, pc2, pc3 = st.columns(3)
        with pc1:
            if st.button("Preview patch dry-run"):
                if patch_path_text.strip():
                    run_cmd(["apply-assistant-patch", "--project", str(PROJECT), "--file", patch_path_text.strip(), "--review", review_path_text.strip() or "05_review/regex/regex_review.csv", "--dry-run"])
                else:
                    st.warning("Choose or upload a patch JSON first.")
        with pc2:
            if st.button("Apply patch"):
                if patch_path_text.strip():
                    run_cmd(["apply-assistant-patch", "--project", str(PROJECT), "--file", patch_path_text.strip(), "--review", review_path_text.strip() or "05_review/regex/regex_review.csv"])
                else:
                    st.warning("Choose or upload a patch JSON first.")
        with pc3:
            if st.button("Open patch imports"):
                open_path_in_os(imports_dir)

        if patch_report.exists():
            st.markdown("**Latest patch apply report**")
            st.dataframe(read_csv(patch_report), width="stretch")

with tab_reports:
    st.subheader("Reports and core actions")
    reports_dir = PROJECT / "07_reports"
    reports = sorted(reports_dir.glob("*.csv"), key=lambda p: p.name.lower()) if reports_dir.exists() else []
    if reports:
        chosen = st.selectbox("CSV report", [p.name for p in reports])
        st.dataframe(read_csv(reports_dir / chosen), width="stretch")
    else:
        st.info("No CSV reports yet.")
    st.divider()
    cols = st.columns(4)
    with cols[0]:
        if st.button("Status"):
            run_cmd(["status", "--project", str(PROJECT), "--update-manifest"])
    with cols[1]:
        if st.button("Doctor"):
            run_cmd(["doctor", "--project", str(PROJECT)])
    with cols[2]:
        if st.button("Normalize client"):
            run_cmd(["normalize-client", "--project", str(PROJECT), "--overwrite"])
    with cols[3]:
        if st.button("Normalize web"):
            run_cmd(["normalize-web", "--project", str(PROJECT), "--overwrite"])
