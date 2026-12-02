# Vendored wterm

The playground's terminal seat loads these local files instead of a CDN, so no outside
server can change what runs next to the bridge.

| File | What | sha256 |
|---|---|---|
| `wterm-bundle.js` | @wterm/dom 0.6.1 + @wterm/just-bash 0.6.1 + just-bash 3.6.0, bundled | `487aef71dc9ecb5b129628fd765625b379e0164ef6e96b32b487ff3595bbc604` |
| `wterm-terminal.css` | @wterm/dom 0.6.1 `src/terminal.css`, unchanged | `01be4dbfb085f9367315a4e38eb14b370cb4e00b2e60a483dd1ec4a5139a0f66` |

just-bash's browser build imports `node:zlib`, which browsers don't have. esm.sh used to
swap in a substitute silently; here `zlib-shim.js` does it openly with fflate (MIT), so the
sandbox's gzip/gunzip commands still work.

## Rebuild and verify

```bash
mkdir /tmp/wt && cd /tmp/wt && npm init -y
npm i @wterm/dom@0.6.1 @wterm/just-bash@0.6.1 just-bash@3.6.0 fflate@0.8.2 esbuild
cp <repo>/playground/vendor/{entry.js,zlib-shim.js} .
npx esbuild entry.js --bundle --format=esm --platform=browser --minify \
  --legal-comments=eof --alias:node:zlib=./zlib-shim.js --outfile=wterm-bundle.js
sha256sum wterm-bundle.js   # compare with the table above
```

Licenses: `LICENSES.txt`.
