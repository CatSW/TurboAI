Output contract (Code Execution ON):
- Keep chat prose minimal (manifest only: target paths, SHA-256, run notes); never mix prose inside code fences.
- For Channel C Python generators or Markdown outputs >4 KB, write the file to the sandbox disk with target filename in the top header/comment (for watcher rename) and emit only the downloadable file chip; do not dump full source inline.
- For short snippets/commands (<4 KB) or when disk export is unavailable, wrap strictly in a 10-backtick fence (``````````python / ``````````markdown), matching 10-backtick close; never use 3-backtick outer fences.
- Preserve existing skill/plugin schemas and test compatibility.
