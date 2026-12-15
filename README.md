# RepoLens AI 2.0 — Advanced local project intelligence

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
repolens/advanced.py    Graph analytics, snapshots, evidence imports, search and exports
repolens/explore.py     Saved-report question and impact explorer
repolens/gui.py         Optional Tk desktop launcher
tests/                 automated tests
examples/polyglot/     multi-language sample repository
```

## Development and verification

```bash
python -m unittest discover -s tests -v
python -m repolens examples/polyglot --output sample-output --no-tree-sitter
```

The original nine test methods cover 20 language samples, AST evidence, syntax failure, comment/string masking, dependency/SQL extraction, scan/export/secret-pattern filtering, mocked AI success/failure, overwrite prevention and HTML escaping. Baseline verified using Python 3.13 on Linux; Windows/macOS and optional native parsers/live AI are not verified here. CI runs Python 3.11 and 3.13 on Ubuntu and Windows when the project is pushed to GitHub Actions (workflow provided; not run here).

## Development direction

Language-specific semantic analyzers (LSP/compiler APIs), reliable dependency resolution, full ORM and OpenAPI parsing, verified runtime traces, dependency audits, incremental caching and a direct PDF renderer remain future work. See the advanced features below for implemented changes.

## Version 2.0 — advanced intelligence

The original GitHub repository name is retained for compatibility. This release preserves the dependency-free v2 scanner and extends it without executing target code. Use Python 3.11+; all core additions use the standard library. The optional desktop launcher needs Tkinter (on some Linux distributions install the OS package `python3-tk`). No separate server, API key or database is required.

### Choose the right analysis mode

| Mode | Command / option | Purpose |
|---|---|---|
| Standard static scan | `python -m repolens PROJECT` | Offline structural evidence and 12 diagrams |
| Extended inventory | `--include-unknown-text` | Bounded UTF-8 inventory for unrecognized extensions; binaries still skipped |
| Local AI | `--ollama-model MODEL` | Explain extracted evidence |
| AI with code excerpts | `--ai-source` | Explicit opt-in to transmit bounded source to trusted loopback model |
| Deep AI | `--ai-deep` | One request per symbol plus inventory-only files, up to request budget; not unlimited |
| Desktop | `python -m repolens.gui` | Choose directories and model, launch analyzer and open HTML |
| Saved report explorer | `python -m repolens.explore REPORT_JSON QUESTION` | Search evidence without rereading project |

```powershell
python -m repolens "D:\Projects\MyApplication" --output "D:\Reports\MyApplication-v2" --include-unknown-text --impact "backend/service.py" --question "How does authentication work?"
```

For per-symbol AI onboarding, install a trusted local Ollama model first (see earlier section):

```powershell
python -m repolens "D:\Projects\MyApplication" --output "D:\Reports\MyApplication-ai" --ollama-model qwen2.5-coder:7b --ai-source --ai-deep --ai-max-requests 500 --ai-timeout 300
```

AI requests are sequential and the request budget can leave files unexplained. Source excerpts are truncated to existing bounds; do not assume a long function is fully explained. Up to ten explicit `--question` AI answers use a separate budget of one request per question. Reports remain useful without AI. Never use a model that forwards private data externally. The report may contain metadata and AI-generated text, so review it before sharing.

### Language and project coverage

In addition to the original twenty tested programming/scripting languages, the dependency-free extractor now has named declaration rules for Elixir, Erlang, Haskell, F#, OCaml, Visual Basic, Nim, Zig, Julia, Perl, Tcl, Solidity, GDScript, Fortran, VHDL, Verilog, Apex, shader code and Clojure. Each has a minimal extraction regression test, not comprehensive language conformance. Many are line-only candidates; bodies, types, imports, call graphs and parameters can be incomplete. Additional formats such as COBOL, Assembly, MATLAB/Objective-C, Bicep, Nix, CUE, Rego, Prisma, Razor, Thrift and templates are recognized at inventory level. Unknown text is opt-in. Binary executables, archives, encrypted or non-UTF-8 data and generated/dependency directories are not deeply analyzed. No claim of universal semantic support.

Project profile candidates are based on manifests, languages and directory clues: web/frontend, backend, Python packages, JVM/Android, .NET, Node workspaces, Go/Rust/native, data/ML/notebooks, databases, IaC/platform, mobile, game/embedded/hardware, documentation and API contracts. A repository may match multiple profiles. GraphQL, Protobuf, OpenAPI, notebook cells, HTML IDs, CSS selector clues, Make/CMake targets and hardware declarations have metadata extractors. These are structural clues, not a verified runtime topology or an exhaustive parser.

### Change intelligence and regression planning

The report now includes candidate strongly connected dependency groups, top 30 dependency hotspots (direct and transitive consumers), exact normalized token fingerprint duplicate candidates and reverse-graph impact queries. `--impact` accepts an exact relative path, a symbol ID from the report or a symbol name; ambiguous names are returned separately. Graphs are approximate, so absence of a dependency is not proof of independence.

```bash
python -m repolens examples/polyglot --output baseline --impact backend/service.py
# After changing the project, use the same scan filters and a new report directory.
python -m repolens examples/polyglot --output changed --compare baseline/snapshot.json --impact backend/service.py
python -m repolens.explore changed/report.json "service" --impact backend/service.py
```

Snapshots use SHA-256 of scanned file bytes, relative paths and scan settings, not stored source text. The comparison identifies added, changed, unchanged and currently absent files. Absent does not mean deleted; filters and scan limits can change. Fingerprint matches are review candidates, not semantic clones. The explorer uses keyword matching over extracted evidence, not embeddings, and loads reports up to 20 MB. With `--ollama-model MODEL`, an advisory answer is generated from matched metadata only.

### Import actual test evidence

RepoLens never executes untrusted target tests. Run tests separately in an authorized isolated environment, then supply existing results to the scanner:

```bash
python -m repolens /path/to/project -o qa-report --junit /path/to/junit.xml --cobertura /path/to/coverage.xml --lcov /path/to/lcov.info
```

Each file is optional and repeatable (maximum 20 MB per artifact). JUnit counts testcase elements; Cobertura uses root line totals; LCOV counts distinct source/line entries. XML DTD and entity declarations are rejected. No test messages or absolute LCOV paths are exported by the evidence importer. Imported results are displayed separately and are not verified for age or association with this revision. Generated tests remain proposed, not executed. `traceability.csv` maps proposals to source locations.

### Additional exports and diagrams

| Output | Contents |
|---|---|
| `snapshot.json` | File hashes and scan metadata for later comparison |
| `sbom.cdx.json` | CycloneDX-format declared package-name inventory; no resolved versions, transitive completeness, or vulnerability assessment |
| `findings.sarif` | SARIF-format candidate findings for review tools (note severity, no verified vulnerabilities) |
| `dependency-hotspots.csv` | Dependency consumer metrics |
| `traceability.csv` | Proposed test ID, source, level, priority and execution status |
| `diagrams/dependency-cycles.*` | Candidate cycle groups |
| `diagrams/change-impact.*` | Requested impact relationships |
| `diagrams/test-traceability.*` | Test proposals mapped to source |
| `diagrams/function-operations.*` | Function statement/operation clues, not runtime order |

All previous exports remain. Use HTML **Print / Save PDF** for PDF export. SVG preview sizes are bounded; Mermaid sources preserve generated graph nodes and edges. No Graphviz, remote scripts, cloud AI, or target execution is required for baseline mode.

### Validation and remaining limits

Run `python -m unittest discover -s tests -v`. The advanced edition adds eight test methods for the 19 additional declaration adapters, deep/cyclic graphs, impact, snapshot comparison, search, test artifact import, API/notebook evidence, duplicate fingerprinting, desktop argument construction and CLI export. Baseline verification: 17 test methods passed on Linux. The Tk GUI was not visually exercised in a desktop session; its command construction is tested. Live Ollama and optional Tree-sitter integrations remain unverified in this environment. CI is provided for Windows and Linux. No target commands, tests or builds run. There is no native compiler/LSP semantic indexing, dynamic tracing, automated remediation, resolved vulnerability scanner, actual benchmark, vector database, native PDF writer or universal language parser in this release. These require separate verified integrations. Treat estimates and static candidate relationships accordingly.
