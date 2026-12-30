# Same stdlib suite as CI, including the benchmark helpers.
test:
    python3 -m unittest discover -s tests

# Only maintainers need the tokenizer.
context:
    npm install --prefix tools --no-save --ignore-scripts --no-audit --no-fund tiktoken@1.0.22
    node tools/check-context.cjs

# Requires the built guest from media/demo/README.md.
proof-budget: context
    node tools/check-proof.cjs
