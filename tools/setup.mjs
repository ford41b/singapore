// npm run setup   Installs what is needed to change the city. Only looking at it needs none of this.
//   1. a private Python 3.13 in .venv with Blender's module, 2. the texture packer, 3. the furniture models prepared for the builder
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, rmSync, readdirSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { tmpdir } from 'node:os';
const root = resolve( import.meta.dirname, '..' ), win = process.platform === 'win32', py = resolve( root, win ? '.venv/Scripts/python.exe' : '.venv/bin/python' );
const has = c => spawnSync( c, [ '--version' ], { stdio: 'ignore' } ).status === 0, run = ( c, a, o = {} ) => { console.log( '>', c, ...a.map( x => x.length > 90 ? x.slice( 0, 90 ) + '...' : x ) ); const r = spawnSync( c, a, { stdio: 'inherit', cwd: root, ...o } ); if ( r.status !== 0 ) { console.error( `\nThis step failed: ${c} ${a[ 0 ] || ''}` ); process.exit( 1 ); } };
if ( ! existsSync( py ) ) {
	if ( has( 'uv' ) ) run( 'uv', [ 'venv', '--python', '3.13', '.venv' ] );
	else if ( has( 'python3.13' ) ) run( 'python3.13', [ '-m', 'venv', '.venv' ] );
	else { console.error( 'Python 3.13 is needed. The easiest way is uv, a small free tool that fetches it by itself:\n  Mac:      brew install uv      or   curl -LsSf https://astral.sh/uv/install.sh | sh\n  Windows:  winget install astral-sh.uv\nThen run npm run setup again.' ); process.exit( 1 ); }
}
if ( has( 'uv' ) ) run( 'uv', [ 'pip', 'install', '--python', py, '-r', 'tools/py/requirements.txt' ] ); else run( py, [ '-m', 'pip', 'install', '-r', 'tools/py/requirements.txt' ] );
// Basis Universal packs textures into KTX2. It is compiled here because there is no official download for every machine.
const bin = resolve( root, 'tools/bin', `basisu-${process.platform}-${process.arch}` + ( win ? '.exe' : '' ) );
if ( ! existsSync( bin ) ) {
	const cc = [ 'c++', 'clang++', 'g++' ].find( has ); if ( ! cc || ! has( 'git' ) ) { console.error( 'A C++ compiler and git are needed once, to build the texture packer. On a Mac run: xcode-select --install' ); process.exit( 1 ); }
	const src = join( tmpdir(), 'basis_universal' ), tag = 'v2_50', x86 = process.arch === 'x64'; if ( ! existsSync( src ) ) run( 'git', [ '-c', 'advice.detachedHead=false', 'clone', '--depth', '1', '--branch', tag, 'https://github.com/BinomialLLC/basis_universal.git', src ] );
	const files = [ 'basisu_tool.cpp', 'basisu_text_image.cpp', ...readdirSync( join( src, 'encoder' ) ).filter( f => f.endsWith( '.cpp' ) ).map( f => 'encoder/' + f ), 'encoder/3rdparty/android_astc_decomp.cpp', 'transcoder/basisu_transcoder.cpp' ]; mkdirSync( resolve( root, 'tools/bin' ), { recursive: true } );
	const flags = [ '-O2', '-std=c++17', '-w', '-fno-strict-aliasing', '-DBASISU_SUPPORT_OPENCL=0', `-DBASISU_SUPPORT_SSE=${x86 ? 1 : 0}`, '-DBASISD_SUPPORT_KTX2_ZSTD=1', ...( x86 ? [ '-msse4.1' ] : [] ), '-I.' ], objs = []; console.log( 'Compiling the texture packer (a few minutes, only once)' );
	const { availableParallelism } = await import( 'node:os' ), { spawn } = await import( 'node:child_process' ), todo = [ ...files, 'zstd/zstd.c' ], work = async () => { while ( todo.length ) { const f = todo.shift(), o = f.replace( /\W/g, '_' ) + '.o', c = f.endsWith( '.c' ); objs.push( o ); await new Promise( ( ok, no ) => spawn( c ? ( has( 'cc' ) ? 'cc' : cc ) : cc, [ ...( c ? [ '-O2', '-w' ] : flags ), '-c', f, '-o', o ], { cwd: src, stdio: 'inherit' } ).on( 'close', s => s ? no( new Error( 'could not compile ' + f ) ) : ok() ) ); } };
	await Promise.all( Array.from( { length: Math.max( 1, availableParallelism() - 1 ) }, work ) ); run( cc, [ ...objs, '-o', bin, '-lpthread', '-lm' ], { cwd: src } ); rmSync( src, { recursive: true, force: true } );
}
run( py, [ 'tools/py/import_props.py' ] );
console.log( '\nReady. Try: npm run world:check' );
