// Runs one of the Python tools with the project's own Python.  node tools/py.mjs build.py --draft
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
const root = resolve( import.meta.dirname, '..' ), py = [ '.venv/bin/python', '.venv/Scripts/python.exe' ].map( p => resolve( root, p ) ).find( existsSync ); if ( ! py ) { console.error( 'The build tools are not installed yet. Run: npm run setup' ); process.exit( 1 ); }
const [ script, ...args ] = process.argv.slice( 2 ); process.exit( spawnSync( py, [ resolve( root, 'tools/py', script ), ...args ], { stdio: 'inherit' } ).status ?? 1 );
