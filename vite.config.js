import { defineConfig } from 'vite';
import { cpSync, existsSync, createReadStream, statSync } from 'node:fs';
import { resolve, join, normalize } from 'node:path';
const root = import.meta.dirname, serve = { '/city/build/': join( root, 'city/build' ), '/basis/': join( root, 'node_modules/three/examples/jsm/libs/basis' ) };
const types = { '.json': 'application/json', '.js': 'text/javascript', '.wasm': 'application/wasm' };
// the generated city is served as plain files next to the page, never bundled
const cityFiles = { name: 'city-files', configureServer( s ) { s.middlewares.use( use ); }, configurePreviewServer( s ) { s.middlewares.use( use ); },
	// a finished site has to carry the city along: everything the page can ask for, but no working files of the build
	writeBundle( { dir } ) { for ( const k in serve ) { if ( ! existsSync( serve[ k ] ) ) throw new Error( `${serve[ k ]} is missing, so the finished site would be empty.` ); cpSync( serve[ k ], join( dir, k ), { recursive: true, filter: f => ! /[\\/]build[\\/](cache|looks)$|\.(new|key|md)$/.test( f ) } ); } } };
function use( req, res, next ) { const u = decodeURIComponent( req.url.split( '?' )[ 0 ] ); for ( const k in serve ) if ( u.startsWith( k ) ) { const f = normalize( join( serve[ k ], u.slice( k.length ) ) ); if ( ! f.startsWith( serve[ k ] ) || u.slice( k.length ).startsWith( 'cache/' ) || ! existsSync( f ) || ! statSync( f ).isFile() ) { res.statusCode = 404; return res.end(); } res.setHeader( 'Content-Type', types[ f.slice( f.lastIndexOf( '.' ) ) ] || 'application/octet-stream' ); res.setHeader( 'Content-Length', statSync( f ).size ); res.setHeader( 'Cache-Control', 'no-cache' ); return createReadStream( f ).pipe( res ); } next(); }
// three.js without its debugging maps: 7 MB instead of 24
const noMaps = { name: 'no-maps', transform( code, id ) { if ( id.includes( '/node_modules/' ) ) return { code, map: { mappings: '' } }; } };
export default defineConfig( ( { mode } ) => ( { root: join( root, mode === 'starter' ? 'starter' : 'viewer' ), publicDir: false, plugins: [ cityFiles, noMaps ], build: { target: 'esnext', outDir: join( root, 'dist' ), emptyOutDir: true }, server: { port: 5173, fs: { allow: [ root ] } }, optimizeDeps: { exclude: [ 'three' ] }, esbuild: { target: 'esnext' } } ) );
