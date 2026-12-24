// world:look --before : draws the same view from the last commit and puts the two pictures side by side.
// It unpacks the committed viewer and built city into .before (outside any folder called cache, which the page server never serves) (nothing is rebuilt) and runs that copy's own look tool.
import { spawnSync, execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { open, root } from './browser.mjs';
const git = ( ...a ) => execFileSync( 'git', a, { cwd: root, encoding: 'utf8', maxBuffer: 1e9 } ).trim();
export function oldPicture( argv, out ) {
	const dir = resolve( root, '.before' ), rev = git( 'rev-parse', 'HEAD' ), mark = dir + '/rev';
	if ( ! existsSync( mark ) || readFileSync( mark, 'utf8' ) !== rev ) {
		rmSync( dir, { recursive: true, force: true } ); mkdirSync( dir, { recursive: true } ); const parts = [ 'city/build', 'city/runtime', 'city/world', 'viewer', 'tools/look.mjs', 'tools/browser.mjs', 'vite.config.js', 'package.json' ].filter( p => git( 'ls-tree', 'HEAD', p ) );
		if ( spawnSync( `git archive HEAD ${parts.join( ' ' )} | tar -x -C "${dir}"`, { cwd: root, shell: true, stdio: 'inherit' } ).status ) throw new Error( 'The last commit could not be unpacked.' );
		symlinkSync( resolve( root, 'node_modules' ), dir + '/node_modules', 'junction' ); writeFileSync( mark, rev );
	}
	if ( ! existsSync( dir + '/city/build/manifest.json' ) ) throw new Error( 'The last commit holds no built city, so there is nothing to compare with. Run npm run world:build and commit first.' );
	const pass = []; for ( let i = 0; i < argv.length; i ++ ) { if ( argv[ i ] === '--before' ) continue; if ( argv[ i ] === '--out' ) { i ++; continue; } pass.push( argv[ i ] ); }
	if ( spawnSync( process.execPath, [ 'tools/look.mjs', ...pass, '--out', out ], { cwd: dir, stdio: 'inherit' } ).status ) throw new Error( 'The old version could not be drawn.' );
}
export async function sideBySide( a, b, out, W, H ) {
	const { chromium } = await import( 'playwright-core' ), own = '/opt/pw-browsers/chromium', br = await chromium.launch( existsSync( own ) ? { executablePath: own, args: [ '--no-sandbox' ] } : { channel: 'chrome' } ), wide = W >= H * 2, p = await br.newPage( { viewport: wide ? { width: W, height: H * 2 + 4 } : { width: W * 2 + 4, height: H } } ), u = f => 'data:image/png;base64,' + readFileSync( f ).toString( 'base64' );
	await p.setContent( `<body style="margin:0;background:#fff;display:flex;gap:4px;flex-direction:${wide ? 'column' : 'row'};font:15px system-ui;color:#fff">${[ [ a, 'Last commit' ], [ b, 'Now' ] ].map( ( [ f, t ] ) => `<div style="position:relative;width:${W}px;height:${H}px"><img src="${u( f )}"><b style="position:absolute;left:10px;top:8px;background:#000a;padding:3px 9px;border-radius:4px">${t}</b></div>` ).join( '' )}` ); await p.screenshot( { path: out } ); await br.close();
}
