// Build only the configured Vercel root and materialize the serverless bundle.
const { build } = require('@vercel/python');
const { glob, download } = require('@vercel/build-utils');
const fs = require('node:fs');
const path = require('node:path');

async function buildPackage() {
  const source = path.resolve('source');
  const workPath = path.resolve('build');
  const bundle = path.resolve('bundle');
  fs.mkdirSync(workPath);
  fs.mkdirSync(bundle);
  const result = await build({
    files: await glob('**', source),
    workPath, repoRootPath:workPath,
    entrypoint:'app.py', config:{framework:'flask'}, meta:{}
  });
  const output = result.result?.output ?? result.output;
  const fn = output.flask ?? Object.values(output).find(value => value.handler) ?? output;
  if (!fn.handler || !fn.files) throw Error('No Flask function in deployment');
  console.log('Vercel handler:', fn.handler);
  await download(fn.files, bundle);
  fs.writeFileSync('handler', fn.handler.split('.')[0]);
}
buildPackage().catch(error => { console.error(error); process.exitCode = 1; });
