// Shared by the tools that need a browser: starts the viewer's server and a headless Chromium with WebGPU.
import { chromium } from 'playwright-core';
import { createServer } from 'vite';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
export const root = resolve( import.meta.dirname, '..' );
export function readArgs() { const args = { _: [] }; process.argv.slice( 2 ).forEach( ( a, i, all ) => { if ( /^--[\w-]+=/.test( a ) ) args[ a.slice( 2, a.indexOf( '=' ) ) ] = a.slice( a.indexOf( '=' ) + 1 ); else if ( a.startsWith( '--' ) ) args[ a.slice( 2 ) ] = all[ i + 1 ] !== undefined && ! all[ i + 1 ].startsWith( '--' ) ? all[ i + 1 ] : true; else if ( ! all[ i - 1 ]?.startsWith( '--' ) ) args._.push( a ); } ); return args; }
export async function open( { width = 1280, height = 720, verbose = false, dir = 'viewer', env = {} } = {} ) {
	Object.assign( process.env, env ); const server = await createServer( { root: `${root}/${dir}`, configFile: root + '/vite.config.js', logLevel: 'error', server: { port: 0, hmr: false, watch: null } } ); await server.listen(); const port = server.httpServer.address().port;
	const own = '/opt/pw-browsers/chromium', opts = { headless: true, args: [ '--enable-unsafe-webgpu', '--disable-gpu-watchdog', '--no-sandbox', '--js-flags=--max-old-space-size=6000' ] }, browser = await chromium.launch( existsSync( own ) ? { ...opts, executablePath: own } : { ...opts, channel: 'chrome' } );
	const page = await browser.newPage( { viewport: { width, height }, deviceScaleFactor: 1 } ); let crash; const crashed = new Promise( r => crash = r ), errors = [];
	page.on( 'console', m => { const t = m.text(); if ( m.type() === 'error' && ! /404/.test( t ) ) { errors.push( t ); console.error( t.slice( 0, 1500 ) ); } else if ( verbose || /^frame \d*[05] /.test( t ) ) console.log( t.slice( 0, 300 ) ); } );
	page.on( 'pageerror', e => { errors.push( e.message ); console.error( 'page error:', e.message, ( e.stack || '' ).slice( 0, 700 ) ); if ( /Instance|lost/i.test( e.message ) ) crash( 'graphics process stopped' ); else setTimeout( () => crash( 'page error' ), 1500 ); } );
	return { page, port, errors, ready: s => Promise.race( [ page.waitForFunction( () => document.title === 'ready', null, { timeout: s * 1000 } ), crashed.then( r => { throw new Error( r ); } ) ] ), close: async () => { await browser.close(); await server.close(); } };
}
