# RepoLens AI 2.0

Local, read-only, multi-language repository analysis and onboarding report generator. Designed for developers, QA engineers, DevOps engineers and newcomers to a codebase.

## Quick start (Windows, macOS, Linux)

Install Python 3.11 or newer and Git. Clone the repository, then open a terminal **inside the project folder**.

```bash
git clone https://github.com/pkiran1004/RepoLens-AI-2.0.git
cd RepoLens-AI-2.0
python --version
python -m repolens --help
```

Alternatively, download and extract the repository ZIP from GitHub. On Windows use PowerShell; on macOS/Linux use a terminal (replace `python` with `python3` if necessary). The baseline needs no pip dependencies, internet access or AI model.

```powershell
python repolens.py "D:\Projects\MyApplication"
python repolens.py "D:\Projects\MyApplication" --output "D:\Reports\MyApplication"
```

On macOS/Linux use `python3` if needed and a POSIX directory path. Output must be new or empty. By default a timestamped report folder is created in the current working directory. Prefer storing reports outside the target repository.

Try the included sample (independent snippets, not a deployable application):

```bash
python -m repolens examples/polyglot --output example-report
```

Open `example-report/report.html`. Keep its `diagrams` folder alongside it. Use the report's **Print / Save PDF** button to export through the browser. The HTML works offline and supports filtering table rows. JSON and CSV exports are useful for automation and spreadsheets.

## Optional local AI (recommended for deeper explanations)

Install Ollama from https://ollama.com/ and download a local model appropriate for your available RAM/VRAM. Verify its exact installed tag with `ollama list`. For example, if you have installed `qwen2.5-coder:7b`:

```powershell
ollama list
python repolens.py "D:\Projects\MyApplication" --ollama-model qwen2.5-coder:7b --ai-max-requests 100
```

For richer explanations using actual code and README excerpts, explicitly opt in:

```powershell
python repolens.py "D:\Projects\MyApplication" --ollama-model qwen2.5-coder:7b --ai-source --ai-max-requests 200 --ai-timeout 300
```

The model first receives a bounded structural overview, then batches of up to 12 symbols per file. With `--ai-source`, up to 12,000 characters of code per batch and bounded README excerpts are sent to the loopback Ollama API, except files with recognized credential-like patterns. Only metadata is sent by default. This is **not** comprehensive secret detection. Use only trusted local models and disable cloud features/network access as appropriate for sensitive repositories. The program requests only 127.0.0.1:11434, disables proxies and redirects, rejects cloud-tagged models, and does not invoke model-provided commands or tools; it cannot control how the local server processes data. Model output is advisory, never executed, escaped in HTML, and may contain hallucinations or sensitive information. Review before sharing. AI requests are sequential and bounded. If unavailable, the static report is still generated. Live Ollama was not available in the development environment; mock integration tests passed.

## Optional syntax parser installation

Python uses the built-in `ast` module. Other languages have a dependency-free pattern extractor. Modern Tree-sitter integration can be enabled by installing optional parser wheels:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-parsers.txt
```

On Linux/macOS activate with `source .venv/bin/activate`. Install individual grammar packages if the full requirements installation fails. Parser packages need compatible native wheels. The analyzer automatically falls back to language heuristics if a parser is missing or incompatible. Tree-sitter is a syntax parser, not a semantic compiler; support varies by grammar and node mapping. The optional parser bindings were unavailable in the build environment and have **not** been integration-tested. Use `--no-tree-sitter` for the tested baseline.

| Analysis tier | Languages / formats |
|---|---|
| Python AST | Python: named functions, async functions, nested classes, parameters, return forms, raised exception expressions, statements, calls, decorators, import candidates |
| Tested basic language extraction | JavaScript, TypeScript, Java, Go, C#, C, C++, Rust, Ruby, PHP, Kotlin, Swift, Scala, Shell, PowerShell, Lua, R, Dart, Groovy (20 languages including Python) |
| Additional heuristic extensions | JSX, TSX, Vue, Svelte, C/C++ headers, Gradle, Bash/Zsh; embedded code and complex constructs have partial support |
| Configuration evidence | JSON package manifests, requirements, TOML, Maven XML, .csproj, Go manifests, Gradle, Gemfile, Dockerfile, Terraform/HCL, YAML CI/CD and Kubernetes kind candidates, simple SQL CREATE TABLE |
| Inventory only where no specialized extractor applies | HTML/CSS, Markdown, XML, GraphQL, Protocol Buffers, notebooks, lockfiles, batch and other recognized formats |

## Outputs

```
repolens-report-.../
  report.html           offline browser report, navigation and search
  report.md             full Markdown report
  report.json           structured analysis, limitations and AI outputs
  files.csv             scanned file inventory
  symbols.csv           declaration-level catalog
  test-cases.csv        proposed test scenarios and priorities
  findings.csv          review candidates
  diagrams/             8 graph types, each .mmd and .svg
```

The report includes an executive overview, coverage/skips, onboarding path, stack and dependencies, folder structure, entry points, per-file and per-symbol explanations, parameter/call/statement evidence, candidate APIs, SQL relationships, environment variable names, deployment/CI evidence, security review, testing strategy, test catalog, readiness evidence index, improvement opportunities, troubleshooting and interview preparation. Optional AI adds natural-language purpose, examples and more specific suggestions.

The eight diagrams are directory tree, candidate module dependencies, candidate function calls, class/type inventory and detected Python inheritance, SQL table references, API-to-file map, logical role architecture, and deployment evidence. Offline SVG previews are capped at 100 nodes/250 edges and labeled; Mermaid source includes all generated graph nodes and edges. No fabricated runtime sequence or network topology: those require actual traces and runtime context.

## Configuration and safety

```bash
python -m repolens --help
python -m repolens /path/to/project --max-files 5000 --max-bytes 1000000 --ignore 'generated/*' --ignore '*.min.js'
```

Default limits: 3,000 supported files and 512,000 bytes per file. Only UTF-8 text is processed. Common dependency/build/cache directories, symlinks and secret-like file names are excluded. `.gitignore` is not interpreted; use repeated `--ignore` glob flags. The tool never imports target code, runs project scripts, installs project dependencies, executes tests or deploys infrastructure. It reads a user-authorized directory; not a hardened sandbox against a concurrently modified or hostile filesystem. Report metadata can itself contain confidential information. Keep reports local and inspect before publishing. The directory scanner is intentionally non-destructive and refuses nonempty output folders.

## Interpreting results

- AST/syntax-tree facts are syntax-level, not runtime facts. Heuristics can miss declarations, overloads, decorators, complex signatures, nested scopes, comments, and dynamic behavior. Ruby/Lua fallback may only cover the declaration line; call/branch lists may be incomplete. Import, API, config and SQL extractors use limited patterns. Do not treat absence of an item as proof it does not exist.
- Call edges are candidate name matches within language families, preferring local and imported files; dynamic dispatch, aliases, overloads and cross-language service calls are not resolved. Unmatched or ambiguous calls are counted.
- Physical and nonblank line counts are not true code LOC. Branch indicators are not validated cyclomatic complexity. No measured coverage, benchmark, live schema, dependency audit or security certification.
- The 0–100 artifact evidence index is a transparent weighted checklist of recognized documentation/test/manifests/CI/entrypoint/parse/deployment evidence. It is not a quality, security, release readiness or business prediction. Missing evidence can be inapplicable or skipped. Do not compare repositories using it as a quality ranking.
- Test case expected results are suggested contracts to validate with requirements; no tests were run against the analyzed project. No automatic target-code modification.

## Source layout

```
repolens.py             convenient command-line launcher
repolens/__main__.py    CLI argument parsing and orchestration
repolens/parsers.py     Python AST, optional Tree-sitter, heuristic language adapters
repolens/engine.py      scanner, metadata, config, graphs, tests, scoring
repolens/ai.py          optional loopback model integration
repolens/diagrams.py    SVG and Mermaid generators
repolens/report.py      HTML, Markdown, JSON and CSV generation
tests/                 automated tests
examples/polyglot/     multi-language sample repository
```

## Development and verification

```bash
python -m unittest discover -s tests -v
python -m repolens examples/polyglot --output sample-output --no-tree-sitter
```

The nine included test methods cover 20 language samples, AST evidence, syntax failure, comment/string masking, dependency/SQL extraction, scan/export/secret-pattern filtering, mocked AI success/failure, overwrite prevention and HTML escaping. Baseline verified using Python 3.13 on Linux; Windows/macOS and optional native parsers/live AI are not verified here. CI runs Python 3.11 and 3.13 on Ubuntu and Windows when the project is pushed to GitHub Actions (workflow provided; not run here).

## Future development

Language-specific semantic analyzers (LSP/compiler APIs), reliable dependency resolution, ORM and OpenAPI parsing, runtime traces and verified sequence diagrams, actual coverage/SAST/dependency audit imports, opt-in execution in a hardened sandbox, incremental caching, richer file-level AI indexing, conversational UI, and a direct PDF renderer. These are not part of the current release.
